import { useBackendStatus } from "@/hooks/use-backend-status";
import { Server, ServerOff, Loader2 } from "lucide-react";

export function BackendStatus({ compact = false }: { compact?: boolean }) {
  const { status, url } = useBackendStatus();
  const label =
    status === "online" ? "AI backend online" : status === "offline" ? "AI backend offline" : "Checking…";
  const dot =
    status === "online"
      ? "bg-success"
      : status === "offline"
        ? "bg-destructive"
        : "bg-muted-foreground animate-pulse";
  const Icon = status === "online" ? Server : status === "offline" ? ServerOff : Loader2;

  return (
    <div
      title={`${label} — ${url}`}
      className="inline-flex items-center gap-2 rounded-full border border-border bg-card/70 px-3 py-1.5 text-xs font-medium backdrop-blur"
    >
      <span className={`inline-block h-2 w-2 rounded-full ${dot}`} />
      <Icon
        className={`h-3.5 w-3.5 ${status === "checking" ? "animate-spin text-muted-foreground" : status === "online" ? "text-success" : "text-destructive"}`}
      />
      {!compact && <span className="text-foreground/80">{label}</span>}
    </div>
  );
}
