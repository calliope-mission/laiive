import path from "node:path";

export interface GatewayConfig {
  host: string;
  port: number;
  logLevel: string;
  retrieverUrl: string;
  pusherUrl: string;
  searchUrl: string;
  writesDisabled: boolean;
  chatDisabled: boolean;
  supabaseUrl: string;
  supabaseServiceRoleKey: string;
  jwksUrl: string;
  jwtIssuer: string;
  jwtAudience: string;
  corsAllowOrigins: string[];
  internalApiKey: string;
  redisUrl: string;
  rateLimitWindowMs: number;
  rateLimitAnonMax: number;
  rateLimitUserMax: number;
  rateLimitProMax: number;
  rateLimitAdminMax: number;
  /** Running on Fly, whose proxy names the caller in Fly-Client-IP. */
  onFly: boolean;
  dailyChatAnonMax: number;
  dailyChatAddressMax: number;
  dailyChatAccountMax: number;
  dailyVoiceAnonMax: number;
  dailyVoiceAddressMax: number;
  dailyVoiceAccountMax: number;
  dailyPushAccountMax: number;
  dailyPushTotalMax: number;
  dailyFilesAccountMax: number;
  uploadMaxBytes: number;
  conversationLogging: boolean;
  resendUrl: string;
  resendApiKey: string;
  welcomeHookSecret: string;
}

const REQUIRED = ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"] as const;

/**
 * Same convention as the Python services: a single root .env two levels up,
 * resolved against CWD — run from services/gateway. A missing file is fine
 * (Docker injects env directly); missing keys are not.
 */
export function loadConfig(env: NodeJS.ProcessEnv = process.env): GatewayConfig {
  // Node's own loader, which throws on a missing file where the REQUIRED check
  // below is the error worth showing — so swallow it and let that speak. Values
  // already in the real environment win over the file's, which is what keeps
  // `GATEWAY_PORT=… npm run dev` overriding the root .env.
  try {
    process.loadEnvFile(process.env.ENV_FILE ?? path.resolve(process.cwd(), "../../.env"));
  } catch {
    /* no .env — Docker injects the environment directly */
  }

  const missing = REQUIRED.filter((key) => !env[key]);
  if (missing.length > 0) {
    throw new Error(
      `gateway config: missing required environment keys: ${missing.join(", ")}. ` +
        `Set them in the root .env (see .env.example).`,
    );
  }

  const supabaseUrl = env.SUPABASE_URL!.replace(/\/$/, "");

  return {
    host: env.GATEWAY_HOST ?? "0.0.0.0",
    port: Number(env.GATEWAY_PORT ?? 8000),
    logLevel: "info",
    retrieverUrl: env.RETRIEVER_URL ?? "http://localhost:8002",
    pusherUrl: env.PUSHER_URL ?? "http://localhost:8003",
    searchUrl: env.SEARCH_URL ?? "http://localhost:8004",
    // The write kill switch. Default OFF: an unset or mistyped value must never
    // silently stop publishing. Exactly "true" pauses every route that mutates
    // the graph; chat, transcribe and every read keep serving.
    writesDisabled: env.WRITES_DISABLED === "true",
    // The chat kill switch, same rule: exactly "true" answers every chat turn
    // with a maintenance note and never reaches the retriever.
    chatDisabled: env.CHAT_DISABLED === "true",
    supabaseUrl,
    supabaseServiceRoleKey: env.SUPABASE_SERVICE_ROLE_KEY!,
    jwksUrl: env.SUPABASE_JWKS_URL ?? `${supabaseUrl}/auth/v1/.well-known/jwks.json`,
    jwtIssuer: env.SUPABASE_JWT_ISSUER ?? `${supabaseUrl}/auth/v1`,
    jwtAudience: "authenticated",
    corsAllowOrigins: (env.CORS_ALLOW_ORIGINS ?? "http://localhost:8081")
      .split(",")
      .map((origin) => origin.trim())
      .filter(Boolean),
    // Shared with the Python services, which reject anything without it. Unset
    // on both sides means no check — the local and single-host path.
    internalApiKey: env.INTERNAL_API_KEY ?? "",
    // Unset means the rate limiter keeps its in-memory store, which is correct
    // for a single process and wrong for replicas — see server.ts.
    redisUrl: env.REDIS_URL ?? "",
    rateLimitWindowMs: Number(env.RATE_LIMIT_WINDOW_MS ?? 60_000),
    rateLimitAnonMax: Number(env.RATE_LIMIT_ANON_MAX ?? 10),
    rateLimitUserMax: Number(env.RATE_LIMIT_USER_MAX ?? 60),
    // Pro carries the walk's turns plus the venue combobox; admin carries the
    // dashboard plus a sweep's own 15s polling. One flat number starved both.
    rateLimitProMax: Number(env.RATE_LIMIT_PRO_MAX ?? 120),
    rateLimitAdminMax: Number(env.RATE_LIMIT_ADMIN_MAX ?? 240),
    // Fly sets FLY_APP_NAME in every machine.
    onFly: Boolean(env.FLY_APP_NAME),
    // Paid turns and recordings a day (daily.ts): all anonymous visitors
    // together, one anonymous address, and each account.
    dailyChatAnonMax: Number(env.DAILY_CHAT_ANON_MAX ?? 1000),
    dailyChatAddressMax: Number(env.DAILY_CHAT_ADDRESS_MAX ?? 100),
    dailyChatAccountMax: Number(env.DAILY_CHAT_ACCOUNT_MAX ?? 200),
    dailyVoiceAnonMax: Number(env.DAILY_VOICE_ANON_MAX ?? 100),
    dailyVoiceAddressMax: Number(env.DAILY_VOICE_ADDRESS_MAX ?? 10),
    dailyVoiceAccountMax: Number(env.DAILY_VOICE_ACCOUNT_MAX ?? 50),
    // The promoter's chat and uploads: each account, and all promoters' turns
    // together (owner, 2027-01-02). A walk of 25 events is about 50 turns.
    dailyPushAccountMax: Number(env.DAILY_PUSH_ACCOUNT_MAX ?? 300),
    dailyPushTotalMax: Number(env.DAILY_PUSH_TOTAL_MAX ?? 1000),
    dailyFilesAccountMax: Number(env.DAILY_FILES_ACCOUNT_MAX ?? 50),
    // Uploads stream straight through to the services, so this header check is
    // the only thing that stops a large body from reaching a metered API.
    uploadMaxBytes: Number(env.UPLOAD_MAX_BYTES ?? 10 * 1024 * 1024),
    conversationLogging: env.CONVERSATION_LOGGING !== "false",
    // The pro welcome mail (routes/welcome.ts). Both unset means no mail is sent and
    // the hook route refuses everything: the local and test path.
    resendUrl: env.RESEND_URL ?? "https://api.resend.com",
    resendApiKey: env.RESEND_API_KEY ?? "",
    welcomeHookSecret: env.WELCOME_HOOK_SECRET ?? "",
  };
}
