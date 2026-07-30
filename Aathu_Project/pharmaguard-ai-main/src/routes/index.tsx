import { createFileRoute, Link } from "@tanstack/react-router";
import { ShieldCheck, Camera, FileText, Zap, Users, BarChart3 } from "lucide-react";

export const Route = createFileRoute("/")({
  component: LandingPage,
});

function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-surface">
      <header className="border-b border-border/60 bg-background/70 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link to="/" className="flex items-center gap-2 font-semibold">
            <ShieldCheck className="h-6 w-6 text-primary" />
            <span>PharmaGuard AI</span>
          </Link>
          <nav className="flex items-center gap-3">
            <Link
              to="/auth"
              className="inline-flex h-9 items-center rounded-md px-4 text-sm font-medium hover:bg-accent hover:text-accent-foreground"
            >
              Sign in
            </Link>
            <Link
              to="/auth"
              search={{ mode: "signup" }}
              className="inline-flex h-9 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-90"
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-20 text-center">
        <div className="mx-auto max-w-3xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground">
            <span className="h-1.5 w-1.5 rounded-full bg-success" /> Beta — AI verification pipeline
          </span>
          <h1 className="mt-6 text-4xl font-semibold tracking-tight text-foreground sm:text-6xl">
            Verify medicines before you trust them.
          </h1>
          <p className="mt-5 text-lg text-muted-foreground">
            PharmaGuard AI scans packaging, checks QR codes, reads printed text,
            and compares against genuine references so you can spot counterfeit
            medicines in seconds.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link
              to="/auth"
              search={{ mode: "signup" }}
              className="inline-flex h-11 items-center rounded-md bg-primary px-6 text-sm font-medium text-primary-foreground shadow-soft hover:opacity-90"
            >
              Create free account
            </Link>
            <Link
              to="/auth"
              className="inline-flex h-11 items-center rounded-md border border-input bg-card px-6 text-sm font-medium hover:bg-accent hover:text-accent-foreground"
            >
              Sign in
            </Link>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div
              key={f.title}
              className="rounded-xl border border-border bg-card p-6 shadow-soft"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <f.icon className="h-5 w-5" />
              </div>
              <h3 className="mt-4 font-semibold">{f.title}</h3>
              <p className="mt-1 text-sm text-muted-foreground">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-border/60 py-8">
        <div className="mx-auto max-w-6xl px-6 text-center text-xs text-muted-foreground">
          PharmaGuard AI — For research and pilot use. Not a substitute for regulatory approval.
        </div>
      </footer>
    </div>
  );
}

const FEATURES = [
  {
    icon: Camera,
    title: "Camera & upload scanning",
    body: "Capture a medicine pack from your device camera or upload an existing photo.",
  },
  {
    icon: Zap,
    title: "Multi-stage AI pipeline",
    body: "Detection, classification, OCR, QR check, packaging & texture comparison run together.",
  },
  {
    icon: FileText,
    title: "Downloadable PDF reports",
    body: "Every verification produces a signed report you can archive or share.",
  },
  {
    icon: Users,
    title: "Roles for every stakeholder",
    body: "Consumers, pharmacists, manufacturers and regulators each get a tailored dashboard.",
  },
  {
    icon: ShieldCheck,
    title: "Explainable decisions",
    body: "See why a result was flagged — never a black-box verdict.",
  },
  {
    icon: BarChart3,
    title: "Model evaluation dashboard",
    body: "Administrators track real accuracy, precision, recall, CER, and more.",
  },
];
