import type { FastifyReply, FastifyRequest } from "fastify";
import type { Redis } from "ioredis";
import type { GatewayConfig } from "./config.js";

/**
 * How many paid turns and recordings one day may hold: one total for every
 * anonymous visitor together, one per signed-in account
 * (docs/plans/chat-and-voice-limits.md, step 4). The per-minute quota bounds a
 * burst; this bounds the bill. Accepted by the owner: past the anonymous total
 * every anonymous visitor pauses, not only the one who used it up.
 */
export type DailyKind = "chat" | "voice";

const TWO_DAYS_S = 2 * 24 * 60 * 60;

export function createDailyCeiling(config: GatewayConfig, redis: Redis | undefined) {
  const ceilings = {
    chat: { anon: config.dailyChatAnonMax, account: config.dailyChatAccountMax },
    voice: { anon: config.dailyVoiceAnonMax, account: config.dailyVoiceAccountMax },
  };

  // Without REDIS_URL, one process counts for itself, like the rate limiter.
  let localDay = "";
  let local = new Map<string, number>();

  const count = async (day: string, who: string): Promise<number> => {
    if (redis) {
      const key = `daily:${day}:${who}`;
      const replies = await redis.multi().incr(key).expire(key, TWO_DAYS_S).exec();
      const [error, value] = replies?.[0] ?? [new Error("no reply"), null];
      if (error) throw error;
      return Number(value);
    }
    if (day !== localDay) {
      localDay = day;
      local = new Map();
    }
    const value = (local.get(who) ?? 0) + 1;
    local.set(who, value);
    return value;
  };

  /**
   * A preHandler for the routes that cost money. It runs after auth, the
   * per-minute quota and the size checks, so a refused request is not counted.
   */
  return (kind: DailyKind) => async (request: FastifyRequest, reply: FastifyReply) => {
    if (request.method !== "POST") return;
    const max = request.user ? ceilings[kind].account : ceilings[kind].anon;
    const who = `${kind}:${request.user ? `user:${request.user.id}` : "anon"}`;
    // A UTC day, like the admin console's costs.
    const day = new Date().toISOString().slice(0, 10);
    let used: number;
    try {
      used = await count(day, who);
    } catch (error) {
      // Redis down: nothing counts and the product stays up, as with the quota.
      // The prepaid provider balances are the last stop.
      request.log.error({ err: error }, "daily ceiling not counted");
      return;
    }
    if (used <= max) return;
    // Once per day and bucket, so a full day is one line and not thousands.
    if (used === max + 1) request.log.warn({ kind, anonymous: !request.user, max }, "daily ceiling reached");
    return reply.code(429).send({
      error: "Too Many Requests",
      // What the page reads to tell this from the per-minute quota.
      code: "daily_limit",
      message: request.user ? "daily limit reached, back tomorrow" : "daily limit reached, sign in to keep going",
    });
  };
}

export type DailyCeiling = ReturnType<typeof createDailyCeiling>;
