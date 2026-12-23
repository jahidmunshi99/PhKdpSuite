// Server-only helper for calling the Python/FastAPI backend (backend/app/main.py).
// Route handlers under app/api/* use this so the admin API key never reaches the browser.
import "server-only";

const BACKEND_URL = process.env.BACKEND_API_URL ?? "http://localhost:8000";
const BACKEND_API_KEY = process.env.BACKEND_API_KEY ?? "";

export class BackendError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/**
 * Calls the backend API and returns the parsed JSON body.
 * Throws BackendError with the backend's own status code and detail message on failure,
 * so route handlers can forward both straight to the client.
 */
export async function backendFetch(path: string, init?: RequestInit): Promise<unknown> {
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "X-API-Key": BACKEND_API_KEY,
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  const text = await res.text();
  const body = text ? JSON.parse(text) : null;

  if (!res.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? String((body as { detail: unknown }).detail)
        : `Backend request failed (${res.status})`;
    throw new BackendError(res.status, detail);
  }

  return body;
}
