import { createFileRoute, Outlet, redirect, Link, useNavigate } from "@tanstack/react-router";
import { supabase } from "@/integrations/supabase/client";
import { useSession, useRoles, primaryRole } from "@/hooks/use-auth";
import { BackendStatus } from "@/components/backend-status";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  ShieldCheck,
  LayoutDashboard,
  ScanLine,
  History,
  Pill,
  Factory,
  Users2,
  BarChart3,
  LogOut,
} from "lucide-react";

export const Route = createFileRoute("/_authenticated")({
  ssr: false,
  beforeLoad: async ({ location }) => {
    const { data, error } = await supabase.auth.getUser();
    if (error || !data.user) {
      throw redirect({ to: "/auth", search: { mode: "signin", redirect: location.href } });
    }
    return { user: data.user };
  },
  component: AuthedLayout,
});

function AuthedLayout() {
  const { user } = useSession();
  const { roles, loading } = useRoles(user?.id);
  const navigate = useNavigate();
  const role = primaryRole(roles);

  async function signOut() {
    await supabase.auth.signOut();
    navigate({ to: "/auth", search: { mode: "signin" }, replace: true });
  }

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 lg:px-6">
        <aside className="hidden w-56 shrink-0 md:block">
          <Link to="/" className="mb-6 flex items-center gap-2 font-semibold">
            <ShieldCheck className="h-5 w-5 text-primary" />
            <span>PharmaGuard</span>
          </Link>
          <nav className="flex flex-col gap-1 text-sm">
            <NavItem to="/dashboard" icon={LayoutDashboard} label="Dashboard" />
            <NavItem to="/verify" icon={ScanLine} label="Verify medicine" />
            <NavItem to="/history" icon={History} label="History" />
            {(role === "pharmacist" || role === "manufacturer" || role === "admin") && (
              <NavItem to="/medicines" icon={Pill} label="Medicines" />
            )}
            {(role === "manufacturer" || role === "admin") && (
              <NavItem to="/manufacturer" icon={Factory} label="Manufacturer" />
            )}
            {role === "admin" && (
              <>
                <NavItem to="/admin" icon={Users2} label="Admin" />
                <NavItem to="/admin/evaluation" icon={BarChart3} label="AI evaluation" />
              </>
            )}
          </nav>
          <button
            onClick={signOut}
            className="mt-6 inline-flex h-9 w-full items-center gap-2 rounded-md px-3 text-sm text-muted-foreground hover:bg-accent hover:text-accent-foreground"
          >
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </aside>
        <main className="min-w-0 flex-1">
          <div className="mb-4 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 md:hidden">
              <Link to="/" className="flex items-center gap-2 font-semibold">
                <ShieldCheck className="h-5 w-5 text-primary" /> PharmaGuard
              </Link>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <BackendStatus />
              <ThemeToggle />
              <button
                onClick={signOut}
                className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border bg-card/70 px-3 text-sm text-muted-foreground hover:bg-accent hover:text-accent-foreground md:hidden"
              >
                <LogOut className="h-4 w-4" /> Sign out
              </button>
            </div>
          </div>
          {loading ? (
            <div className="p-8 text-sm text-muted-foreground">Loading your workspace…</div>
          ) : (
            <Outlet />
          )}
        </main>
      </div>
    </div>
  );
}

function NavItem({
  to,
  icon: Icon,
  label,
}: {
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  label: string;
}) {
  return (
    <Link
      to={to}
      activeProps={{ className: "bg-primary/10 text-primary" }}
      className="inline-flex h-9 items-center gap-2 rounded-md px-3 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
    >
      <Icon className="h-4 w-4" />
      {label}
    </Link>
  );
}
