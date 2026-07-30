import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useSession, useRoles } from "@/hooks/use-auth";

export const Route = createFileRoute("/_authenticated/admin")({
  head: () => ({ meta: [{ title: "Admin — PharmaGuard AI" }] }),
  component: AdminPage,
});

function AdminPage() {
  const { user } = useSession();
  const { roles, loading } = useRoles(user?.id);
  const [counts, setCounts] = useState<{ users: number; verifs: number; medicines: number } | null>(null);

  useEffect(() => {
    if (!roles.includes("admin")) return;
    Promise.all([
      supabase.from("profiles").select("id", { count: "exact", head: true }),
      supabase.from("verification_history").select("id", { count: "exact", head: true }),
      supabase.from("medicines").select("id", { count: "exact", head: true }),
    ]).then(([p, v, m]) => {
      setCounts({ users: p.count ?? 0, verifs: v.count ?? 0, medicines: m.count ?? 0 });
    });
  }, [roles]);

  if (loading) return <div className="p-6 text-sm text-muted-foreground">Loading…</div>;
  if (!roles.includes("admin")) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-sm">
        You need administrator privileges to view this page.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Administration</h1>
        <p className="text-sm text-muted-foreground">System overview and management.</p>
      </header>
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Users" value={counts?.users} />
        <Stat label="Verifications" value={counts?.verifs} />
        <Stat label="Medicines" value={counts?.medicines} />
      </div>
      <div className="rounded-xl border border-border bg-card p-5 shadow-soft">
        <h2 className="font-semibold">More</h2>
        <Link to="/admin/evaluation" className="mt-2 inline-block text-primary hover:underline">
          Open AI evaluation dashboard →
        </Link>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | undefined }) {
  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-soft">
      <div className="text-sm text-muted-foreground">{label}</div>
      <div className="mt-2 text-3xl font-semibold">{value ?? "—"}</div>
    </div>
  );
}
