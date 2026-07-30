import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { z } from "zod";
import { toast } from "sonner";
import { Eye, EyeOff, ShieldCheck, Loader2, Check, X } from "lucide-react";
import { supabase } from "@/integrations/supabase/client";
import {
  checkPassword,
  isPasswordAcceptable,
  passwordScore,
  passwordStrengthLabel,
} from "@/lib/password";
import { ThemeToggle } from "@/components/theme-toggle";

const search = z.object({
  mode: z.enum(["signin", "signup", "forgot"]).optional(),
  redirect: z.string().optional(),
});

export const Route = createFileRoute("/auth")({
  validateSearch: (raw) => search.parse(raw),
  head: () => ({
    meta: [
      { title: "Sign in — PharmaGuard AI" },
      { name: "description", content: "Access your PharmaGuard AI dashboard." },
    ],
  }),
  component: AuthPage,
});

const emailSchema = z.string().trim().email("Enter a valid email address").max(255);
const nameSchema = z.string().trim().min(2, "Enter your full name").max(100);

function AuthPage() {
  const { mode = "signin", redirect } = Route.useSearch();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    // Reset fields when switching modes so stale values don't leak.
    setErrors({});
    setPassword("");
    setConfirm("");
  }, [mode]);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      if (data.session) navigate({ to: redirect ?? "/dashboard" });
    });
  }, [navigate, redirect]);

  const pwChecks = useMemo(() => checkPassword(password), [password]);
  const pwScore = useMemo(() => passwordScore(password), [password]);
  const pwLabel = passwordStrengthLabel(pwScore);

  function validate(): boolean {
    const e: Record<string, string> = {};
    const em = emailSchema.safeParse(email);
    if (!em.success) e.email = em.error.issues[0].message;

    if (mode === "signup") {
      const nm = nameSchema.safeParse(fullName);
      if (!nm.success) e.full_name = nm.error.issues[0].message;
      if (!isPasswordAcceptable(password))
        e.password = "Password does not meet the requirements below.";
      if (password !== confirm) e.confirm = "Passwords do not match.";
    } else if (mode === "signin") {
      if (password.length < 6) e.password = "Enter your password.";
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function onSubmit(ev: React.FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    if (!validate()) return;
    setLoading(true);
    try {
      if (mode === "signup") {
        const { error } = await supabase.auth.signUp({
          email,
          password,
          options: {
            emailRedirectTo: `${window.location.origin}/dashboard`,
            data: { full_name: fullName },
          },
        });
        if (error) {
          setErrors({ form: friendlyAuthError(error.message) });
          return;
        }
        toast.success("Account created. Please sign in.");
        navigate({ to: "/auth", search: { mode: "signin" } });
      } else if (mode === "forgot") {
        const { error } = await supabase.auth.resetPasswordForEmail(email, {
          redirectTo: `${window.location.origin}/reset-password`,
        });
        if (error) {
          setErrors({ form: friendlyAuthError(error.message) });
          return;
        }
        toast.success("If that email exists, a reset link has been sent.");
      } else {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) {
          setErrors({ form: friendlyAuthError(error.message) });
          return;
        }
        toast.success("Welcome back.");
        navigate({ to: redirect ?? "/dashboard" });
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-background px-4 py-10">
      {/* Decorative background */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute -top-32 -left-32 h-96 w-96 rounded-full bg-primary/20 blur-3xl" />
        <div className="absolute -bottom-32 -right-32 h-96 w-96 rounded-full bg-accent/20 blur-3xl" />
      </div>

      <div className="absolute right-4 top-4">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-md">
        <Link to="/" className="mb-8 flex items-center justify-center gap-2 font-semibold">
          <ShieldCheck className="h-6 w-6 text-primary" />
          <span>PharmaGuard AI</span>
        </Link>

        <div className="rounded-2xl border border-border bg-card/80 p-8 shadow-lift backdrop-blur">
          <h1 className="text-2xl font-semibold tracking-tight">
            {mode === "signup" && "Create your account"}
            {mode === "signin" && "Welcome back"}
            {mode === "forgot" && "Reset your password"}
          </h1>
          <p className="mt-1.5 text-sm text-muted-foreground">
            {mode === "signup" && "Start verifying medicines in minutes."}
            {mode === "signin" && "Sign in to continue to your dashboard."}
            {mode === "forgot" && "We'll email you a link to set a new password."}
          </p>

          <form onSubmit={onSubmit} noValidate className="mt-6 space-y-4">
            {mode === "signup" && (
              <Field
                label="Full name"
                type="text"
                value={fullName}
                onChange={(v) => setFullName(v)}
                error={errors.full_name}
                autoComplete="name"
              />
            )}

            <Field
              label="Email address"
              type="email"
              value={email}
              onChange={(v) => setEmail(v)}
              error={errors.email}
              autoComplete="email"
            />

            {mode !== "forgot" && (
              <PasswordField
                label="Password"
                value={password}
                onChange={setPassword}
                show={showPw}
                onToggle={() => setShowPw((s) => !s)}
                error={errors.password}
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
              />
            )}

            {mode === "signup" && (
              <>
                <PasswordField
                  label="Confirm password"
                  value={confirm}
                  onChange={setConfirm}
                  show={showConfirm}
                  onToggle={() => setShowConfirm((s) => !s)}
                  error={errors.confirm}
                  autoComplete="new-password"
                />
                <div className="space-y-2 rounded-md border border-border bg-muted/40 p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-muted-foreground">Password strength</span>
                    <span className="font-medium">{password ? pwLabel.label : "—"}</span>
                  </div>
                  <div className="flex gap-1">
                    {[0, 1, 2, 3, 4].map((i) => (
                      <div
                        key={i}
                        className={`h-1.5 flex-1 rounded-full ${i < pwScore ? pwLabel.tone : "bg-border"}`}
                      />
                    ))}
                  </div>
                  <ul className="mt-2 grid grid-cols-1 gap-1 text-xs sm:grid-cols-2">
                    <Req ok={pwChecks.length} label="At least 8 characters" />
                    <Req ok={pwChecks.upper} label="One uppercase letter" />
                    <Req ok={pwChecks.lower} label="One lowercase letter" />
                    <Req ok={pwChecks.digit} label="One number" />
                    <Req ok={pwChecks.symbol} label="One symbol" />
                  </ul>
                </div>
              </>
            )}

            {errors.form && (
              <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {errors.form}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-soft transition hover:opacity-90 disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              {loading
                ? "Please wait…"
                : mode === "signup"
                  ? "Create account"
                  : mode === "forgot"
                    ? "Send reset link"
                    : "Sign in"}
            </button>
          </form>

          <div className="mt-6 space-y-2 text-center text-sm">
            {mode === "signin" && (
              <>
                <Link
                  to="/auth"
                  search={{ mode: "forgot" }}
                  className="text-primary hover:underline"
                >
                  Forgot password?
                </Link>
                <div className="text-muted-foreground">
                  New here?{" "}
                  <Link
                    to="/auth"
                    search={{ mode: "signup" }}
                    className="font-medium text-primary hover:underline"
                  >
                    Create an account
                  </Link>
                </div>
              </>
            )}
            {mode === "signup" && (
              <div className="text-muted-foreground">
                Already have an account?{" "}
                <Link
                  to="/auth"
                  search={{ mode: "signin" }}
                  className="font-medium text-primary hover:underline"
                >
                  Sign in
                </Link>
              </div>
            )}
            {mode === "forgot" && (
              <Link
                to="/auth"
                search={{ mode: "signin" }}
                className="text-primary hover:underline"
              >
                Back to sign in
              </Link>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
  error,
  ...rest
}: Omit<React.InputHTMLAttributes<HTMLInputElement>, "onChange" | "value"> & {
  label: string;
  value: string;
  onChange: (v: string) => void;
  error?: string;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      <input
        {...rest}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`h-11 w-full rounded-md border bg-background px-3 text-sm outline-none transition focus:ring-2 focus:ring-ring/40 ${error ? "border-destructive" : "border-input focus:border-ring"}`}
      />
      {error && <span className="mt-1 block text-xs text-destructive">{error}</span>}
    </label>
  );
}

function PasswordField({
  label,
  value,
  onChange,
  show,
  onToggle,
  error,
  autoComplete,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  show: boolean;
  onToggle: () => void;
  error?: string;
  autoComplete?: string;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      <div className="relative">
        <input
          type={show ? "text" : "password"}
          value={value}
          autoComplete={autoComplete}
          onChange={(e) => onChange(e.target.value)}
          className={`h-11 w-full rounded-md border bg-background pl-3 pr-11 text-sm outline-none transition focus:ring-2 focus:ring-ring/40 ${error ? "border-destructive" : "border-input focus:border-ring"}`}
        />
        <button
          type="button"
          onClick={onToggle}
          aria-label={show ? "Hide password" : "Show password"}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-muted-foreground hover:text-foreground"
        >
          {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {error && <span className="mt-1 block text-xs text-destructive">{error}</span>}
    </label>
  );
}

function Req({ ok, label }: { ok: boolean; label: string }) {
  return (
    <li
      className={`flex items-center gap-1.5 ${ok ? "text-success" : "text-muted-foreground"}`}
    >
      {ok ? <Check className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5 opacity-60" />}
      <span>{label}</span>
    </li>
  );
}

function friendlyAuthError(raw: string): string {
  const m = raw.toLowerCase();
  if (m.includes("invalid login")) return "Incorrect email or password.";
  if (m.includes("email not confirmed")) return "Please verify your email before signing in.";
  if (m.includes("already registered") || m.includes("user already"))
    return "An account with this email already exists. Try signing in instead.";
  if (m.includes("rate")) return "Too many attempts. Please wait a moment and try again.";
  return raw;
}
