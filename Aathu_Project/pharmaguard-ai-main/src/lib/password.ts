export type PasswordCheck = {
  length: boolean;
  upper: boolean;
  lower: boolean;
  digit: boolean;
  symbol: boolean;
};

export function checkPassword(pw: string): PasswordCheck {
  return {
    length: pw.length >= 8,
    upper: /[A-Z]/.test(pw),
    lower: /[a-z]/.test(pw),
    digit: /\d/.test(pw),
    symbol: /[^A-Za-z0-9]/.test(pw),
  };
}

export function passwordScore(pw: string): number {
  const c = checkPassword(pw);
  const base = [c.length, c.upper, c.lower, c.digit, c.symbol].filter(Boolean).length;
  const bonus = pw.length >= 12 ? 1 : 0;
  return Math.min(5, base + bonus); // 0..5
}

export function passwordStrengthLabel(score: number): { label: string; tone: string } {
  if (score <= 1) return { label: "Very weak", tone: "bg-destructive" };
  if (score === 2) return { label: "Weak", tone: "bg-destructive/80" };
  if (score === 3) return { label: "Fair", tone: "bg-warning" };
  if (score === 4) return { label: "Strong", tone: "bg-success/80" };
  return { label: "Very strong", tone: "bg-success" };
}

export function isPasswordAcceptable(pw: string): boolean {
  const c = checkPassword(pw);
  // Require length + 3 of the 4 character classes.
  const classes = [c.upper, c.lower, c.digit, c.symbol].filter(Boolean).length;
  return c.length && classes >= 3;
}
