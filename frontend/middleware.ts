import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const sessionCookie = request.cookies.get("session_id");
  const isAuthPage = request.nextUrl.pathname === "/login";
  const isProfilePage = request.nextUrl.pathname === "/profile";
  const isTailorPage = request.nextUrl.pathname === "/tailor";
  const isAuthRoute = request.nextUrl.pathname.startsWith("/api/v1/auth");

  if (!sessionCookie && !isAuthPage && !isProfilePage && !isTailorPage && !isAuthRoute) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (sessionCookie && isAuthPage) {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/((?!_next|favicon.ico|.*\\..*|api/(?!v1/auth)).*)",
  ],
};
