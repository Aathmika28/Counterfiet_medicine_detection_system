import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { toast } from "sonner";
import { z } from "zod";
import { useSession, useRoles, primaryRole } from "@/hooks/use-auth";

export const Route = createFileRoute("/_authenticated/medicines")({
  head: () => ({ meta: [{ title: "Medicines — PharmaGuard AI" }] }),
  component: MedicinesPage,
});

type Medicine = {
  id: string;
  name: string;
  generic_name: string | null;
  strength: string | null;
  form: string | null;
  barcode: string | null;
};

const schema = z.object({
  name: z.string().trim().min(2).max(200),
  generic_name: z.string().trim().max(200).optional(),
  strength: z.string().trim().max(60).optional(),
  form: z.string().trim().max(60).optional(),
  barcode: z.string().trim().max(120).optional(),
});

function MedicinesPage() {
  const { user } = useSession();
  const { roles } = useRoles(user?.id);
  const role = primaryRole(roles);
  const canWrite = role === "pharmacist" || role === "manufacturer" || role === "admin";

  const [rows, setRows] = useState<Medicine[] | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    const { data } = await supabase
      .from("medicines")
      .select("id, name, generic_name, strength, form, barcode")
      .order("created_at", { ascending: false })
      .limit(200);
    setRows((data ?? []) as Medicine[]);
  }
  useEffect(() => {
    load();
  }, []);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    const cleaned = Object.fromEntries(Object.entries(fd).filter(([, v]) => v !== ""));
    const p = schema.safeParse(cleaned);
    if (!p.success) return toast.error(p.error.issues[0].message);
    setBusy(true);
    const { error } = await supabase.from("medicines").insert({
      ...p.data,
      registered_by: user!.id,
    });
    setBusy(false);
    if (error) return toast.error(error.message);
    toast.success("Medicine registered.");
    (e.target as HTMLFormElement).reset();
    load();
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Medicines</h1>
        <p className="text-sm text-muted-foreground">
          Registered medicines available for verification lookup.
        </p>
      </header>

      {canWrite && (
        <form
          onSubmit={onSubmit}
          className="grid gap-3 rounded-xl border border-border bg-card p-5 shadow-soft sm:grid-cols-2 lg:grid-cols-5"
        >
          <Input name="name" placeholder="Name *" required />
          <Input name="generic_name" placeholder="Generic name" />
          <Input name="strength" placeholder="Strength (e.g. 500mg)" />
          <Input name="form" placeholder="Form (tablet, syrup…)" />
          <Input name="barcode" placeholder="Barcode / QR" />
          <div className="sm:col-span-2 lg:col-span-5">
            <button
              disabled={busy}
              className="inline-flex h-10 items-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-60"
            >
              {busy ? "Saving…" : "Add medicine"}
            </button>
          </div>
        </form>
      )}

      <div className="overflow-hidden rounded-xl border border-border bg-card shadow-soft">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Generic</th>
              <th className="px-4 py-3">Strength</th>
              <th className="px-4 py-3">Form</th>
              <th className="px-4 py-3">Barcode</th>
            </tr>
          </thead>
          <tbody>
            {(rows ?? []).map((m) => (
              <tr key={m.id} className="border-t border-border">
                <td className="px-4 py-3 font-medium">{m.name}</td>
                <td className="px-4 py-3 text-muted-foreground">{m.generic_name ?? "—"}</td>
                <td className="px-4 py-3">{m.strength ?? "—"}</td>
                <td className="px-4 py-3">{m.form ?? "—"}</td>
                <td className="px-4 py-3 font-mono text-xs">{m.barcode ?? "—"}</td>
              </tr>
            ))}
            {rows?.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-muted-foreground">
                  No medicines registered yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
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
