import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import type {
  DiscoveryRun,
  DiscoverySource,
  FieldDecision,
  FieldRead,
  ProviderMonth,
  ReviewItem,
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
} from "@/api/review";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Badge, Empty, Panel, type Tone } from "@/admin/ui";
import { Icon } from "@/components/Icon";
import { Label } from "@/components/ui/Label";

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
  "price_currency",
  "genre",
  "description",
  "ticket_url",
] as const;

const STATUSES = ["pending", "duplicate", "approved", "rejected", "missed"] as const;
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

// ── the queue ──────────────────────────────────────────────────────────────

function ItemRow({ item, selected, onPick }: { item: ReviewItem; selected: boolean; onPick: () => void }) {
  const dedup = item.dedup?.status ?? "new";
  return (
    <button
      type="button"
      onClick={onPick}
      aria-pressed={selected}
      className={`grid w-full grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 border-b border-pro-border px-4 py-3 text-left transition-colors last:border-b-0 hover:bg-pro-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent ${selected ? "bg-pro-elevated" : ""}`}
    >
      <span className="truncate text-md text-pro-fg">{item.draft.name || item.draft.artists?.join(", ") || "—"}</span>
      <Badge tone={DEDUP_TONE[dedup] ?? "quiet"}>{R.verdict[dedup] ?? dedup}</Badge>
      <span className="truncate text-sm text-pro-muted">
        {adminWhen(item.draft.start_at)} · {item.draft.venue || "—"}
        {item.draft.stage ? ` - ${item.draft.stage}` : ""}
      </span>
      <span className="font-mono text-2xs text-pro-dim">
        {item.confidence !== null ? R.confidence(item.confidence) : ""}
      </span>
    </button>
  );
}

function ItemPanel({ item }: { item: ReviewItem }) {
  const decide = useDecide();
  const { data: reasons = [] } = useReasons();
  const [decisions, setDecisions] = useState<Record<string, FieldDecision>>({});
  const [reason, setReason] = useState("");
  const open = item.status === "pending" || item.status === "duplicate";
  const doubts = (item.extraction.doubts as string[] | undefined) ?? [];

  const set = (field: string, decision: FieldDecision) =>
    setDecisions((previous) => ({ ...previous, [field]: decision }));

  const onComment = (field: string) => {
    const comment = window.prompt(R.commentPrompt);
    if (comment === null) return;
    set(field, { ...(decisions[field] ?? { verdict: "ok" }), comment });
  };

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
      setDecisions({});
    } catch (error) {
      toast.error(error instanceof Error ? error.message : R.actionFailed);
    }
  };

  return (
    <Panel className="flex flex-col gap-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge tone={STATUS_TONE[item.status] ?? "quiet"}>{R.statuses[item.status] ?? item.status}</Badge>
          <Badge tone={DEDUP_TONE[item.dedup?.status ?? "new"] ?? "quiet"}>
            {R.verdict[item.dedup?.status ?? "new"] ?? item.dedup?.status}
          </Badge>
          {item.dedup?.matched_name && (
            <span className="text-sm text-pro-muted">{R.matched(item.dedup.matched_name)}</span>
          )}
          {item.confidence !== null && (
            <span className="font-mono text-2xs text-pro-dim">{R.confidence(item.confidence)}</span>
          )}
        </div>
        {item.source_url && (
          <a
            href={item.source_url}
            target="_blank"
            rel="noreferrer noopener"
            className="text-md text-pro-accent underline underline-offset-2 hover:opacity-80"
          >
            {R.post}
          </a>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div className="flex flex-col gap-3">
          {item.image_url ? (
            <img
              src={item.image_url}
              alt={R.image}
              className="w-full rounded-[14px] border border-pro-border object-contain"
            />
          ) : (
            <Empty>{R.noImage}</Empty>
          )}
          {item.raw_text && (
            <div>
              <Label>{R.caption}</Label>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-[1.45] text-pro-muted [overflow-wrap:anywhere]">
                {item.raw_text}
              </p>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-3">
          <Label>{R.fields}</Label>
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-pro-border text-left">
                <th className="py-1 pr-2"><Label>{R.colField}</Label></th>
                <th className="py-1 pr-2"><Label>{R.colValue}</Label></th>
                <th className="py-1 pr-2"><Label>{R.colOrigin}</Label></th>
                <th className="py-1 pr-2"><Label>{R.colSure}</Label></th>
                <th className="py-1" />
              </tr>
            </thead>
            <tbody>
              {FIELDS.map((field) => {
                const value = text(item.draft[field]);
                const read = readOf(item, field);
                const decision = decisions[field];
                if (!value && !read && !decision) return null;
                return (
                  <tr key={field} className="border-b border-pro-border align-top last:border-b-0">
                    <td className="py-2 pr-2 font-mono text-2xs uppercase tracking-[0.08em] text-pro-dim">{field}</td>
                    <td className="py-2 pr-2 text-pro-fg [overflow-wrap:anywhere]">
                      {decision?.verdict === "changed" ? (
                        <input
                          aria-label={`${field} value`}
                          className={inputClass}
                          value={text(decision.value)}
                          onChange={(event) => set(field, { ...decision, value: event.target.value })}
                        />
                      ) : (
                        value || <span className="text-pro-dim">—</span>
                      )}
                      {decision?.comment && (
                        <div className="pt-1 text-xs text-pro-accent">{decision.comment}</div>
                      )}
                    </td>
                    <td className="py-2 pr-2 text-pro-dim">{read?.origin ?? ""}</td>
                    <td className="py-2 pr-2 font-mono text-2xs tabular-nums text-pro-dim">
                      {read ? Math.round(read.confidence * 100) : ""}
                    </td>
                    <td className="py-2">
                      {open && (
                        <span className="flex gap-1">
                          <AdminButton
                            variant={decision?.verdict === "changed" ? "quiet" : "primary"}
                            className="!px-2 !py-1 !text-xs"
                            aria-label={`${field} ${R.ok}`}
                            onClick={() => set(field, { ...(decision ?? {}), verdict: "ok" })}
                          >
                            {R.ok}
                          </AdminButton>
                          <AdminButton
                            className="!px-2 !py-1 !text-xs"
                            aria-label={`${field} ${R.change}`}
                            onClick={() => set(field, { ...(decision ?? {}), verdict: "changed", value })}
                          >
                            {R.change}
                          </AdminButton>
                          <AdminButton
                            className="!px-2 !py-1 !text-xs"
                            aria-label={`${field} ${R.comment}`}
                            onClick={() => onComment(field)}
                          >
                            {R.comment}
                          </AdminButton>
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {doubts.length > 0 && (
            <div>
              <Label>{R.doubts}</Label>
              <ul className="mt-1 list-disc pl-5 text-sm text-status-attention">
                {doubts.map((doubt) => (
                  <li key={doubt}>{doubt}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {open ? (
        <div className="flex flex-wrap items-center gap-2 border-t border-pro-border pt-4">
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
        </div>
      ) : (
        <p className="border-t border-pro-border pt-3 text-sm text-pro-dim">
          {R.settled(R.statuses[item.status] ?? item.status, adminWhen(item.reviewed_at ?? item.created_at))}
          {item.reject_reason ? ` · ${R.reasons[item.reject_reason] ?? item.reject_reason}` : ""}
        </p>
      )}
    </Panel>
  );
}

function MissedForm({ city }: { city: string }) {
  const add = useAddMissed();
  const [form, setForm] = useState({ name: "", date: "", venue: "", town: "", url: "", note: "" });
  const field = (key: keyof typeof form, label: string) => (
    <label className="flex flex-col gap-1 text-sm text-pro-muted">
      {label}
      <input
        className={inputClass}
        value={form[key]}
        onChange={(event) => setForm({ ...form, [key]: event.target.value })}
      />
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
      <Label>{R.missed.heading}</Label>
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

function QueueTab({ city }: { city: string }) {
  const [status, setStatus] = useState<string>("pending");
  const [picked, setPicked] = useState<string | null>(null);
  const { data, isLoading, isError } = useReviewItems(city, status);
  const items = data ?? [];
  const selected = items.find((item) => item.id === picked) ?? items[0] ?? null;
  return (
    <>
      <div className="flex flex-wrap gap-2">
        {STATUSES.map((option) => (
          <AdminButton
            key={option}
            variant={status === option ? "primary" : "quiet"}
            aria-pressed={status === option}
            onClick={() => {
              setStatus(option);
              setPicked(null);
            }}
          >
            {R.statuses[option]}
          </AdminButton>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <Panel className="overflow-hidden self-start">
          {isLoading && <Empty>{R.loading}</Empty>}
          {isError && <Empty>{R.failed}</Empty>}
          {data && items.length === 0 && <Empty>{R.empty}</Empty>}
          {items.map((item) => (
            <ItemRow key={item.id} item={item} selected={selected?.id === item.id} onPick={() => setPicked(item.id)} />
          ))}
        </Panel>
        {selected ? <ItemPanel key={selected.id} item={selected} /> : <Panel><Empty>{R.pick}</Empty></Panel>}
      </div>
      <MissedForm city={city} />
    </>
  );
}

// ── runs and sources ───────────────────────────────────────────────────────

function MonthTile({ month }: { month: ProviderMonth }) {
  const over = month.month_left !== null && month.month_left <= 0;
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-[14px] border border-pro-border bg-pro-card px-4 py-3">
      <Label>{month.provider}</Label>
      <span className={`truncate font-bebas text-2xl leading-none ${over ? "text-status-attention" : "text-pro-fg"}`}>
        {R.runs.used(Math.round(month.month_used * 100) / 100, month.month_cap, month.unit)}
      </span>
      <span className="font-mono text-2xs text-pro-dim">
        {R.runs.left(month.month_left === null ? null : Math.round(month.month_left * 100) / 100)} · ${month.usd.toFixed(2)}
      </span>
    </div>
  );
}

function RunsTab({ city }: { city: string }) {
  const { data, isLoading, isError } = useRuns(city);
  return (
    <>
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
    </>
  );
}

function SourceRow({ source, city }: { source: DiscoverySource; city: string }) {
  const update = useUpdateSource(city);
  const save = async (edit: Omit<Parameters<typeof update.mutateAsync>[0], "domain">) => {
    try {
      await update.mutateAsync({ domain: source.domain, ...edit });
      toast.success(R.sources.saved);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : R.actionFailed);
    }
  };
  const chosen = source.channels.filter((channel) => channel.chosen);
  return (
    <tr className="border-b border-pro-border align-top last:border-b-0">
      <td className="px-3 py-2">
        <div className="text-md text-pro-fg">{source.name ?? source.domain}</div>
        <div className="text-xs text-pro-dim">{source.town ?? ""} · {source.domain}</div>
      </td>
      <td className="px-3 py-2 text-pro-muted">{source.kind ?? "—"}</td>
      <td className="px-3 py-2">
        <select
          aria-label={`${source.name ?? source.domain} ${R.sources.colStatus}`}
          className={`${inputClass} !w-auto`}
          value={source.registry_status ?? "candidate"}
          onChange={(event) => save({ registry_status: event.target.value as DiscoverySource["registry_status"] })}
        >
          {["candidate", "active", "silent", "dropped"].map((option) => (
            <option key={option} value={option}>{option}</option>
          ))}
        </select>
      </td>
      <td className="px-3 py-2">
        <input
          type="checkbox"
          aria-label={`${source.name ?? source.domain} ${R.sources.colTrusted}`}
          checked={source.trusted}
          onChange={(event) => save({ trusted: event.target.checked })}
          className="mt-1 h-4 w-4 accent-[hsl(var(--pro-accent))]"
        />
      </td>
      <td className="px-3 py-2 text-pro-muted">
        {chosen.length
          ? chosen.map((channel) => channel.handle ? `@${channel.handle}` : channel.url).join(", ")
          : R.sources.noChannel}
      </td>
      <td className="max-w-xs px-3 py-2 text-xs text-pro-dim [overflow-wrap:anywhere]">{source.notes}</td>
    </tr>
  );
}

function SourcesTab({ city }: { city: string }) {
  const { data, isLoading, isError } = useSources(city);
  return (
    <Panel className="overflow-hidden">
      <p className="px-5 pt-4 text-sm text-pro-muted">{R.sources.trustedHint}</p>
      {isLoading && <Empty>{R.loading}</Empty>}
      {isError && <Empty>{R.failed}</Empty>}
      {data && data.length === 0 && <Empty>{R.sources.empty}</Empty>}
      {data && data.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-pro-border text-left">
                {[R.sources.colName, R.sources.colKind, R.sources.colStatus, R.sources.colTrusted, R.sources.colChannels, R.sources.colNotes].map((heading) => (
                  <th key={heading} className="px-3 py-2"><Label>{heading}</Label></th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.map((source) => <SourceRow key={source.domain} source={source} city={city} />)}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

// ── the page ───────────────────────────────────────────────────────────────

export default function AdminReview() {
  const { data: cities = [] } = useCities();
  const [cityPick, setCityPick] = useState<string | null>(null);
  const city = cityPick ?? cities[0] ?? "";
  const [tab, setTab] = useState<"queue" | "runs" | "sources">("queue");
  return (
    <div className="min-h-[100dvh] bg-pro-bg">
      <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-pro-border bg-pro-chrome px-5 py-4">
        <div className="flex items-baseline gap-3">
          <h1 className="font-bebas text-3xl leading-none tracking-[0.03em] text-pro-fg">{R.title}</h1>
          {cities.length > 1 ? (
            <select aria-label={R.city} className={`${inputClass} !w-auto`} value={city} onChange={(event) => setCityPick(event.target.value)}>
              {cities.map((option) => <option key={option} value={option}>{option}</option>)}
            </select>
          ) : (
            <Label>{city}</Label>
          )}
        </div>
        <Link
          to="/admin/sweeps"
          className="flex items-center gap-1.5 text-md text-pro-muted transition-colors hover:text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
        >
          <Icon name="back" className="h-4 w-4" />
          {R.back}
        </Link>
      </header>
      <main className="mx-auto flex max-w-6xl flex-col gap-4 p-5">
        <div className="flex gap-2">
          {(["queue", "runs", "sources"] as const).map((option) => (
            <AdminButton key={option} variant={tab === option ? "primary" : "quiet"} aria-pressed={tab === option} onClick={() => setTab(option)}>
              {R.tabs[option]}
            </AdminButton>
          ))}
        </div>
        {city && tab === "queue" && <QueueTab city={city} />}
        {city && tab === "runs" && <RunsTab city={city} />}
        {city && tab === "sources" && <SourcesTab city={city} />}
      </main>
    </div>
  );
}
