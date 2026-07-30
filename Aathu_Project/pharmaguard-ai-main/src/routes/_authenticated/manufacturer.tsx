import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { toast } from "sonner";
import { useSession, useRoles } from "@/hooks/use-auth";

export const Route = createFileRoute("/_authenticated/manufacturer")({
  head: () => ({ meta: [{ title: "Manufacturer — PharmaGuard AI" }] }),
  component: ManufacturerPage,
});

function ManufacturerPage() {
  const { user } = useSession();
  const { roles } = useRoles(user?.id);
  const allowed = roles.includes("manufacturer") || roles.includes("admin");
  const [mfrs, setMfrs] = useState<{ id: string; name: string }[] | null>(null);

  async function load() {
    const { data } = await supabase
      .from("manufacturers")
      .select("id, name")
      .order("created_at", { ascending: false });
    setMfrs(data ?? []);
  }
  useEffect(() => {
    load();
  }, []);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    if (!fd.name?.trim()) return toast.error("Name is required.");
    const { error } = await supabase.from("manufacturers").insert({
      owner_id: user!.id,
      name: fd.name.trim(),
      license_number: fd.license_number || null,
      country: fd.country || null,
      contact_email: fd.contact_email || null,
      contact_phone: fd.contact_phone || null,
      website: fd.website || null,
    });
    if (error) return toast.error(error.message);
    toast.success("Manufacturer registered.");
    (e.target as HTMLFormElement).reset();
    load();
  }

  if (!allowed) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-sm">
        This section is available to manufacturers and administrators only.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Manufacturer</h1>
        <p className="text-sm text-muted-foreground">
          Register your company and manage reference materials.
        </p>
      </header>

      <form
        onSubmit={onSubmit}
        className="grid gap-3 rounded-xl border border-border bg-card p-5 shadow-soft sm:grid-cols-2"
      >
        <Input name="name" placeholder="Company name *" required />
        <Input name="license_number" placeholder="License number" />
        <Input name="country" placeholder="Country" />
        <Input name="website" placeholder="Website" />
        <Input name="contact_email" type="email" placeholder="Contact email" />
        <Input name="contact_phone" placeholder="Contact phone" />
        <div className="sm:col-span-2">
          <button className="inline-flex h-10 items-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground hover:opacity-90">
            Register
          </button>
        </div>
      </form>

      <section className="rounded-xl border border-border bg-card p-5 shadow-soft">
        <h2 className="mb-3 font-semibold">Your manufacturers</h2>
        {mfrs === null ? (
          <div className="text-sm text-muted-foreground">Loading…</div>
        ) : mfrs.length === 0 ? (
          <div className="text-sm text-muted-foreground">None registered yet.</div>
        ) : (
          <ul className="space-y-1 text-sm">
            {mfrs.map((m) => (
              <li key={m.id} className="rounded-md border border-border bg-background px-3 py-2">
                {m.name}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/40"
    />
  );
}
