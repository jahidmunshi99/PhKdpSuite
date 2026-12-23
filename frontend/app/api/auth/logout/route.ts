import { NextResponse } from "next/server";
import { clearSessionCookie } from "@/lib/session";

// No need to call the backend's own /api/auth/logout here: that route only clears the
// backend's *own* cookie (for direct/CLI callers), which the browser never holds anyway
// since every browser request goes through this app's proxy. Clearing our session cookie is
// enough to sign the browser out; the JWT itself just expires on its own schedule.
export async function POST() {
  await clearSessionCookie();
  return NextResponse.json({ ok: true });
}
