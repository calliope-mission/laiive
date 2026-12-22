import { isIPv6 } from "node:net";
import type { FastifyRequest } from "fastify";
import type { GatewayConfig } from "./config.js";

/**
 * Who an anonymous caller is, for the quotas. On Fly, X-Forwarded-For ends with
 * Fly's own address ("<caller>, <fly>"), so `request.ip` would put every visitor
 * in one bucket. Fly-Client-IP is the caller, and Fly overwrites one the caller
 * sends (both checked against debug.fly.dev, 2026-12-22). Anywhere else that
 * header is the caller's own word and is not read.
 */
export function callerAddress(request: FastifyRequest, config: GatewayConfig): string {
  const header = config.onFly ? request.headers["fly-client-ip"] : undefined;
  return network(typeof header === "string" && header ? header : request.ip);
}

/** One IPv6 connection owns a whole /64, so an address each would be no limit. */
export function network(address: string): string {
  if (!isIPv6(address) || address.includes(".")) return address;
  const [head = "", tail] = address.split("::");
  const left = head ? head.split(":") : [];
  const right = tail ? tail.split(":") : [];
  const gap = tail === undefined ? 0 : 8 - left.length - right.length;
  const groups = [...left, ...Array<string>(gap).fill("0"), ...right];
  return `${groups.slice(0, 4).map((group) => parseInt(group, 16).toString(16)).join(":")}::/64`;
}
