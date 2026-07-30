import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  Camera,
  Upload,
  Loader2,
  ShieldCheck,
  ShieldAlert,
  HelpCircle,
  Check,
  X,
  CircleDot,
  CameraOff,
  RotateCcw,
  SwitchCamera,
  Info,
} from "lucide-react";
import { API_BASE_URL, apiFetch, ApiError, isBackendUnreachable } from "@/lib/api";
import { DEMO_MODE_ENABLED, runDemoPipeline } from "@/lib/demo-pipeline";
import { supabase } from "@/integrations/supabase/client";
import { useSession } from "@/hooks/use-auth";

export const Route = createFileRoute("/_authenticated/verify")({
  head: () => ({ meta: [{ title: "Verify a medicine — PharmaGuard AI" }] }),
  component: VerifyPage,
});

/**
 * Pipeline stages. `key` matches the backend's `pipeline_stage` field so we
 * can mark stages complete based on how far the server actually got.
 */
const STAGES = [
  { key: "upload", label: "Uploading image" },
  { key: "detect", label: "Detecting medicine" },
  { key: "classify", label: "Classifying medicine" },
  { key: "ocr", label: "Reading OCR text" },
  { key: "qr", label: "Verifying QR / barcode" },
  { key: "packaging", label: "Comparing packaging" },
  { key: "texture", label: "Analysing texture" },
  { key: "database", label: "Cross-checking database" },
  { key: "risk", label: "Assessing risk" },
  { key: "explain", label: "Generating explanation" },
  { key: "report", label: "Generating PDF report" },
] as const;

type StageState = "pending" | "active" | "done" | "failed" | "skipped";

type VlmResult = {
  available: boolean;
  is_medicine_package?: boolean | null;
  medicine_name?: string | null;
  manufacturer?: string | null;
  batch_number?: string | null;
  mfg_date?: string | null;
  expiry_date?: string | null;
  mrp?: string | null;
  red_flags?: string[];
  note?: string;
};

type BatchResult = {
  checked: boolean;
  found?: boolean;
  registered_medicine?: string;
  name_match?: boolean;
  expiry_consistent?: boolean;
  notes?: string[];
  note?: string;
};

type PipelineResult = {
  verification_id: string;
  decision: "genuine" | "suspicious" | "counterfeit" | "inconclusive";
  risk_score: number;
  ocr_text?: string;
  qr_result?: unknown;
  vlm_result?: VlmResult;
  batch_result?: BatchResult;
  explanation?: { summary?: string; reasons?: string[] };
  pipeline_stage?: string;
  pdf_url?: string | null;
  demo?: boolean;
};

type CameraStatus =
  | "idle"
  | "requesting"
  | "streaming"
  | "denied"
  | "unavailable"
  | "in_use"
  | "insecure";

function initialStageStates(): StageState[] {
  return STAGES.map(() => "pending");
}

function VerifyPage() {
  const { user } = useSession();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<PipelineResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stageStates, setStageStates] = useState<StageState[]>(initialStageStates);
  const [failedStage, setFailedStage] = useState<number | null>(null);

  // Camera
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraStatus, setCameraStatus] = useState<CameraStatus>("idle");
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string | "">("");

  async function refreshDevices() {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.enumerateDevices) return;
    try {
      const devs = await navigator.mediaDevices.enumerateDevices();
      setDevices(devs.filter((d) => d.kind === "videoinput"));
    } catch {
      /* ignore */
    }
  }

  useEffect(() => {
    void refreshDevices();
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);


  function onFile(f: File | null) {
    setFile(f);
    setResult(null);
    setError(null);
    setFailedStage(null);
    setStageStates(initialStageStates());
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(f ? URL.createObjectURL(f) : null);
  }

  // ------- Camera flow with graceful fallback --------------------------------
  async function startCamera() {
    setCameraError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setCameraStatus("unavailable");
      setCameraError(
        "Your browser doesn't support camera access. Please upload a photo instead.",
      );
      return;
    }
    if (typeof window !== "undefined" && !window.isSecureContext) {
      setCameraStatus("insecure");
      setCameraError(
        "Camera access requires HTTPS. Please upload a photo, or open this app over a secure connection.",
      );
      return;
    }

    setCameraStatus("requesting");
    // Best-effort pre-check on Chromium-style browsers (Safari throws here).
    try {
      if (navigator.permissions) {
        const s = await navigator.permissions.query({
          name: "camera" as PermissionName,
        });
        if (s.state === "denied") {
          setCameraStatus("denied");
          setCameraError(
            "Camera permission is blocked. Click the camera icon in your browser's address bar and allow access, then reload.",
          );
          return;
        }
      }
    } catch {
      /* Safari doesn't support this — proceed with getUserMedia. */
    }

    try {
      // Stop any existing stream before re-requesting (e.g. on flip).
      streamRef.current?.getTracks().forEach((t) => t.stop());

      const constraints: MediaStreamConstraints = {
        video: selectedDeviceId
          ? { deviceId: { exact: selectedDeviceId }, width: { ideal: 1920 }, height: { ideal: 1080 } }
          : {
              facingMode: { ideal: facingMode },
              width: { ideal: 1920 },
              height: { ideal: 1080 },
            },
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        try {
          await videoRef.current.play();
        } catch {
          /* autoplay warnings are non-fatal */
        }
      }
      setCameraStatus("streaming");
      // Refresh device list once we have permission (labels populate now).
      void refreshDevices();

    } catch (e) {
      const name = (e as DOMException | undefined)?.name ?? "";
      console.error("[PharmaGuard] Camera error", e);
      if (name === "NotAllowedError" || name === "SecurityError") {
        setCameraStatus("denied");
        setCameraError(
          "Camera permission was denied. Enable it in your browser settings, or upload a photo instead.",
        );
      } else if (name === "NotFoundError" || name === "OverconstrainedError") {
        setCameraStatus("unavailable");
        setCameraError("No camera was found on this device. Please upload a photo instead.");
      } else if (name === "NotReadableError" || name === "AbortError") {
        setCameraStatus("in_use");
        setCameraError(
          "The camera is being used by another app. Close it and try again.",
        );
      } else {
        setCameraStatus("unavailable");
        setCameraError("Couldn't open the camera. Please upload a photo instead.");
      }
    }
  }

  async function flipCamera() {
    setSelectedDeviceId("");
    setFacingMode((m) => (m === "environment" ? "user" : "environment"));
    setTimeout(() => void startCamera(), 0);
  }


  function stopCamera() {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCameraStatus("idle");
    setCameraError(null);
  }

  function capture() {
    const v = videoRef.current;
    const c = canvasRef.current;
    if (!v || !c || v.videoWidth === 0) {
      toast.error("Camera isn't ready yet. Try again in a moment.");
      return;
    }
    c.width = v.videoWidth;
    c.height = v.videoHeight;
    c.getContext("2d")?.drawImage(v, 0, 0);
    c.toBlob(
      (blob) => {
        if (!blob) {
          toast.error("Couldn't capture the frame. Try again.");
          return;
        }
        const f = new File([blob], `capture-${Date.now()}.jpg`, { type: "image/jpeg" });
        onFile(f);
        stopCamera();
      },
      "image/jpeg",
      0.92,
    );
  }

  function retakePhoto() {
    onFile(null);
    void startCamera();
  }

  // ------- Verification pipeline --------------------------------------------
  async function runVerification() {
    if (!file) return toast.error("Please add an image first.");
    if (!user) return toast.error("Session expired. Sign in again.");

    setRunning(true);
    setResult(null);
    setError(null);
    setFailedStage(null);

    // Start with the upload stage active; the rest are pending.
    const next = initialStageStates();
    next[0] = "active";
    setStageStates(next);

    // Client-side tick advances the visible stage while the backend runs. When
    // the backend responds, we sync stage state to the real `pipeline_stage`.
    let currentIdx = 0;
    const ticker = window.setInterval(() => {
      setStageStates((prev) => {
        const s = [...prev];
        // Don't run past "risk"; the final stages (explain + report) complete
        // only when the backend confirms.
        if (currentIdx < STAGES.length - 3 && s[currentIdx] === "active") {
          s[currentIdx] = "done";
          currentIdx += 1;
          s[currentIdx] = "active";
        }
        return s;
      });
    }, 650);

    try {
      const fd = new FormData();
      fd.append("image", file);
      fd.append("user_id", user.id);

      const data = await apiFetch<PipelineResult>("/api/verify", {
        method: "POST",
        body: fd,
      });

      window.clearInterval(ticker);

      // Success — mark every stage complete up to whatever the backend
      // reported (or all of them if it didn't report a stage).
      const reachedIdx = data.pipeline_stage
        ? Math.max(
            STAGES.findIndex((s) => s.key === data.pipeline_stage),
            STAGES.length - 1,
          )
        : STAGES.length - 1;
      setStageStates(
        STAGES.map((_, i) => (i <= reachedIdx ? "done" : "skipped")) as StageState[],
      );
      setResult(data);
      toast.success("Verification complete.");
    } catch (e) {
      window.clearInterval(ticker);

      const rawMsg =
        e instanceof ApiError
          ? e.message
          : e instanceof Error
            ? e.message
            : "Unknown error";
      const unreachable = isBackendUnreachable(e);
      console.error("[PharmaGuard] Verification failed", { url: API_BASE_URL, error: e });

      // ---- Demo Mode fallback ------------------------------------------
      // Only when the backend is fully unreachable (network / DNS / CORS)
      // AND demo mode is enabled by env. Real 4xx/5xx errors surface as-is.
      if (unreachable && DEMO_MODE_ENABLED) {
        try {
          const demo = await runDemoPipeline();
          setStageStates(STAGES.map(() => "done") as StageState[]);
          setResult(demo);
          toast.warning("Demo Mode — backend offline, showing illustrative response");
          return;
        } catch {
          /* fall through to failure UI */
        }
      }

      const friendly = unreachable
        ? "The AI verification server is currently offline. Ensure the FastAPI backend is running and VITE_API_BASE_URL points at it."
        : rawMsg;

      // Try to find the failing stage from the API error body.
      let failIdx = currentIdx;
      if (e instanceof ApiError) {
        if (e.pipelineStage) {
          const found = STAGES.findIndex((s) => s.key === e.pipelineStage);
          if (found >= 0) failIdx = found;
        } else if (e.body && typeof e.body === "object") {
          const stageKey = (e.body as Record<string, unknown>).pipeline_stage;
          if (typeof stageKey === "string") {
            const found = STAGES.findIndex((s) => s.key === stageKey);
            if (found >= 0) failIdx = found;
          }
        }
      }
      setFailedStage(failIdx);
      setStageStates(
        STAGES.map((_, i) =>
          i < failIdx ? "done" : i === failIdx ? "failed" : "skipped",
        ) as StageState[],
      );
      setError(friendly);

      await supabase.from("scan_logs").insert({
        user_id: user.id,
        level: "error",
        stage: STAGES[failIdx]?.key ?? "verify_call",
        message: rawMsg,
      });
    } finally {
      setRunning(false);
    }
  }

  const cameraStreaming = cameraStatus === "streaming";
  const cameraRequesting = cameraStatus === "requesting";

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Verify a medicine</h1>
        <p className="text-sm text-muted-foreground">
          Upload a clear photo of the packaging, or use your camera.
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-border bg-card p-5 shadow-soft">
          <h2 className="mb-3 font-semibold">1. Add an image</h2>

          {!cameraStreaming && !cameraRequesting && (
            <>
              <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-border p-8 text-sm text-muted-foreground hover:bg-accent/30">
                <Upload className="h-6 w-6" />
                <span>{file ? file.name : "Click to upload a photo"}</span>
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => onFile(e.target.files?.[0] ?? null)}
                />
              </label>
              <button
                onClick={startCamera}
                className="mt-3 inline-flex h-10 w-full items-center justify-center gap-2 rounded-md border border-input bg-background text-sm font-medium hover:bg-accent hover:text-accent-foreground"
              >
                <Camera className="h-4 w-4" /> Use camera
              </button>
              <p className="mt-2 flex items-start gap-1.5 text-xs text-muted-foreground">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  Camera works on <code>https://</code> or <code>http://localhost</code>.
                  If you opened this app via a LAN IP, switch to <code>localhost</code>.
                </span>
              </p>
            </>
          )}


          {cameraRequesting && (
            <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border p-8 text-sm text-muted-foreground">
              <Loader2 className="h-5 w-5 animate-spin" />
              <span>Requesting camera permission…</span>
              <button
                onClick={() => setCameraStatus("idle")}
                className="mt-2 text-xs text-primary hover:underline"
              >
                Cancel
              </button>
            </div>
          )}

          {cameraStreaming && (
            <div className="space-y-3">
              <video
                ref={videoRef}
                className="w-full rounded-lg bg-black"
                playsInline
                muted
                autoPlay
              />
              {devices.length > 1 && (
                <select
                  value={selectedDeviceId}
                  onChange={(e) => {
                    setSelectedDeviceId(e.target.value);
                    setTimeout(() => void startCamera(), 0);
                  }}
                  className="h-9 w-full rounded-md border border-input bg-background px-2 text-sm"
                >
                  <option value="">Auto ({facingMode === "environment" ? "rear" : "front"})</option>
                  {devices.map((d, i) => (
                    <option key={d.deviceId || i} value={d.deviceId}>
                      {d.label || `Camera ${i + 1}`}
                    </option>
                  ))}
                </select>
              )}
              <div className="flex gap-2">
                <button
                  onClick={capture}
                  className="inline-flex h-10 flex-1 items-center justify-center rounded-md bg-primary text-sm font-medium text-primary-foreground hover:opacity-90"
                >
                  Capture
                </button>
                {devices.length > 1 && (
                  <button
                    onClick={flipCamera}
                    title="Switch front / rear"
                    className="inline-flex h-10 items-center justify-center rounded-md border border-input px-3 text-sm hover:bg-accent"
                  >
                    <SwitchCamera className="h-4 w-4" />
                  </button>
                )}
                <button
                  onClick={stopCamera}
                  className="inline-flex h-10 items-center justify-center rounded-md border border-input px-4 text-sm hover:bg-accent"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}


          {cameraError && !cameraStreaming && !cameraRequesting && (
            <div className="mt-3 rounded-md border border-warning/40 bg-warning/10 p-3 text-sm">
              <div className="flex items-start gap-2">
                <CameraOff className="mt-0.5 h-4 w-4 text-warning-foreground" />
                <div className="flex-1">
                  <p className="font-medium text-foreground">Camera unavailable</p>
                  <p className="mt-0.5 text-muted-foreground">{cameraError}</p>
                  <div className="mt-2 flex gap-2">
                    <button
                      onClick={startCamera}
                      className="inline-flex h-8 items-center gap-1.5 rounded-md border border-input bg-background px-3 text-xs font-medium hover:bg-accent"
                    >
                      <RotateCcw className="h-3.5 w-3.5" /> Try again
                    </button>
                    <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border border-input bg-background px-3 text-xs font-medium hover:bg-accent">
                      <Upload className="h-3.5 w-3.5" /> Upload instead
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={(e) => {
                          onFile(e.target.files?.[0] ?? null);
                          setCameraError(null);
                        }}
                      />
                    </label>
                  </div>
                </div>
              </div>
            </div>
          )}

          {previewUrl && !cameraStreaming && (
            <div className="mt-4 space-y-2">
              <img
                src={previewUrl}
                alt="Preview"
                className="max-h-64 w-full rounded-lg border border-border object-contain"
              />
              <div className="flex justify-end">
                <button
                  onClick={retakePhoto}
                  className="inline-flex h-8 items-center gap-1.5 rounded-md border border-input bg-background px-3 text-xs font-medium text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Retake
                </button>
              </div>
            </div>
          )}
          <canvas ref={canvasRef} className="hidden" />

          <button
            onClick={runVerification}
            disabled={!file || running}
            className="mt-5 inline-flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary text-sm font-medium text-primary-foreground shadow-soft hover:opacity-90 disabled:opacity-60"
          >
            {running ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Verifying…
              </>
            ) : (
              <>Start verification</>
            )}
          </button>
        </section>

        <section className="rounded-xl border border-border bg-card p-5 shadow-soft">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold">2. Pipeline progress</h2>
            <span className="text-xs text-muted-foreground">
              {stageStates.filter((s) => s === "done").length}/{STAGES.length}
            </span>
          </div>

          <ol className="space-y-1.5 text-sm">
            {STAGES.map((s, i) => (
              <StageRow
                key={s.key}
                label={s.label}
                state={stageStates[i] ?? "pending"}
                failed={failedStage === i}
              />
            ))}
          </ol>

          {error && (
            <div className="mt-4 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              <p className="font-medium">
                {failedStage !== null
                  ? `Stopped at "${STAGES[failedStage]?.label}"`
                  : "Verification failed"}
              </p>
              <p className="mt-0.5 text-destructive/90">{error}</p>
            </div>
          )}

          {result && <ResultCard result={result} />}
        </section>
      </div>
    </div>
  );
}

function StageRow({
  label,
  state,
  failed,
}: {
  label: string;
  state: StageState;
  failed?: boolean;
}) {
  const Icon =
    state === "done"
      ? Check
      : state === "failed"
        ? X
        : state === "active"
          ? Loader2
          : state === "skipped"
            ? X
            : CircleDot;

  const iconColor =
    state === "done"
      ? "text-success"
      : state === "failed"
        ? "text-destructive"
        : state === "active"
          ? "text-primary animate-spin"
          : state === "skipped"
            ? "text-muted-foreground/50"
            : "text-muted-foreground/60";

  const textColor =
    state === "pending" || state === "skipped"
      ? "text-muted-foreground"
      : state === "failed"
        ? "text-destructive"
        : "text-foreground";

  return (
    <li className="flex items-center gap-2">
      <Icon className={`h-4 w-4 shrink-0 ${iconColor}`} />
      <span className={`${textColor} ${failed ? "font-medium" : ""}`}>{label}</span>
      {state === "active" && (
        <span className="ml-1 text-xs text-muted-foreground">Working…</span>
      )}
      {state === "skipped" && (
        <span className="ml-1 text-xs text-muted-foreground/70">Skipped</span>
      )}
    </li>
  );
}

function ResultCard({ result }: { result: PipelineResult }) {
  const tone =
    result.decision === "genuine"
      ? "success"
      : result.decision === "counterfeit"
        ? "destructive"
        : "warning";
  const Icon =
    result.decision === "genuine"
      ? ShieldCheck
      : result.decision === "counterfeit"
        ? ShieldAlert
        : HelpCircle;

  return (
    <div className="mt-5 space-y-3">
      {result.demo && (
        <div className="flex items-start gap-2 rounded-lg border border-warning/50 bg-warning/10 p-3 text-sm">
          <Info className="mt-0.5 h-4 w-4 text-warning-foreground" />
          <div>
            <p className="font-medium text-foreground">Demo Mode active</p>
            <p className="mt-0.5 text-muted-foreground">
              Results are illustrative only. No AI inference was run and this scan
              was NOT written to your verification history. Start the FastAPI
              backend to run the real pipeline.
            </p>
          </div>
        </div>
      )}
      <div className="rounded-lg border border-border bg-background p-4">
      <div className="flex items-center gap-3">
        <div
          className={
            "flex h-10 w-10 items-center justify-center rounded-lg " +
            (tone === "success"
              ? "bg-success/15 text-success"
              : tone === "destructive"
                ? "bg-destructive/15 text-destructive"
                : "bg-warning/15 text-warning-foreground")
          }
        >
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm text-muted-foreground">Decision</div>
          <div className="text-lg font-semibold capitalize">{result.decision}</div>
        </div>
        <div className="ml-auto text-right">
          <div className="text-xs text-muted-foreground">Risk score</div>
          <div className="text-lg font-semibold">{result.risk_score.toFixed(2)}</div>
        </div>
      </div>
      {result.explanation?.summary ? (
        <p className="mt-3 text-sm">{result.explanation.summary}</p>
      ) : (
        <p className="mt-3 text-sm text-muted-foreground">Explanation unavailable.</p>
      )}
      {!!result.explanation?.reasons?.length && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
          {result.explanation.reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
      )}

      {result.vlm_result?.available && (
        <div className="mt-4 rounded-md border border-border bg-muted/30 p-3 text-sm">
          <p className="font-medium text-foreground">Read from packaging</p>
          <dl className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 text-muted-foreground">
            <dt>Medicine</dt>
            <dd className="text-foreground">{result.vlm_result.medicine_name ?? "—"}</dd>
            <dt>Manufacturer</dt>
            <dd className="text-foreground">{result.vlm_result.manufacturer ?? "—"}</dd>
            <dt>Batch number</dt>
            <dd className="text-foreground">{result.vlm_result.batch_number ?? "—"}</dd>
            <dt>Expiry date</dt>
            <dd className="text-foreground">{result.vlm_result.expiry_date ?? "—"}</dd>
          </dl>
          {!!result.vlm_result.red_flags?.length && (
            <div className="mt-2">
              <p className="font-medium text-destructive">Visual concerns</p>
              <ul className="list-disc space-y-0.5 pl-5">
                {result.vlm_result.red_flags.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {result.batch_result?.checked && (
        <div className="mt-3 rounded-md border border-border p-3 text-sm">
          <p className="font-medium text-foreground">Batch registry check</p>
          <p className="mt-1 text-muted-foreground">
            {result.batch_result.found
              ? `Found — registered to "${result.batch_result.registered_medicine}".`
              : result.batch_result.note ?? "Batch number not found in the registry."}
          </p>
        </div>
      )}

      {result.pdf_url && (
        <a
          href={result.pdf_url.startsWith("http") ? result.pdf_url : `${API_BASE_URL}${result.pdf_url}`}
          target="_blank"
          rel="noreferrer"
          className="mt-4 inline-flex h-10 items-center justify-center rounded-md border border-input bg-background px-4 text-sm font-medium hover:bg-accent hover:text-accent-foreground"
        >
          Download PDF report
        </a>
      )}
      </div>
    </div>
  );
}
