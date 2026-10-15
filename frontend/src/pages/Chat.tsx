import type { EventCard } from "@shared/protocol";
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import {
  rememberLocation,
  rememberView,
  sendFeedback,
  storedLocation,
  storedView,
  streamChat,
  type ChatMessage,
  type UserLocation,
  type View,
} from "@/api/chat";
import { transcribe as transcribeRecording } from "@/api/ingest";
import { fetchEventsByUid, useSavedUids, useToggleSaved } from "@/api/savedEvents";
import { Composer } from "@/components/Composer";
import { Button } from "@/components/ui/Button";
import { EventCardView } from "@/components/EventCardView";
import { Icon } from "@/components/Icon";
import { MapLegend } from "@/components/MapLegend";
import { Mark } from "@/components/Mark";
import { Markdown } from "@/components/Markdown";
import { UserMenu } from "@/components/UserMenu";
import { useAuth } from "@/auth/AuthProvider";
import { claimTarget } from "@/auth/claimTarget";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { EDGE } from "@/lib/edge";
import { familiesOf, placeable } from "@/lib/mapFeatures";

/**
 * Loaded on the first tap of the map toggle: MapLibre is bigger than the rest
 * of the app, and most visits never open it.
 */
const MapView = lazy(() =>
  import("@/components/MapView").then((m) => ({ default: m.MapView })),
);

/** One array for "no events", so the map's effect does not fire on every render. */
const NONE: EventCard[] = [];

export default function Chat() {
  const { t, language } = useTranslation();

  // Pipeline states the retriever emits, worded for humans.
  const statusLabel: Record<string, string> = {
    classifying: t.chat.statusReading,
    searching: t.chat.statusSearching,
    composing: t.chat.statusWriting,
  };
  const { user, role } = useAuth();

  // A shared link — EventCardView's shareLink — opens on its card.
  const { search } = useLocation();
  const sharedUid = new URLSearchParams(search).get("event");

  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [location, setLocation] = useState<UserLocation | null>(storedLocation);
  const remember = (here: UserLocation) => setLocation(rememberLocation(here));
  const abortRef = useRef<AbortController | null>(null);
  const [view, setView] = useState<View>(storedView);
  // What a tap on the map picked: one night, or a venue's several. Cleared by
  // the close, by the next question and by leaving the map.
  const [picked, setPicked] = useState<EventCard[] | null>(null);

  // One query for every card on the page rather than one per card, which
  // is why EventCardView takes the state as a prop instead of reading it.
  const { data: savedUids } = useSavedUids(user?.id);
  const savedSet = useMemo(() => new Set(savedUids ?? []), [savedUids]);
  const toggleSaved = useToggleSaved(user?.id);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, status]);

  // Location is optional: "near me" queries need it, everything else does not,
  // so a denied permission is not worth a toast. A live position replaces the
  // one remembered from an earlier visit.
  useEffect(() => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => remember({ latitude: coords.latitude, longitude: coords.longitude }),
      () => undefined,
      { timeout: 8000 },
    );
  }, []);

  useEffect(() => {
    if (!sharedUid) return;
    let stale = false;
    fetchEventsByUid([sharedUid])
      .then((events) => {
        if (stale || events.length === 0) return;
        // Only into an empty chat. A reader who has already asked something is
        // mid-conversation, and a card arriving late would land in the middle.
        setMessages((prev) =>
          prev.length ? prev : [{ role: "assistant", content: t.chat.shared, events }],
        );
      })
      // An event that is gone, a gateway older than the open route, no
      // network: the chat is still a chat, and there is nothing to say.
      .catch(() => undefined);
    return () => {
      stale = true;
    };
  }, [sharedUid, t.chat.shared]);

  // Without a location, the first finished reply also offers to share it, once
  // per session and never again, so it improves answers without nagging (owner,
  // 2026-10-10). A reply that needs the location has its own button instead.
  const offerAt = messages.findIndex((m) => m.role === "assistant" && m.requestId);

  // The map draws the latest search: a turn with a context searched, even for
  // nothing, and a shared card arrives with no context. A thank-you has
  // neither and leaves the points where they are.
  const mapTurn = [...messages]
    .reverse()
    .find(
      (m) => m.role === "assistant" && (m.context !== undefined || (m.events?.length ?? 0) > 0),
    );
  const mapEvents = mapTurn?.events ?? NONE;
  const families = useMemo(() => familiesOf(mapEvents), [mapEvents]);
  const unplaced = mapEvents.length - placeable(mapEvents).length;

  const toggleView = () => {
    setView(rememberView(view === "map" ? "list" : "map"));
    setPicked(null);
  };

  const stop = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setStatus(null);
  };

  /**
   * `preset` is how the example chips ask: they cannot fill the composer
   * and then call this, because the state they wrote is not readable until
   * the next render.
   */
  const send = async (preset?: string, here?: UserLocation) => {
    const text = (preset ?? input).trim();
    if (!text || isStreaming) return;

    // No guessing the language from the words typed: the picker on /account is
    // persisted and is the one answer. A word-list guesser overrode a reader's
    // own choice on the overlap between four Romance languages.
    const history: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(history);
    setInput("");
    setPicked(null);
    setIsStreaming(true);
    // The line shows the instant the question is posted, chip or keyboard
    // (owner, 2026-10-15), not when the retriever's first frame says so.
    setStatus(t.chat.statusReading);

    const controller = new AbortController();
    abortRef.current = controller;

    // The assistant turn is appended once and then mutated in place as frames
    // arrive — cards land before the first token, per the protocol's ordering.
    let answer = "";
    let cards: EventCard[] = [];
    let capped = false;
    let needsLocation = false;
    let context: Record<string, unknown>[] | undefined;
    let shown: string[] | undefined;
    let started = false;

    const upsert = () => {
      const turn: ChatMessage = {
        role: "assistant",
        content: answer,
        events: cards,
        capped,
        needsLocation,
        context,
        shown,
      };
      setMessages((prev) => {
        if (!started) return prev;
        const last = prev[prev.length - 1];
        return last?.role === "assistant"
          ? [...prev.slice(0, -1), turn]
          : [...prev, turn];
      });
    };

    try {
      const requestId = await streamChat(history, {
        location: here ?? location,
        signal: controller.signal,
        handlers: {
          onStatus: (state) => {
            if (state === "needs_location") needsLocation = true;
            else setStatus(statusLabel[state] ?? state);
          },
          onContext: (searches, uids) => {
            context = searches;
            shown = uids;
          },
          onEvents: (events, more) => {
            cards = events;
            capped = more;
            started = true;
            setMessages((prev) => [
              ...prev,
              { role: "assistant", content: "", events, capped, needsLocation, context, shown },
            ]);
            setStatus(null);
          },
          onDelta: (chunk) => {
            answer += chunk;
            if (!started) {
              started = true;
              setMessages((prev) => [
                ...prev,
                { role: "assistant", content: answer, events: [], needsLocation, context, shown },
              ]);
              setStatus(null);
              return;
            }
            upsert();
          },
          onError: (message, code) => {
            // An outage is said in the chat, in the reader's language: a toast
            // vanishes, and the server's English message is not theirs.
            if (code === "graph_unavailable") {
              setMessages((prev) => [
                ...prev,
                { role: "assistant", content: t.chat.graphUnavailable },
              ]);
              return;
            }
            toast.error(message);
          },
        },
      });
      // Stamped after the stream ends: the id's presence is also what tells
      // the UI this turn is finished and can take feedback.
      if (requestId) {
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          return last?.role === "assistant"
            ? [...prev.slice(0, -1), { ...last, requestId }]
            : prev;
        });
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      handleFailure(error);
    } finally {
      abortRef.current = null;
      setIsStreaming(false);
      setStatus(null);
    }
  };

  const handleFailure = (error: unknown) => {
    if (error instanceof ApiError && error.status === 429) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: user ? t.chat.rateLimited : t.chat.rateLimitedAnon,
        },
      ]);
      return;
    }
    if (error instanceof ApiError && error.status === 401) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: t.chat.sessionExpired },
      ]);
      return;
    }
    toast.error(error instanceof Error ? error.message : t.chat.genericError);
  };

  const isEmpty = messages.length === 0 && !status;
  const lastIndex = messages.length - 1;
  const last = messages[lastIndex];

  const eventCard = (card: EventCard) => (
    <EventCardView
      key={card.uid}
      card={card}
      language={language}
      saved={savedSet.has(card.uid)}
      claimTo={claimTarget(Boolean(user), role)}
      // No control at all when signed out, rather than a pill
      // that breaks its promise once per card.
      onToggleSave={user ? (uid, next) => toggleSaved.mutate({ uid, next }) : undefined}
    />
  );

  /**
   * An assistant turn: the answer first, at the same size as the reader's own
   * messages (owner, 2026-10-15), the cards second (the list only; on the map
   * they are the points), then what hangs under it. The map's sheet shows the
   * last one.
   */
  const assistantTurn = (message: ChatMessage, index: number, withCards: boolean) => (
    <div key={index} className="flex flex-col gap-2.5">
      {message.content && (
        <Markdown
          text={message.content}
          className="whitespace-pre-wrap text-lg leading-[1.55] text-foreground"
        />
      )}
      {withCards && message.events && message.events.length > 0 && (
        <ResultCards
          events={message.events}
          capped={Boolean(message.capped)}
          render={eventCard}
        />
      )}
      {message.needsLocation && message.requestId && !location && index === lastIndex && (
        <ShareLocation
          onShared={(here) => {
            remember(here);
            void send(messages[index - 1]?.content, here);
          }}
        />
      )}
      {!message.needsLocation && !location && index === offerAt && (
        <ShareLocation label={t.chat.offerLocation} onShared={remember} />
      )}
      {index === lastIndex && widerKm(message.context) !== null && (
        <LookFurther
          km={widerKm(message.context) as number}
          onAsk={(sentence) => void send(sentence)}
        />
      )}
      {message.requestId && <TurnFeedback requestId={message.requestId} />}
    </div>
  );

  /* Three real queries, sent verbatim. An empty chat gives no clue what it
     will understand, and a promoter's event is only found if somebody asks
     in a shape that reaches it. */
  const examples = (
    <div className="flex max-w-md flex-wrap justify-center gap-2">
      {t.chat.examples.map((example) => (
        <button
          key={example}
          type="button"
          onClick={() => void send(example)}
          className={cn(
            "min-h-11 rounded-full px-3.5 text-md leading-tight text-text transition-colors hover:bg-muted",
            EDGE,
          )}
        >
          {example}
        </button>
      ))}
    </div>
  );

  // System text: mono, small caps, the muted grey (owner, 2026-10-15).
  const statusLine = status && (
    <p className="animate-pulse font-mono text-xs uppercase tracking-[0.1em] text-text-muted">
      {status}
    </p>
  );

  return (
    <div className="flex h-[100dvh] flex-col overflow-hidden bg-background">
      {/* The whole chrome inventory: mark + wordmark, map, saved, account. */}
      <header className="flex-shrink-0 border-b border-rule bg-chrome px-4 pb-2 pt-3 sm:px-5">
        <div className="mx-auto flex max-w-3xl items-center justify-between">
          <Mark size={30} live />
          <div className="flex items-center">
            {/* The same answer as a map. A pressed toggle, not a route: the
                conversation stays where it is. Icon and word (owner,
                2026-10-15): the icon alone did not say what it switched. */}
            {/* Pink means on, grey means off, for every header item (owner,
                2026-10-15): map mode when the map is up, the bookmark when
                something is saved, the account when signed in. */}
            <button
              type="button"
              onClick={toggleView}
              aria-pressed={view === "map"}
              className={cn(
                "flex h-11 items-center gap-1 pl-2 pr-3 text-sm leading-none transition-colors",
                view === "map" ? "text-pink" : "text-text-muted hover:text-text",
              )}
            >
              <Icon name="map" />
              {t.chat.mapView}
            </button>
            {/* Visible signed out too: the route sends you to /auth and
                back, and a header control that appears on sign-in makes
                the bar jump. */}
            <Link
              to="/saved"
              aria-label={t.menu.saved}
              className={cn(
                "flex h-11 w-11 items-center justify-center transition-colors",
                savedSet.size > 0 ? "text-pink" : "text-text-muted hover:text-text",
              )}
            >
              <Icon name="saved" />
            </Link>
            <UserMenu />
          </div>
        </div>
      </header>

      <div className="relative flex min-h-0 flex-1 flex-col">
        {isEmpty && view === "list" && (
          /* The grey wordmark behind the empty chat.
             Its geometry was measured off the last frame of the opening film
             (since removed), in a 1080x1080 viewBox with a `meet` fit: ink from x 192 to 876, baseline at
             y 441, cap height 232, stable between luminance thresholds 40 and
             60 so that is the letters and not their glow.

             Bebas sits its caps at 0.70em, so 232/0.70 gives the 330. The 16.4
             of tracking is 0.0497em, a hair over the 0.04em brand-rules.md
             gives the lockup: the cut was set fractionally wider, and 685 of
             ink is the target here, not the rule. `x` is 182 rather than 192
             because L carries a 10px left side bearing at this size, and it is
             the ink that has to line up, not the origin. */
          <svg
            aria-hidden="true"
            viewBox="0 0 1080 1080"
            preserveAspectRatio="xMidYMid meet"
            className="pointer-events-none absolute inset-0 h-full w-full select-none text-foreground/[0.05]"
          >
            <text
              x="182"
              y="441"
              fill="currentColor"
              className="font-bebas"
              fontSize="330"
              letterSpacing="16.4"
            >
              LAIIVE
            </text>
          </svg>
        )}

        {view === "map" ? (
          <>
            <div className="relative min-h-0 flex-1">
              <Suspense fallback={<div className="h-full w-full" />}>
                <MapView
                  events={mapEvents}
                  position={location}
                  onSelect={setPicked}
                  className="h-full w-full"
                />
              </Suspense>
              {families.length > 0 && (
                <div className="pointer-events-none absolute left-4 right-4 top-3 sm:left-5 sm:right-5">
                  <MapLegend families={families} />
                </div>
              )}
            </div>
            {/* The sheet under the map: the answer, or the tapped night(s).
                Never more than two fifths of the screen; past that it scrolls. */}
            <div className="relative z-10 max-h-[40dvh] flex-shrink-0 overflow-y-auto border-t border-rule bg-background px-4 sm:px-5">
              <div className="mx-auto flex max-w-3xl flex-col gap-2.5 py-3">
                {picked ? (
                  <>
                    <button
                      type="button"
                      onClick={() => setPicked(null)}
                      aria-label={t.chat.close}
                      title={t.chat.close}
                      className="-ml-3 flex h-11 w-11 items-center justify-center self-start text-ink-dim transition-colors hover:text-foreground"
                    >
                      <Icon name="close" />
                    </button>
                    {picked.map(eventCard)}
                  </>
                ) : isEmpty ? (
                  <div className="flex justify-center py-2">{examples}</div>
                ) : (
                  <>
                    {last?.role === "assistant" && assistantTurn(last, lastIndex, false)}
                    {unplaced > 0 && (
                      <p className="text-sm text-ink-dim">{t.chat.withoutPlace(unplaced)}</p>
                    )}
                    {statusLine}
                  </>
                )}
              </div>
            </div>
          </>
        ) : (
          <div className="relative z-0 min-h-0 flex-1 overflow-y-auto px-4 sm:px-5">
            {isEmpty ? (
              <div className="flex h-full flex-col items-center justify-center gap-8">
                {examples}
              </div>
            ) : (
              <div className="mx-auto flex max-w-3xl flex-col gap-4 py-4">
                {messages.map((message, index) =>
                  message.role === "user" ? (
                    <p
                      key={index}
                      className="max-w-[85%] self-end whitespace-pre-wrap rounded-[22px] bg-muted px-4 py-2.5 text-lg leading-[1.45] text-text"
                    >
                      {message.content}
                    </p>
                  ) : (
                    assistantTurn(message, index, true)
                  ),
                )}
                {statusLine}
                <div ref={bottomRef} />
              </div>
            )}
          </div>
        )}
      </div>

      <div className="relative z-20 flex-shrink-0 border-t border-rule bg-chrome px-4 pb-[max(env(safe-area-inset-bottom),14px)] pt-3 sm:px-5">
        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send()}
          onStop={stop}
          isStreaming={isStreaming}
          accent="consumer"
          placeholder={t.chat.placeholder}
          transcribe={transcribeRecording}
          onTranscript={(text) =>
            setInput((current) => (current ? `${current} ${text}` : text))
          }
        />
      </div>
    </div>
  );
}

/** Cards shown a page at a time; the retriever sends up to 50 at once. */
const RESULTS_PAGE = 10;

/**
 * An answer's cards, ten first and the rest behind "show more". A list past two
 * pages is too long to browse, so it says how many there are and suggests
 * narrowing the search instead (owner, 2026-10-09).
 */
/**
 * A suggestion under an answer: show more, look further, share the location.
 * The same edge as the cards (owner, 2026-10-15; an amber line before).
 */
const CHIP = cn(
  "self-start rounded-full px-4 py-1.5 text-sm text-foreground transition-colors hover:bg-muted",
  EDGE,
);

export function ResultCards({
  events,
  capped,
  render,
}: {
  events: EventCard[];
  capped: boolean;
  render: (card: EventCard) => ReactNode;
}) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(RESULTS_PAGE);
  const left = events.length - shown;
  const total = capped ? `${events.length}+` : String(events.length);
  // No rail beside the cards (owner, 2026-10-15): their edges group them.
  return (
    <div className="flex flex-col gap-2">
      {events.slice(0, shown).map(render)}
      {events.length > 2 * RESULTS_PAGE && (
        <p className="text-sm text-ink-dim">{t.chat.manyResults(total)}</p>
      )}
      {left > 0 && (
        <button type="button" onClick={() => setShown((n) => n + RESULTS_PAGE)} className={CHIP}>
          {t.chat.showMore(Math.min(left, RESULTS_PAGE), total)}
        </button>
      )}
    </div>
  );
}

/** The next ring the reply offered, read off the answer's search context. */
export function widerKm(context?: Record<string, unknown>[]): number | null {
  const km = context?.[0]?.wider_km;
  return typeof km === "number" ? km : null;
}

/**
 * Under an answer that reached only a few km (the retriever sends `wider_km`
 * while it still offers the next ring): one tap asks for it, as the sentence
 * the chip shows, so the classifier reads a plain radius (owner, 2026-10-14).
 */
export function LookFurther({
  km,
  onAsk,
}: {
  km: number;
  onAsk: (sentence: string) => void;
}) {
  const { t } = useTranslation();
  const sentence = t.chat.lookFurther(km);
  return (
    <button type="button" onClick={() => onAsk(sentence)} className={CHIP}>
      {sentence}
    </button>
  );
}

/**
 * Offered under a reply that needed the asker's position and had none: one tap
 * asks the browser, and the same question goes again with the location. The
 * silent ask on page load is easy to miss or dismiss (owner, 2026-10-09).
 */
export function ShareLocation({
  onShared,
  label,
}: {
  onShared: (here: UserLocation) => void;
  label?: string;
}) {
  const { t } = useTranslation();
  const [denied, setDenied] = useState(false);
  if (!navigator.geolocation) return null;
  if (denied) return <p className="text-sm text-ink-dim">{t.chat.locationDenied}</p>;
  const ask = () =>
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => onShared({ latitude: coords.latitude, longitude: coords.longitude }),
      () => setDenied(true),
      { timeout: 8000 },
    );
  return (
    <button type="button" onClick={ask} className={CHIP}>
      {label ?? t.chat.shareLocation}
    </button>
  );
}

/**
 * Thumbs on an assistant turn (eval phase 1). The down is the informative
 * event: it posts immediately so an abandoned reason box still counts, and a
 * typed reason goes out as a second post for the same request_id. The up
 * posts once and stops — a stored positive label; only downs feed error
 * analysis.
 */
export function TurnFeedback({ requestId }: { requestId: string }) {
  const { t } = useTranslation();
  const [stage, setStage] = useState<"idle" | "asking" | "done">("idle");
  const [reason, setReason] = useState("");

  const down = () => {
    setStage("asking");
    sendFeedback(requestId, "down").catch(() => {
      setStage("idle");
      toast.error(t.chat.genericError);
    });
  };

  const up = () => {
    setStage("done");
    sendFeedback(requestId, "up").catch(() => {
      setStage("idle");
      toast.error(t.chat.genericError);
    });
  };

  const submit = () => {
    const text = reason.trim();
    setStage("done");
    if (text) sendFeedback(requestId, "down", text).catch(() => undefined);
  };

  if (stage === "done") {
    return (
      <p
        role="status"
        className="font-mono text-xs uppercase tracking-[0.1em] text-text-muted"
      >
        {t.chat.feedbackThanks}
      </p>
    );
  }

  if (stage === "asking") {
    return (
      <input
        autoFocus
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") submit();
        }}
        placeholder={t.chat.feedbackReasonPlaceholder}
        maxLength={2000}
        className="h-11 w-full max-w-sm rounded-full border border-rule bg-transparent px-3.5 text-base text-foreground placeholder:text-ink-dim focus:outline-none"
      />
    );
  }

  return (
    <div className="-ml-3.5 flex items-center self-start">
      <ThumbButton label={t.chat.feedbackUp} onClick={up}>
        <path d="M7 10v12" />
        <path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z" />
      </ThumbButton>
      <ThumbButton label={t.chat.feedbackDown} onClick={down}>
        <path d="M17 14V2" />
        <path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z" />
      </ThumbButton>
    </div>
  );
}

/** One 44px ghost pill per thumb; only the label, handler and paths differ. */
function ThumbButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <Button variant="ghost" size="icon" onClick={onClick} aria-label={label} title={label}>
      <svg
        className="h-4 w-4"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {children}
      </svg>
    </Button>
  );
}
