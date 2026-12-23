import { NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth";

export async function GET() {
  const user = await getCurrentUser();
  if (!user) return NextResponse.json({ detail: "Not signed in." }, { status: 401 });
  return NextResponse.json(user);
}
