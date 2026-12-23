import { NextResponse } from "next/server";
import { backendFetch, BackendError } from "@/lib/backend";

export async function GET(
  _request: Request,
  ctx: RouteContext<"/api/keyword-reports/[id]">
) {
  const { id } = await ctx.params;
  try {
    const data = await backendFetch(`/api/keyword-reports/${encodeURIComponent(id)}`);
    return NextResponse.json(data);
  } catch (err) {
    if (err instanceof BackendError) {
      return NextResponse.json({ detail: err.message }, { status: err.status });
    }
    return NextResponse.json({ detail: "Could not reach the backend." }, { status: 502 });
  }
}
