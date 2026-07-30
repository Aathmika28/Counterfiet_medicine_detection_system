import { useEffect, useState } from "react";
import { useBackendStatus } from "@/hooks/use-backend-status";
import { API_BASE_URL } from "@/lib/api";
import { Check, X, HelpCircle, Loader2 } from "lucide-react";

type SystemStatus = {
  backend?: boolean;
  detector_model_loaded?: boolean | null;
  classifier_model_loaded?: boolean | null;
  ocr_ready?: boolean | null;
  qr_ready?: boolean | null;
  opencv_ready?: boolean | null;
  database?: boolean | null;
  storage?: boolean | null;
  uptime_seconds?: number;
};

const LABELS: Array<[keyof SystemStatus, string]> = [
  ["backend", "Backend"],
  ["detector_model_loaded", "Detector model"],
  ["classifier_model_loaded", "Classifier model"],
  ["ocr_ready", "OCR"],
  ["qr_ready", "QR / Barcode"],
  ["opencv_ready", "OpenCV"],
  ["database", "Database"],
  ["storage", "Storage"],
];

/**
 * Live subsystem status panel. Reads real values from GET /api/status —
 * never fabricates. Missing components are shown as "Unknown", not green.
 */
export function SystemStatusPanel() {
  const { status: backend, latencyMs, lastChecked } = useBackendStatus();
  const [detail, setDetail] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (backend !== "online") {
      setDetail(null);
      return;
    }
    let alive = true;
    setLoading(true);
    fetch(`${API_BASE_URL}/api/status`, { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => alive && setDetail(d))
      .catch(() => alive && setDetail(null))
      .finally(() => alive && setLoading(false));
    const t = window.setInterval(() => {
      fetch(`${API_BASE_URL}/api/status`, { cache: "no-store" })
        .then((r) => r.json())
        .then((d) => alive && setDetail(d))
        .catch(() => {});
    }, 30_000);
    return () => {
      alive = false;
      window.clearInterval(t);
    };
  }, [backend]);

  return (
    <div className="rounded-lg border border-border bg-card p-4 text-sm shadow-soft">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-semibold">System status</h3>
        <span className="text-xs text-muted-foreground">
          {lastChecked ? `Checked ${lastChecked.toLocaleTimeString()}` : "—"}
        </span>
      </div>

      {backend !== "online" && (
        <p className="mb-3 rounded-md border border-warning/40 bg-warning/10 p-2 text-xs">
          Backend unreachable at{" "}
          <code className="rounded bg-background/60 px-1">{API_BASE_URL}</code>. Start
          the FastAPI server or update <code>VITE_API_BASE_URL</code>. Detailed
          subsystem checks are hidden until the backend responds.
        </p>
      )}

      <ul className="space-y-1.5">
        {LABELS.map(([key, label]) => {
          const value =
            key === "backend" ? backend === "online" : (detail?.[key] as boolean | null | undefined);
          return <Row key={key} label={label} value={value} loading={loading && key !== "backend"} />;
        })}
      </ul>

      <div className="mt-3 flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
        <span>API latency</span>
        <span className="font-mono">{latencyMs !== null ? `${latencyMs} ms` : "—"}</span>
      </div>
    </div>
  );
}

function Row({
  label,
  value,
  loading,
}: {
  label: string;
  value: boolean | null | undefined;
  loading?: boolean;
}) {
  let Icon = HelpCircle;
  let cls = "text-muted-foreground";
  let text = "Unknown";
  if (loading) {
    Icon = Loader2;
    cls = "text-muted-foreground animate-spin";
    text = "Checking…";
  } else if (value === true) {
    Icon = Check;
    cls = "text-success";
    text = "OK";
  } else if (value === false) {
    Icon = X;
    cls = "text-destructive";
    text = "Down";
  } else if (value === null || value === undefined) {
    text = "Unknown";
  }
  return (
    <li className="flex items-center justify-between">
      <span className="flex items-center gap-2">
        <Icon className={`h-4 w-4 ${cls}`} />
        {label}
      </span>
      <span className="text-xs text-muted-foreground">{text}</span>
    </li>
  );
}
