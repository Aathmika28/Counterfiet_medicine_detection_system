"""PDF report generator using ReportLab."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    Table,
    TableStyle,
)
from reportlab.lib import colors


def generate_pdf(
    output_path: Path,
    verification_id: str,
    user_email: str,
    image_path: Path,
    result: dict[str, Any],
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, title="PharmaGuard Report")
    styles = getSampleStyleSheet()
    story: list[Any] = []

    story.append(Paragraph("PharmaGuard AI — Verification Report", styles["Title"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"Verification ID: {verification_id}", styles["Normal"]))
    story.append(Paragraph(f"User: {user_email or 'n/a'}", styles["Normal"]))
    story.append(Paragraph(f"Generated: {datetime.utcnow().isoformat()}Z", styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))

    try:
        story.append(Image(str(image_path), width=12 * cm, height=8 * cm, kind="proportional"))
    except Exception:
        story.append(Paragraph("(Image preview unavailable.)", styles["Italic"]))
    story.append(Spacer(1, 0.5 * cm))

    decision = str(result.get("decision", "inconclusive")).upper()
    risk = float(result.get("risk_score") or 0.0)
    tbl = Table(
        [["Decision", decision], ["Risk score", f"{risk:.2f}"]],
        colWidths=[4 * cm, 10 * cm],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5f2")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph("<b>OCR</b>", styles["Heading3"]))
    story.append(Paragraph((result.get("ocr_text") or "No text extracted.").replace("\n", "<br/>"), styles["Normal"]))
    story.append(Spacer(1, 0.3 * cm))

    for key, label in [
        ("qr_result", "QR / Barcode"),
        ("packaging_result", "Packaging comparison"),
        ("texture_result", "Texture analysis"),
        ("classification_result", "Classification"),
        ("vlm_result", "AI extraction (Ollama vision model)"),
        ("batch_result", "Batch registry check"),
    ]:
        story.append(Paragraph(f"<b>{label}</b>", styles["Heading3"]))
        data = result.get(key) or {}
        text = ", ".join(f"{k}: {v}" for k, v in data.items()) or "n/a"
        story.append(Paragraph(text, styles["Normal"]))
        story.append(Spacer(1, 0.2 * cm))

    story.append(Paragraph("<b>Explainable AI summary</b>", styles["Heading3"]))
    exp = result.get("explanation") or {}
    story.append(Paragraph(exp.get("summary", "Explanation unavailable."), styles["Normal"]))
    for r in exp.get("reasons", []) or []:
        story.append(Paragraph(f"• {r}", styles["Normal"]))

    doc.build(story)
