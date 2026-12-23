import { NextResponse } from "next/server";
import { backendFetch, BackendError } from "@/lib/backend";
import { setSessionCookie } from "@/lib/session";
import type { PublicUser } from "@/lib/types";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const data = (await backendFetch("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    })) as { access_token: string; user: PublicUser };

    await setSessionCookie(data.access_token);
    return NextResponse.json({ user: data.user });
  } catch (err) {
    if (err instanceof BackendError) {
      return NextResponse.json({ detail: err.message }, { status: err.status });
    }
    return NextResponse.json({ detail: "Could not reach the backend." }, { status: 502 });
  }
}
