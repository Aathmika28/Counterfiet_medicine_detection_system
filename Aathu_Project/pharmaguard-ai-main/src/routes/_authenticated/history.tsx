import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useSession } from "@/hooks/use-auth";
import { FileText } from "lucide-react";

export const Route = createFileRoute("/_authenticated/history")({
  head: () => ({ meta: [{ title: "Verification history — PharmaGuard AI" }] }),
  component: HistoryPage,
});

type Row = {
  id: string;
  decision: string;
  risk_score: number | null;
  created_at: string;
  ocr_text: string | null;
  medicine_id: string | null;
};

function HistoryPage() {
  const { user } = useSession();
  const [rows, setRows] = useState<Row[] | null>(null);

  useEffect(() => {
    if (!user) return;
    supabase
      .from("verification_history")
      .select("id, decision, risk_score, created_at, ocr_text, medicine_id")
      .order("created_at", { ascending: false })
      .limit(100)
      .then(({ data, error }) => {
        if (error) console.error(error);
        setRows((data ?? []) as Row[]);
      });
  }, [user]);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Verification history</h1>
        <p className="text-sm text-muted-foreground">
          Your most recent verification runs.
        </p>
      </header>

      {rows === null ? (
        <div className="p-6 text-sm text-muted-foreground">Loading…</div>
      ) : rows.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border p-10 text-center text-sm text-muted-foreground">
          You haven't verified anything yet.
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-border bg-card shadow-soft">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-3">When</th>
                <th className="px-4 py-3">Decision</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">OCR excerpt</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-border">
                  <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
                    {new Date(r.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    <span className={"rounded-full px-2 py-0.5 text-xs font-medium " + toneFor(r.decision)}>
                      {r.decision}
                    </span>
                  </td>
                  <td className="px-4 py-3">{r.risk_score?.toFixed(2) ?? "—"}</td>
                  <td className="px-4 py-3 max-w-xs truncate text-muted-foreground">
                    {r.ocr_text ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button className="inline-flex items-center gap-1 text-primary hover:underline">
                      <FileText className="h-4 w-4" /> Report
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function toneFor(decision: string) {
  switch (decision) {
    case "genuine":
      return "bg-success/15 text-success";
    case "counterfeit":
      return "bg-destructive/15 text-destructive";
    case "suspicious":
      return "bg-warning/20 text-warning-foreground";
    default:
      return "bg-muted text-muted-foreground";
  }
}
