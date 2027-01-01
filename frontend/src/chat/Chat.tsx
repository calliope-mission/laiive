import type { EventCard } from "@shared/protocol";
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import {
  rememberLocation,
  rememberMessages,
  rememberView,
  sendFeedback,
  storedLocation,
  storedMessages,
  storedView,
  streamChat,
  type ChatMessage,
  type UserLocation,
  type View,
} from "@/chat/api/chat";
import { transcribe as transcribeRecording } from "@/chat/api/transcribe";
import { useProfile } from "@/api/profile";
import { fetchEventsByUid, useSavedUids, useToggleSaved } from "@/api/savedEvents";
import { AppHeader } from "@/components/AppHeader";
import { Composer } from "@/components/Composer";
import { Button } from "@/components/ui/Button";
import { EventCardView, isVerified } from "@/components/EventCardView";
import { FollowUps } from "@/chat/FollowUps";
import { followUps } from "@/chat/followUpRules";
import { GenreChips } from "@/chat/GenreChips";
import { Markdown } from "@/components/Markdown";
import { PrivacyLink } from "@/components/PrivacyLink";
import { ViewSwitch } from "@/chat/ViewSwitch";
import { useAuth } from "@/components/AuthProvider";
import { claimTarget } from "@/lib/claimTarget";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { LINK } from "@/lib/link";
import { dedupeEvents, formatDay } from "@/lib/eventText";
import { genreFamily, type GenreFamily } from "@/lib/genreFamily";
import { familiesOf, placeable } from "@/chat/mapFeatures";
import { useVisibleViewport } from "@/chat/useVisibleViewport";

/**
 * Loaded on the first tap of the map toggle: MapLibre is bigger than the rest
 * of the app, and most visits never open it.
 */
const MapView = lazy(() =>
  import("@/chat/MapView").then((m) => ({ default: m.MapView })),
);

/** One array for "no events", so the map's effect does not fire on every render. */
const NONE: EventCard[] = [];

/**
 * Scrolls the chat's own box, and only it, until `target` sits at an edge of
 * it. `scrollIntoView` also scrolls every ancestor, the page included: with
 * its default edge it pushed the conversation up under the map, and on a phone
 * it could take the header off the screen (owner, 2026-12-25).
 */
function scrollBox(
  box: HTMLElement | null,
  target: Element | null,
  edge: "start" | "end" | "nearest",
) {
  if (!box || !target) return;
  const frame = box.getBoundingClientRect();
  const rect = target.getBoundingClientRect();
  // How far the target's top and bottom are past the box's own.
  const above = rect.top - frame.top;
  const below = rect.bottom - frame.bottom;
  const nearest = above < 0 ? above : below > 0 ? Math.min(below, above) : 0;
  const top = edge === "start" ? above : edge === "end" ? below : nearest;
  // jsdom has no scrollBy.
  if (top) box.scrollBy?.({ top, behavior: "smooth" });
}

export default function Chat() {
  const { t, language } = useTranslation();
  useVisibleViewport();

  // Pipeline states the retriever emits, worded for humans.
  const statusLabel: Record<string, string> = {
    classifying: t.chat.statusReading,
    searching: t.chat.statusSearching,
    composing: t.chat.statusWriting,
  };
  const { user, role } = useAuth();
  // The places and likes the chat keeps in mind (docs/plans/done/user-places.md); sent
  // with every message, nothing until the row has loaded.
  const { data: profile } = useProfile(user?.id);

  // A shared link — EventCardView's shareLink — opens on its card.
  const { search } = useLocation();
  const sharedUid = new URLSearchParams(search).get("event");

  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>(storedMessages);
  useEffect(() => rememberMessages(messages), [messages]);
  const [status, setStatus] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [location, setLocation] = useState<UserLocation | null>(storedLocation);
  // Hands back the rounded position, the only one that may leave the browser.
  const remember = (here: UserLocation) => {
    const rounded = rememberLocation(here);
    setLocation(rounded);
    return rounded;
  };
  const abortRef = useRef<AbortController | null>(null);
  const [view, setView] = useState<View>(storedView);
  // The families the genre chips hid from the map and the cards (spec §5);
  // the next question shows everything again.
  const [hidden, setHidden] = useState<Set<GenreFamily>>(() => new Set());
  // The one open card (spec §5: one at a time); the next question closes it.
  const [openUid, setOpenUid] = useState<string | null>(null);

  // One query for every card on the page rather than one per card, which
  // is why EventCardView takes the state as a prop instead of reading it.
  const { data: savedUids } = useSavedUids(user?.id);
  const savedSet = useMemo(() => new Set(savedUids ?? []), [savedUids]);
  const toggleSaved = useToggleSaved(user?.id);
  const bottomRef = useRef<HTMLDivElement>(null);
  // The box the conversation scrolls in: the list's, or the one under the map.
  const scrollerRef = useRef<HTMLDivElement>(null);

  // The end of the conversation at the bottom of its box, so the last lines
  // are the ones on screen.
  useEffect(() => {
    scrollBox(scrollerRef.current, bottomRef.current, "end");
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
  const visible = useMemo(
    () => (hidden.size ? mapEvents.filter((e) => !hidden.has(genreFamily(e.genres))) : mapEvents),
    [mapEvents, hidden],
  );
  const unplaced = visible.length - placeable(visible).length;
  const toggleFamily = (family: GenreFamily) =>
    setHidden((prev) => {
      const next = new Set(prev);
      if (!next.delete(family)) next.add(family);
      return next;
    });

  const changeView = (next: View) => setView(rememberView(next));

  // Under the map, the nights of the tapped point and nothing before a tap
  // (owner, 2026-10-25): the map is the answer, the list is one point's
  // detail. A new answer clears it.
  const [picked, setPicked] = useState<EventCard[] | null>(null);
  useEffect(() => setPicked(null), [mapTurn]);

  // Opening a card brings it into view: in map mode to the top of the list,
  // so its header sits right under the map (owner, 2026-10-25), or as near
  // the top as the end of the list lets it; in list mode only as far as needed.
  const scrollToRef = useRef<string | null>(null);
  const show = (uid: string) => {
    setOpenUid(uid);
    scrollToRef.current = uid;
  };
  // After the render that put the open card in the DOM: on the map a tapped
  // night may be new to the list, so a frame later was too early.
  useEffect(() => {
    const uid = scrollToRef.current;
    if (!uid) return;
    scrollToRef.current = null;
    scrollBox(
      scrollerRef.current,
      document.getElementById(`event-${uid}`),
      view === "map" ? "start" : "nearest",
    );
  });
  // A tap on a point: its nights become the list under the map. One night
  // opens; several stay closed, a list to pick from (owner, 2026-10-25). Either
  // way the list comes up under the map: it sits below the conversation, which
  // can fill the box by itself.
  const pick = (stack: EventCard[]) => {
    setPicked(stack);
    const only = stack.length === 1 ? stack[0] : undefined;
    if (only) show(only.uid);
    else {
      setOpenUid(null);
      scrollToRef.current = stack[0]?.uid ?? null;
    }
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
    setHidden(new Set());
    setOpenUid(null);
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

    const failureText: Record<string, string> = {
      graph_unavailable: t.chat.graphUnavailable,
      question_unread: t.chat.questionUnread,
      reply_failed: t.chat.replyFailed,
    };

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
        profile: profile
          ? {
              home_place: profile.home_place,
              usual_places: profile.usual_places,
              interests: profile.interests,
            }
          : null,
        language,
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
            // One card per night before anything draws them (owner, 2026-10-15).
            cards = dedupeEvents(events);
            capped = more;
            started = true;
            setMessages((prev) => [
              ...prev,
              { role: "assistant", content: "", events: cards, capped, needsLocation, context, shown },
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
          onError: (code) => {
            // A failure is said in the chat, in the reader's language: a toast
            // vanishes, and the server's English message is not theirs. It goes
            // under the cards and words already there: those still stand.
            const said = failureText[code] ?? t.chat.genericError;
            answer = answer ? `${answer}\n\n${said}` : said;
            if (started) {
              upsert();
              return;
            }
            started = true;
            setMessages((prev) => [...prev, { role: "assistant", content: answer }]);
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
    if (isDailyLimit(error)) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", notice: true, content: user ? t.chat.dailyLimit : t.chat.dailyLimitAnon },
      ]);
      return;
    }
    if (error instanceof ApiError && error.status === 429) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          notice: true,
          content: user ? t.chat.rateLimited : t.chat.rateLimitedAnon,
        },
      ]);
      return;
    }
    if (error instanceof ApiError && error.status === 401) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", notice: true, content: t.chat.sessionExpired },
      ]);
      return;
    }
    toast.error(error instanceof Error ? error.message : t.chat.genericError);
  };

  const isEmpty = messages.length === 0 && !status;
  const lastIndex = messages.length - 1;
  const last = messages[lastIndex];
  // What to ask next, offered once the last answer is whole: its id arrives
  // when the stream ends, and the next question takes the row away.
  const suggestions = useMemo(
    () => (!isStreaming && last?.requestId ? followUps(last, new Date()) : []),
    [isStreaming, last],
  );

  // `others` is the answer the card belongs to, for its "also nearby" rows.
  const eventCard = (card: EventCard, others: EventCard[]) => (
    <EventCardView
      key={card.uid}
      card={card}
      language={language}
      open={openUid === card.uid}
      onToggle={() => (openUid === card.uid ? setOpenUid(null) : show(card.uid))}
      others={others}
      onOpen={show}
      saved={savedSet.has(card.uid)}
      claimTo={claimTarget(Boolean(user), role)}
      // No control at all when signed out, rather than a pill
      // that breaks its promise once per card.
      onToggleSave={user ? (uid, next) => toggleSaved.mutate({ uid, next }) : undefined}
    />
  );

  /**
   * An assistant turn (spec §4): the answer at 17px, the count, the cards
   * (the list only; on the map they are the points), then what hangs under it.
   * The map's sheet shows every turn, without the cards.
   */
  const assistantTurn = (message: ChatMessage, index: number, withCards: boolean) => (
    <div key={index} className="flex flex-col gap-3.5">
      {message.content && (
        <Markdown
          text={message.content}
          links={message.notice}
          className="whitespace-pre-wrap text-md leading-[1.45] text-foreground"
        />
      )}
      {withCards && message.events && message.events.length > 0 && (
        <>
          <p className="flex min-h-11 items-center text-[14px] text-text-muted">
            {t.chat.resultCount(
              message.capped ? `${message.events.length}+` : String(message.events.length),
            )}
          </p>
          <ResultCards
            events={verifiedFirst(message.events, language)}
            capped={Boolean(message.capped)}
            render={(page) => page.map((card) => eventCard(card, message.events ?? NONE))}
          />
        </>
      )}
      {turnExtras(message, index)}
    </div>
  );

  /** What hangs under an answer: the location ask, look further, the thumbs. On the map too (owner, 2026-10-24). */
  const turnExtras = (message: ChatMessage, index: number) => (
    <>
      {message.needsLocation && message.requestId && !location && index === lastIndex && (
        <ShareLocation
          onShared={(here) => void send(messages[index - 1]?.content, remember(here))}
        />
      )}
      {!message.needsLocation && !location && index === offerAt && (
        <ShareLocation onShared={remember} />
      )}
      {index === lastIndex && widerKm(message.context) !== null && (
        <LookFurther
          km={widerKm(message.context) as number}
          onAsk={(sentence) => void send(sentence)}
        />
      )}
      {message.requestId && <TurnFeedback requestId={message.requestId} />}
    </>
  );

  /** Every turn: the reader's bubbles and the answers, with their cards in the list only. */
  const conversation = (withCards: boolean) =>
    messages.map((message, index) =>
      message.role === "user" ? (
        <p
          key={index}
          className="max-w-[85%] self-end whitespace-pre-wrap rounded-[22px] bg-bubble px-4 py-2.5 text-[16px] leading-[1.45] text-on-bubble"
        >
          {message.content}
        </p>
      ) : (
        assistantTurn(message, index, withCards)
      ),
    );

  /* Real queries, sent verbatim. An empty chat gives no clue what it
     will understand, and a promoter's event is only found if somebody asks
     in a shape that reaches it. Filled pills like the action chips, so they
     read as buttons, and no `lowercase`: the city names keep their capitals
     (owner, 2026-10-16; the pink outline, lowercase, before). */
  const examples = (
    <div className="flex max-w-md flex-wrap justify-center gap-2">
      {t.chat.examples.map((example) => (
        <button
          key={example}
          type="button"
          onClick={() => void send(example)}
          className="inline-flex min-h-11 items-center rounded-pill bg-pill px-4 text-md leading-tight text-text transition-colors hover:bg-muted"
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
    // Fixed to the part of the screen the reader can see (useVisibleViewport),
    // so neither a scroll of the page nor a phone's keyboard moves the header.
    <div className="fixed inset-x-0 top-[var(--vv-top,0px)] flex h-[var(--vv-h,100dvh)] flex-col overflow-hidden bg-background">
      {/* The app header (mark, saved, account) with the List/Map switch: the
          map is the same answer drawn differently (owner, 2026-10-26; the
          switch sat on the results row and over the map before). */}
      <AppHeader>
        <ViewSwitch view={view} onChange={changeView} />
      </AppHeader>

      <div className="relative flex min-h-0 flex-1 flex-col">
        {isEmpty && view === "list" && (
          /* The grey wordmark behind the empty chat.
             Its geometry was measured off the last frame of the opening film
             (since removed), in a 1080x1080 viewBox with a `meet` fit: ink from x 192 to 876, baseline at
             y 441, cap height 232, stable between luminance thresholds 40 and
             60 so that is the letters and not their glow.

             Bebas sits its caps at 0.70em, so 232/0.70 gives the 330. The 16.4
             of tracking is 0.0497em, a hair over the 0.04em brand.md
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
            {/* The map (spec §5): straight down to the cards, with only the
                genre chips over it. 384px where there is room, and never more
                than 45% of the space, so the chat under it keeps the larger
                half on a phone (owner, 2026-12-25; a fixed 384px left it
                144px, or none with the keyboard up). */}
            <div className="relative h-[min(384px,45%)] flex-none bg-map-base [background-image:var(--map-wash)]">
              <Suspense fallback={<div className="h-full w-full" />}>
                <MapView
                  events={visible}
                  position={location}
                  selectedUid={openUid}
                  onSelect={pick}
                  className="h-full w-full"
                />
              </Suspense>
              <GenreChips families={families} hidden={hidden} onToggle={toggleFamily} />
            </div>
            {/* The tapped point's nights as date-rail cards, a line asking for
                the tap before one, then what hangs under the answer. */}
            <div
              ref={scrollerRef}
              className="relative z-10 min-h-0 flex-1 overflow-y-auto bg-background px-3"
            >
              {/* No empty room after the last line (owner, 2026-12-25: under
                  the map there is the chat, never a black box). Half a screen
                  of padding sat here so the last card could scroll up to the
                  map, and it let the whole conversation scroll out of sight.
                  A card too short to reach the top is in full view anyway. */}
              <div className="mx-auto flex max-w-3xl flex-col gap-2 pt-3">
                {isEmpty ? (
                  <div className="flex justify-center py-2">{examples}</div>
                ) : (
                  <>
                    {/* The chat under the map too, without its cards: the
                        points are the cards (owner, 2026-11-06; only the tap
                        ask and the extras were here from 2026-10-25). */}
                    {conversation(false)}
                    {statusLine}
                    {picked ? (
                      picked
                        .filter((card) => visible.includes(card))
                        .map((card) => eventCard(card, visible))
                    ) : (
                      last?.role === "assistant" && (
                        <p className="pt-1 text-md text-ink-dim">{t.map.tapPoint}</p>
                      )
                    )}
                    {unplaced > 0 && (
                      <p className="pt-1 text-md text-ink-dim">{t.chat.withoutPlace(unplaced)}</p>
                    )}
                    {/* The end marker is the bottom padding too, as in the list. */}
                    <div ref={bottomRef} className="h-2 flex-none" />
                  </>
                )}
              </div>
            </div>
          </>
        ) : (
          <div ref={scrollerRef} className="relative z-0 min-h-0 flex-1 overflow-y-auto px-4 sm:px-5">
            {isEmpty ? (
              <div className="flex h-full flex-col items-center justify-center gap-8">
                {examples}
                {/* Under the chips, for whoever is not a promoter: the one line
                    of the consumer chat that speaks to the other side. The
                    owner's words (2026-10-16); /promote says how it works. */}
                <div className="flex flex-col items-center gap-1">
                  {role !== "pro" && role !== "admin" && (
                    <p className="max-w-sm text-center text-md leading-[1.4] text-text-muted">
                      {t.chat.promoteAsk}{" "}
                      <Link to="/promote" className={cn("inline-flex min-h-11 items-center", LINK)}>
                        {t.chat.promoteCta}
                      </Link>
                    </p>
                  )}
                  <PrivacyLink />
                </div>
              </div>
            ) : (
              <div className="mx-auto flex max-w-3xl flex-col gap-3.5 pt-4">
                {conversation(true)}
                {statusLine}
                {/* The end marker is the bottom padding too, so scrolling to
                    it leaves that room under the last line. */}
                <div ref={bottomRef} className="h-4 flex-none" />
              </div>
            )}
          </div>
        )}
      </div>

      <div className="relative z-20 flex-shrink-0 border-t border-rule bg-chrome px-4 pb-[max(env(safe-area-inset-bottom),14px)] pt-3 sm:px-5">
        <FollowUps items={suggestions} onAsk={(sentence) => void send(sentence)} />
        <Composer
          value={input}
          onChange={setInput}
          onSend={() => void send()}
          onStop={stop}
          isStreaming={isStreaming}
          accent="consumer"
          placeholder={t.chat.placeholder}
          transcribe={async (recording) => {
            try {
              return await transcribeRecording(recording);
            } catch (error) {
              // The mic shows the message of whatever it catches.
              if (!isDailyLimit(error)) throw error;
              throw new Error(user ? t.voice.dailyLimit : t.voice.dailyLimitAnon);
            }
          }}
          // Voice is paid by the second; the retriever keeps the first 90.
          maxRecordingSeconds={60}
          // Spoken, then sent: a second of quiet ends the recording and the
          // transcript is the message (owner, 2026-12-23). `send` refuses while
          // a reply streams, so there the words wait in the field.
          silenceSeconds={1}
          onTranscript={(text) => {
            const message = input.trim() ? `${input.trim()} ${text}` : text;
            if (isStreaming) setInput(message);
            else void send(message);
          }}
        />
      </div>
    </div>
  );
}

/** The day's ceiling, not the per-minute quota: waiting a minute does not help. */
const isDailyLimit = (error: unknown): boolean =>
  error instanceof ApiError && error.code === "daily_limit";

/** Cards shown a page at a time; the retriever sends up to 50 at once. */
const RESULTS_PAGE = 10;

/**
 * An answer's cards, ten first and the rest behind "show more". A list past two
 * pages is too long to browse, so it says how many there are and suggests
 * narrowing the search instead (owner, 2026-10-09).
 */
/**
 * Two kinds of chip (owner, 2026-10-15). A question chip asks something and
 * wears the pink outline: "look further". An action chip does something and
 * is a filled secondary pill, 44px tall: show more, use my location. Both
 * lowercase. The welcome's example questions wore the outline until
 * 2026-10-16; they are filled pills now, with their city names capitalised
 * (see `examples` in Chat).
 */
// The question chip's outline: the pink at 80%, 0.8px.
const EDGE = "border-[0.8px] border-pink/80";
const ASK = cn("rounded-pill lowercase text-text transition-colors hover:bg-muted", EDGE);
const ACT =
  "inline-flex h-11 items-center gap-1.5 self-start rounded-pill bg-pill px-4 text-md lowercase " +
  "text-text transition-colors hover:bg-muted";
const LOOK = cn(ASK, "self-start px-4 py-1.5 text-md");

export function ResultCards({
  events,
  capped,
  render,
}: {
  events: EventCard[];
  capped: boolean;
  /** Draws the page of cards shown so far, as one list. */
  render: (events: EventCard[]) => ReactNode;
}) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(RESULTS_PAGE);
  const left = events.length - shown;
  const total = capped ? `${events.length}+` : String(events.length);
  return (
    <div className="flex flex-col gap-2">
      {render(events.slice(0, shown))}
      {events.length > 2 * RESULTS_PAGE && (
        <p className="text-md text-ink-dim">{t.chat.manyResults(total)}</p>
      )}
      {left > 0 && (
        <button type="button" onClick={() => setShown((n) => n + RESULTS_PAGE)} className={ACT}>
          {t.chat.showMore(Math.min(left, RESULTS_PAGE))}
        </button>
      )}
    </div>
  );
}

/**
 * The answer's nights in its order, but inside a day the verified ones first,
 * the rest in the time order the retriever sent (owner, 2026-10-26). A day is
 * a run of consecutive nights on it. Per day, not per list: the retriever's
 * date order and its cap decide which nights are here.
 */
export function verifiedFirst(events: EventCard[], language: string): EventCard[] {
  const days: { day: string | null; events: EventCard[] }[] = [];
  for (const event of events) {
    const day = formatDay(event.start_at, language, event.timezone);
    const last = days[days.length - 1];
    if (last && last.day === day) last.events.push(event);
    else days.push({ day, events: [event] });
  }
  return days.flatMap(({ events: run }) =>
    run.sort((a, b) => Number(isVerified(b)) - Number(isVerified(a))),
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
    <button type="button" onClick={() => onAsk(sentence)} className={LOOK}>
      {sentence}
    </button>
  );
}

/**
 * Offered under a reply that needed the asker's position and had none: one tap
 * asks the browser, and the same question goes again with the location. The
 * silent ask on page load is easy to miss or dismiss (owner, 2026-10-09).
 */
export function ShareLocation({ onShared }: { onShared: (here: UserLocation) => void }) {
  const { t } = useTranslation();
  const [denied, setDenied] = useState(false);
  if (!navigator.geolocation) return null;
  if (denied) return <p className="text-md text-ink-dim">{t.chat.locationDenied}</p>;
  const ask = () =>
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => onShared({ latitude: coords.latitude, longitude: coords.longitude }),
      () => setDenied(true),
      { timeout: 8000 },
    );
  return (
    <button type="button" onClick={ask} className={ACT}>
      {/* A pin, drawn here: the brand sprite has none. */}
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-4 w-4"
        aria-hidden="true"
      >
        <path d="M12 21s-6-5.3-6-11a6 6 0 0 1 12 0c0 5.7-6 11-6 11Z" />
        <circle cx="12" cy="10" r="2.3" />
      </svg>
      {t.chat.shareLocation}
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
