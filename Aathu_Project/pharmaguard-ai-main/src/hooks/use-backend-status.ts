import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

export type BackendStatus = "checking" | "online" | "offline";

export type BackendStatusInfo = {
  status: BackendStatus;
  url: string;
  latencyMs: number | null;
  lastChecked: Date | null;
};

const POLL_MS = 15_000;
const TIMEOUT_MS = 4_000;

async function ping(): Promise<{ ok: boolean; latencyMs: number | null }> {
  const started = performance.now();
  try {
    const ctrl = new AbortController();
    const t = window.setTimeout(() => ctrl.abort(), TIMEOUT_MS);
    const res = await fetch(`${API_BASE_URL}/healthz`, {
      method: "GET",
      signal: ctrl.signal,
      cache: "no-store",
    });
    window.clearTimeout(t);
    return { ok: res.ok, latencyMs: Math.round(performance.now() - started) };
  } catch {
    return { ok: false, latencyMs: null };
  }
}

/**
 * Poll the FastAPI backend's /healthz endpoint. Reconnects automatically
 * as soon as the backend becomes available again.
 */
export function useBackendStatus(): BackendStatusInfo {
  const [info, setInfo] = useState<BackendStatusInfo>({
    status: "checking",
    url: API_BASE_URL,
    latencyMs: null,
    lastChecked: null,
  });

  useEffect(() => {
    let alive = true;

    async function check() {
      const { ok, latencyMs } = await ping();
      if (!alive) return;
      setInfo({
        status: ok ? "online" : "offline",
        url: API_BASE_URL,
        latencyMs,
        lastChecked: new Date(),
      });
    }

    check();
    const interval = window.setInterval(check, POLL_MS);
    const onFocus = () => check();
    window.addEventListener("focus", onFocus);
    window.addEventListener("online", onFocus);

    return () => {
      alive = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("online", onFocus);
    };
  }, []);

  return info;
}
