import type { EventDraft, FormExtracted, WalkState } from "@shared/protocol";
import { apiFetch } from "@/api/client";
import { readProtocolStream } from "@/api/sse";

/** One turn of the submission chat. The pusher reads who spoke and the words, nothing else. */
export interface SubmissionMessage {
  role: "user" | "assistant";
  content: string;
}

export interface SubmissionHandlers {
  onStatus?: (state: string) => void;
  /**
   * The whole frame, not its fields spread out: it already carries four things
   * and now carries corrections and doubts too, and a six-argument callback is
   * a place for two of them to end up swapped.
   */
  onForm?: (form: FormExtracted) => void;
  onWalk?: (walk: WalkState) => void;
  onDelta?: (text: string) => void;
  /** `code` is what the page words itself: `timeout`, `too_long`. */
  onError?: (error: { code: string; message: string }) => void;
}

/** The service refuses more (`MAX_MESSAGES`), and the gateway a bigger body
 *  (`PUSH_MAX_BYTES`). */
const MAX_MESSAGES = 200;
const MAX_BYTES = 200 * 1024;

/** What the page has open, sent up with each message: the draft set and the
 *  cursor, the one under it as the form shows it. One event is a set of one. */
export interface WalkEcho {
  drafts: EventDraft[];
  cursor: number;
}

/**
 * What goes up. Once a form is open it is the form that holds what was said, so
 * the oldest lines are left out until the rest fits: a long programme, sent
 * once, would otherwise stop every message after it. Before that nothing may be
 * left out in silence, because the events are read from all of it.
 */
function packed(messages: SubmissionMessage[], walk?: WalkEcho | null): string {
  let recent = messages.slice(-MAX_MESSAGES).map(({ role, content }) => ({ role, content }));
  const pack = () => JSON.stringify({ messages: recent, ...(walk ? { walk } : {}) });
  const tooBig = () => new TextEncoder().encode(pack()).length > MAX_BYTES;
  while (walk && recent.length > 1 && tooBig()) recent = recent.slice(1);
  return pack();
}

/**
 * One submission-chat turn against the pusher.
 *
 * The pusher is stateless: the whole conversation goes up every turn. Until a
 * form is open, extraction runs over all of it. Once one is, the form goes up
 * too (`walk`) and the newest message changes only the fields it speaks of.
 * Either way, text pulled out of a flyer or a recording only has to be appended
 * to `messages`.
 *
 * A turn that recognized several events starts a walk — the server hands the
 * whole draft set back in walk.state, and we echo it with the cursor.
 */
export async function streamSubmission(
  messages: SubmissionMessage[],
  options: {
    signal?: AbortSignal;
    handlers?: SubmissionHandlers;
    walk?: WalkEcho | null;
  } = {},
): Promise<void> {
  const { signal, handlers = {}, walk } = options;

  const response = await apiFetch("/api/push/chat/stream", {
    method: "POST",
    signal,
    body: packed(messages, walk),
  });

  for await (const frame of readProtocolStream(response)) {
    switch (frame.event) {
      case "status":
        handlers.onStatus?.(frame.data.state);
        break;
      case "form.extracted":
        handlers.onForm?.(frame.data);
        break;
      case "walk.state":
        handlers.onWalk?.(frame.data);
        break;
      case "message.delta":
        handlers.onDelta?.(frame.data.text);
        break;
      case "error":
        handlers.onError?.(frame.data);
        break;
      default:
        break;
    }
  }
}

export interface SavedEvent {
  success: boolean;
  event_id: string;
  event_name: string;
  artist?: string | null;
  venue?: string | null;
  city?: string | null;
  warnings?: string[];
}

/**
 * Publish the completed draft. The service does dedup, geocoding and the
 * embedding calculations on the way into the graph — the client never computes
 * an embedding or writes Cypher.
 *
 * `venueUid` is the graph venue the form picked from the lookup. It travels
 * beside the draft, never on it: drafts round-trip through an LLM mid-walk,
 * and the writer must be able to trust that a uid was a human's pick.
 *
 * Posted to /api/publish rather than straight at the pusher: the gateway
 * forwards the same body and then records what the write created against the
 * promoter's organization, bootstrapping one if they have none. Publishing
 * without that hop leaves a promoter not owning their own event, and nothing
 * afterwards knows it was theirs.
 */
export async function saveEvent(
  draft: EventDraft,
  venueUid?: string | null,
  orgId?: string | null,
): Promise<SavedEvent> {
  const response = await apiFetch("/api/publish", {
    method: "POST",
    body: JSON.stringify({
      draft,
      ...(venueUid ? { venue_uid: venueUid } : {}),
      // Named rather than inferred. The gateway's fallback is the first seat it
      // reads, which for anybody in two organizations filed the event wherever
      // the query happened to land — and /pro/org lists events per organization,
      // so they simply were not there.
      ...(orgId ? { org_id: orgId } : {}),
    }),
  });
  return (await response.json()) as SavedEvent;
}

/** What the gateway answers an edit with — the writer's UpdateResult. */
export interface EditResult {
  status: string;
  uid: string | null;
  /** Per-field {old, new} delta — only what actually changed. */
  changed: Record<string, { old: unknown; new: unknown }>;
  warnings: string[];
  message: string;
}

/** The three records an organisation can hold, as the gateway's route plurals. */
export type EditablePlural = "events" | "venues" | "artists";

/**
 * PATCH one record the organisation holds. `fields` carries ONLY what changed —
 * the writer is PATCH-semantics (an explicit null clears), so sending untouched
 * fields would file phantom deltas into the audit log. One function for the
 * three kinds: the gateway's edit routes differ only in the plural.
 */
export async function editEntity(
  plural: EditablePlural,
  uid: string,
  fields: Record<string, unknown>,
): Promise<EditResult> {
  const response = await apiFetch(`/api/${plural}/${encodeURIComponent(uid)}`, {
    method: "PATCH",
    body: JSON.stringify({ fields }),
  });
  return (await response.json()) as EditResult;
}
