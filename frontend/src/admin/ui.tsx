/**
 * The handful of primitives an admin surface needs and the app does not have.
 *
 * Built on the `status.*` and `pro.*` tokens, which brand-tokens.css already
 * declared and nothing used — review / published / attention / rejected is a
 * moderation vocabulary, and this is the moderation surface.
 */
import { useSearchParams } from "react-router-dom";
import { Icon } from "@/components/Icon";
import { Label } from "@/components/ui/Label";
import { cn } from "@/lib/cn";

// The small-caps Label that used to live here is now the app's one label, in
// components/ui/Label.tsx — this surface just happens to be its biggest caller.

const TONES = {
  waiting: "border-status-review/45 bg-status-review/[0.12] text-status-review",
  good: "border-status-published/45 bg-status-published/[0.12] text-status-published",
  warn: "border-status-attention/45 bg-status-attention/[0.12] text-status-attention",
  bad: "border-status-rejected/45 bg-status-rejected/[0.12] text-status-rejected",
  quiet: "border-pro-border bg-pro-elevated text-pro-dim",
} as const;

export type Tone = keyof typeof TONES;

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

/** Report status → tone. Kept in one place so the queue and the detail agree. */
export function statusTone(status: string): Tone {
  if (status === "dry_run" || status === "running") return "waiting";
  if (status === "approved" || status === "done") return "good";
  if (status === "failed") return "bad";
  return "quiet";
}

/** A moment as the admin screens print it, on the reader's clock: "Sun 15 Nov, 21:00". */
export function adminWhen(iso: string | null | undefined, weekday = true): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    weekday: weekday ? "short" : undefined,
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function Panel({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "rounded-[20px] border border-pro-border bg-pro-card",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function AdminButton({
  children,
  variant = "quiet",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" | "danger" }) {
  const styles = {
    primary: "bg-pro-accent text-pro-bg hover:opacity-90 disabled:opacity-40",
    quiet: "border border-pro-border text-pro-fg hover:bg-pro-elevated disabled:opacity-40",
    danger: "border border-status-rejected/50 text-status-rejected hover:bg-status-rejected/10 disabled:opacity-40",
  }[variant];
  return (
    <button
      {...props}
      className={cn(
        "rounded-full px-4 py-2 text-md font-medium transition-colors",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent",
        "disabled:cursor-not-allowed",
        styles,
        props.className,
      )}
    >
      {children}
    </button>
  );
}

/** The top of a screen inside the admin shell: what it is, its controls on the right. */
export function PageHead({ title, children }: { title: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="flex min-w-0 items-center gap-2 text-xl font-semibold text-pro-fg">{title}</h2>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

/** Says what is absent and why, never just "no data". */
export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="px-6 py-14 text-center text-md leading-[1.5] text-pro-muted">
      {children}
    </div>
  );
}

export function Tile({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "attention";
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-[14px] border border-pro-border bg-pro-card px-4 py-3">
      <Label>{label}</Label>
      <span
        className={cn(
          "truncate font-bebas text-3xl leading-none tracking-[0.02em]",
          tone === "attention" ? "text-status-attention" : "text-pro-fg",
        )}
      >
        {value}
      </span>
      {hint && <span className="font-mono text-2xs text-pro-dim">{hint}</span>}
    </div>
  );
}

/** Small columns, one hue, values on hover — a shape, not a table. */
export function Columns({
  items,
  ariaLabel,
}: {
  items: { key: string; label?: string; value: number; title: string }[];
  ariaLabel: string;
}) {
  const max = Math.max(...items.map((item) => item.value), 1);
  return (
    <div className="flex items-end gap-1.5" role="img" aria-label={ariaLabel}>
      {items.map((item) => (
        <div
          key={item.key}
          className="flex min-w-0 flex-1 flex-col items-center gap-1"
          title={item.title}
        >
          <div
            className="w-full rounded-t-[4px] bg-pro-accent"
            style={{ height: `${Math.max((item.value / max) * 56, 2)}px` }}
          />
          {item.label !== undefined && (
            <span className="font-mono text-2xs leading-none text-pro-dim">
              {item.label}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

/** Horizontal bars: identity in text ink, magnitude in the data hue. */
export function Rows({
  items,
}: {
  items: { key: string; label: React.ReactNode; value: number; hint?: string }[];
}) {
  const max = Math.max(...items.map((item) => item.value), 1);
  return (
    <div className="flex flex-col gap-2">
      {items.map((item) => (
        <div
          key={item.key}
          className="grid grid-cols-[minmax(0,1.3fr)_1.5fr_auto] items-center gap-3"
        >
          <span className="min-w-0 truncate text-sm text-pro-fg">{item.label}</span>
          <div className="h-2 overflow-hidden rounded-full bg-pro-elevated">
            <div
              className="h-full rounded-full bg-pro-accent"
              style={{ width: `${(item.value / max) * 100}%` }}
            />
          </div>
          <span className="font-mono text-xs tabular-nums text-pro-muted">
            {item.hint ?? item.value}
          </span>
        </div>
      ))}
    </div>
  );
}

/**
 * A console section: closed, it still shows its headline in `hint`; open, the
 * detail. Native <details>, so it opens with no script and the phone's own
 * tap target.
 */
export function Section({
  title,
  hint,
  open,
  tone,
  children,
}: {
  title: string;
  hint?: React.ReactNode;
  open?: boolean;
  tone?: Tone;
  children: React.ReactNode;
}) {
  return (
    <details open={open} className="group rounded-[20px] border border-pro-border bg-pro-card">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent [&::-webkit-details-marker]:hidden">
        <span className="flex min-w-0 flex-col gap-1">
          <span className="flex items-center gap-2">
            <Label>{title}</Label>
            {tone && tone !== "quiet" && <Badge tone={tone}>{tone === "bad" ? "urgent" : "check"}</Badge>}
          </span>
          {hint !== undefined && <span className="text-sm text-pro-muted">{hint}</span>}
        </span>
        <Icon
          name="plus"
          className="h-4 w-4 flex-none text-pro-dim transition-transform group-open:rotate-45"
        />
      </summary>
      <div className="flex flex-col gap-4 border-t border-pro-border px-5 py-4">{children}</div>
    </details>
  );
}

/** One line of a list: what on the left, a quiet fact on the right. */
export function Line({
  children,
  aside,
}: {
  children: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-pro-border pb-2 last:border-b-0 last:pb-0">
      <div className="min-w-0 flex-1 text-sm leading-[1.45] text-pro-fg [overflow-wrap:anywhere]">
        {children}
      </div>
      {aside !== undefined && (
        <div className="flex-none text-right font-mono text-2xs tabular-nums text-pro-dim">
          {aside}
        </div>
      )}
    </div>
  );
}

/**
 * This window against the one before it: per row, a full bar for now and a
 * thin muted one for before, on one scale, the value on the right.
 */
export function Pairs({
  items,
}: {
  items: { key: string; label: React.ReactNode; now: number; prev: number; hint?: string }[];
}) {
  const max = Math.max(...items.flatMap((item) => [item.now, item.prev]), 1);
  return (
    <div className="flex flex-col gap-2.5">
      {items.map((item) => (
        <div
          key={item.key}
          className="grid grid-cols-[minmax(0,1.3fr)_1.5fr_auto] items-center gap-3"
        >
          <span className="min-w-0 truncate text-sm text-pro-fg">{item.label}</span>
          <div className="flex flex-col gap-1">
            <div className="h-2 overflow-hidden rounded-full bg-pro-elevated">
              <div
                className="h-full rounded-full bg-pro-accent"
                style={{ width: `${(item.now / max) * 100}%` }}
              />
            </div>
            <div className="h-1 overflow-hidden rounded-full bg-pro-elevated">
              <div
                className="h-full rounded-full bg-pro-dim"
                style={{ width: `${(item.prev / max) * 100}%` }}
              />
            </div>
          </div>
          <span className="font-mono text-xs tabular-nums text-pro-muted">
            {item.hint ?? `${item.now} / ${item.prev}`}
          </span>
        </div>
      ))}
      <span className="font-mono text-2xs text-pro-dim">thick: this window · thin: the one before</span>
    </div>
  );
}

/**
 * Metrics the console cannot compute yet, each with why and what unlocks it.
 * A missing number is said, never filled in.
 */
export function Unavailable({
  items,
}: {
  items: readonly { metric: string; why: string; unlock: string }[];
}) {
  return (
    <>
      {items.map((item) => (
        <Stacked key={item.metric} under={item.unlock}>
          <span className="font-medium">{item.metric}</span>
          <span className="text-pro-muted"> · {item.why}</span>
        </Stacked>
      ))}
    </>
  );
}

/** A list row whose quiet fact goes underneath, for facts too long to sit beside it on a phone. */
function Stacked({ children, under }: { children: React.ReactNode; under: string }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-pro-border pb-2 last:border-b-0 last:pb-0">
      <p className="text-sm leading-[1.45] text-pro-fg [overflow-wrap:anywhere]">{children}</p>
      <p className="font-mono text-2xs text-pro-dim [overflow-wrap:anywhere]">→ {under}</p>
    </div>
  );
}

/**
 * The AI and Product tabs' "what to improve": each finding with where it
 * belongs (admin/metrics.ts writes them), or a plain all-clear.
 */
export function Findings({
  title,
  none,
  note,
  items,
}: {
  title: string;
  none: string;
  note?: string;
  items: { text: string; where: string }[];
}) {
  return (
    <Panel className="flex flex-col gap-3 p-5">
      <span>
        <Badge tone={items.length ? "warn" : "good"}>{title}</Badge>
      </span>
      {items.length === 0 ? (
        <p className="text-md text-status-published">{none}</p>
      ) : (
        items.map((item) => (
          <Stacked key={item.text} under={item.where}>
            {item.text}
          </Stacked>
        ))
      )}
      {note && <p className="font-mono text-2xs text-pro-dim">{note}</p>}
    </Panel>
  );
}

const WINDOWS = [7, 30, 90] as const;

/** The console's time window, kept in the URL so a reload keeps it. */
export function useDays(): [number, (days: number) => void] {
  const [params, setParams] = useSearchParams();
  const asked = Number(params.get("days"));
  const days = (WINDOWS as readonly number[]).includes(asked) ? asked : 30;
  return [days, (next) => setParams({ days: String(next) }, { replace: true })];
}

export function WindowSwitch({ days, onChange }: { days: number; onChange: (days: number) => void }) {
  return (
    <div className="flex gap-2" role="group" aria-label="Time window">
      {WINDOWS.map((option) => (
        <AdminButton
          key={option}
          variant={days === option ? "primary" : "quiet"}
          aria-pressed={days === option}
          onClick={() => onChange(option)}
        >
          {option} days
        </AdminButton>
      ))}
    </div>
  );
}
