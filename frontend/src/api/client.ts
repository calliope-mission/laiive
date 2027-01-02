import { env } from "@/env";
import { supabase } from "@/lib/supabase";

/** Everything the UI needs to react to a non-200 from the gateway. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** The gateway's own name for the refusal, when it gives one (`daily_limit`). */
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Single entry point to the gateway (:8000). The services are not reachable
 * from the browser any more (Phase 3), so every call goes through /api/*.
 *
 * The access token is read per request rather than captured once: supabase-js
 * refreshes it in the background and a stale closure would send an expired JWT,
 * which the gateway rejects with 401 rather than downgrading to anonymous.
 */
export async function apiFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers);
  // Only with a body, and not a multipart one: the browser alone knows the
  // boundary it is about to write, and a content-type without it makes the
  // body unparseable server-side. Without a body the header must go too —
  // Fastify refuses a bodiless DELETE that announces JSON with a 400
  // (FST_ERR_CTP_EMPTY_JSON_BODY) before any handler runs, which is what
  // broke "stop managing" and revoking an invitation in production.
  if (init.body != null && !(init.body instanceof FormData)) {
    headers.set("content-type", "application/json");
  }

  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (token) headers.set("authorization", `Bearer ${token}`);

  const response = await fetch(`${env.apiUrl}${path}`, { ...init, headers });

  if (!response.ok) {
    const { message, code } = await refusal(response);
    throw new ApiError(response.status, message, code);
  }
  return response;
}

async function refusal(response: Response): Promise<{ message: string; code?: string }> {
  const unnamed = `request failed (${response.status})`;
  try {
    const body = (await response.json()) as {
      message?: string;
      error?: string;
      code?: string;
      // FastAPI's HTTPException speaks `detail`; the pusher's duplicate and
      // outage messages pass through the gateway in that shape, and without
      // this they all rendered as "request failed (409)". With a name for the
      // refusal it is an object, and its words and name are read from there.
      detail?: string | { message?: string; code?: string };
    };
    const named = typeof body.detail === "object" ? body.detail : undefined;
    return {
      message:
        body.message ??
        body.error ??
        (typeof body.detail === "string" ? body.detail : named?.message) ??
        unnamed,
      code: body.code ?? named?.code,
    };
  } catch {
    return { message: unnamed };
  }
}
