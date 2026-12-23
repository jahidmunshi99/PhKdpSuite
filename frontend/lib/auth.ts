// Server-only "Data Access Layer" for the signed-in user, per the App Router auth pattern:
// proxy.ts (project root) only does an optimistic check that the session cookie exists, with
// no backend call -- the actual verification (is the token still valid? has the account been
// deactivated since it was issued?) happens here, close to the data, in Server Components and
// Route Handlers that need to know who's asking. cache() means repeated calls within the same
// request (e.g. the dashboard layout and a page it renders) only hit the backend once.
import "server-only";
import { cache } from "react";
import { backendFetch, BackendError } from "@/lib/backend";
import { getSessionToken } from "@/lib/session";
import type { PublicUser } from "@/lib/types";

export const getCurrentUser = cache(async (): Promise<PublicUser | null> => {
  const token = await getSessionToken();
  if (!token) return null;

  try {
    return (await backendFetch("/api/auth/me")) as PublicUser;
  } catch (err) {
    // Expired/invalid token, or the account was deactivated since the token was issued.
    if (err instanceof BackendError && (err.status === 401 || err.status === 403)) return null;
    throw err;
  }
});

export function isAdmin(user: PublicUser | null): boolean {
  return user?.role === "owner" || user?.role === "admin";
}
