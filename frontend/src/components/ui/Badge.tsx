import { cn } from "@/lib/cn";

// Built on the status.* and pro.* tokens: review / published / attention /
// rejected is a moderation vocabulary, and `quiet` is the pro palette at rest.
const TONES = {
  waiting: "border-status-review/45 bg-status-review/[0.12] text-status-review",
  good: "border-status-published/45 bg-status-published/[0.12] text-status-published",
  warn: "border-status-attention/45 bg-status-attention/[0.12] text-status-attention",
  bad: "border-status-rejected/45 bg-status-rejected/[0.12] text-status-rejected",
  quiet: "border-pro-border bg-pro-elevated text-pro-dim",
} as const;

export type Tone = keyof typeof TONES;

/** The small pill that names a state. The admin console and the promoter pages both use it. */
export function Badge({ tone = "quiet", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex flex-none items-center rounded-full border px-2 py-[3px]",
        "font-mono text-2xs uppercase leading-none tracking-[0.11em]",
        TONES[tone],
      )}
    >
      {children}
    </span>
  );
}
