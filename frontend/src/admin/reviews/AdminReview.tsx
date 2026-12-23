import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import type {
  DiscoveryRun,
  DiscoverySource,
  FieldDecision,
  FieldRead,
  ProviderMonth,
  ReviewItem,
  SourceChannel,
} from "@shared/protocol";
import {
  useAddMissed,
  useCities,
  useDecide,
  useReasons,
  useReviewItems,
  useRuns,
  useSources,
  useUpdateSource,
  type SourceEdit,
} from "@/admin/api/review";
import { ReviewBox } from "@/admin/reviews/ReviewBox";
import { unreviewed } from "@/admin/reviews/reviews";
import { ColumnBody, ColumnFoot, ReviewFrame, usePosition, type RailEntry } from "@/admin/reviews/ReviewFrame";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Empty, PageHead } from "@/admin/ui";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { Icon } from "@/components/Icon";
import { Label } from "@/components/ui/Label";

/**
 * The discovery pipeline's review (docs/plans/city-discovery-pipeline.md), in
 * the Reviews tab's shape (docs/plans/admin-reviews.md): the events and the
 * sources one at a time, the runs and the month's budget on a page of their own.
 */
const R = A.review;

/** The fields a reviewer decides on, in the order they read best. */
const FIELDS = [
  "name",
  "artists",
  "start_at",
  "start_at_claim",
  "venue",
  "stage",
  "address",
  "city",
  "price_min",
  "price_max",
  "price_currency",
  "genre",
  "description",
  "ticket_url",
] as const;

// Shown even when the post gave none (owner, 2026-11-13), so a missing one is
// seen and can be typed in with "change".
const ALWAYS = new Set<string>(["description", "price_min", "ticket_url"]);

// "" is every status (owner, 2026-11-13: "all, waiting, approved...").
const STATUSES = ["", "pending", "duplicate", "approved", "rejected", "missed"] as const;
const REGISTRY = ["active", "candidate", "silent", "dropped"] as const;
const DEDUP_TONE: Record<string, Tone> = { new: "waiting", exists: "quiet", similar: "warn" };
const STATUS_TONE: Record<string, Tone> = {
  pending: "waiting",
  duplicate: "quiet",
  approved: "good",
  rejected: "bad",
  missed: "warn",
  done: "good",
  running: "waiting",
  failed: "bad",
  budget_stop: "warn",
  active: "good",
  candidate: "waiting",
  silent: "quiet",
  dropped: "bad",
};

function text(value: unknown): string {
  if (value === null || value === undefined || value === "") return "";
  if (Array.isArray(value)) return value.map(String).join(", ");
  return String(value);
}

function readOf(item: ReviewItem, field: string): FieldRead | null {
  const read = item.extraction[field];
  return read && typeof read === "object" && "confidence" in read ? (read as FieldRead) : null;
}

const inputClass =
  "w-full rounded-[10px] border border-pro-border bg-pro-bg px-2 py-1 text-sm text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent";
const small = "!px-2 !py-0.5 !text-xs";

/** The city in `?city=`, else the first the search service knows. */
function useCity(): [string, string[], (city: string) => void] {
  const { data: cities = [] } = useCities();
  const [params, setParams] = useSearchParams();
  const city = params.get("city") ?? cities[0] ?? "";
  const pick = (next: string) => setParams({ city: next }, { replace: true });
  return [city, cities, pick];
}

/** A filter of the set: changing it starts again at the first item. */
function useFilter(name: string, fallback: string): [string, (value: string) => void] {
  const [params, setParams] = useSearchParams();
  const set = (value: string) => {
    const copy = new URLSearchParams(params);
    copy.set(name, value);
    copy.delete("i");
    setParams(copy, { replace: true });
  };
  return [params.get(name) ?? fallback, set];
}

function CityPick({ city, cities, onPick }: { city: string; cities: string[]; onPick: (city: string) => void }) {
  if (cities.length < 2) return null;
  return (
    <select aria-label={R.city} className={`${inputClass} !w-auto`} value={city} onChange={(event) => onPick(event.target.value)}>
      {cities.map((option) => <option key={option} value={option}>{option}</option>)}
    </select>
  );
}

// ── events ─────────────────────────────────────────────────────────────────

function Post({ item }: { item: ReviewItem }) {
  const dedup = item.dedup?.status ?? "new";
  return (
    <ColumnBody>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={STATUS_TONE[item.status] ?? "quiet"}>{R.statuses[item.status] ?? item.status}</Badge>
        <Badge tone={DEDUP_TONE[dedup] ?? "quiet"}>{R.verdict[dedup] ?? dedup}</Badge>
        {item.dedup?.matched_name && <span className="text-sm text-pro-muted">{R.matched(item.dedup.matched_name)}</span>}
        {item.confidence !== null && <span className="font-mono text-2xs text-pro-dim">{R.confidence(item.confidence)}</span>}
        {item.source_url && (
          <a
            href={item.source_url}
            target="_blank"
            rel="noreferrer noopener"
            className="ml-auto text-sm text-pro-accent underline underline-offset-2 hover:opacity-80"
          >
            {R.post}
          </a>
        )}
      </div>
      {item.image_url ? (
        <img
          src={item.image_url}
          alt={R.image}
          className="max-h-[55vh] w-full rounded-[12px] border border-pro-border object-contain"
        />
      ) : (
        <Empty>{R.noImage}</Empty>
      )}
      {item.raw_text && (
        <div>
          <Label>{R.caption}</Label>
          <p className="mt-1 whitespace-pre-wrap text-sm leading-[1.5] text-pro-muted [overflow-wrap:anywhere]">
            {item.raw_text}
          </p>
        </div>
      )}
    </ColumnBody>
  );
}

/** Each field a full-width block: its name and buttons, the value, where it came from. */
function Fields({ item }: { item: ReviewItem }) {
  const decide = useDecide();
  const { data: reasons = [] } = useReasons();
  const [decisions, setDecisions] = useState<Record<string, FieldDecision>>({});
  const [reason, setReason] = useState("");
  const open = item.status === "pending" || item.status === "duplicate";
  const doubts = (item.extraction.doubts as string[] | undefined) ?? [];

  const set = (field: string, decision: FieldDecision) =>
    setDecisions((previous) => ({ ...previous, [field]: decision }));

  // A decided item leaves the list, so the same position shows the next one.
  const submit = async (status: "approved" | "rejected") => {
    try {
      const outcome = await decide.mutateAsync({
        id: item.id,
        status,
        decisions,
        ...(status === "rejected" ? { reject_reason: reason } : {}),
      });
      toast.success(
        outcome.status === "approved" ? R.written(outcome.name ?? item.draft.name ?? "") : R.decided(outcome.status),
      );
    } catch (error) {
      toast.error(error instanceof Error ? error.message : R.actionFailed);
    }
  };

  return (
    <>
      <ColumnBody>
        <Label>{R.fields}</Label>
        <div className="flex flex-col gap-3">
          {FIELDS.map((field) => {
            const value = text(item.draft[field]);
            const read = readOf(item, field);
            const decision = decisions[field];
            if (!value && !read && !decision && !ALWAYS.has(field)) return null;
            return (
              <div key={field} className="flex flex-col gap-1 border-b border-pro-border pb-3 last:border-b-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-2xs uppercase tracking-[0.08em] text-pro-dim">{field}</span>
                  {open && (
                    <span className="flex gap-1">
                      <AdminButton
                        variant={decision?.verdict === "changed" ? "quiet" : "primary"}
                        className={small}
                        aria-label={`${field} ${R.ok}`}
                        onClick={() => set(field, { ...(decision ?? {}), verdict: "ok" })}
                      >
                        {R.ok}
                      </AdminButton>
                      <AdminButton
                        className={small}
                        aria-label={`${field} ${R.change}`}
                        onClick={() => set(field, { ...(decision ?? {}), verdict: "changed", value })}
                      >
                        {R.change}
                      </AdminButton>
                      <AdminButton
                        className={small}
                        aria-label={`${field} ${R.comment}`}
                        onClick={() => set(field, { ...(decision ?? { verdict: "ok" }), comment: decision?.comment ?? "" })}
                      >
                        {R.comment}
                      </AdminButton>
                    </span>
                  )}
                </div>
                {decision?.verdict === "changed" ? (
                  <input
                    aria-label={`${field} value`}
                    className={inputClass}
                    value={text(decision.value)}
                    onChange={(event) => set(field, { ...decision, value: event.target.value })}
                  />
                ) : (
                  <p className="text-md leading-[1.45] text-pro-fg [overflow-wrap:anywhere]">
                    {!value ? (
                      <span className="text-pro-dim">{R.notInPost}</span>
                    ) : field === "ticket_url" ? (
                      <a href={value} target="_blank" rel="noreferrer noopener" className="text-pro-accent underline underline-offset-2">
                        {value}
                      </a>
                    ) : (
                      value
                    )}
                  </p>
                )}
                {read && (
                  <span className="font-mono text-2xs text-pro-dim">
                    {read.origin} · {Math.round(read.confidence * 100)}%
                  </span>
                )}
                {decision?.comment !== undefined && (
                  <ReviewBox
                    aria-label={`${field} ${R.comment}`}
                    placeholder={R.commentPrompt}
                    className={inputClass}
                    value={decision.comment}
                    onChange={(comment) => set(field, { ...decision, comment })}
                    to="en"
                  />
                )}
              </div>
            );
          })}
        </div>
        {doubts.length > 0 && (
          <div>
            <Label>{R.doubts}</Label>
            <ul className="mt-1 list-disc pl-5 text-sm text-status-attention">
              {doubts.map((doubt) => <li key={doubt}>{doubt}</li>)}
            </ul>
          </div>
        )}
      </ColumnBody>
      <ColumnFoot>
        {open ? (
          <>
            <select
              aria-label={R.reason}
              className={`${inputClass} !w-auto`}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            >
              <option value="">{R.pickReason}</option>
              {reasons.map((code) => (
                <option key={code} value={code}>
                  {R.reasons[code] ?? code}
                </option>
              ))}
            </select>
            <AdminButton variant="danger" disabled={!reason || decide.isPending} onClick={() => submit("rejected")}>
              {decide.isPending ? R.rejecting : R.reject}
            </AdminButton>
            <span className="ml-auto">
              <AdminButton variant="primary" disabled={decide.isPending} onClick={() => submit("approved")}>
                {decide.isPending ? R.approving : R.approve}
              </AdminButton>
            </span>
          </>
        ) : (
          <p className="text-sm text-pro-dim">
            {R.settled(R.statuses[item.status] ?? item.status, adminWhen(item.reviewed_at ?? item.created_at))}
            {item.reject_reason ? ` · ${R.reasons[item.reject_reason] ?? item.reject_reason}` : ""}
          </p>
        )}
      </ColumnFoot>
    </>
  );
}

function MissedForm({ city }: { city: string }) {
  const add = useAddMissed();
  const [form, setForm] = useState({ name: "", date: "", venue: "", town: "", url: "", note: "" });
  const field = (key: keyof typeof form, label: string) => (
    <label className="flex flex-col gap-1 text-sm text-pro-muted">
      {label}
      {key === "note" ? (
        <ReviewBox className={inputClass} value={form.note} onChange={(note) => setForm({ ...form, note })} to="en" />
      ) : (
        <input
          className={inputClass}
          value={form[key]}
          onChange={(event) => setForm({ ...form, [key]: event.target.value })}
        />
      )}
    </label>
  );
  const submit = async () => {
    try {
      await add.mutateAsync({ city, ...form });
      toast.success(R.missed.added);
      setForm({ name: "", date: "", venue: "", town: "", url: "", note: "" });
    } catch (error) {
      toast.error(error instanceof Error ? error.message : R.actionFailed);
    }
  };
  return (
    <Panel className="flex flex-col gap-3 p-5">
      <p className="text-sm text-pro-muted">{R.missed.hint}</p>
      <div className="grid gap-2 sm:grid-cols-3">
        {field("name", R.missed.name)}
        {field("date", R.missed.date)}
        {field("venue", R.missed.venue)}
        {field("town", R.missed.town)}
        {field("url", R.missed.url)}
        {field("note", R.missed.note)}
      </div>
      <span>
        <AdminButton variant="primary" disabled={!form.name || form.date.length < 4 || add.isPending} onClick={submit}>
          {R.missed.add}
        </AdminButton>
      </span>
    </Panel>
  );
}

export function EventsReview() {
  const [city, cities, pickCity] = useCity();
  const [status, setStatus] = useFilter("status", "pending");
  const [missing, setMissing] = useState(false);
  const { data, isLoading, isError } = useReviewItems(city, status);
  const items = data ?? [];
  const [index, go] = usePosition(items.length);
  const item = items[index];

  if (isLoading) return <Empty>{R.loading}</Empty>;
  if (isError) return <Panel><Empty>{R.failed}</Empty></Panel>;
  return (
    <div className="flex flex-col gap-3">
      <ReviewFrame
        service="search"
        name={A.reviews.sets.events(city)}
        when={item?.draft.start_at}
        index={index}
        total={items.length}
        onMove={go}
        controls={
          <>
            <CityPick city={city} cities={cities} onPick={pickCity} />
            <AdminButton className="!px-3 !py-1" aria-pressed={missing} onClick={() => setMissing(!missing)}>
              {R.missed.heading}
            </AdminButton>
            <Link to={`/admin/reviews/runs?city=${encodeURIComponent(city)}`} className="text-sm text-pro-accent underline-offset-2 hover:underline">
              {A.reviews.runs}
            </Link>
          </>
        }
        filter={
          <select aria-label={R.status} className={inputClass} value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUSES.map((option) => <option key={option} value={option}>{option ? R.statuses[option] : R.all}</option>)}
          </select>
        }
        entries={items.map((entry): RailEntry => {
          const dedup = entry.dedup?.status ?? "new";
          return {
            key: entry.id,
            title: entry.draft.name || entry.draft.artists?.join(", ") || "—",
            meta: `${adminWhen(entry.draft.start_at, false)} · ${entry.draft.venue || "—"}`,
            badge: status
              ? { label: R.verdict[dedup] ?? dedup, tone: DEDUP_TONE[dedup] ?? "quiet" }
              : { label: R.statuses[entry.status] ?? entry.status, tone: STATUS_TONE[entry.status] ?? "quiet" },
          };
        })}
        left={item && <Post item={item} />}
        right={item && <Fields key={item.id} item={item} />}
      />
      {missing && <MissedForm city={city} />}
    </div>
  );
}

// ── sources ────────────────────────────────────────────────────────────────

const SOURCE_FILTERS = ["unreviewed", ...REGISTRY, "all"] as const;

function channelLink(channel: SourceChannel): string | null {
  if (channel.type === "instagram" && channel.handle) return `https://www.instagram.com/${channel.handle}/`;
  return channel.url || null;
}

function SourceFacts({ source }: { source: DiscoverySource }) {
  return (
    <ColumnBody>
      <div className="flex flex-col gap-1">
        <h3 className="text-lg font-semibold text-pro-fg">{source.name ?? source.domain}</h3>
        <span className="text-sm text-pro-muted">
          {[source.town, source.kind, source.added_by && R.sources.addedBy(source.added_by)].filter(Boolean).join(" · ")}
        </span>
        <span className="font-mono text-2xs text-pro-dim [overflow-wrap:anywhere]">{source.domain}</span>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={STATUS_TONE[source.registry_status ?? "candidate"] ?? "quiet"}>{source.registry_status ?? "candidate"}</Badge>
        {source.trusted && <Badge tone="good">{R.sources.colTrusted}</Badge>}
        <span className="text-sm text-pro-dim">
          {source.last_reviewed_at ? R.sources.reviewedOn(adminWhen(source.last_reviewed_at, false)) : R.sources.neverReviewed}
        </span>
      </div>
      <div>
        <Label>{R.sources.colNotes}</Label>
        <p className="mt-1 whitespace-pre-wrap text-sm leading-[1.5] text-pro-muted [overflow-wrap:anywhere]">
          {source.notes || "—"}
        </p>
      </div>
    </ColumnBody>
  );
}

function SourceDecision({ source, city }: { source: DiscoverySource; city: string }) {
  const update = useUpdateSource(city);
  // Every save here is a review: the row is stamped, and leaves "not reviewed".
  const save = async (edit: Omit<SourceEdit, "domain" | "reviewed">) => {
    try {
      await update.mutateAsync({ domain: source.domain, ...edit, reviewed: true });
      toast.success(R.sources.saved);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : R.actionFailed);
    }
  };
  const status = source.registry_status ?? "candidate";
  return (
    <>
      <ColumnBody>
        <Label>{R.sources.colChannels}</Label>
        {source.channels.length === 0 && <p className="text-sm text-pro-dim">{R.sources.noChannel}</p>}
        <div className="flex flex-col gap-3">
          {source.channels.map((channel, index) => {
            const href = channelLink(channel);
            return (
              <div key={index} className="flex flex-col gap-1 border-b border-pro-border pb-3 last:border-b-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-2xs uppercase tracking-[0.08em] text-pro-dim">{channel.type}</span>
                  {channel.chosen && <Badge tone="good">{R.sources.chosen}</Badge>}
                </div>
                {href ? (
                  <a href={href} target="_blank" rel="noreferrer noopener" className="text-md text-pro-accent underline-offset-2 hover:underline [overflow-wrap:anywhere]">
                    {channel.handle ? `@${channel.handle}` : channel.url}
                  </a>
                ) : (
                  <span className="text-md text-pro-fg">{channel.handle ?? "—"}</span>
                )}
                <span className="font-mono text-2xs text-pro-dim">
                  {[
                    channel.posts_per_month != null && R.sources.perMonth(channel.posts_per_month),
                    channel.last_post_at && R.sources.lastPost(adminWhen(channel.last_post_at, false)),
                    channel.info,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </div>
            );
          })}
        </div>
        <div className="flex flex-col gap-2 border-t border-pro-border pt-4">
          <Label>{R.sources.colStatus}</Label>
          <div className="flex flex-wrap gap-2">
            {REGISTRY.map((option) => (
              <AdminButton
                key={option}
                variant={status === option ? "primary" : "quiet"}
                aria-pressed={status === option}
                disabled={update.isPending}
                onClick={() => save({ registry_status: option })}
              >
                {option}
              </AdminButton>
            ))}
          </div>
          <label className="flex items-center gap-2 text-sm text-pro-fg">
            <input
              type="checkbox"
              checked={source.trusted}
              disabled={update.isPending}
              onChange={(event) => save({ trusted: event.target.checked })}
              className="h-4 w-4 accent-[hsl(var(--pro-accent))]"
            />
            {R.sources.colTrusted}
          </label>
          <span className="text-sm text-pro-dim">{R.sources.trustedHint}</span>
        </div>
      </ColumnBody>
      <ColumnFoot>
        <AdminButton variant="primary" disabled={update.isPending} onClick={() => save({})}>
          {R.sources.keep}
        </AdminButton>
      </ColumnFoot>
    </>
  );
}

export function SourcesReview() {
  const [city, cities, pickCity] = useCity();
  const [filter, setFilter] = useFilter("status", "unreviewed");
  const { data, isLoading, isError } = useSources(city);
  const sources = (data ?? []).filter((source) =>
    filter === "unreviewed" ? unreviewed(source) : filter === "all" || (source.registry_status ?? "candidate") === filter,
  );
  const [index, go] = usePosition(sources.length);
  const source = sources[index];

  if (isLoading) return <Empty>{R.loading}</Empty>;
  if (isError) return <Panel><Empty>{R.failed}</Empty></Panel>;
  return (
    <ReviewFrame
      service="search"
      name={A.reviews.sets.sources(city)}
      when={source?.updated_at}
      index={index}
      total={sources.length}
      onMove={go}
      controls={
        <>
          <CityPick city={city} cities={cities} onPick={pickCity} />
        </>
      }
      filter={
        <select aria-label={R.status} className={inputClass} value={filter} onChange={(event) => setFilter(event.target.value)}>
          {SOURCE_FILTERS.map((option) => <option key={option} value={option}>{R.sources.filters[option]}</option>)}
        </select>
      }
      entries={sources.map((entry): RailEntry => ({
        key: entry.domain,
        title: entry.name ?? entry.domain,
        meta: [entry.town, entry.registry_status ?? "candidate"].filter(Boolean).join(" · "),
      }))}
      left={source && <SourceFacts source={source} />}
      right={source && <SourceDecision key={source.domain} source={source} city={city} />}
    />
  );
}

// ── runs and the month ─────────────────────────────────────────────────────

function MonthTile({ month }: { month: ProviderMonth }) {
  const over = month.month_left !== null && month.month_left <= 0;
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-[14px] border border-pro-border bg-pro-card px-4 py-3">
      <Label>{month.provider}</Label>
      <span className={`truncate text-xl font-semibold leading-none ${over ? "text-status-attention" : "text-pro-fg"}`}>
        {R.runs.used(Math.round(month.month_used * 100) / 100, month.month_cap, month.unit)}
      </span>
      <span className="font-mono text-2xs text-pro-dim">
        {R.runs.left(month.month_left === null ? null : Math.round(month.month_left * 100) / 100)} · ${month.usd.toFixed(2)}
      </span>
    </div>
  );
}

export function RunsPage() {
  const [city, cities, pickCity] = useCity();
  const { data, isLoading, isError } = useRuns(city);
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-4">
      <PageHead title={`${A.reviews.runs}, ${city}`}>
        <CityPick city={city} cities={cities} onPick={pickCity} />
        <Link
          to={`/admin/reviews/events?city=${encodeURIComponent(city)}`}
          className="flex items-center gap-1 text-sm text-pro-muted hover:text-pro-fg"
        >
          <Icon name="back" className="h-4 w-4" />
          {A.reviews.sets.events(city)}
        </Link>
      </PageHead>
      <Label>{R.runs.month}</Label>
      <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {(data?.month ?? []).map((month) => <MonthTile key={month.provider} month={month} />)}
      </div>
      <Panel className="overflow-hidden">
        {isLoading && <Empty>{R.loading}</Empty>}
        {isError && <Empty>{R.failed}</Empty>}
        {data && data.runs.length === 0 && <Empty>{R.runs.empty}</Empty>}
        {data && data.runs.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <thead>
                <tr className="border-b border-pro-border text-left">
                  {[R.runs.colWhen, R.runs.colStage, R.runs.colKind, R.runs.colProvider, R.runs.colStatus, R.runs.colUnits, R.runs.colUsd, R.runs.colFound].map((heading) => (
                    <th key={heading} className="px-3 py-2"><Label>{heading}</Label></th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.runs.map((run: DiscoveryRun) => (
                  <tr key={run.id} className="border-b border-pro-border last:border-b-0">
                    <td className="px-3 py-2 tabular-nums text-pro-muted">{adminWhen(run.started_at, false)}</td>
                    <td className="px-3 py-2 text-pro-fg">{run.stage}</td>
                    <td className="px-3 py-2 text-pro-muted">{run.kind}</td>
                    <td className="px-3 py-2 text-pro-muted">{run.provider}</td>
                    <td className="px-3 py-2"><Badge tone={STATUS_TONE[run.status] ?? "quiet"}>{run.status}</Badge></td>
                    <td className="px-3 py-2 tabular-nums text-pro-muted">{run.units}</td>
                    <td className="px-3 py-2 tabular-nums text-pro-muted">{run.usd.toFixed(3)}</td>
                    <td className="px-3 py-2 text-pro-muted">{R.runs.found(run)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
