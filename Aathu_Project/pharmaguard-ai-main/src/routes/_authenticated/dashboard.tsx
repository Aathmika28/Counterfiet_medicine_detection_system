import { createFileRoute, Link } from "@tanstack/react-router";
import { useSession, useRoles, primaryRole } from "@/hooks/use-auth";
import { Camera, ScanLine, History, FileText, Users2, BarChart3, Factory, Pill } from "lucide-react";

export const Route = createFileRoute("/_authenticated/dashboard")({
  head: () => ({ meta: [{ title: "Dashboard — PharmaGuard AI" }] }),
  component: DashboardPage,
});

function DashboardPage() {
  const { user } = useSession();
  const { roles } = useRoles(user?.id);
  const role = primaryRole(roles);

  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm text-muted-foreground">Signed in as {user?.email}</p>
        <h1 className="text-2xl font-semibold">
          Welcome to your {roleLabel(role)} dashboard
        </h1>
      </header>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {tilesForRole(role).map((t) => (
          <Link
            key={t.title}
            to={t.to}
            className="group rounded-xl border border-border bg-card p-5 shadow-soft transition hover:shadow-lift"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary transition group-hover:bg-primary group-hover:text-primary-foreground">
              <t.icon className="h-5 w-5" />
            </div>
            <h3 className="mt-4 font-semibold">{t.title}</h3>
            <p className="mt-1 text-sm text-muted-foreground">{t.body}</p>
          </Link>
        ))}
      </section>
    </div>
  );
}

function roleLabel(r: string) {
  return r.charAt(0).toUpperCase() + r.slice(1);
}

function tilesForRole(role: string) {
  const consumer = [
    { title: "Quick verify", body: "Upload or capture a medicine photo.", to: "/verify", icon: Camera },
    { title: "History", body: "See past verification results.", to: "/history", icon: History },
    { title: "Reports", body: "Download your PDF reports.", to: "/history", icon: FileText },
  ];
  const pharmacist = [
    ...consumer,
    { title: "Medicines", body: "Register and manage medicine records.", to: "/medicines", icon: Pill },
    { title: "Batch scan", body: "Verify multiple items in a session.", to: "/verify", icon: ScanLine },
  ];
  const manufacturer = [
    ...pharmacist,
    { title: "Manufacturer", body: "Reference images, batches, packaging.", to: "/manufacturer", icon: Factory },
  ];
  const admin = [
    ...manufacturer,
    { title: "Users", body: "Manage accounts and roles.", to: "/admin", icon: Users2 },
    { title: "AI Evaluation", body: "Real model performance metrics.", to: "/admin/evaluation", icon: BarChart3 },
  ];
  return role === "admin"
    ? admin
    : role === "manufacturer"
      ? manufacturer
      : role === "pharmacist"
        ? pharmacist
        : consumer;
}
