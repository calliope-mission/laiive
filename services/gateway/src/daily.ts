import { createHmac } from "node:crypto";
import type { FastifyReply, FastifyRequest } from "fastify";
import type { Redis } from "ioredis";
import { callerAddress } from "./address.js";
import type { GatewayConfig } from "./config.js";

/**
 * How many paid turns and recordings one day may hold: one total for every
 * anonymous visitor together, a share of it per address, one per signed-in
 * account (docs/plans/done/chat-and-voice-limits.md, step 4). The per-minute quota
 * bounds a burst; this bounds the bill. The share is what keeps one visitor
 * from using up the day of all the others.
 *
 * `push` is a turn of the promoter's chat and `files` a flyer or a document they
 * send (docs/plans/promoter-limits.md). Only accounts get there, and the turns
 * have a total for all promoters too: they spend the same prepaid balance as the
 * public chat.
 */
export type DailyKind = "chat" | "voice" | "push" | "files";

interface Ceiling {
  account: number;
  /** All accounts together. */
  everyone?: number;
  /** Anonymous visitors: one address, and all of them. Unset where none gets in. */
  address?: number;
  anon?: number;
}

const TWO_DAYS_S = 2 * 24 * 60 * 60;

// The product's cities (Spain, Italy) share this clock, so "back tomorrow" means
// their midnight, in winter and in summer. "sv-SE" writes a date as 2026-12-22.
const localDate = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Madrid" });

export function createDailyCeiling(config: GatewayConfig, redis: Redis | undefined) {
  const ceilings: Record<DailyKind, Ceiling> = {
    chat: { anon: config.dailyChatAnonMax, address: config.dailyChatAddressMax, account: config.dailyChatAccountMax },
    voice: { anon: config.dailyVoiceAnonMax, address: config.dailyVoiceAddressMax, account: config.dailyVoiceAccountMax },
    push: { account: config.dailyPushAccountMax, everyone: config.dailyPushTotalMax },
    files: { account: config.dailyFilesAccountMax },
  };

  // The count outlives the visit by two days, so Redis never holds the address.
  const pseudonym = (day: string, address: string): string =>
    createHmac("sha256", config.internalApiKey).update(`${day}:${address}`).digest("hex").slice(0, 32);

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
    const day = localDate.format(new Date());
    const max = ceilings[kind];
    // In order, stopping at the first full one: a turn refused for its address
    // or its account must not use up the total of everyone else.
    const buckets = request.user
      ? [
          { scope: "account", who: `user:${request.user.id}`, max: max.account },
          { scope: "everyone", who: "everyone", max: max.everyone ?? Infinity },
        ]
      : [
          { scope: "address", who: `address:${pseudonym(day, callerAddress(request, config))}`, max: max.address ?? 0 },
          { scope: "anonymous", who: "anon", max: max.anon ?? 0 },
        ];
    let full = false;
    try {
      for (const bucket of buckets) {
        if (bucket.max === Infinity) continue;
        const used = await count(day, `${kind}:${bucket.who}`);
        if (used <= bucket.max) continue;
        full = true;
        // Once per day and bucket, so a full day is one line and not thousands.
        if (used === bucket.max + 1) {
          request.log.warn({ kind, scope: bucket.scope, max: bucket.max }, "daily ceiling reached");
        }
        break;
      }
    } catch (error) {
      // Redis down: nothing counts and the product stays up, as with the quota.
      // The prepaid provider balances are the last stop.
      request.log.error({ err: error }, "daily ceiling not counted");
      return;
    }
    if (!full) return;
    return reply.code(429).send({
      error: "Too Many Requests",
      // What the page reads to tell this from the per-minute quota.
      code: "daily_limit",
      message: request.user ? "daily limit reached, back tomorrow" : "daily limit reached, sign in to keep going",
    });
  };
}

export type DailyCeiling = ReturnType<typeof createDailyCeiling>;
