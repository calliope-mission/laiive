import type { Correction, EventDraft, WalkState } from "@shared/protocol";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { useMyOrgs } from "@/api/organizations";
import { transcribe } from "@/api/transcribe";
import { ingestFile } from "@/pro/api/ingest";
import {
  saveEvent,
  streamSubmission,
  type SubmissionMessage,
  type WalkEcho,
} from "@/pro/api/push";
import { Composer } from "@/components/Composer";
import { EventForm } from "@/pro/EventForm";
import { Icon } from "@/components/Icon";
import { Mark } from "@/components/Mark";
import { Markdown } from "@/components/Markdown";
import { OrgIdentity } from "@/pro/OrgIdentity";
import { ProBadge } from "@/components/ProBadge";
import { ProOnboarding } from "@/pro/ProOnboarding";
import { ProWatermark } from "@/pro/ProWatermark";
import { UserMenu } from "@/components/UserMenu";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/components/AuthProvider";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

const ACCEPTED =
  "image/*,audio/*,.pdf,.docx,.txt,.md,.csv";

/** The endings the voice service takes (`ALLOWED_AUDIO_SUFFIXES`). Some systems
 *  name no type for a recording, or call it a video. */
const RECORDING = /\.(webm|og[ga]|mp[34]|mpga|mpeg|m4a|wav|flac)$/i;

/**
 * The open form and a multi-event walk survive a page reload: both live only in
 * the browser (the server is stateless), so losing them would lose what the
 * promoter typed and their place mid-walk.
 */
const STORAGE_KEY = "laiive-pro-submission";

interface StoredSession {
  messages: SubmissionMessage[];
  walk: WalkState | null;
  /** The form as it stood, hand edits included. */
  draft: EventDraft | null;
  missing: string[];
  // Restored with the rest: a promoter who reloads mid-submission would
  // otherwise see the corrected values with nothing saying they were changed,
  // which is the silent edit the whole layer exists to avoid.
  corrections: Correction[];
  doubted: string[];
}

function loadSession(): StoredSession | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  } catch {
    return null;
  }
}

const same = (a: unknown, b: unknown) =>
  JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/**
 * The reply's draft, without undoing what the promoter typed while it was on
 * its way: a field the reply left as it was sent keeps the value it has now.
 */
function keepTyped(sent: EventDraft, now: EventDraft, reply: EventDraft): EventDraft {
  const kept = Object.entries(now).filter(([key]) =>
    same(reply[key as keyof EventDraft], sent[key as keyof EventDraft]),
  );
  return { ...reply, ...Object.fromEntries(kept) };
}

/** The day's ceiling, not the per-minute quota: waiting a minute does not help. */
const isDailyLimit = (error: unknown): boolean =>
  error instanceof ApiError && error.code === "daily_limit";

export default function ProSubmit() {
  const { user, role, isLoading } = useAuth();
  const { t } = useTranslation();
  const { data: orgs, isLoading: orgsLoading } = useMyOrgs(user?.id);

  // Which organization a publish is filed against. Named explicitly, because
  // the gateway's fallback is whichever seat it reads first — for anybody in
  // two organizations that filed events somewhere they then could not find
  // them, since /pro/org lists events per organization.
  const [publishOrgId, setPublishOrgId] = useState<string | null>(null);
  const publishOrg = orgs?.find((candidate) => candidate.id === publishOrgId) ?? orgs?.[0];

  const restored = useRef(loadSession()).current;

  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<SubmissionMessage[]>(restored?.messages ?? []);
  const [walk, setWalk] = useState<WalkState | null>(restored?.walk ?? null);
  // `draft` is what the form was last given; `form` is the form as it stands,
  // hand edits included. The ref is the same value for a turn already running.
  const [draft, setDraft] = useState<EventDraft | null>(restored?.draft ?? null);
  const [form, setForm] = useState<EventDraft | null>(restored?.draft ?? null);
  const formRef = useRef(form);
  const onFormChange = useCallback((next: EventDraft | null) => {
    formRef.current = next;
    setForm(next);
  }, []);
  const [missing, setMissing] = useState<string[]>(restored?.missing ?? []);
  const [corrections, setCorrections] = useState<Correction[]>(
    restored?.corrections ?? [],
  );
  // Field names only — the questions themselves are already in the chat, asked
  // in the promoter's own language. The form just marks where to look.
  const [doubted, setDoubted] = useState<string[]>(restored?.doubted ?? []);
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // `busy` covers the whole turn, ingest included; `streaming` only the part a
  // stop can actually abort, so the composer never offers a stop that is a lie.
  const [streaming, setStreaming] = useState(false);
  const [saving, setSaving] = useState(false);
  // Says so and stays, unlike a toast: no more messages today, or a night that
  // is on laiive already (`way` is the button that leads past it).
  const [notice, setNotice] = useState<{ text: string; way?: () => void } | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, draft, status, notice]);

  useEffect(() => {
    if (messages.length === 0 && !walk && !draft) {
      sessionStorage.removeItem(STORAGE_KEY);
    } else {
      const session: StoredSession = {
        messages,
        walk,
        draft: draft && (form ?? draft),
        missing,
        corrections,
        doubted,
      };
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    }
  }, [messages, walk, draft, form, missing, corrections, doubted]);

  if (isLoading || (user && orgsLoading)) return null;
  // Signed out: the door. Signed in without a promoter account, or a promoter
  // with no organization yet: the identity step, once, here — the moment
  // someone is about to hand over an event is when they will answer it.
  // Admins skip it; they publish on the platform's behalf.
  const needsIdentity =
    user && role !== "admin" && (role !== "pro" || (orgs ?? []).length === 0);
  if (!user || needsIdentity) {
    return (
      <div className="flex min-h-[100dvh] flex-col items-center justify-center gap-4 bg-pro-bg p-6 text-center">
        <span className="flex items-center gap-2.5">
          <Mark size={34} />
          <ProBadge />
        </span>
        {user ? (
          <OrgIdentity />
        ) : (
          <>
            <p className="max-w-sm text-lg leading-[1.5] text-pro-fg">{t.pro.needsPro}</p>
            <Link
              to="/auth?kind=pro"
              className="inline-flex min-h-11 items-center text-md text-pro-accent transition-opacity hover:opacity-80"
            >
              {t.pro.signInLink}
            </Link>
          </>
        )}
      </div>
    );
  }

  /**
   * Send the conversation up. Before there is a form the server extracts over
   * all of it; after, the open form goes with it (`open`) and the newest
   * message changes only the fields it speaks of.
   *
   * False when the last message is too long to be read: it is taken out of the
   * conversation, or it would stop every message after it too.
   */
  const runTurn = async (
    history: SubmissionMessage[],
    open: WalkEcho | null,
  ): Promise<boolean> => {
    let readable = true;
    const tooLong = () => {
      readable = false;
      setMessages(history.slice(0, -1));
      toast.error(t.pro.tooLong);
    };
    setMessages(history);
    setNotice(null);
    setBusy(true);
    setStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    let answer = "";
    let started = false;
    let formCame = false;

    try {
      await streamSubmission(history, {
        walk: open,
        signal: controller.signal,
        handlers: {
          onStatus: (state) =>
            setStatus(state === "extracting" ? t.pro.statusExtracting : state),
          onWalk: (state) => setWalk(state),
          onForm: (reply) => {
            formCame = true;
            const sent = open?.drafts[open.cursor];
            const now = formRef.current;
            const next = sent && now ? keepTyped(sent, now, reply.draft) : reply.draft;
            setDraft(next);
            onFormChange(next);
            setMissing(reply.missing);
            setCorrections(reply.corrections);
            setDoubted(reply.doubts.map((d) => d.field));
            setStatus(null);
          },
          onDelta: (chunk) => {
            answer += chunk;
            setStatus(null);
            // Decide append-vs-replace *outside* the updater: StrictMode calls
            // updaters twice, and flipping `started` inside one made the second
            // pass replace the user's message instead of appending the answer.
            const isFirstChunk = !started;
            started = true;
            const turn: SubmissionMessage = { role: "assistant", content: answer };
            setMessages((prev) =>
              isFirstChunk ? [...prev, turn] : [...prev.slice(0, -1), turn],
            );
          },
          onError: ({ code }) => {
            if (code === "too_long") tooLong();
            else toast.error(code === "timeout" ? t.pro.tooSlow : t.pro.genericError);
          },
        },
      });
      // The message was read and the chat found no words for it. Without a line
      // of its own here, the next turn would read the same message again.
      if (formCame && !started) {
        setMessages((prev) => [...prev, { role: "assistant", content: t.pro.formReady }]);
      }
    } catch (error) {
      if (controller.signal.aborted) {
        // The promoter pressed stop; whatever streamed so far stands.
      } else if (error instanceof ApiError && error.status === 403) {
        toast.error(t.pro.notPromoter);
      } else if (error instanceof ApiError && error.status === 413) {
        tooLong();
      } else if (isDailyLimit(error)) {
        const rest = formRef.current ? ` ${t.pro.dailyLimitForm}` : "";
        setNotice({ text: t.pro.dailyLimit + rest });
      } else {
        toast.error(error instanceof Error ? error.message : t.pro.genericError);
      }
    } finally {
      abortRef.current = null;
      setBusy(false);
      setStreaming(false);
      setStatus(null);
    }
    return readable;
  };

  const stopStreaming = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    // Clear eagerly, as Chat's stop() does — waiting for the rejection to
    // reach finally leaves a stop button pressed against a dead stream.
    setStreaming(false);
    setStatus(null);
  };

  /** The form that is open, as it stands now, in its place in the set. */
  const openForm = (): WalkEcho | null => {
    const now = draft && formRef.current;
    if (!walk) return now ? { drafts: [now], cursor: 0 } : null;
    const drafts = walk.drafts.map((d, i) => (now && i === walk.cursor ? now : d));
    return { drafts, cursor: walk.cursor };
  };

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setInput("");
    const read = await runTurn([...messages, { role: "user", content: trimmed }], openForm());
    if (!read) setInput(trimmed);
  };

  /** A recording, spoken here or attached: the public chat's own voice route. */
  const listen = async (recording: Blob, name?: string): Promise<string> => {
    try {
      return await transcribe(recording, name);
    } catch (error) {
      throw isDailyLimit(error) ? new Error(t.voice.dailyLimit) : error;
    }
  };

  /**
   * Attachments do not have their own extraction path: the server turns the
   * file into text, the text joins the conversation, and the ordinary turn
   * merges it with everything already said.
   */
  const attach = async (file: File) => {
    const spoken = file.type.startsWith("audio/") || RECORDING.test(file.name);
    setBusy(true);
    setNotice(null);
    setStatus(spoken ? t.pro.listeningTo(file.name) : t.pro.readingFile(file.name));
    try {
      const { text, source, kind } = spoken
        ? { text: await listen(file, file.name), source: file.name, kind: "audio" }
        : await ingestFile(file);
      if (!text.trim()) throw new Error(t.voice.nothing);
      await runTurn(
        [...messages, { role: "user", content: `[${kind} · ${source}]\n${text}` }],
        openForm(),
      );
    } catch (error) {
      if (isDailyLimit(error)) toast.error(t.pro.dailyLimitFiles);
      else if (error instanceof ApiError && error.status === 504) toast.error(t.pro.tooSlow);
      else toast.error(error instanceof Error ? error.message : t.pro.couldNotRead);
      setBusy(false);
      setStatus(null);
    }
  };

  /**
   * Past the event on the form: to the next one of the walk, or to the end.
   * `line` is what the promoter's side says about the one left behind.
   */
  const goOn = async (left: EventDraft, line: (k: number, n: number) => string) => {
    setNotice(null);
    if (walk && walk.cursor + 1 < walk.total) {
      // Mid-walk: keep the promoter's final edits in the echoed set, tell
      // the server we advanced, and let it introduce the next event. The
      // cursor is client-owned, so advance it here and now — advancing only
      // when the server echoes walk.state let a stopped turn strand the
      // cursor on the event just published. The next form is here already too:
      // it opens even when the reply fails or the day's messages are used up.
      const cursor = walk.cursor + 1;
      const drafts = walk.drafts.map((d, i) => (i === walk.cursor ? left : d));
      setWalk({ ...walk, drafts, cursor });
      setDraft(drafts[cursor]!);
      onFormChange(drafts[cursor]!);
      setMissing(walk.missing[cursor] ?? []);
      setCorrections([]);
      setDoubted((walk.doubts?.[cursor] ?? []).map((d) => d.field));
      const marker = line(cursor, walk.total);
      await runTurn([...messages, { role: "user", content: marker }], { drafts, cursor });
    } else {
      // End of the walk: reset the draft state but leave a completion
      // message behind. It names no event details, so a fresh listing
      // typed after it extracts cleanly.
      setWalk(null);
      setDraft(null);
      onFormChange(null);
      setMissing([]);
      setMessages([{ role: "assistant", content: t.pro.walkComplete(walk?.total ?? 1) }]);
    }
  };

  const publish = async (completed: EventDraft, venueUid: string | null) => {
    setSaving(true);
    setNotice(null);
    try {
      const result = await saveEvent(completed, venueUid, publishOrg?.id ?? null);
      toast.success(t.pro.published(result.event_name ?? completed.name ?? "✓"));
      for (const warning of result.warnings ?? []) toast.warning(warning);
      const name = result.event_name ?? completed.name ?? "the event";
      await goOn(completed, (k, n) => t.pro.publishedMarker(name, k, n));
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        // On laiive already, so the walk does not end here. Their own may be
        // the publish whose answer never arrived.
        const own = error.code === "own_event";
        const name = completed.name || (completed.artists ?? []).join(", ");
        setNotice({
          text: own ? t.pro.alreadyYours : t.pro.alreadyExists,
          way:
            walk || own
              ? () => void goOn(completed, (k, n) => t.pro.skippedMarker(name, k, n))
              : undefined,
        });
      } else {
        toast.error(error instanceof Error ? error.message : t.pro.publishFailed);
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="relative flex h-[100dvh] flex-col overflow-hidden bg-pro-bg">
      {/* First child, so it paints under everything positioned after it. The
          root is the clip, not the scroll region, so the ground stays still
          while the conversation moves over it. */}
      <ProWatermark />
      <header className="relative flex-shrink-0 border-b border-pro-border px-4 pb-2 pt-3 sm:px-6">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3">
          {/* Not a link. The way back to the consumer chat is in the account
              menu, where the way to every other surface already is — a logo
              that navigates somewhere else is a door nobody means to open. */}
          <span className="flex min-w-0 items-center gap-2.5">
            <Mark size={30} />
            <ProBadge />
            {/* The organization this publish will be filed against, and a way
                to change it when there is more than one. It used to print
                orgs[0] while the gateway picked its own first seat from a
                different query — so the header could name one organization and
                the event land in another. */}
            {publishOrg &&
              (orgs && orgs.length > 1 ? (
                <select
                  value={publishOrg.id}
                  onChange={(event) => setPublishOrgId(event.target.value)}
                  aria-label={t.pro.publishingAs}
                  className={cn(
                    "min-w-0 max-w-[12rem] truncate rounded-full border bg-transparent",
                    "border-pro-border py-1 pl-2 pr-1 text-sm text-pro-muted",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent",
                    "[color-scheme:dark]",
                  )}
                >
                  {orgs.map((candidate) => (
                    <option key={candidate.id} value={candidate.id}>
                      {candidate.display_name}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="truncate text-sm text-pro-muted">
                  {publishOrg.display_name}
                </span>
              ))}
          </span>
          <UserMenu />
        </div>
      </header>

      {/* The conversation is flat on the page — no chat panel, no bubbles for
          what laiive says. Only the promoter's own lines are pills. */}
      <div className="relative min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        {/* Above the conversation and scrolling with it, after the role
            refusal, so only an actual promoter ever sees it. Outside the
            column, so the video can run to the screen's edges. */}
        <ProOnboarding />
        <div className="mx-auto flex max-w-3xl flex-col gap-4">
          {messages.map((message, index) =>
            message.role === "user" ? (
              <p
                key={index}
                className="max-w-[85%] self-end whitespace-pre-wrap rounded-[22px] bg-muted px-5 py-3 text-lg leading-[1.5] text-text"
              >
                {message.content}
              </p>
            ) : (
              <Markdown
                key={index}
                text={message.content}
                className="max-w-[85%] whitespace-pre-wrap text-xl leading-[1.55] text-pro-fg"
              />
            ),
          )}

          {status && (
            <span className="self-start rounded-full border border-pro-accent/40 bg-pro-accent/10 px-3 py-[7px] font-mono text-2xs uppercase leading-none tracking-[0.06em] text-pro-accent">
              {status}
            </span>
          )}

          {draft && (
            <div className="flex flex-col gap-2">
              {walk && (
                <span className="self-start rounded-full border border-pro-accent/40 bg-pro-accent/10 px-3 py-[7px] font-mono text-2xs uppercase leading-none tracking-[0.06em] text-pro-accent">
                  {t.pro.eventOf(walk.cursor + 1, walk.total)}
                </span>
              )}
              <EventForm
                key={walk?.cursor ?? 0}
                draft={draft}
                missing={missing}
                corrections={corrections}
                doubted={doubted}
                onSave={publish}
                onChange={onFormChange}
                saving={saving}
                waiting={busy}
              />
            </div>
          )}
          {notice && (
            <div
              role="status"
              className="flex flex-wrap items-center gap-x-4 gap-y-2.5 text-lg leading-[1.5] text-pro-fg"
            >
              {/* The page's own words, so the one place here with a link. */}
              <Markdown text={notice.text} links />
              {notice.way && (
                <Button variant="proNeutral" onClick={notice.way} disabled={busy || saving}>
                  {walk && walk.cursor + 1 < walk.total ? t.pro.nextEvent : t.pro.closeForm}
                </Button>
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* Cyan accents per brand.md: outlined mic, filled send. Only the
          attach control stays warm-neutral, so the accent means "speak or send". */}
      <div className="flex-shrink-0 border-t border-pro-border bg-pro-chrome px-4 pb-[max(env(safe-area-inset-bottom),16px)] pt-4 sm:px-6">
        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send(input)}
          onStop={stopStreaming}
          isStreaming={streaming}
          disabled={busy || saving}
          accent="pro"
          placeholder={t.pro.placeholder}
          transcribe={listen}
          // What the service reads of a recording.
          maxRecordingSeconds={90}
          onTranscript={(text) => setInput((current) => (current ? `${current} ${text}` : text))}
          attachSlot={
            <>
              <input
                ref={fileInput}
                type="file"
                accept={ACCEPTED}
                className="hidden"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  event.target.value = "";
                  if (file) void attach(file);
                }}
              />
              <Button
                variant="proNeutral"
                size="icon"
                onClick={() => fileInput.current?.click()}
                disabled={busy}
                aria-label={t.pro.attach}
                title={t.pro.attach}
              >
                <Icon name="attach" />
              </Button>
            </>
          }
        />
      </div>
    </div>
  );
}
