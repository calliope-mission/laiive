import type { EventCard } from "@shared/protocol";
import { useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Icon } from "@/components/Icon";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { calendarLink } from "@/lib/calendar";
import { dayParts, formatDay, formatTime, hasPlace, placeOf, titleCase, weekdayOf } from "@/lib/eventText";
import { familyColor, genreFamily } from "@/lib/genreFamily";
import { SocialIcon } from "./SocialIcon";

function formatPrice(card: EventCard, free: string): string | null {
  const { price_min: min, price_max: max, price_currency: currency } = card;
  if (min === null || min === undefined) return null;
  const unit = currency ?? "EUR";
  // "€3 – €9", and "€6.50" only when the cents are real (spec §4).
  const money = (value: number) =>
    new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: unit,
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(value);
  if (min === 0 && (max === null || max === undefined || max === 0)) return free;
  if (max === null || max === undefined || max === min) return money(min);
  return `${money(min)} – ${money(max)}`;
}

/**
 * Always the apex and never window.location.origin: a share sent from a
 * preview deploy must not carry that deploy's host into somebody's chat.
 */
const LAIIVE_URL = "https://laiive.com";

/**
 * Where a share points: laiive itself, opening on this card. Chat.tsx reads
 * `event` and shows the card as its first turn — there is no page per event.
 */
export function shareLink(card: EventCard): string {
  return `${LAIIVE_URL}/?event=${encodeURIComponent(card.uid)}`;
}

/**
 * What a share carries: the night in one line, then the link. One link and no
 * other — WhatsApp builds its preview card from the first URL in a message,
 * so laiive's artwork is what shows. The tickets are on the card it opens.
 */
export function shareMessage(card: EventCard, place: string, when: string | null): string {
  const night = [card.name, [place, when].filter(Boolean).join(" · ")]
    .filter(Boolean)
    .join(" — ");
  return `${night}\n${shareLink(card)}`;
}

/** A day label: "FRI 23 OCT" over a list group, "WED" on a date rail (spec §1). */
/**
 * Only a promoter submission is a claim by someone who can actually make it
 * true. `claimed` is the Phase C field: once a claim on a swept listing is
 * verified, the tick wins over the web mark whatever the source says. Seed
 * rows are ours and get neither mark. A verified night also sorts first in
 * its day (owner, 2026-10-26).
 */
export const isVerified = (card: EventCard) => card.source === "pro_submission" || card.claimed === true;

const DAY_TYPE = "text-[12px] font-bold uppercase leading-none tracking-[1.6px]";
const DAY_LABEL = cn(DAY_TYPE, "text-rail-day");
/** The list's "FRI 23 OCT": pink text on dark, a pink tag with dark ink on light. */
export const DAY_TAG = cn(DAY_TYPE, "inline-block rounded-[6px] bg-day-tag p-[var(--day-tag-pad)] text-day-tag-text");
/** A card's edge: 1px on dark, 1.5px black on light. */
const CARD_EDGE = "rounded-[16px] border-[length:var(--border-w)] border-card-border bg-card";
/** The 11px tracked label of a detail row and of the nearby block. */
const SECTION_LABEL = "text-[12px] font-bold uppercase leading-none tracking-[1.4px] text-text-muted";
/** A 44px pill in the expanded card's second action row. */
const ACTION =
  "flex h-11 flex-1 items-center justify-center gap-1.5 rounded-pill border-[length:var(--border-w)] border-ghost-border text-[16px] font-medium leading-none text-text transition-colors hover:bg-pill";
/** The 48px share targets: a circle each, in the filled secondary. */
const ROUND =
  "inline-flex h-11 w-11 flex-none items-center justify-center rounded-full bg-pill text-text transition-colors hover:bg-muted";
/** The one way to open or close a card: the title, stretched over its whole row. */
const STRETCH = "text-left after:absolute after:inset-0 after:content-['']";

/** The lime price chip, or the muted "n/a" when the listing gave no price. */
export function PriceChip({ price }: { price: string | null }) {
  const { t } = useTranslation();
  if (!price) {
    return <span className="flex-none text-[14px] font-bold text-text-muted">{t.cards.priceNa}</span>;
  }
  return (
    <span className="flex-none whitespace-nowrap rounded-pill bg-lime px-[9px] py-[5px] text-[14px] font-bold leading-none text-primary-foreground">
      {price}
    </span>
  );
}

/** An 8px genre dot with its glow (spec §2); `color` is a family's CSS variable. */
export function GenreDot({ color, className }: { color: string; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn("genre-dot inline-block h-2 w-2 flex-none rounded-full", className)}
      style={{ "--g": color } as CSSProperties}
    />
  );
}

/** One row of the expanded card's details: a 64px label column, then the value. */
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-3">
      <dt className={cn(SECTION_LABEL, "w-16 flex-none pt-1")}>{label}</dt>
      <dd className="min-w-0 flex-1">{children}</dd>
    </div>
  );
}

/**
 * One night, two shapes (spec §4-§6). Collapsed it is a compact row: `time`
 * leads with the hour (list mode, inside a day group) and `date` with a
 * date rail (map mode and the saved list, a card of its own). Open, both
 * show the same body: a header that closes it, the details, the actions and
 * the share row. The page may own which card is open (`open`/`onToggle`, one
 * at a time); left alone the card opens itself.
 */
export function EventCardView({
  card,
  language,
  saved,
  onToggleSave,
  claimTo,
  variant = "date",
  open,
  onToggle,
  others,
  onOpen,
}: {
  card: EventCard;
  language: string;
  saved?: boolean;
  /**
   * Where the claim invitation points — auth/claimTarget computes it. Required
   * rather than defaulted: the card stays presentational (it never reads the
   * auth provider), and a surface that forgot it would silently send a
   * signed-in promoter to the sign-up form.
   */
  claimTo: string;
  /**
   * Omit and the card renders with no save control, which is what a
   * signed-out reader gets. The card stays presentational — it already
   * takes `language` rather than reading the provider — so the page owns
   * one uid query for all N cards instead of N subscriptions.
   */
  onToggleSave?: (uid: string, next: boolean) => void;
  variant?: "time" | "date";
  open?: boolean;
  onToggle?: () => void;
  /** The answer's other nights, for "also <weekday> nearby" (spec §6): the same day, nearest first. */
  others?: EventCard[];
  /** A tap on one of those rows opens that night instead. */
  onOpen?: (uid: string) => void;
}) {
  const { t } = useTranslation();
  const [openSelf, setOpenSelf] = useState(false);
  const [showShare, setShowShare] = useState(false);
  const expanded = open ?? openSelf;
  const toggle = onToggle ?? (() => setOpenSelf(!openSelf));

  // The hour at the venue's clock, never the reader's. A listing that gave a
  // date and no time parses to midnight upstream; printing "00:00" would turn
  // that default into a claim, so it reads "tbc".
  const when = dayParts(card.start_at, language, card.timezone);
  const time =
    (card.start_time_known !== false && formatTime(card.start_at, language, card.timezone)) ||
    t.cards.tbc;
  const price = formatPrice(card, t.cards.free);
  const family = genreFamily(card.genres);
  const color = familyColor(family);
  // The source genre after the family: what kind of night, the festival's
  // name first as a tag, then up to two slugs read as words.
  const genre = [
    card.group,
    card.format ? t.cards.formats[card.format] : null,
    (card.genres ?? [])
      .slice(0, 2)
      .map((g) => g.replace(/-/g, " "))
      .join(", "),
  ]
    .filter(Boolean)
    .join(" · ");
  // Who plays: only the artists the name does not already say. An event named
  // after its one artist would say the same thing twice (owner, 2026-10-13).
  const title = card.name.toLowerCase();
  const lineup = card.artists
    .filter((a) => a && !title.includes(a.toLowerCase()))
    .map(titleCase);
  // Somewhere to go is a venue the listing named, not just the town (owner,
  // 2026-10-15). The directions go to its door when the pin is the venue's
  // own, else to its name: a centroid's pin is the middle of town.
  const place = placeOf(card.venue, card.city);
  const somewhere = hasPlace(card.venue, card.city);
  const exact =
    typeof card.lat === "number" &&
    typeof card.lng === "number" &&
    card.geocode_precision !== "city_centroid";
  const mapsQuery = exact ? `${card.lat},${card.lng}` : encodeURIComponent(place);
  const verified = isVerified(card);
  // The brand name is not translated, so each language's line splits on it.
  const [proBefore, proAfter = ""] = t.cards.webVerifiedNote.split("LAIIVE PRO");
  const fromSearch = !verified && card.source !== "seed" && card.source !== "pro_submission";
  // The night's page on the web: the ticket link when there is one, since a
  // listing's ticket link is very often the page it was read off, else that
  // page itself. A promoter's night has only the former.
  const page = card.ticket_url || card.source_url;

  const day = formatDay(card.start_at, language, card.timezone);
  const link = shareLink(card);
  const calendar = calendarLink(card, place, link);
  // Up to two other nights the same day, the nearest first when both have a
  // pin, else in the answer's order.
  const weekday = weekdayOf(card.start_at, language, card.timezone);
  const apart = (other: EventCard) =>
    exact && typeof other.lat === "number" && typeof other.lng === "number"
      ? Math.hypot(other.lat - (card.lat as number), other.lng - (card.lng as number))
      : Number.POSITIVE_INFINITY;
  const nearby = day
    ? (others ?? [])
        .filter((o) => o.uid !== card.uid && formatDay(o.start_at, language, o.timezone) === day)
        .sort((a, b) => apart(a) - apart(b))
        .slice(0, 2)
    : [];
  const message = shareMessage(card, place, [day, day && time].filter(Boolean).join(" · ") || null);

  const copy = async (text: string, done: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(done);
    } catch {
      // Refused outside a secure context and in some in-app browsers. The
      // link is on screen and selectable either way.
      toast.error(t.cards.shareCopyFailed);
    }
  };
  const canSheet = typeof navigator.share === "function";
  // A phone, near enough: a share sheet to open and a finger to open it with.
  // Desktop Chrome and Edge have navigator.share as well and their sheet lists
  // almost nothing, so its mere existence is not the test.
  const onPhone = canSheet && window.matchMedia?.("(pointer: coarse)").matches === true;
  const shareNative = (data: ShareData) => {
    // Closing the sheet rejects, and so does a double tap. Neither is worth a
    // toast — the icons and the copy row are still on screen.
    navigator.share(data).catch(() => {});
  };

  const titleButton = (className: string) => (
    <button type="button" onClick={toggle} aria-expanded={expanded} className={cn(STRETCH, className)}>
      {card.name}
    </button>
  );
  // The provenance mark right of the name on every card, open or not (owner,
  // 2026-10-27): a bare red "!" for a web find, the plain green tick for a
  // pro account's night. Outside the heading so the title stays its name.
  const mark = (fromSearch || verified) && (
    <span
      role="img"
      aria-label={fromSearch ? t.cards.webAria : t.cards.verifiedAria}
      className={cn(
        "flex-none",
        fromSearch
          ? "text-[20px] font-black leading-none text-mark-unverified"
          : "text-mark-verified",
      )}
    >
      {fromSearch ? "!" : <Icon name="done" className="h-[18px] w-[18px]" />}
    </span>
  );
  const venue = card.venue || card.city || "";

  if (!expanded && variant === "time") {
    // C1 (spec §4): the hour, the title over the venue, the price.
    return (
      <article
        id={`event-${card.uid}`}
        className="relative flex min-h-[60px] items-center gap-3 py-1.5 pb-3 pl-3.5 pr-2.5"
      >
        <span className="w-12 flex-none font-bebas text-[26px] leading-none text-text">{time}</span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <h4 className="min-w-0 truncate text-[17px] font-bold leading-tight text-text">
              {titleButton("w-full truncate")}
            </h4>
            {mark}
          </div>
          <p className="truncate text-[14px] leading-tight text-text-muted">{venue}</p>
        </div>
        <PriceChip price={price} />
      </article>
    );
  }

  if (!expanded) {
    // C2 (spec §5): the date rail, the title over "dot · time · venue", the price.
    return (
      <article
        id={`event-${card.uid}`}
        className={cn("relative flex min-h-[62px] overflow-hidden", CARD_EDGE)}
      >
        <div className="flex w-14 flex-none flex-col items-center justify-center gap-0.5 bg-rail py-1.5">
          {when ? (
            <>
              <span className={DAY_LABEL}>{when.dow}</span>
              <span className="font-bebas text-[26px] leading-none text-rail-text">{when.day}</span>
            </>
          ) : (
            <span className="font-bebas text-[26px] leading-none text-rail-text">{t.cards.tbc}</span>
          )}
        </div>
        <div className="min-w-0 flex-1 py-2 pl-3 pr-2.5">
          <div className="flex items-center gap-1.5">
            <h4 className="min-w-0 truncate text-[16px] font-bold leading-tight text-text">
              {titleButton("w-full truncate")}
            </h4>
            {mark}
          </div>
          <p className="flex items-center gap-1.5 pt-0.5 text-[14px] leading-tight text-text-muted">
            <GenreDot color={color} />
            <span className="font-bold text-text">{time}</span>
            <span>·</span>
            <span className="truncate">{venue}</span>
          </p>
        </div>
        <div className="flex flex-none items-center pr-2.5">
          <PriceChip price={price} />
        </div>
      </article>
    );
  }

  // Expanded (spec §6): header, details, actions, share.
  return (
    <article
      id={`event-${card.uid}`}
      className={cn(
        "p-2.5",
        variant === "date" && CARD_EDGE,
      )}
    >
      {/* 1. Header, the tap that closes it. */}
      <div className="relative flex overflow-hidden rounded-[14px] bg-pill">
        <div className="flex w-16 flex-none flex-col items-center justify-center gap-1 bg-rail-strong py-2">
          <span className={DAY_LABEL}>{when?.dow ?? ""}</span>
          <span className="font-bebas text-[34px] leading-none text-rail-text">
            {variant === "time" ? time : (when?.day ?? t.cards.tbc)}
          </span>
        </div>
        <div className="min-w-0 flex-1 px-3 py-2.5">
          <div className="flex items-center gap-1.5">
            <h4 className="min-w-0 truncate font-bebas text-[26px] leading-none tracking-[0.03em] text-text">
              {titleButton("truncate")}
            </h4>
            {mark}
          </div>
          <p className="truncate pt-1.5 text-[14px] leading-tight text-text-muted">
            <span className="font-bold text-text">{time}</span>
            {venue && ` · ${venue}`}
          </p>
        </div>
        <div className="flex flex-none flex-col items-end justify-between py-2.5 pr-3">
          <PriceChip price={price} />
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-5 w-5 text-text-muted"
            aria-hidden="true"
          >
            <path d="m6 15 6-6 6 6" />
          </svg>
        </div>
      </div>

      {/* 2. A web find says the risk first, before any detail (owner,
          2026-10-26/27): one red line, then in white what a verified night is,
          with LAIIVE PRO in the promoter cyan as the door to a pro account. The
          time and the price stay wherever the graph has them; no list of what
          the page left out, and no source link here (the "source" action). */}
      {fromSearch && (
        <div className="flex flex-col gap-1 px-1.5 pt-4 text-[15px] leading-[1.45]">
          <p className="font-bold text-mark-unverified">{t.cards.webTitle}</p>
          <p className="text-text">
            {proBefore}
            <Link
              to={claimTo}
              className="inline-flex min-h-11 items-center font-bold text-pro-accent underline underline-offset-2 hover:brightness-125"
            >
              LAIIVE PRO
            </Link>
            {proAfter}
          </p>
        </div>
      )}

      {/* 3. Details. */}
      <dl className="flex flex-col gap-3 px-1.5 py-4">
        <Row label={t.cards.genre}>
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <GenreDot color={color} />
            <span className="text-[15px] font-bold leading-tight text-text">{t.map.families[family]}</span>
            {genre && <span className="text-[15px] leading-tight text-text-muted">{genre}</span>}
          </span>
        </Row>
        {lineup.length > 0 && (
          <Row label={t.cards.lineup}>
            <p className="text-[16px] font-medium leading-[1.4] text-text">{lineup.join(" · ")}</p>
          </Row>
        )}
        {card.description && (
          <Row label={t.cards.about}>
            <p className="whitespace-pre-wrap text-[16px] leading-[1.5] text-text">{card.description}</p>
          </Row>
        )}
        {/* A confirmed night says who vouched for it. */}
        {verified && (
          <Row label={t.cards.source}>
            <p className="text-[15px] leading-[1.45] text-text-muted">{t.cards.verifiedTitle}</p>
          </Row>
        )}
      </dl>

      {/* 4. Actions: the way there, then save · share · source. */}
      <div className="flex flex-col gap-2 border-t border-line pt-3.5">
        <div className="flex gap-2">
          {somewhere ? (
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${mapsQuery}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex h-12 flex-1 items-center justify-center gap-1.5 rounded-pill bg-pink text-[16px] font-bold leading-none text-primary-foreground hover:brightness-110"
            >
              <Icon name="send" className="h-[18px] w-[18px]" />
              {t.cards.directions}
            </a>
          ) : (
            <p className="flex h-12 flex-1 items-center justify-center rounded-pill bg-pill text-[16px] leading-none text-text-muted">
              {t.cards.noDirections}
            </p>
          )}
          {calendar && (
            <a
              href={calendar}
              target="_blank"
              rel="noopener noreferrer"
              className="flex h-12 flex-1 items-center justify-center gap-1.5 rounded-pill bg-text text-[16px] font-bold leading-none text-background hover:brightness-110"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-[18px] w-[18px]"
                aria-hidden="true"
              >
                <rect x="3" y="5" width="18" height="16" rx="2" />
                <path d="M3 10h18M8 3v4M16 3v4" />
              </svg>
              {t.cards.calendar}
            </a>
          )}
        </div>
        <div className="flex gap-2">
          {onToggleSave && (
            <button
              type="button"
              onClick={() => onToggleSave(card.uid, !saved)}
              aria-pressed={saved}
              aria-label={saved ? t.cards.saved : t.cards.save}
              // The sprite bookmark carries fill="none" on the symbol itself,
              // which no rule in this document can reach, so the state is
              // colour, and aria-pressed and the label say it in words.
              className={cn(ACTION, saved && "text-pink")}
            >
              <Icon name="saved" className="h-[17px] w-[17px]" />
              {saved ? t.cards.saved : t.cards.save}
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowShare(!showShare)}
            aria-expanded={showShare}
            aria-label={t.cards.share}
            className={cn(ACTION, showShare && "bg-pill")}
          >
            {/* Three joined nodes, the owner's pick over the sprite's `share`. */}
            <svg
              viewBox="0 0 24 24"
              fill="currentColor"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              className="h-[17px] w-[17px]"
              aria-hidden="true"
              focusable="false"
            >
              <path d="M6 12 18 5.5M6 12l12 6.5" fill="none" />
              <circle cx="6" cy="12" r="3" stroke="none" />
              <circle cx="18" cy="5.5" r="3" stroke="none" />
              <circle cx="18" cy="18.5" r="3" stroke="none" />
            </svg>
            {t.cards.share}
          </button>
          {page && (
            <a href={page} target="_blank" rel="noopener noreferrer" className={ACTION}>
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
                aria-hidden="true"
              >
                <path d="M7 17 17 7M8 7h9v9" />
              </svg>
              {t.cards.source}
            </a>
          )}
        </div>
      </div>

      {/* Under the actions: the icon that was tapped stays under the thumb. */}
      {showShare && (
        <div className="flex flex-col gap-2.5 pt-3">
          <div className="flex items-center gap-2.5">
            {/* Real anchors with the href built during render. A link into an
                app only opens the app on a direct tap; navigation from script
                is what iOS and popup blockers both refuse. api.whatsapp.com
                rather than wa.me, which redirects here and turns every emoji
                into U+FFFD on the way. */}
            <a
              href={`https://api.whatsapp.com/send?text=${encodeURIComponent(message)}`}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="WhatsApp"
              title="WhatsApp"
              className={ROUND}
            >
              <SocialIcon name="whatsapp" />
            </a>
            {/* Instagram has no share link of any kind. So this copies the
                message and opens Instagram, and its label says exactly that
                rather than promising a share it cannot make. */}
            <a
              href="https://www.instagram.com/"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => void copy(message, t.cards.sharePaste)}
              aria-label={t.cards.shareInstagram}
              title={t.cards.shareInstagram}
              className={ROUND}
            >
              <SocialIcon name="instagram" />
            </a>
            {/* Facebook takes one link and drops any text sent with it. On a
                phone its share link is not usable: it has answered "Sorry,
                something went wrong" on iPhones with the app since late 2025,
                and every facebook.com host hands the tap to the app. So there
                the sheet is the way in, given a bare `url` because a link is
                all Facebook's target accepts. Elsewhere the link works, and
                the words go to the clipboard to be pasted. */}
            {onPhone ? (
              <button
                type="button"
                onClick={() => shareNative({ url: link })}
                aria-label="Facebook"
                title="Facebook"
                className={ROUND}
              >
                <SocialIcon name="facebook" />
              </button>
            ) : (
              <a
                href={`https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(link)}`}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => void copy(message, t.cards.sharePaste)}
                aria-label="Facebook"
                title="Facebook"
                className={ROUND}
              >
                <SocialIcon name="facebook" />
              </a>
            )}
            {/* The device's own sheet: Telegram, mail, everything else. One
                string and no `url` field — iOS hands the two to each app
                separately and several keep only one, while Android joins them
                anyway. Absent in Firefox on a desktop and inside Android
                in-app browsers, where the icons and the copy row are the
                whole panel. */}
            {canSheet && (
              <button
                type="button"
                onClick={() => shareNative({ text: message })}
                aria-label={t.cards.shareMore}
                title={t.cards.shareMore}
                className={ROUND}
              >
                <svg viewBox="0 0 24 24" fill="currentColor" className="h-5 w-5" aria-hidden="true">
                  <circle cx="5" cy="12" r="1.8" />
                  <circle cx="12" cy="12" r="1.8" />
                  <circle cx="19" cy="12" r="1.8" />
                </svg>
              </button>
            )}
          </div>
          <div className="flex items-center gap-2 rounded-full bg-field-border py-1 pl-4 pr-1">
            <span className="min-w-0 flex-1 truncate text-sm text-muted-foreground">
              {link.slice("https://".length)}
            </span>
            <button
              type="button"
              onClick={() => void copy(link, t.cards.shareCopied)}
              className={cn(
                "relative flex-none rounded-full bg-muted px-3.5 py-[10px] text-sm font-medium leading-none text-text",
                "transition-colors hover:bg-muted/80 after:absolute after:inset-x-0 after:-inset-y-1 after:content-['']",
              )}
            >
              {t.cards.shareCopy}
            </button>
          </div>
        </div>
      )}

      {/* 4. Also <weekday> nearby: up to two other nights the same day; a tap opens that one. */}
      {nearby.length > 0 && weekday && (
        <div className="mt-3 border-t border-line pt-3">
          <p className={cn(SECTION_LABEL, "px-1.5")}>{t.cards.alsoNearby(weekday)}</p>
          <ul className="flex flex-col">
            {nearby.map((other) => {
              const otherColor = familyColor(genreFamily(other.genres));
              const otherTime =
                (other.start_time_known !== false &&
                  formatTime(other.start_at, language, other.timezone)) ||
                t.cards.tbc;
              return (
                <li key={other.uid} className="relative flex min-h-11 items-center gap-2.5 px-1.5 py-1.5">
                  <span className="w-12 flex-none font-bebas text-[22px] leading-none text-text">
                    {otherTime}
                  </span>
                  <GenreDot color={otherColor} />
                  <span className="min-w-0 flex-1">
                    <button
                      type="button"
                      onClick={() => onOpen?.(other.uid)}
                      className={cn(STRETCH, "block w-full truncate text-[16px] font-bold leading-tight text-text")}
                    >
                      {other.name}
                    </button>
                    <span className="block truncate text-[14px] leading-tight text-text-muted">
                      {other.venue || other.city || ""}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </article>
  );
}
