import failureModes from "@evals/failure_modes.json";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { A } from "@/admin/strings";
import { adminWhen, AdminButton, Badge, Empty, Line, Panel, Section, Tile } from "@/admin/ui";
import { useHomework, useSaveLabel, type HomeworkItem, type Label as Verdict } from "@/api/console";
import { Label } from "@/components/ui/Label";
import { cn } from "@/lib/cn";

const H = A.console.homework;

// The owner's own names for what goes wrong (real-user-feedback.md, step 3).
const MODES = Object.entries(failureModes as Record<string, { kind: string; description: string }>)
  .filter(([, mode]) => mode.kind === "failure")
  .map(([name, mode]) => ({ name, description: mode.description }));

const DATASETS = [
  ["none", "no test case"],
  ["classifier", "classifier (understanding the ask)"],
  ["retrieval", "retrieval (finding the events)"],
  ["answer_quality", "answer quality (the reply text)"],
] as const;

const KIND: Record<HomeworkItem["kind"], string> = { down: "thumbs down", error: "error", empty: "no events" };

const field =
  "w-full rounded-[14px] border border-pro-border bg-pro-elevated px-3 py-2 text-md text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent";

export function HomeworkTab() {
  const { data, isLoading, isError, refetch } = useHomework();
  const [picked, setPicked] = useState<string | null>(null);

  if (isLoading) return <Empty>{A.console.loading}</Empty>;
  if (isError || !data) {
    return (
      <Panel>
        <Empty>
          <p className="mb-3">{A.console.failed}</p>
          <AdminButton onClick={() => refetch()}>{A.console.retry}</AdminButton>
        </Empty>
      </Panel>
    );
  }

  const { counts, queue } = data;
  const current = queue.find((item) => item.request_id === picked) ?? queue[0];

  return (
    <>
      <div className="grid grid-cols-3 gap-3">
        <Tile label={H.toLabel} value={String(counts.to_label)} />
        <Tile label={H.labeledWeek} value={String(counts.labeled_7d)} hint={`${counts.labeled} in all`} />
        <Tile label={H.sweepsWaiting} value={String(counts.sweeps_waiting)} />
      </div>
      {counts.sweeps_waiting > 0 && (
        <Link to="/admin/sweeps" className="text-md text-pro-accent underline-offset-2 hover:underline">
          {H.sweepsLink}
        </Link>
      )}

      {current ? (
        <LabelCard key={current.request_id} item={current} onDone={() => setPicked(null)} />
      ) : (
        <Panel>
          <Empty>{H.empty}</Empty>
        </Panel>
      )}

      {queue.length > 1 && (
        <Section title={H.queue} hint={`${queue.length - 1} more shown, ${counts.to_label} in all`}>
          {queue
            .filter((item) => item !== current)
            .map((item) => (
              <button
                key={item.request_id}
                type="button"
                onClick={() => setPicked(item.request_id)}
                className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
              >
                <Line aside={adminWhen(item.created_at, false)}>
                  <Badge tone={item.kind === "down" ? "warn" : "quiet"}>{KIND[item.kind]}</Badge>{" "}
                  {lastQuestion(item) ?? "(no question)"}
                </Line>
              </button>
            ))}
        </Section>
      )}
    </>
  );
}

function lastQuestion(item: HomeworkItem): string | null {
  return [...(item.messages ?? [])].reverse().find((m) => m.role === "user")?.content ?? null;
}

function asked(item: HomeworkItem): string {
  const queries = item.asked?.queries ?? [];
  const parts = queries.map((q) =>
    Object.entries(q)
      .map(([key, value]) => (value === true ? key : `${key}: ${String(value)}`))
      .join(", "),
  );
  return parts.filter(Boolean).join(" | ") || H.none;
}

function LabelCard({ item, onDone }: { item: HomeworkItem; onDone: () => void }) {
  const save = useSaveLabel();
  const [verdict, setVerdict] = useState<"right" | "wrong" | null>(item.kind === "down" ? "wrong" : null);
  const [mode, setMode] = useState("");
  const [dataset, setDataset] = useState<Verdict["dataset"]>("none");
  const [expected, setExpected] = useState("");
  const [note, setNote] = useState("");

  const send = (label: Verdict) =>
    save.mutate(label, {
      onSuccess: () => {
        toast.success(H.saved);
        onDone();
      },
      onError: (error) => toast.error(error.message),
    });

  const messages = (item.messages ?? []).slice(-6);

  return (
    <Panel className="flex flex-col gap-4 p-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={item.kind === "down" ? "warn" : "quiet"}>{KIND[item.kind]}</Badge>
        <Badge>{item.role}</Badge>
        <span className="font-mono text-2xs text-pro-dim">{adminWhen(item.created_at)}</span>
      </div>

      <div className="flex flex-col gap-2">
        {messages.map((m, index) => (
          <p
            key={index}
            className={cn(
              "max-w-[90%] whitespace-pre-wrap rounded-[14px] px-3 py-2 text-md leading-[1.45] [overflow-wrap:anywhere]",
              m.role === "user"
                ? "self-end bg-pro-accent/15 text-pro-fg"
                : "self-start bg-pro-elevated text-pro-muted",
            )}
          >
            {m.content}
          </p>
        ))}
      </div>

      <div className="flex flex-col gap-1">
        <Label>{H.answer}</Label>
        <p className="whitespace-pre-wrap text-md leading-[1.45] text-pro-fg">{item.answer ?? "—"}</p>
        <span className="font-mono text-2xs text-pro-dim">
          {item.row_count ?? 0} events · {item.query_type ?? "?"}
        </span>
        {item.errors?.length ? (
          <span className="font-mono text-2xs text-status-rejected">{item.errors.join(" · ")}</span>
        ) : null}
      </div>
      {item.reason && (
        <div className="flex flex-col gap-1">
          <Label>{H.reason}</Label>
          <p className="text-md text-status-attention">“{item.reason}”</p>
        </div>
      )}
      <div className="flex flex-col gap-1">
        <Label>{H.asked}</Label>
        <p className="font-mono text-xs text-pro-muted">{asked(item)}</p>
      </div>

      <div className="flex flex-col gap-2 border-t border-pro-border pt-4">
        <Label>{H.verdict}</Label>
        <div className="flex gap-2">
          <AdminButton variant={verdict === "right" ? "primary" : "quiet"} aria-pressed={verdict === "right"} onClick={() => setVerdict("right")}>
            {H.right}
          </AdminButton>
          <AdminButton variant={verdict === "wrong" ? "primary" : "quiet"} aria-pressed={verdict === "wrong"} onClick={() => setVerdict("wrong")}>
            {H.wrong}
          </AdminButton>
        </div>
      </div>

      {verdict === "wrong" && (
        <>
          <div className="flex flex-col gap-1">
            <Label htmlFor="hw-mode">{H.failureMode}</Label>
            <select id="hw-mode" className={field} value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="">—</option>
              {MODES.map((m) => (
                <option key={m.name} value={m.name} title={m.description}>
                  {m.name}
                </option>
              ))}
              <option value="other">other (say in the note)</option>
            </select>
            {MODES.find((m) => m.name === mode) && (
              <span className="text-sm text-pro-dim">{MODES.find((m) => m.name === mode)!.description}</span>
            )}
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="hw-expected">{H.expected}</Label>
            <textarea id="hw-expected" rows={3} className={field} value={expected} onChange={(e) => setExpected(e.target.value)} />
          </div>
        </>
      )}

      <div className="flex flex-col gap-1">
        <Label htmlFor="hw-dataset">{H.dataset}</Label>
        <select
          id="hw-dataset"
          className={field}
          value={dataset ?? "none"}
          onChange={(e) => setDataset(e.target.value as Verdict["dataset"])}
        >
          {DATASETS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="hw-note">{H.note}</Label>
        <textarea id="hw-note" rows={2} className={field} value={note} onChange={(e) => setNote(e.target.value)} />
      </div>

      <div className="flex gap-2">
        <AdminButton
          variant="primary"
          disabled={!verdict || save.isPending}
          onClick={() =>
            verdict &&
            send({
              request_id: item.request_id,
              verdict,
              failure_mode: verdict === "wrong" ? mode || null : null,
              dataset,
              expected: verdict === "wrong" ? expected : null,
              note,
            })
          }
        >
          {save.isPending ? H.saving : H.save}
        </AdminButton>
        <AdminButton disabled={save.isPending} onClick={() => send({ request_id: item.request_id, verdict: "skip", note })}>
          {H.skip}
        </AdminButton>
      </div>
    </Panel>
  );
}
