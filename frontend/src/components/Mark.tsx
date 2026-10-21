import { cn } from "@/lib/cn";

/**
 * A live accent: a hole in the black window onto the one moving world that
 * styles/live-accents.css paints and useLiveAccents keeps aligned. Consumer
 * side only — pro screens, focus rings, amber and cyan stay flat.
 *
 * - By default a fuchsia fill (primary button, FREE chip, account chip). Dark
 *   ink stays on top.
 * - `mark`: the mark's shape cut from its stencil. (The header's saved glyph
 *   was one too, until pink came to mean "something is saved", 2026-10-15.)
 */
export function liveAccent(mark = false): string {
  return mark ? "live-accent live-accent--mask live-mark" : "live-accent";
}

/**
 * The mark plus the wordmark, the one lockup the app uses. The PNG is the
 * original outline recoloured — never redrawn, never in a circle
 * (brand-rules.md, "Locked").
 *
 * `live` cuts the same outline out of the live-accent world instead
 * (consumer screens only); the wordmark beside it never goes live.
 *
 * `size` is the mark's px; the wordmark beside it is the one Bebas display
 * size (--size-display, 28px) that the auth and card titles share (owner,
 * 2026-10-15), in the one text white.
 */
export function Mark({
  className,
  size = 30,
  live = false,
}: {
  className?: string;
  size?: number;
  live?: boolean;
}) {
  return (
    <span className={cn("flex items-center gap-2", className)}>
      {/* Hidden from assistive tech either way: the wordmark beside it
          already says laiive. */}
      {live ? (
        <span
          aria-hidden="true"
          className={cn(liveAccent(true), "block")}
          style={{ width: size, height: size }}
        />
      ) : (
        <img
          src="/brand/mark-fuchsia-alpha.png"
          alt=""
          width={size}
          height={size}
          className="block"
          style={{ width: size, height: size }}
        />
      )}
      <span className="font-bebas text-2xl leading-none tracking-[0.04em] text-text">laiive</span>
    </span>
  );
}
