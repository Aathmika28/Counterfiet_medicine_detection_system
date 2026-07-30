import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useSession, useRoles } from "@/hooks/use-auth";

export const Route = createFileRoute("/_authenticated/admin/evaluation")({
  head: () => ({ meta: [{ title: "AI evaluation — PharmaGuard AI" }] }),
  component: EvalPage,
});

type Row = { module: string; metric: string; value: number; evaluated_at: string };

function EvalPage() {
  const { user } = useSession();
  const { roles, loading } = useRoles(user?.id);
  const [rows, setRows] = useState<Row[] | null>(null);

  useEffect(() => {
    if (!roles.includes("admin")) return;
    supabase
      .from("evaluation_results")
      .select("module, metric, value, evaluated_at")
      .order("evaluated_at", { ascending: false })
      .limit(500)
      .then(({ data }) => setRows((data ?? []) as Row[]));
  }, [roles]);

  if (loading) return <div className="p-6 text-sm text-muted-foreground">Loading…</div>;
  if (!roles.includes("admin"))
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-sm">
        Administrator access required.
      </div>
    );

  const grouped: Record<string, Row[]> = {};
  (rows ?? []).forEach((r) => {
    (grouped[r.module] ??= []).push(r);
  });

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">AI evaluation dashboard</h1>
        <p className="text-sm text-muted-foreground">
          Metrics recorded after model evaluation. Values here come only from real runs.
        </p>
      </header>

      {rows === null ? (
        <div className="p-6 text-sm text-muted-foreground">Loading…</div>
      ) : rows.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border p-10 text-center text-sm text-muted-foreground">
          Evaluation results are not available.
        </div>
      ) : (
        <div className="space-y-5">
          {Object.entries(grouped).map(([mod, items]) => (
            <section key={mod} className="rounded-xl border border-border bg-card p-5 shadow-soft">
              <h2 className="mb-3 font-semibold capitalize">{mod}</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {items.map((r, i) => (
                  <div key={i} className="rounded-lg border border-border bg-background p-3">
                    <div className="text-xs uppercase text-muted-foreground">{r.metric}</div>
                    <div className="mt-1 text-2xl font-semibold">{Number(r.value).toFixed(3)}</div>
                    <div className="text-[11px] text-muted-foreground">
                      {new Date(r.evaluated_at).toLocaleDateString()}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
