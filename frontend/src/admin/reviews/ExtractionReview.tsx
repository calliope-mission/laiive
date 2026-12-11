import type { EventDraft } from "@shared/protocol";
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { ReviewBox } from "@/admin/reviews/ReviewBox";
import { ColumnBody, ColumnFoot, ReviewFrame, usePosition, type RailEntry } from "@/admin/reviews/ReviewFrame";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Empty } from "@/admin/ui";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import {
  useAddExtractionCase,
  useExtractionCases,
  useSaveExtractionLabel,
  type ExtractionCase,
  type ExtractionExpect,
} from "@/admin/api/console";
import { Label } from "@/components/ui/Label";
import { cn } from "@/lib/cn";

/**
 * The publisher's extraction set (docs/plans/admin-reviews.md, part 2, step
 * 8): left the input as the promoter gave it (a text, a flyer, a voice note,
 * a document) and as the pusher read it; right what the pusher extracted,
 * each field pinned ok or changed, which is the label the suite reads
 * (services/pusher/evals/datasets/extraction/test_cases.json).
 */
const X = A.reviews.extraction;

/** The fields a label can pin, in the order they read best. `group_name` and
 * `group_kind` read the draft's group, as the set's vocabulary does. */
export const FIELDS = [
  "name",
  "artists",
  "start_at",
  "start_at_claim",
  "venue",
  "address",
  "city",
  "price_min",
  "price_max",
  "price_currency",
  "genre",
  "description",
  "ticket_url",
  "group_name",
  "group_kind",
] as const;
export type Field = (typeof FIELDS)[number];
const NUMBERS = new Set<Field>(["price_min", "price_max"]);
const STATUSES = ["waiting", "labelled", "all"] as const;
const KIND_TONE: Record<ExtractionCase["kind"], Tone> = {
  text: "quiet",
  image: "good",
  audio: "warn",
  document: "waiting",
};

export interface Decision {
  verdict: "ok" | "changed";
  value: string;
}
/** Per event (by position), per field, what the owner decided. */
export type Decisions = Record<number, Partial<Record<Field, Decision>>>;

const inputClass =
  "w-full rounded-[10px] border border-pro-border bg-pro-bg px-2 py-1 text-sm text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent";
const small = "!px-2 !py-0.5 !text-xs";

/** A draft's field as the label reads it: the group's name and kind flattened. */
export function fieldOf(draft: Partial<EventDraft>, field: Field): unknown {
  if (field === "group_name") return draft.group?.name ?? null;
  if (field === "group_kind") return draft.group?.kind ?? null;
  return draft[field] ?? null;
}

function text(value: unknown): string {
  if (value === null || value === undefined || value === "") return "";
  return Array.isArray(value) ? value.map(String).join(", ") : String(value);
}

/** What a typed value means in the set's vocabulary: nothing is null (the
 * field must stay empty), "any" is any, a price is a number, artists a list. */
export function parse(field: Field, typed: string): unknown {
  const value = typed.trim();
  if (!value) return null;
  if (value === "any") return "any";
  if (field === "artists") {
    return value
      .split(",")
      .map((name) => name.trim())
      .filter(Boolean);
  }
  if (NUMBERS.has(field)) {
    const number = Number(value.replace(",", "."));
    return Number.isFinite(number) ? number : value;
  }
  return value;
}

/** The label from the decisions: an ok field pins what the pusher read, a
 * changed one the typed value; a field nobody decided on is not asserted. */
export function toExpect(drafts: Partial<EventDraft>[], decisions: Decisions, count: number): ExtractionExpect {
  const events = drafts.map((draft, i) => {
    const event: Record<string, unknown> = {};
    for (const [field, decision] of Object.entries(decisions[i] ?? {}) as [Field, Decision][]) {
      event[field] = decision.verdict === "ok" ? fieldOf(draft, field) : parse(field, decision.value);
    }
    return event;
  });
  // A trailing event with nothing pinned is not asserted either.
  while (events.length && Object.keys(events[events.length - 1]!).length === 0) events.pop();
  return { count, events };
}

/** A saved label read back into decisions, so the owner re-checks it as given. */
export function fromExpect(drafts: Partial<EventDraft>[], expect: ExtractionExpect | null): Decisions {
  const decisions: Decisions = {};
  (expect?.events ?? []).forEach((event, i) => {
    const draft = drafts[i] ?? {};
    const decided: Partial<Record<Field, Decision>> = {};
    for (const [field, value] of Object.entries(event) as [Field, unknown][]) {
      const same = JSON.stringify(value) === JSON.stringify(fieldOf(draft, field));
      decided[field] = same ? { verdict: "ok", value: text(value) } : { verdict: "changed", value: text(value) };
    }
    decisions[i] = decided;
  });
  return decisions;
}

function Input({ item }: { item: ExtractionCase }) {
  return (
    <ColumnBody>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={KIND_TONE[item.kind]}>{X.kinds[item.kind] ?? item.kind}</Badge>
        <Badge>{item.language}</Badge>
        <span className="font-mono text-2xs text-pro-dim">{X.today(item.today)}</span>
        {item.media_url && item.kind === "document" && (
          <a
            href={item.media_url}
            target="_blank"
            rel="noreferrer noopener"
            className="ml-auto text-sm text-pro-accent underline underline-offset-2 hover:opacity-80"
          >
            {X.open}
          </a>
        )}
      </div>
      {item.kind === "image" && item.media_url && (
        <img
          src={item.media_url}
          alt={X.kinds.image}
          className="max-h-[55vh] w-full rounded-[12px] border border-pro-border object-contain"
        />
      )}
      {item.kind === "audio" && item.media_url && <audio controls src={item.media_url} className="w-full" />}
      <div>
        <Label>{item.kind === "text" ? X.text : X.asRead}</Label>
        <p className="mt-1 whitespace-pre-wrap text-sm leading-[1.5] text-pro-fg [overflow-wrap:anywhere]">{item.text}</p>
      </div>
      <p className="text-xs text-pro-dim">{item.source}</p>
    </ColumnBody>
  );
}

function LabelForm({ item }: { item: ExtractionCase }) {
  const save = useSaveExtractionLabel();
  const [decisions, setDecisions] = useState<Decisions>(() => fromExpect(item.drafts, item.expect));
  const [count, setCount] = useState(String(item.expect?.count ?? item.drafts.length));
  const [note, setNote] = useState(item.note ?? "");

  const decide = (i: number, field: Field, decision: Decision) =>
    setDecisions((previous) => ({ ...previous, [i]: { ...(previous[i] ?? {}), [field]: decision } }));
  const submit = () =>
    save.mutate(
      { id: item.id, expect: toExpect(item.drafts, decisions, Number(count) || 0), note },
      { onSuccess: () => toast.success(X.saved), onError: (error) => toast.error(error.message) },
    );

  return (
    <>
      <ColumnBody>
        <div className="flex flex-col gap-1">
          <Label>{A.review.fields}</Label>
          <span className="text-xs text-pro-dim">{X.hint}</span>
          {item.read_with && (
            <span className="font-mono text-2xs text-pro-dim">
              {X.readWith(item.read_with.model ?? "?", item.read_with.prompt_version ?? "?")}
            </span>
          )}
        </div>
        {item.drafts.length === 0 && <Empty>{X.noDrafts}</Empty>}
        {item.drafts.map((draft, i) => (
          <div key={i} className="flex flex-col gap-3 border-t border-pro-border pt-3">
            <Label>{X.event(i + 1, item.drafts.length)}</Label>
            {FIELDS.map((field) => {
              const read = text(fieldOf(draft, field));
              const decision = decisions[i]?.[field];
              return (
                <div key={field} className="flex flex-col gap-1 border-b border-pro-border pb-2 last:border-b-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-2xs uppercase tracking-[0.08em] text-pro-dim">{field}</span>
                    <span className="flex gap-1">
                      <AdminButton
                        variant={decision?.verdict === "ok" ? "primary" : "quiet"}
                        aria-pressed={decision?.verdict === "ok"}
                        className={small}
                        aria-label={`${field} ${A.review.ok}`}
                        onClick={() => decide(i, field, { verdict: "ok", value: read })}
                      >
                        {A.review.ok}
                      </AdminButton>
                      <AdminButton
                        variant={decision?.verdict === "changed" ? "primary" : "quiet"}
                        aria-pressed={decision?.verdict === "changed"}
                        className={small}
                        aria-label={`${field} ${A.review.change}`}
                        onClick={() => decide(i, field, { verdict: "changed", value: decision?.value ?? read })}
                      >
                        {A.review.change}
                      </AdminButton>
                    </span>
                  </div>
                  {decision?.verdict === "changed" ? (
                    <>
                      <input
                        aria-label={`${field} value`}
                        className={inputClass}
                        value={decision.value}
                        onChange={(event) => decide(i, field, { verdict: "changed", value: event.target.value })}
                      />
                      <span className="font-mono text-2xs text-pro-dim">{X.was(read || X.notRead)}</span>
                    </>
                  ) : (
                    <p className={cn("text-md leading-[1.45] [overflow-wrap:anywhere]", read ? "text-pro-fg" : "text-pro-dim")}>
                      {read || X.notRead}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        ))}
        <div className="flex flex-col gap-1 border-t border-pro-border pt-3">
          <Label htmlFor="xt-count">{X.count}</Label>
          <input
            id="xt-count"
            type="number"
            min={0}
            className={`${inputClass} !w-24`}
            value={count}
            onChange={(event) => setCount(event.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="xt-note">{X.note}</Label>
          <ReviewBox id="xt-note" rows={2} className={inputClass} value={note} onChange={setNote} to="en" />
        </div>
      </ColumnBody>
      <ColumnFoot>
        <AdminButton variant="primary" disabled={save.isPending} onClick={submit}>
          {save.isPending ? X.saving : X.save}
        </AdminButton>
        {item.labeled_at && <span className="text-sm text-pro-dim">{X.labelledOn(adminWhen(item.labeled_at))}</span>}
      </ColumnFoot>
    </>
  );
}

/** Today in the browser's own calendar, as `<input type="date">` wants it. */
function localDay(): string {
  const now = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/**
 * One flyer, voice note or document into the set, from the browser (owner,
 * 2026-11-18: the laptop commands were too much for a routine). The pusher
 * reads it, keeps the file and queues the case; it shows up waiting.
 */
function AddCase() {
  const add = useAddExtractionCase();
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    // The chosen file, read from the input itself: the browser puts it in the
    // form's data by itself, a test's DOM does not.
    const file = (form.elements.namedItem("file") as HTMLInputElement | null)?.files?.[0];
    if (!file) return;
    fields.set("file", file);
    add.mutate(fields, {
      onSuccess: (added) => {
        toast.success(X.add.added(added.id, added.drafts));
        form.reset();
      },
      onError: (error) => toast.error(error.message),
    });
  };
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-pro-accent">{X.add.open}</summary>
      <form className="mt-2 flex flex-col gap-2" onSubmit={submit}>
        <Label htmlFor="xt-add-file">{X.add.file}</Label>
        <input
          id="xt-add-file"
          name="file"
          type="file"
          required
          accept="image/*,audio/*,.pdf,.docx,.txt"
          className="text-xs text-pro-fg"
        />
        <Label htmlFor="xt-add-language">{X.add.language}</Label>
        <select id="xt-add-language" name="language" defaultValue="it" className={inputClass}>
          {Object.entries(A.reviews.box.languages).map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
        <Label htmlFor="xt-add-source">{X.add.source}</Label>
        <input id="xt-add-source" name="source" required className={inputClass} placeholder={X.add.sourceHint} />
        <Label htmlFor="xt-add-today">{X.add.today}</Label>
        <input id="xt-add-today" name="today" type="date" defaultValue={localDay()} className={inputClass} />
        <AdminButton type="submit" variant="primary" disabled={add.isPending} className={small}>
          {add.isPending ? X.add.adding : X.add.submit}
        </AdminButton>
      </form>
    </details>
  );
}

export function ExtractionReview() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "waiting";
  const setStatus = (value: string) => {
    const copy = new URLSearchParams(params);
    copy.set("status", value);
    copy.delete("i");
    setParams(copy, { replace: true });
  };
  const { data, isLoading, isError } = useExtractionCases();
  const items = (data ?? []).filter((entry) =>
    status === "all" ? true : status === "waiting" ? !entry.expect : Boolean(entry.expect),
  );
  const [index, go] = usePosition(items.length);
  const item = items[index];

  if (isLoading) return <Empty>{A.console.loading}</Empty>;
  if (isError) return <Panel><Empty>{A.console.failed}</Empty></Panel>;
  return (
    <ReviewFrame
      service="publisher"
      name={A.reviews.sets.extraction}
      when={item?.created_at}
      index={index}
      total={items.length}
      onMove={go}
      filter={
        <>
          <select aria-label={X.status} className={inputClass} value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUSES.map((option) => <option key={option} value={option}>{X.statuses[option]}</option>)}
          </select>
          <AddCase />
        </>
      }
      entries={items.map((entry): RailEntry => ({
        key: entry.id,
        title: entry.id,
        meta: `${X.kinds[entry.kind] ?? entry.kind} · ${entry.language}`,
        badge: entry.expect
          ? { label: X.statuses.labelled!, tone: "good" }
          : { label: X.statuses.waiting!, tone: "waiting" },
      }))}
      left={item && <Input item={item} />}
      right={item && <LabelForm key={item.id} item={item} />}
    />
  );
}
