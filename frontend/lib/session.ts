// Server-only helper for the frontend's own session cookie.
//
// This is deliberately separate from the backend's own `kdp_session` cookie (set by
// backend/app/main.py's auth routes): the browser never talks to the FastAPI backend
// directly, only through this Next.js app's route handlers, so the backend's Set-Cookie
// header is never what reaches the browser. Instead, after calling the backend's
// /api/auth/register|login|google, we take the `access_token` it returns and store *that*
// in our own httpOnly cookie. Every subsequent backend call then reads this cookie and
// forwards the token as `Authorization: Bearer <token>` (see lib/backend.ts).
import "server-only";
import { cookies } from "next/headers";

export const SESSION_COOKIE = "session";

// Matches backend/app/config.py's jwt_expires_minutes default (10080 min = 7 days) so the
// browser cookie and the token's own expiry fall away at roughly the same time.
const DEFAULT_MAX_AGE_SECONDS = 7 * 24 * 60 * 60;

export async function getSessionToken(): Promise<string | undefined> {
  const store = await cookies();
  return store.get(SESSION_COOKIE)?.value;
}

export async function setSessionCookie(token: string): Promise<void> {
  const store = await cookies();
  store.set({
    name: SESSION_COOKIE,
    value: token,
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: DEFAULT_MAX_AGE_SECONDS,
  });
}

export async function clearSessionCookie(): Promise<void> {
  const store = await cookies();
  store.delete(SESSION_COOKIE);
}
