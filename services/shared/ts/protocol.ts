/**
 * TS mirror of laiive_shared/protocol.py + cards.py.
 * Field names are the JSON wire names (snake_case) — do not camelCase them.
 * tests/test_ts_contract.py diffs these interfaces against the pydantic
 * models; a field added on one side only fails CI.
 */

export const SSE_EVENTS = [
  "message.delta",
  "events.result",
  "form.extracted",
  "walk.state",
  "search.context",
  "status",
  "error",
  "done",
] as const;

export type SSEEventName = (typeof SSE_EVENTS)[number];

export interface EventCard {
  uid: string;
  name: string;
  artists: string[];
  venue?: string | null;
  // The venue's graph identity and address — what the ownership screens
  // reference. Null on rows read by paths that do not select them.
  venue_uid?: string | null;
  venue_address?: string | null;
  venue_type?: string | null;
  city?: string | null;
  start_at?: string | null;
  // IANA zone of the venue, so the card prints the time at the door rather
  // than on the reader's clock. Empty or null is a row written before the
  // writer resolved zones, whose start_at is UTC by default.
  timezone?: string | null;
  price_min?: number | null;
  price_max?: number | null;
  price_currency?: string | null;
  description?: string | null;
  ticket_url?: string | null;
  lat?: number | null;
  lng?: number | null;
  source: string;
  // The page a discovered event was read off, and its host. Empty or null on a
  // promoter submission and on rows written before the writer carried it.
  source_url?: string | null;
  source_domain?: string | null;
  distance_km?: number | null;
  // false when the listing gave a date and no time: start_at's 00:00 is a
  // default, so the card must show the day without an hour.
  start_time_known?: boolean | null;
  // 'venue' | 'city_centroid' | null -- how precisely lat/lng locates the
  // event. A centroid means "somewhere in this city", so the map must not
  // draw it as a street address.
  geocode_precision?: string | null;
  // true once an organization's verified claim stamped the graph node — the
  // card treats it as vouched, like a promoter's own submission.
  claimed?: boolean;
  // Genre slugs ("indie-rock"): the event's own, else its artists'.
  genres?: string[];
  // What kind of night ("tribute", "dj-set"), or null when not stated.
  format?: string | null;
  // The festival, celebration or convention the night is part of, by name.
  group?: string | null;
}

// GET /api/venues — one venue in a lookup answer, enough to pick it and
// prefill the event form.
export interface VenueHit {
  uid: string;
  name: string;
  venue_type?: string | null;
  address?: string | null;
  city?: string | null;
  // The owner-editable facts (Phase E).
  capacity?: number | null;
  description?: string | null;
  // The owner's photo: a public URL in our storage bucket, or null.
  image_url?: string | null;
}

export interface VenueLookupResult {
  venues: VenueHit[];
}

// GET /api/artists
export interface ArtistHit {
  uid: string;
  name: string;
  genres: string[];
  // BASED_IN city and the owner-written description (Phase E).
  city?: string | null;
  description?: string | null;
  image_url?: string | null;
}

export interface ArtistLookupResult {
  artists: ArtistHit[];
}

/** The festival, celebration or convention a night is part of. */
export interface EventGroupDraft {
  name: string;
  kind?: string | null;
  aliases?: string[];
}

export interface EventDraft {
  name?: string | null;
  artists: string[];
  start_at?: string | null;
  /** The date as the source worded it, kept so it can be checked against start_at. */
  start_at_claim?: string | null;
  venue?: string | null;
  venue_type?: string | null;
  /** What the place is: venue, park, square, street, hall, stage, other. */
  place_kind?: string | null;
  /** A stage inside the place, when the page names one. */
  stage?: string | null;
  group?: EventGroupDraft | null;
  address?: string | null;
  city?: string | null;
  price_min?: number | null;
  price_max?: number | null;
  price_currency?: string | null;
  description?: string | null;
  genre?: string | null;
  format?: string | null;
  format_words?: string | null;
  ticket_url?: string | null;
}

// ── The discovery pipeline's review queue (search service, /discovery/*) ──
// Rows of review_items, discovery_runs and the registry columns of
// search_sources (migration 37), as the admin review page reads them.

/** One field as the pipeline read it: from the caption, the poster, or code. */
export interface FieldRead {
  value: unknown;
  confidence: number;
  origin: string;
}

/** The owner's verdict on one field of a review item. */
export interface FieldDecision {
  verdict: "ok" | "changed";
  value?: unknown;
  comment?: string;
}

export interface ReviewDedup {
  status?: "new" | "exists" | "similar";
  matched_uid?: string | null;
  matched_name?: string | null;
  similarity?: number | null;
}

export interface ReviewItem {
  id: string;
  city_profile: string;
  run_id: string | null;
  source_id: string | null;
  platform: string | null;
  post_id: string | null;
  source_url: string | null;
  image_sha256: string | null;
  /** Added by the service from the dataset row: the bucket's public URL. */
  image_url: string | null;
  raw_text: string | null;
  /** Per field a FieldRead, plus `doubts` (string[]) and `poster` ({read, is_poster}). */
  extraction: Record<string, unknown>;
  draft: Partial<EventDraft>;
  missing: string[];
  dedup: ReviewDedup;
  confidence: number | null;
  status: "pending" | "approved" | "rejected" | "duplicate" | "missed";
  decisions: Record<string, FieldDecision>;
  reject_reason: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  written_uid: string | null;
  created_at: string;
}

export interface DiscoveryRun {
  id: string;
  city_profile: string;
  stage: "discover" | "profile" | "collect" | "extract" | "eval";
  kind: string;
  provider: string;
  request: Record<string, unknown>;
  result: Record<string, unknown>;
  status: "running" | "done" | "failed" | "budget_stop";
  units: number;
  usd: number;
  month_units_after: number | null;
  month_usd_after: number | null;
  results: number;
  new_sources: number;
  candidates: number;
  duplicates: number;
  error: string | null;
  started_at: string;
  finished_at: string | null;
}

/** This month per provider, from GET /discovery/runs. */
export interface ProviderMonth {
  provider: string;
  runs: number;
  units: number;
  usd: number;
  month_used: number;
  month_cap: number | null;
  month_left: number | null;
  unit: string;
}

export interface SourceChannel {
  type: string;
  url?: string;
  handle?: string;
  method?: string;
  info?: string;
  chosen?: boolean;
  last_post_at?: string | null;
  posts_per_month?: number | null;
  checked_at?: string | null;
}

export interface DiscoverySource {
  domain: string;
  name: string | null;
  kind: string | null;
  town: string | null;
  city_profile: string | null;
  channels: SourceChannel[];
  registry_status: "candidate" | "active" | "silent" | "dropped" | null;
  added_by: "discovery" | "seed" | "manual" | null;
  found_by_run: string | null;
  notes: string;
  last_reviewed_at: string | null;
  trusted: boolean;
  updated_at: string | null;
  /** The sweep's own ranking status; not the registry's. */
  status?: string;
}

/** A value the correction layer changed, and what it was before. */
export interface Correction {
  field: string;
  before: string;
  after: string;
  why: string;
}

/** Something the correction layer could not settle on its own. */
export interface Doubt {
  field: string;
  question: string;
}

// event: message.delta
export interface MessageDelta {
  text: string;
}

// event: events.result
export interface EventsResult {
  events: EventCard[];
  /** A search hit its fetch limit: there are more than `events` ("50+"). */
  capped?: boolean;
}

// event: form.extracted
// One frame per recognized event, in source order: a turn that reads a
// spreadsheet or a festival line-up emits several, and the client shows them
// one at a time. A single event is index 0 of 1.
export interface FormExtracted {
  draft: EventDraft;
  missing: string[];
  /** Already applied to `draft`; shown so the promoter can overrule them. */
  corrections: Correction[];
  /** Questions only the promoter can settle; the reply asks them. */
  doubts: Doubt[];
  index: number;
  total: number;
}

// event: walk.state
// A turn that recognized several events starts a walk: this frame carries the
// whole set, the client persists it and echoes it back with each message, and
// form.extracted shows only the event under the cursor. A single event never
// enters a walk.
export interface WalkState {
  drafts: EventDraft[];
  missing: string[][];
  /** Parallel to `drafts`: the page opens the next form before the chat speaks of it. */
  doubts?: Doubt[][];
  cursor: number;
  total: number;
}

// event: search.context
// What a search turn searched for. The chat keeps it on that answer and sends
// it back as `previous` with the next message, so a follow-up keeps what it
// did not change. The retriever owns the fields and re-validates them.
export interface SearchContext {
  searches: Record<string, unknown>[];
  /** The uids this answer showed; sent back as `shown` so "other ones?" can leave them out. */
  shown?: string[];
}

// event: status
export interface Status {
  state: string;
}

// event: error
export interface Error {
  code: string;
  message: string;
}

// event: done
export interface Done {
  request_id: string;
}
