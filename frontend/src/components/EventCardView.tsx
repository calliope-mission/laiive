import type { EventCard } from "@shared/protocol";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Icon } from "@/components/Icon";
import { liveAccent } from "@/components/LiveAccent";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { excerpt, formatDay, formatTime, hasPlace, placeOf, titleCase } from "@/lib/eventText";
import { SocialIcon } from "./SocialIcon";

/** "sáb 15 nov, 21:00" in the user's language, or null when the date is absent. */
export function formatWhen(
  startAt: string | null | undefined,
  language: string,
  timeKnown: boolean,
  timeZone: string | null | undefined,
): string | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return startAt;
  // A listing that gave only a date parses to midnight upstream. Printing
  // "00:00" would turn that default into a claim about when the doors open.
  const time = timeKnown ? ({ hour: "2-digit", minute: "2-digit" } as const) : {};
  // Doors open at 21:00 where the venue is, not where the reader is. Without
  // this the same gig reads an hour earlier from Lisbon than from Berlin, and
  // a late one changes date. Rows written before the writer resolved zones
  // carry no zone; those fall back to the reader's clock, as they always did.
  const zone = timeZone ? ({ timeZone } as const) : {};
  try {
    return new Intl.DateTimeFormat(language, {
      weekday: "short",
      day: "numeric",
      month: "short",
      ...time,
      ...zone,
    }).format(date);
  } catch {
    // An unknown zone throws a RangeError rather than degrading, and a card
    // that renders no date at all is worse than one on the reader's clock.
    return new Intl.DateTimeFormat(language, {
      weekday: "short",
      day: "numeric",
      month: "short",
      ...time,
    }).format(date);
  }
}

function formatPrice(card: EventCard, free: string): string | null {
  const { price_min: min, price_max: max, price_currency: currency } = card;
  if (min === null || min === undefined) return null;
  const unit = currency ?? "EUR";
  const money = (value: number) =>
    new Intl.NumberFormat(undefined, { style: "currency", currency: unit }).format(value);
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

/**
 * The action row (owner, 2026-10-15): every control is 44px tall, a pill for
 * the worded ones and a 44px circle for the icons (save and share are icons,
 * not words, owner 2026-10-13; the label is aria-label), all in the filled
 * secondary. The tickets pill went the same day: the night's page is a link
 * in the read-more text instead.
 */
const ACTION =
  "inline-flex h-11 items-center justify-center gap-1.5 rounded-pill px-4 text-sm font-medium " +
  "leading-none transition-colors";
const SECONDARY = "bg-pill text-text hover:bg-muted";
/** The way there and the night's page: icon, then words, one per line, in the brand colour. */
// The two ways out of a read-more: directions in lime, the night's page in
// white (owner, 2026-10-16; both were fuchsia before). The colour is added
// where each is used.
const WAY = "flex min-h-11 items-center gap-1 font-medium hover:brightness-125";
const CIRCLE = "inline-flex h-11 w-11 flex-none items-center justify-center rounded-full transition-colors";

/** A share target. Icon-only, so the circle is itself the 44px touch target. */
const ROUND = cn(CIRCLE, SECONDARY);

export function EventCardView({
  card,
  language,
  saved,
  onToggleSave,
  claimTo,
}: {
  card: EventCard;
  language: string;
  saved?: boolean;
  /**
   * The card the reader picked: opened from a map marker, in the sheet under
   * it. It wore the one pink edge from 2026-10-15; since 2026-10-16 every
   * card's edge is pink, so this changes nothing on screen. Still accepted,
   * so the chat keeps saying which card it is.
   */
  selected?: boolean;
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
}) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState(false);
  const [showProvenance, setShowProvenance] = useState(false);
  const [showShare, setShowShare] = useState(false);

  // The meta line's parts (owner, 2026-10-15): "genre · venue, city · Fri 13
  // Nov · 20:00", 24-hour, at the venue's clock, omitting what is missing
  // and never saying a thing twice. A listing that gave a date and no time
  // parses to midnight upstream; printing "00:00" would turn that default
  // into a claim, so it reads "time tbc". Rows written before the flag
  // existed have no value and keep the old behaviour, right for every seed.
  const day = formatDay(card.start_at, language, card.timezone);
  const time =
    card.start_time_known === false
      ? t.cards.timeUnknown
      : formatTime(card.start_at, language, card.timezone);
  const when = [day, day && time].filter(Boolean).join(" · ") || null;
  // Line 2, who plays: only the artists the name does not already say. An
  // event with no name of its own is named after its artists, and "Ana Beck"
  // under "Ana Beck" says nothing twice (owner, 2026-10-13). Shouted source
  // strings read in title case.
  const title = card.name.toLowerCase();
  const byline = card.artists
    .filter((a) => a && !title.includes(a.toLowerCase()))
    .map(titleCase)
    .join(", ");
  // Line 3 opens with what kind of night it is: "tribute - rock" (owner,
  // 2026-10-13). A concert is what nearly every card is, and "other" has no
  // name to show, so neither is printed. Genre slugs read as words until the
  // cards carry the genre tree's translated labels. A festival's name goes
  // first, as a tag: "Club to Club - festival - electronic".
  const genres = [
    card.group,
    card.format ? t.cards.formats[card.format] : null,
    (card.genres ?? [])
      .slice(0, 2)
      .map((g) => g.replace(/-/g, " "))
      .join(", "),
  ]
    .filter(Boolean)
    .join(" - ");
  const price = formatPrice(card, t.cards.free);
  const isFree = price === t.cards.free;
  // Somewhere to go is a venue the listing named, not just the town (owner,
  // 2026-10-15). The directions go to its door when the pin is the venue's
  // own, else to its name: a centroid's pin is the middle of town. No place,
  // no link; a note says so where the link would be.
  const place = placeOf(card.venue, card.city);
  const somewhere = hasPlace(card.venue, card.city);
  const exact =
    typeof card.lat === "number" &&
    typeof card.lng === "number" &&
    card.geocode_precision !== "city_centroid";
  // Only a promoter submission is a claim by someone who can actually make it
  // true. Seed rows are ours: real, but nobody at the door vouched for them,
  // so they get neither mark rather than borrowing the promoter's. `claimed`
  // is the Phase C field, flipped by the admin verify: once a claim on a
  // swept listing is verified, the tick wins over the web mark whatever the
  // source says.
  const verified = card.source === "pro_submission" || card.claimed === true;
  // Swept from a listing page rather than submitted by whoever is putting the
  // night on. Seed rows are ours and pro_submission rows came from a promoter.
  const fromSearch =
    !verified && card.source !== "seed" && card.source !== "pro_submission";
  // What this card is actually missing, read off the card — never a guess about
  // why. An empty list is normal: a swept listing can be complete.
  const notStated = [
    card.start_time_known === false && t.cards.fieldTime,
    card.price_min === null || card.price_min === undefined ? t.cards.fieldPrice : null,
    card.geocode_precision === "city_centroid" && t.cards.fieldLocation,
  ].filter(Boolean) as string[];
  const mapsQuery = exact ? `${card.lat},${card.lng}` : encodeURIComponent(place);
  // The night's page on the web, under the directions (owner, 2026-10-15; it
  // was a tickets pill in the action row): the ticket link when there is one,
  // since a listing's ticket link is very often the page it was read off,
  // else that page itself. A promoter's night has only the former.
  const page = card.ticket_url || card.source_url;

  const meta = [
    genres,
    place,
    when,
    typeof card.distance_km === "number" ? `${card.distance_km.toFixed(1)} km` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  // The description, cut on a boundary until read more shows it whole. Every
  // card has a read-more: the way there, or the note that there is none,
  // lives in it.
  const preview = card.description ? excerpt(card.description) : "";

  // Built from `place` and `when`, not from `meta`: the distance in `meta` is
  // the reader's, and it means nothing to whoever receives the message.
  const link = shareLink(card);
  const message = shareMessage(card, place, when);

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

  // Magenta on every card, in hand or not (owner, 2026-10-16, after a day of
  // lime at rest; before that a neutral hairline with pink for the card in
  // hand). `selected` and `expanded` no longer move the edge. 2px, not 0.8
  // or 1.5: a browser floors a border to whole device pixels, so on a 125%
  // screen both of those drew one device pixel, a hairline that made a full
  // colour read as 80%. Two pixels is the first width that shows it.
  return (
    <article
      className="rounded-lg border-2 border-pink bg-card px-[15px] py-[13px] transition-colors"
    >
      <header className="flex items-baseline justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <h4 className="min-w-0 truncate font-bebas text-2xl leading-[1.05] tracking-[0.03em] text-text">
            {card.name}
          </h4>
          {(fromSearch || verified) && (
            <button
              type="button"
              onClick={() => setShowProvenance(!showProvenance)}
              aria-expanded={showProvenance}
              aria-label={fromSearch ? t.cards.webAria : t.cards.verifiedAria}
              // A title attribute is a hover, and a phone has no hover — the
              // explanation has to be reachable by tapping. 44px of target
              // under a 16px mark, the same trick the card pills use.
              className={cn(
                "relative flex-none transition-colors",
                "after:absolute after:-inset-3.5 after:content-['']",
                // Hover brightens rather than fades: a dimmed mark drops under
                // the 3:1 floor for non-text contrast. The web mark is the
                // muted grey, not the destructive red (owner, 2026-10-15): a
                // question, not a warning.
                "hover:brightness-125",
                fromSearch ? "text-text-muted" : "text-mark-verified",
              )}
            >
              <Icon name={fromSearch ? "error" : "done"} className="h-4 w-4" />
            </button>
          )}
        </div>
        {/* Free is the one thing fuchsia says besides the brand itself: the
            FREE chip. A price is plain grey text, a step smaller than the
            meta, after a day as an amber and then a lime badge (owner,
            2026-10-15). */}
        {price &&
          (isFree ? (
            <span
              className={cn(
                "flex-none rounded-full bg-primary px-[9px] py-[5px] text-sm font-bold leading-none text-primary-foreground",
                liveAccent(),
              )}
            >
              {price.toUpperCase()}
            </span>
          ) : (
            <span className="flex-none text-xs leading-none text-muted-foreground">{price}</span>
          ))}
      </header>

      {byline && (
        <p className="truncate pt-1 text-md leading-[1.45] text-text-muted">
          {byline}
        </p>
      )}
      {meta && (
        <p className="pt-1 text-md leading-[1.45] text-text-muted">{meta}</p>
      )}

      {showProvenance && (
        <div className="pt-2 text-md leading-[1.45] text-muted-foreground">
          {fromSearch ? (
            <>
              <p>
                {t.cards.webTitle}
                {notStated.length > 0 &&
                  ` ${t.cards.webMissing}: ${notStated.join(", ")}.`}
              </p>
              {card.source_url && (
                <p className="pt-1">
                  <a
                    href={card.source_url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="underline underline-offset-2 hover:text-foreground"
                  >
                    {card.source_domain || t.cards.webSourceFallback}
                  </a>
                </p>
              )}
              {/* The ownership call to action — the mark's red, made a door.
                  Brighten on hover, never dim: same 3:1 floor as the mark. */}
              <Link
                to={claimTo}
                className="flex min-h-11 items-center font-medium text-mark-unverified underline underline-offset-2 hover:brightness-125"
              >
                {t.cards.webClaim}
              </Link>
            </>
          ) : (
            <p>{t.cards.verifiedTitle}</p>
          )}
        </div>
      )}

      {/* The read-more text: the description, then the way there in the brand
          colour. The card drew its own map here until the owner took it out
          (2026-10-15); directions are what a reader wanted from it. */}
      {!expanded && preview && (
        <p className="pt-2 text-md leading-[1.5] text-text-muted">{preview}</p>
      )}
      {expanded && (
        <div className="pt-2 text-md leading-[1.5] text-text-muted">
          {card.description && <p className="whitespace-pre-wrap">{card.description}</p>}
          {somewhere ? (
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${mapsQuery}`}
              target="_blank"
              rel="noopener noreferrer"
              className={cn(WAY, "text-lime")}
            >
              <Icon name="map" className="h-3.5 w-3.5" />
              {t.cards.openMaps}
            </a>
          ) : (
            <p className="pt-1">{t.cards.noDirections}</p>
          )}
          {page && (
            <a href={page} target="_blank" rel="noopener noreferrer" className={cn(WAY, "text-text")}>
              <Icon name="share" className="h-3.5 w-3.5" />
              {t.cards.source}
            </a>
          )}
        </div>
      )}

      <footer className="flex flex-wrap items-center gap-2 pt-2.5">
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className={cn(ACTION, SECONDARY)}
        >
          {expanded ? t.cards.less : t.cards.readMore}
        </button>
        {onToggleSave && (
          <button
            type="button"
            onClick={() => onToggleSave(card.uid, !saved)}
            aria-pressed={saved}
            aria-label={saved ? t.cards.saved : t.cards.save}
            title={saved ? t.cards.saved : t.cards.save}
            className={cn(
              CIRCLE,
              SECONDARY,
              // The sprite bookmark carries fill="none" on the symbol itself,
              // which no rule in this document can reach, so the state is
              // colour, and aria-pressed and the label say it in words.
              saved && "text-pink",
            )}
          >
            <Icon name="saved" className="h-[17px] w-[17px]" />
          </button>
        )}
        <button
          type="button"
          onClick={() => setShowShare(!showShare)}
          aria-expanded={showShare}
          aria-label={t.cards.share}
          title={t.cards.share}
          className={cn(CIRCLE, SECONDARY, showShare && "bg-muted")}
        >
          {/* Three joined nodes, the owner's pick over the sprite's `share`
              (a box and an arrow) — which stays what it is for the Maps link
              above. Nodes filled: outlined at 17px they close up anyway. */}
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
        </button>
      </footer>

      {/* Below the footer, not above it like the map: the icon that was
          tapped stays under the thumb instead of sliding away from it. */}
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
    </article>
  );
}
