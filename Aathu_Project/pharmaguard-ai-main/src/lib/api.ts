// Frontend → Python FastAPI backend REST client.
// Point VITE_API_BASE_URL at your FastAPI instance (see .env.example).
import { supabase } from "@/integrations/supabase/client";

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  body: unknown;
  pipelineStage?: string;
  constructor(status: number, message: string, body: unknown, pipelineStage?: string) {
    super(message);
    this.status = status;
    this.body = body;
    this.pipelineStage = pipelineStage;
  }
}

/** True when the failure is a network / DNS / CORS / offline problem
 * (browser never got a response), as opposed to a real 4xx/5xx from the
 * backend. Callers use this to decide whether Demo Mode should kick in. */
export function isBackendUnreachable(err: unknown): boolean {
  if (err instanceof ApiError) return err.status === 0;
  if (err instanceof Error) {
    return (
      err.message.includes("Failed to fetch") ||
      err.message.includes("NetworkError") ||
      err.message.includes("Load failed")
    );
  }
  return false;
}

async function authHeader(): Promise<Record<string, string>> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function apiFetch<T = unknown>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init.body && !(init.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(await authHeader()),
    ...(init.headers as Record<string, string> | undefined),
  };

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch (err) {
    console.error("[PharmaGuard] Backend unreachable", {
      url: `${API_BASE_URL}${path}`,
      err,
    });
    throw new ApiError(
      0,
      "The AI verification server is currently offline. Ensure the FastAPI backend is running and VITE_API_BASE_URL points at it.",
      err,
    );
  }

  const contentType = res.headers.get("content-type") ?? "";
  const body = contentType.includes("application/json")
    ? await res.json().catch(() => null)
    : await res.text().catch(() => null);

  if (!res.ok) {
    const record = (body && typeof body === "object" ? (body as Record<string, unknown>) : {}) as Record<string, unknown>;
    const detail =
      (typeof record.detail === "string" && record.detail) ||
      (typeof record.error === "string" && record.error) ||
      `Request failed (${res.status})`;
    const stage = typeof record.pipeline_stage === "string" ? record.pipeline_stage : undefined;
    throw new ApiError(res.status, detail, body, stage);
  }
  return body as T;
}
