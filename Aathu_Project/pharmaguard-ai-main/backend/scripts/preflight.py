"""Startup validator for the PharmaGuard backend.

Run standalone before `uvicorn` to catch config problems early:

    python scripts/preflight.py

Also imported by `main.py` — startup logs the same summary but never crashes,
so the server still boots and reports subsystem status via `/api/status`.

Every failed check prints exactly how to fix it. No silent failures.
"""
from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

# Make `app.*` importable when running as `python scripts/preflight.py`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402


@dataclass
class Check:
    name: str
    ok: bool | None  # None = "unknown / optional"
    detail: str
    fix: str = ""


def _check_env() -> list[Check]:
    checks: list[Check] = []
    checks.append(
        Check(
            "DATABASE_URL",
            bool(settings.database_url and "://" in settings.database_url),
            settings.database_url.split("@")[-1] if settings.database_url else "(unset)",
            fix="Set DATABASE_URL in backend/.env (Supabase → Project Settings → Database → Connection string).",
        )
    )
    checks.append(
        Check(
            "SUPABASE_JWT_SECRET",
            bool(settings.supabase_jwt_secret),
            "set" if settings.supabase_jwt_secret else "(unset)",
            fix="Copy the JWT Secret from Supabase → Project Settings → API → JWT Secret into backend/.env.",
        )
    )
    checks.append(
        Check(
            "STORAGE_DIR",
            settings.storage_dir.exists() and settings.storage_dir.is_dir(),
            str(settings.storage_dir.resolve()),
            fix=f"mkdir -p {settings.storage_dir} (or set STORAGE_DIR to a writable path).",
        )
    )
    checks.append(
        Check(
            "ALLOWED_ORIGINS",
            bool(settings.allowed_origins_list),
            ", ".join(settings.allowed_origins_list) or "(empty)",
            fix="Set ALLOWED_ORIGINS in backend/.env to a comma-separated list of frontend URLs.",
        )
    )
    return checks


def _check_import(module: str, purpose: str) -> Check:
    try:
        importlib.import_module(module)
        return Check(module, True, purpose)
    except Exception as e:  # noqa: BLE001
        optional = module in {"paddleocr", "ultralytics", "torch", "pyzbar.pyzbar"}
        fix = f"pip install {module}  # (optional AI dep)" if optional else f"pip install {module}"
        if module == "pyzbar.pyzbar":
            fix = (
                "pyzbar's bundled libzbar DLL is missing a dependency on this system "
                "(common on Windows). barcode_detector.py already degrades gracefully "
                "at runtime — install the zbar shared library if you need real QR/"
                "barcode decoding, e.g. via the zbar-shared conda package."
            )
        return Check(
            module,
            None if optional else False,
            f"{purpose} — import failed: {e}",
            fix=fix,
        )


def _check_deps() -> list[Check]:
    return [
        _check_import("fastapi", "web framework"),
        _check_import("sqlalchemy", "database ORM"),
        _check_import("psycopg", "Postgres driver"),
        _check_import("jwt", "Supabase JWT verification"),
        _check_import("cv2", "OpenCV image decoding"),
        _check_import("PIL", "Pillow image handling"),
        _check_import("reportlab", "PDF report generation"),
        _check_import("pyzbar.pyzbar", "QR / barcode decoding"),
        _check_import("paddleocr", "PaddleOCR text recognition"),
        _check_import("ultralytics", "YOLOv8 detector"),
        _check_import("torch", "PyTorch classifier backend"),
    ]


def _check_weights() -> list[Check]:
    def one(label: str, path_str: str, env_var: str) -> Check:
        if not path_str:
            return Check(
                label,
                None,
                "(not configured)",
                fix=f"Set {env_var} in backend/.env to point at your trained weights, or leave unset to disable this stage.",
            )
        p = Path(path_str)
        return Check(
            label,
            p.exists(),
            str(p.resolve()) if p.exists() else f"{p} (missing)",
            fix=f"Place the trained file at {p} or update {env_var}. See backend/models/README.md.",
        )

    return [
        one("YOLOv8 detector weights", settings.yolo_weights, "YOLO_WEIGHTS"),
        one("MobileNetV2 classifier weights", settings.classifier_weights, "CLASSIFIER_WEIGHTS"),
    ]


def _check_ollama() -> Check:
    try:
        import httpx

        r = httpx.get(f"{settings.ollama_host}/api/tags", timeout=2.0)
        r.raise_for_status()
        models = {m.get("name", "").split(":")[0] for m in r.json().get("models", [])}
        wanted = settings.ollama_vision_model.split(":")[0]
        if wanted in models:
            return Check("Ollama vision model", True, f"{settings.ollama_vision_model} is pulled")
        return Check(
            "Ollama vision model",
            None,
            f"Ollama is running but '{settings.ollama_vision_model}' is not pulled",
            fix=f"ollama pull {settings.ollama_vision_model}",
        )
    except Exception as e:  # noqa: BLE001
        return Check(
            "Ollama vision model",
            None,
            f"Ollama unreachable at {settings.ollama_host}: {e}",
            fix="Install Ollama (https://ollama.com), run `ollama serve`, then "
            f"`ollama pull {settings.ollama_vision_model}`. Optional — the OCR "
            "stage degrades gracefully without it.",
        )


def _check_database() -> Check:
    try:
        from app.db.session import ping_db

        ok = ping_db()
        return Check(
            "Postgres reachable",
            ok,
            "SELECT 1 succeeded" if ok else "connection failed",
            fix="Verify DATABASE_URL, network access, and that the Supabase project is not paused.",
        )
    except Exception as e:  # noqa: BLE001
        return Check(
            "Postgres reachable",
            False,
            f"{e.__class__.__name__}: {e}",
            fix="Verify DATABASE_URL syntax and that psycopg is installed.",
        )


def run() -> int:
    """Return a Unix-style exit code: 0 = healthy, 1 = at least one hard failure."""
    print("PharmaGuard backend — preflight")
    print("=" * 60)
    groups: list[tuple[str, Callable[[], list[Check]] | Callable[[], Check]]] = [
        ("Environment", _check_env),
        ("Python dependencies", _check_deps),
        ("Model weights", _check_weights),
        ("Ollama", lambda: [_check_ollama()]),
        ("Database", lambda: [_check_database()]),
    ]
    hard_failures = 0
    for title, fn in groups:
        print(f"\n[{title}]")
        for c in fn():
            icon = {True: "✓", False: "✗", None: "•"}[c.ok]
            print(f"  {icon} {c.name}: {c.detail}")
            if c.ok is False:
                hard_failures += 1
                if c.fix:
                    print(f"      fix → {c.fix}")
    print("\n" + "=" * 60)
    if hard_failures:
        print(f"{hard_failures} check(s) failed. See fix lines above.")
        return 1
    print("All required checks passed. Optional AI deps marked with • can be installed later.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
