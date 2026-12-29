import type { EventCard } from "@shared/protocol";
import { apiFetch } from "@/api/client";
import type { UserProfile } from "@/api/profile";
import { readProtocolStream, type ProtocolFrame } from "@/api/sse";

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  /** The page's own words, not a model's: only these may carry a link. */
  notice?: boolean;
  /** Cards that arrived with this answer (assistant turns only). */
  events?: EventCard[];
  /** The search hit its fetch limit: there are more than `events`. */
  capped?: boolean;
  /** The question needs the asker's position and none was shared. */
  needsLocation?: boolean;
  /** What this answer searched for, sent back with the next question so a
   * follow-up keeps what it does not change (assistant turns only). */
  context?: Record<string, unknown>[];
  /** The uids this answer showed, sent back so "other ones?" leaves them out
   * (assistant turns only). */
  shown?: string[];
  /** The gateway's x-request-id for the turn that produced this answer —
   * the join key for feedback (assistant turns only, set once done). */
  requestId?: string;
}

export interface UserLocation {
  latitude: number;
  longitude: number;
  city?: string;
}

export interface StreamHandlers {
  onStatus?: (state: string) => void;
  onEvents?: (events: EventCard[], capped: boolean) => void;
  onContext?: (searches: Record<string, unknown>[], shown: string[]) => void;
  onDelta?: (text: string) => void;
  /** The failure's code: the caller words it, the server's message is English. */
  onError?: (code: string) => void;
}

/** How much of the conversation goes with a question: every message is paid for
 * again by each model call of the turn (docs/plans/done/chat-and-voice-limits.md). */
const SENT_MESSAGES = 20;

/** The last messages, opening with a question: a cut that lands on an answer
 * leaves that answer out, so no model reads a conversation that starts mid-way. */
function recent(messages: ChatMessage[]): ChatMessage[] {
  const last = messages.slice(-SENT_MESSAGES);
  return last.slice(Math.max(0, last.findIndex((m) => m.role === "user")));
}

/** The reader's IANA zone, or null where Intl cannot name one. */
function browserTimezone(): string | null {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch {
    return null;
  }
}

/**
 * One chat turn against the retriever, through the gateway.
 *
 * `events.result` always precedes the first prose delta, so the UI can render
 * cards before the composer finishes talking about them.
 */
export async function streamChat(
  messages: ChatMessage[],
  options: {
    location?: UserLocation | null;
    /** The signed-in user's places and likes, read by the retriever; null when
     * signed out or the row has not loaded yet (docs/plans/done/user-places.md). */
    profile?: UserProfile | null;
    /** The page's language: the reply's when the message has none of its own,
     * a bare "Coldplay" for one. */
    language?: string;
    signal?: AbortSignal;
    handlers?: StreamHandlers;
  } = {},
): Promise<string | null> {
  const { location, profile, language, signal, handlers = {} } = options;
  const session = chatSession();

  const response = await apiFetch("/api/chat/stream", {
    method: "POST",
    signal,
    // A header, not a body field: the gateway checks it once and logs only the
    // checked value beside the turn.
    headers: session ? { "x-session-id": session } : undefined,
    body: JSON.stringify({
      messages: recent(messages).map(({ role, content }) => ({ role, content })),
      location: location ?? null,
      profile: profile ?? null,
      // "tonight" has to be resolved against the asker's clock, not the
      // server's. Sent every turn because it is free and a laptop crossing a
      // border between turns is exactly the case that would otherwise be wrong.
      timezone: browserTimezone(),
      language: language ?? null,
      // The latest search, so "and next month?" keeps the town. A thank-you in
      // between has no search of its own and does not reset it.
      previous: [...messages].reverse().find((m) => m.role === "assistant" && m.context)?.context ?? null,
      // What that answer showed, so "other ones?" can leave them out.
      shown: [...messages].reverse().find((m) => m.role === "assistant" && m.context)?.shown ?? null,
    }),
  });

  for await (const frame of readProtocolStream(response)) {
    dispatch(frame, handlers);
  }
  return response.headers.get("x-request-id");
}

/**
 * Thumbs-down on an assistant turn. The click fires immediately with no
 * reason — abandoning the reason box must not lose the signal — and a typed
 * reason arrives as a second post for the same request_id. Server-side, the
 * id joins the full conversation (conversation_logs) and the answer
 * (eval_records).
 */
export async function sendFeedback(
  requestId: string,
  rating: "up" | "down",
  reason?: string,
): Promise<void> {
  await apiFetch("/api/chat/feedback", {
    method: "POST",
    body: JSON.stringify({ request_id: requestId, reason: reason ?? null, rating }),
  });
}

function dispatch(frame: ProtocolFrame, handlers: StreamHandlers): void {
  switch (frame.event) {
    case "status":
      handlers.onStatus?.(frame.data.state);
      break;
    case "events.result":
      handlers.onEvents?.(frame.data.events, frame.data.capped ?? false);
      break;
    case "search.context":
      handlers.onContext?.(frame.data.searches, frame.data.shown ?? []);
      break;
    case "message.delta":
      handlers.onDelta?.(frame.data.text);
      break;
    case "error":
      handlers.onError?.(frame.data.code);
      break;
    default:
      // form.extracted belongs to the pusher flow; done needs no handling —
      // the stream ending is the signal.
      break;
  }
}

const LOCATION_KEY = "laiive-location";

/**
 * The last shared position outlives the visit, so the next one starts knowing
 * where the user is (owner, 2026-10-10). A live position or a new share replaces
 * it. Kept to three decimals (about 100 m): enough for a km search, less exact
 * than the device's fix.
 */
export function rememberLocation({ latitude, longitude }: UserLocation): UserLocation {
  const here = {
    latitude: Math.round(latitude * 1000) / 1000,
    longitude: Math.round(longitude * 1000) / 1000,
  };
  try {
    localStorage.setItem(LOCATION_KEY, JSON.stringify(here));
  } catch {
    // Private mode or blocked storage: the location still holds for this visit.
  }
  return here;
}

export function storedLocation(): UserLocation | null {
  try {
    const here = JSON.parse(localStorage.getItem(LOCATION_KEY) ?? "null");
    return typeof here?.latitude === "number" && typeof here?.longitude === "number"
      ? here
      : null;
  } catch {
    return null;
  }
}

const MESSAGES_KEY = "laiive-chat";

/**
 * The conversation, kept for this tab (owner, 2026-10-31): a trip to the menu
 * unmounts the chat, and a reload starts the page again. sessionStorage, not
 * localStorage: closing the tab ends it, so a "tonight" answer never comes
 * back days later.
 */
export function storedMessages(): ChatMessage[] {
  try {
    const messages = JSON.parse(sessionStorage.getItem(MESSAGES_KEY) ?? "[]");
    return Array.isArray(messages) ? messages : [];
  } catch {
    return [];
  }
}

export function rememberMessages(messages: ChatMessage[]): void {
  try {
    sessionStorage.setItem(MESSAGES_KEY, JSON.stringify(messages));
  } catch {
    // Full or blocked storage: the chat still holds until the page goes.
  }
}

const SESSION_KEY = "laiive-chat-session";
let sessionInMemory: string | null = null;

const mintSession = (): string | null =>
  typeof crypto?.randomUUID === "function" ? crypto.randomUUID() : null;

/**
 * The conversation's id (docs/plans/done/evals-and-monitoring.md, "Session id"): a
 * random uuid, minted on the first message and kept beside `laiive-chat`, so it
 * lives exactly as long as the conversation: a reload keeps it, closing the tab
 * ends it. It joins the turns of one chat in the logs and the traces; no IP, no
 * device, never in a URL. A "new chat" button, if one comes, must drop this key
 * with the messages. Null where the browser cannot mint one (no secure context).
 */
export function chatSession(): string | null {
  try {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = mintSession();
      if (id) sessionStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch {
    // Full or blocked storage: the id holds until the page goes, like the chat.
    sessionInMemory ??= mintSession();
    return sessionInMemory;
  }
}

/** The chat's two shapes of the same answer: cards, or a map with the answer under it. */
export type View = "list" | "map";
const VIEW_KEY = "laiive-view";

/** The view the reader last chose, kept like the location: a map person stays on the map. */
export function storedView(): View {
  try {
    return localStorage.getItem(VIEW_KEY) === "map" ? "map" : "list";
  } catch {
    return "list";
  }
}

export function rememberView(view: View): View {
  try {
    localStorage.setItem(VIEW_KEY, view);
  } catch {
    // Private mode or blocked storage: the choice still holds for this visit.
  }
  return view;
}
