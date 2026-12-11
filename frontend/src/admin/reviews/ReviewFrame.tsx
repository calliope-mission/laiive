import { useEffect, useRef } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { Service } from "@/admin/reviews/reviews";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Empty } from "@/admin/ui";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { Icon } from "@/components/Icon";
import { cn } from "@/lib/cn";

/**
 * Which item of a set is on screen: `?i=` in the URL, counted from 1, so a
 * reload keeps the place. Clamped, so when a decided item leaves the set the
 * same number shows the next one.
 */
export function usePosition(total: number): [number, (index: number) => void] {
  const [params, setParams] = useSearchParams();
  const asked = Math.floor(Number(params.get("i") ?? "1")) || 1;
  const index = total === 0 ? 0 : Math.min(Math.max(asked, 1), total) - 1;
  const go = (next: number) => {
    const copy = new URLSearchParams(params);
    copy.set("i", String(next + 1));
    setParams(copy, { replace: true });
  };
  return [index, go];
}

/** A column's scrolling content. */
export function ColumnBody({ children }: { children: React.ReactNode }) {
  return <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-5">{children}</div>;
}

/** A column's foot, pinned under its content: where the decision is taken. */
export function ColumnFoot({ children }: { children: React.ReactNode }) {
  return <div className="flex flex-wrap items-center gap-2 border-t border-pro-border px-5 py-3">{children}</div>;
}

/** One line of the set's list. */
export interface RailEntry {
  key: string;
  title: string;
  meta?: string;
  badge?: { label: string; tone: Tone };
}

/**
 * Every entry of the set in the chosen category, down the left (owner,
 * 2026-11-13): the one on screen marked and kept in view, a click opens one.
 */
function Rail({
  filter,
  entries,
  index,
  onMove,
}: {
  filter?: React.ReactNode;
  entries: RailEntry[];
  index: number;
  onMove: (index: number) => void;
}) {
  const current = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    current.current?.scrollIntoView?.({ block: "nearest" });
  }, [index]);
  return (
    <Panel className="flex max-h-72 min-h-0 flex-col lg:max-h-none">
      {filter && <div className="flex flex-col gap-2 border-b border-pro-border p-3">{filter}</div>}
      <div className="min-h-0 flex-1 overflow-y-auto">
        {entries.map((entry, i) => (
          <button
            key={entry.key}
            ref={i === index ? current : undefined}
            type="button"
            aria-current={i === index}
            onClick={() => onMove(i)}
            className={cn(
              "flex w-full flex-col gap-0.5 border-b border-pro-border px-3 py-2 text-left last:border-b-0",
              "hover:bg-pro-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-pro-accent",
              i === index && "bg-pro-elevated shadow-[inset_3px_0_0_hsl(var(--pro-accent))]",
            )}
          >
            <span className="flex items-center justify-between gap-2">
              <span className="truncate text-sm text-pro-fg">{entry.title}</span>
              {entry.badge && <Badge tone={entry.badge.tone}>{entry.badge.label}</Badge>}
            </span>
            {entry.meta && <span className="truncate text-xs text-pro-dim">{entry.meta}</span>}
          </button>
        ))}
      </div>
    </Panel>
  );
}

/**
 * One review item on one laptop screen (owner, 2026-11-13): the tags and the
 * position on top; then the set's list with its category (`filter`) when it
 * has `entries`, and two columns that each scroll on their own, left what is
 * reviewed, right the decision. Each column is a `ColumnBody`, with a
 * `ColumnFoot` where it has one.
 */
export function ReviewFrame({
  service,
  name,
  when,
  index,
  total,
  onMove,
  controls,
  filter,
  entries,
  left,
  right,
}: {
  service: Service;
  name: string;
  when?: string | null;
  index: number;
  total: number;
  onMove: (index: number) => void;
  controls?: React.ReactNode;
  filter?: React.ReactNode;
  entries?: RailEntry[];
  left: React.ReactNode;
  right: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Link
          to="/admin/reviews"
          className="flex items-center gap-1 text-sm text-pro-muted hover:text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
        >
          <Icon name="back" className="h-4 w-4" />
          {A.reviews.back}
        </Link>
        <Badge>{A.reviews.services[service]}</Badge>
        <h2 className="text-md font-semibold text-pro-fg">{name}</h2>
        {when && <span className="font-mono text-2xs text-pro-dim">{adminWhen(when)}</span>}
        <span className="ml-auto flex flex-wrap items-center gap-2">
          {controls}
          {total > 0 && (
            <span className="font-mono text-2xs tabular-nums text-pro-dim">{A.reviews.position(index + 1, total)}</span>
          )}
          <AdminButton className="!px-3 !py-1" disabled={index <= 0} onClick={() => onMove(index - 1)}>
            {A.reviews.previous}
          </AdminButton>
          <AdminButton className="!px-3 !py-1" disabled={index >= total - 1} onClick={() => onMove(index + 1)}>
            {A.reviews.next}
          </AdminButton>
        </span>
      </div>
      <div
        className={cn(
          "grid gap-4 lg:h-[calc(100dvh-6rem)]",
          entries ? "lg:grid-cols-[15rem_minmax(0,1fr)_minmax(0,1fr)]" : "lg:grid-cols-2",
        )}
      >
        {entries && <Rail filter={filter} entries={entries} index={index} onMove={onMove} />}
        {total === 0 ? (
          <Panel className="lg:col-span-2">
            <Empty>{A.reviews.allDone}</Empty>
          </Panel>
        ) : (
          <>
            <Panel className="flex min-h-0 flex-col">{left}</Panel>
            <Panel className="flex min-h-0 flex-col">{right}</Panel>
          </>
        )}
      </div>
    </div>
  );
}
