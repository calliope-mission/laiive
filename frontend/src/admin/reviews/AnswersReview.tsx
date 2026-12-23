import failureModes from "@evals/failure_modes.json";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { ReviewBox } from "@/admin/reviews/ReviewBox";
import { ANSWER_KINDS } from "@/admin/reviews/reviews";
import { ColumnBody, ColumnFoot, ReviewFrame, usePosition } from "@/admin/reviews/ReviewFrame";
import { A } from "@/admin/strings";
import { AdminButton, adminWhen, Empty } from "@/admin/ui";
import { Panel } from "@/components/ui/Panel";
import { useHomework, useSaveLabel, type HomeworkItem, type Label as Verdict } from "@/admin/api/console";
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

const field =
  "w-full rounded-[10px] border border-pro-border bg-pro-elevated px-3 py-2 text-md text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent";

/**
 * The retriever's answers to label, one kind at a time (thumbs down, pipeline
 * errors, no events): left the conversation, right the verdict.
 */
export function AnswersReview() {
  const { kind: asked } = useParams();
  const kind = ANSWER_KINDS.find((k) => k === asked) ?? "down";
  const { data, isLoading, isError, refetch } = useHomework();
  const items = (data?.queue ?? []).filter((item) => item.kind === kind);
  const [index, go] = usePosition(items.length);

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

  const item = items[index];
  return (
    <ReviewFrame
      service="retriever"
      name={A.reviews.sets[kind]}
      when={item?.created_at}
      index={index}
      total={items.length}
      onMove={go}
      entries={items.map((entry) => ({
        key: entry.request_id,
        title: lastQuestion(entry) ?? "(no question)",
        meta: adminWhen(entry.created_at, false),
      }))}
      left={item && <Conversation item={item} />}
      right={item && <LabelForm key={item.request_id} item={item} />}
    />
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

function Conversation({ item }: { item: HomeworkItem }) {
  const messages = (item.messages ?? []).slice(-6);
  return (
    <ColumnBody>
      <Label>{A.reviews.conversation}</Label>
      <div className="flex flex-col gap-2">
        {messages.map((m, index) => (
          <p
            key={index}
            className={cn(
              "max-w-[85%] whitespace-pre-wrap rounded-[12px] px-3 py-2 text-sm leading-[1.5] [overflow-wrap:anywhere]",
              m.role === "user" ? "self-end bg-pro-accent/15 text-pro-fg" : "self-start bg-pro-elevated text-pro-muted",
            )}
          >
            {m.content}
          </p>
        ))}
      </div>
      <div className="flex flex-col gap-1 border-t border-pro-border pt-4">
        <Label>{H.answer}</Label>
        <p className="whitespace-pre-wrap text-sm leading-[1.5] text-pro-fg [overflow-wrap:anywhere]">{item.answer ?? "—"}</p>
        <span className="font-mono text-2xs text-pro-dim">
          {item.row_count ?? 0} events · {item.query_type ?? "?"} · {item.role}
        </span>
        {item.errors?.length ? (
          <span className="font-mono text-2xs text-status-rejected">{item.errors.join(" · ")}</span>
        ) : null}
      </div>
    </ColumnBody>
  );
}

function LabelForm({ item }: { item: HomeworkItem }) {
  const save = useSaveLabel();
  const [verdict, setVerdict] = useState<"right" | "wrong" | null>(item.kind === "down" ? "wrong" : null);
  const [mode, setMode] = useState("");
  const [dataset, setDataset] = useState<Verdict["dataset"]>("none");
  const [expected, setExpected] = useState("");
  const [note, setNote] = useState("");

  // The saved turn leaves the queue, so the same position shows the next one.
  const send = (label: Verdict) =>
    save.mutate(label, {
      onSuccess: () => toast.success(H.saved),
      onError: (error) => toast.error(error.message),
    });
  const described = MODES.find((m) => m.name === mode);

  return (
    <>
      <ColumnBody>
        {item.reason && (
          <div className="flex flex-col gap-1">
            <Label>{H.reason}</Label>
            <p className="text-md text-status-attention">“{item.reason}”</p>
          </div>
        )}
        <div className="flex flex-col gap-1">
          <Label>{H.asked}</Label>
          <p className="font-mono text-xs text-pro-muted [overflow-wrap:anywhere]">{asked(item)}</p>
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
              {described && <span className="text-sm text-pro-dim">{described.description}</span>}
            </div>
            <div className="flex flex-col gap-1">
              <Label htmlFor="hw-expected">{H.expected}</Label>
              {/* What the answer should have said is a reply: the asker's language. */}
              <ReviewBox id="hw-expected" rows={3} value={expected} onChange={setExpected} to={item.asked?.language ?? "en"} />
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
          {/* A note feeds the datasets and the plans, which are English. */}
          <ReviewBox id="hw-note" rows={2} value={note} onChange={setNote} to="en" />
        </div>
      </ColumnBody>
      <ColumnFoot>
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
      </ColumnFoot>
    </>
  );
}
