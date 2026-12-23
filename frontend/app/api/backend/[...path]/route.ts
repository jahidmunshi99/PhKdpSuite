// Generic proxy for every backend endpoint under /api/* that doesn't have its own dedicated
// route handler (see keyword-reports/ and marketplaces/ for the dedicated-handler pattern —
// use that instead when a resource needs extra logic). This one just forwards method, query
// string and body, adds the X-API-Key server-side, and relays the response back — JSON or
// text (e.g. the Ads Export CSV download) alike — with the backend's own status code.
import "server-only";
import { getSessionToken } from "@/lib/session";

const BACKEND_URL = process.env.BACKEND_API_URL ?? "http://localhost:8000";
const BACKEND_API_KEY = process.env.BACKEND_API_KEY ?? "";

async function proxy(request: Request, path: string[]) {
  const url = new URL(request.url);
  const target = `${BACKEND_URL}/api/${path.join("/")}${url.search}`;

  const token = await getSessionToken();
  const init: RequestInit = {
    method: request.method,
    headers: {
      "X-API-Key": BACKEND_API_KEY,
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    cache: "no-store",
  };
  if (!["GET", "HEAD"].includes(request.method)) {
    const body = await request.text();
    if (body) init.body = body;
  }

  let res: Response;
  try {
    res = await fetch(target, init);
  } catch {
    return new Response(JSON.stringify({ detail: "Could not reach the backend." }), {
      status: 502,
      headers: { "Content-Type": "application/json" },
    });
  }

  const contentType = res.headers.get("content-type") ?? "application/json";
  const bodyText = await res.text();
  return new Response(bodyText, { status: res.status, headers: { "Content-Type": contentType } });
}

export async function GET(request: Request, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  return proxy(request, path);
}

export async function POST(request: Request, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  return proxy(request, path);
}

export async function PUT(request: Request, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  return proxy(request, path);
}

export async function DELETE(request: Request, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  return proxy(request, path);
}
