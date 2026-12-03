import type { NextRequest } from "next/server";
import { getSessionContext, SESSION_COOKIE } from "./session";

/** Session lookup for route handlers, read straight from the request cookies. */
export function getRequestSession(request: NextRequest) {
  return getSessionContext(request.cookies.get(SESSION_COOKIE)?.value);
}
