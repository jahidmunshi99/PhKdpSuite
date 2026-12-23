import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// NOTE: this is `proxy.ts`, not `middleware.ts` -- this Next.js version (16.0+) renamed the
// file convention and the exported function; see node_modules/next/dist/docs/messages/
// middleware-to-proxy.md. Using the old `middleware.ts` name/export here would silently not
// run at all.
//
// This is only the *optimistic* check from the Next.js auth guide (next/dist/docs/app/
// guides/authentication.md): it looks at whether the session cookie exists and redirects
// accordingly, with no backend call. It exists to bounce a signed-out visitor to /login (and
// a signed-in one away from /login, /signup) before a page even starts rendering. The real
// check -- is the token still valid, is the account still active -- happens server-side in
// lib/auth.ts's getCurrentUser(), which the (dashboard) layout calls on every request. Never
// trust this check alone for anything that reveals data; it only decides where to redirect.

// Must match SESSION_COOKIE in lib/session.ts.
const SESSION_COOKIE = "session";

const PUBLIC_PATHS = new Set(["/login", "/signup"]);

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSession = Boolean(request.cookies.get(SESSION_COOKIE)?.value);

  if (PUBLIC_PATHS.has(pathname)) {
    if (hasSession) {
      return NextResponse.redirect(new URL("/keyword-research", request.url));
    }
    return NextResponse.next();
  }

  if (!hasSession) {
    const loginUrl = new URL("/login", request.url);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  // Everything except: Next's own static/image assets, favicon, and API routes (the API
  // routes enforce their own auth via the backend's response codes and don't need a redirect
  // -- a redirect would break a fetch() call expecting JSON).
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
