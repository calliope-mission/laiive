import type { EventCard } from "@shared/protocol";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { toast } from "sonner";
import { describe, expect, it, vi } from "vitest";
import { EventCardView, shareLink, shareMessage } from "./EventCardView";
import { claimTarget } from "@/auth/claimTarget";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

// No <Toaster/> is mounted here, so the toast is asserted as a call.
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

const en = translations.en;

/** The Bergamo gig that started this: 22:00 at the door, 20:00 UTC. */
const BERGAMO: EventCard = {
  uid: "e1",
  name: "BobSin",
  artists: ["BobSin"],
  venue: "train station square",
  city: "Bergamo",
  start_at: "2026-08-22T20:00:00Z",
  timezone: "Europe/Rome",
  start_time_known: true,
  source: "pro_submission",
};

/**
 * The claim invitation is a router link, so every render needs a router —
 * `renderWith` brings one. `extra` is for the two save specs, which are about
 * props the default card deliberately omits.
 */
function renderCard(
  card: EventCard,
  claimTo = "/auth?kind=pro",
  extra: {
    saved?: boolean;
    onToggleSave?: (uid: string, next: boolean) => void;
    variant?: "time" | "date";
    open?: boolean;
    onToggle?: () => void;
    others?: EventCard[];
    onOpen?: (uid: string) => void;
  } = {},
) {
  return renderWith(
    <EventCardView card={card} language="en" claimTo={claimTo} {...extra} />,
  );
}

/** Opens the card: the title is the one tap that expands it. */
async function expand(name = "BobSin") {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name }));
  return user;
}

describe("the time a card prints", () => {
  it("shows the hour at the venue, not on the reader's clock", () => {
    // jsdom runs on this machine's zone; the card must ignore it. Read in UTC
    // this is 20:00 on the 22nd, and in New York 16:00 — neither is the answer.
    renderCard(BERGAMO);
    expect(screen.getByText("22:00")).toBeInTheDocument();
    // The date rail: the weekday over the day number (spec §5).
    expect(screen.getByText("SAT")).toBeInTheDocument();
    expect(screen.getByText("22")).toBeInTheDocument();
  });

  it("keeps a late gig on the day the venue calls it", () => {
    // 23:30 in Barcelona is 21:30 UTC. Printed in UTC the date is right by
    // luck; printed from Tokyo it is the 23rd. The zone is what settles it.
    renderCard({
      ...BERGAMO,
      city: "Barcelona",
      start_at: "2026-08-22T21:30:00Z",
      timezone: "Europe/Madrid",
    });
    expect(screen.getByText("23:30")).toBeInTheDocument();
    expect(screen.getByText("22")).toBeInTheDocument();
  });

  it("falls back to the reader's clock when the row carries no zone", () => {
    // Rows written before the writer resolved zones. A card with no date at
    // all would be worse than one on the wrong clock.
    renderCard({ ...BERGAMO, timezone: null });
    expect(screen.getByText(/^2[123]$/)).toBeInTheDocument();
  });

  it("does not throw on a zone Intl does not know", () => {
    const { container } = renderCard({ ...BERGAMO, timezone: "Mars/Olympus" });
    expect(container.textContent).toContain("BobSin");
  });

  it("leads the list row with the hour, then the title over the venue", () => {
    renderCard(BERGAMO, undefined, { variant: "time" });
    const row = screen.getByRole("article");
    expect(row.textContent?.startsWith("22:00")).toBe(true);
    expect(screen.getByText("train station square")).toBeInTheDocument();
    // No rail in the list: the day label sits over the group (Chat's DayGroups).
    expect(screen.queryByText("SAT")).not.toBeInTheDocument();
  });

  it("names the family and the source genre when open, two genres at most", async () => {
    renderCard({ ...BERGAMO, genres: ["blues", "indie-rock", "jazz"] });
    await expand();
    expect(screen.getByText(en.map.families.jazz)).toBeInTheDocument();
    expect(screen.getByText("blues, indie rock")).toBeInTheDocument();
  });

  it("puts the kind of night before the genre, and never prints a concert", async () => {
    renderCard({ ...BERGAMO, format: "tribute", genres: ["rock"] });
    await expand();
    expect(screen.getByText("tribute · rock")).toBeInTheDocument();
  });

  it("puts the festival's name first on the genre line", async () => {
    renderCard({ ...BERGAMO, group: "Club to Club", format: "festival", genres: ["electronic"] });
    await expand();
    expect(screen.getByText("Club to Club · festival · electronic")).toBeInTheDocument();
  });

  it("lists only the artists the event name does not already say", async () => {
    renderCard({ ...BERGAMO, artists: ["BobSin", "Ana Beck Quartet"] });
    await expand();
    expect(screen.getByText("Ana Beck Quartet")).toBeInTheDocument();
  });

  it("shows the whole description when open, the shouted line-up in title case", async () => {
    const description =
      "A tribute to the Pink Floyd albums, played in full with lights and video. " +
      "Doors open at nine, the band is on at ten, tickets at the door or in advance online.";
    renderCard({ ...BERGAMO, description, artists: ["SHINE ON PROJECT"] });
    expect(screen.queryByText(description)).not.toBeInTheDocument();
    await expand();
    expect(screen.getByText("Shine On Project")).toBeInTheDocument();
    expect(screen.getByText(description)).toBeInTheDocument();
  });

  it("wears the card surface and its edge token, never the pink edge (spec §1)", () => {
    renderCard(BERGAMO);
    const card = screen.getByRole("article");
    expect(card.className).toContain("border-card-border");
    expect(card.className).toContain("bg-card");
    expect(card.className).not.toContain("border-pink");
  });

  it("prices in a lime chip, free included, and says n/a without a price", () => {
    const { rerender } = renderCard({ ...BERGAMO, price_min: 3, price_max: 9, price_currency: "EUR" });
    expect(screen.getByText(/€3.*€9/).className).toContain("bg-lime");
    rerender(<EventCardView card={{ ...BERGAMO, price_min: 0 }} language="en" claimTo="/auth?kind=pro" />);
    expect(screen.getByText(en.cards.free).className).toContain("bg-lime");
    rerender(<EventCardView card={BERGAMO} language="en" claimTo="/auth?kind=pro" />);
    expect(screen.getByText(en.cards.priceNa).className).not.toContain("bg-lime");
  });

  it("opens and closes on the title, and lets the page own which card is open", async () => {
    const onToggle = vi.fn();
    const { rerender } = renderCard(BERGAMO, undefined, { open: false, onToggle });
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "false");
    await expand();
    expect(onToggle).toHaveBeenCalledTimes(1);
    // Controlled: nothing opened until the page says so.
    expect(screen.queryByText(en.cards.genre)).not.toBeInTheDocument();
    rerender(
      <EventCardView card={BERGAMO} language="en" claimTo="/auth?kind=pro" open onToggle={onToggle} />,
    );
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(en.cards.genre)).toBeInTheDocument();
  });

  it("names its actions, 44px each, with the directions in pink", async () => {
    renderCard(
      { ...BERGAMO, lat: 45.7, lng: 9.67, ticket_url: "https://t.example" },
      undefined,
      { saved: false, onToggleSave: () => undefined },
    );
    await expand();
    const names = screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(expect.arrayContaining([en.cards.save, en.cards.share]));
    expect(screen.getByRole("button", { name: en.cards.share }).className).toContain("h-11");
    const way = screen.getByRole("link", { name: en.cards.directions });
    expect(way.getAttribute("href")).toContain("query=45.7,9.67");
    expect(way.className).toContain("bg-pink");
    expect(way.className).toContain("h-12");
    expect(way.firstElementChild?.querySelector("use")?.getAttribute("href")).toBe("#send");
  });

  it("links the night's page as the source: the ticket link, else the listing", async () => {
    const listing = "https://www.ecodibergamo.it/agenda/bobsin";
    const both = { ...BERGAMO, ticket_url: "https://dice.fm/event/bobsin", source_url: listing };
    const { rerender } = renderCard(both);
    await expand();
    const page = () => screen.getByRole("link", { name: en.cards.source });
    expect(page().getAttribute("href")).toBe("https://dice.fm/event/bobsin");
    rerender(
      <EventCardView card={{ ...both, ticket_url: null }} language="en" claimTo="/auth?kind=pro" />,
    );
    expect(page().getAttribute("href")).toBe(listing);
    rerender(<EventCardView card={BERGAMO} language="en" claimTo="/auth?kind=pro" />);
    expect(screen.queryByRole("link", { name: en.cards.source })).toBeNull();
  });

  it("sends an approximate card's directions to the venue's name, not the city's centre", async () => {
    renderCard({ ...BERGAMO, lat: 45.69, lng: 9.67, geocode_precision: "city_centroid" });
    await expand();
    expect(screen.getByRole("link", { name: en.cards.directions }).getAttribute("href")).toContain(
      `query=${encodeURIComponent("train station square, Bergamo")}`,
    );
  });

  it("sends a venue without a pin to its name", async () => {
    renderCard(BERGAMO);
    await expand();
    expect(screen.getByRole("link", { name: en.cards.directions }).getAttribute("href")).toContain(
      `query=${encodeURIComponent("train station square, Bergamo")}`,
    );
  });

  it("has no directions when the listing named only the town, and says so", async () => {
    // The pin is the town's own point; a link there would send the reader to
    // the middle of Bergamo (owner, 2026-10-15).
    renderCard({ ...BERGAMO, venue: "Bergamo", lat: 45.69, lng: 9.67 });
    await expand();
    expect(screen.queryByRole("link", { name: en.cards.directions })).toBeNull();
    expect(screen.getByText(en.cards.noDirections)).toBeInTheDocument();
  });

  it("has no directions without a venue at all", async () => {
    renderCard({ ...BERGAMO, venue: null });
    await expand();
    expect(screen.queryByRole("link", { name: en.cards.directions })).toBeNull();
    expect(screen.getByText(en.cards.noDirections)).toBeInTheDocument();
  });

  it("says tbc when the listing never stated an hour", () => {
    renderCard({
      ...BERGAMO,
      start_at: "2026-08-22T00:00:00+02:00",
      start_time_known: false,
    });
    expect(screen.queryByText(/AM|PM|00:00/)).toBeNull();
    expect(screen.getByText(en.cards.tbc)).toBeInTheDocument();
  });
});

describe("where a card says it came from", () => {
  const WEB: EventCard = {
    ...BERGAMO,
    source: "admin_search",
    source_url: "https://www.ecodibergamo.it/agenda/bobsin",
    source_domain: "ecodibergamo.it",
  };

  it("puts a red ! right of the name on both closed shapes, and a tick on a pro night", () => {
    for (const variant of ["time", "date"] as const) {
      const { unmount } = renderCard(WEB, undefined, { variant });
      const bang = screen.getByLabelText(en.cards.webAria);
      expect(bang.textContent).toBe("!");
      expect(bang.className).toContain("text-mark-unverified");
      // Right of the name, not inside the heading.
      expect(bang.previousElementSibling?.tagName).toBe("H4");
      unmount();
      const { unmount: off } = renderCard(BERGAMO, undefined, { variant }); // pro_submission
      const tick = screen.getByLabelText(en.cards.verifiedAria);
      expect(tick.className).toContain("text-mark-verified");
      expect(tick.previousElementSibling?.tagName).toBe("H4");
      off();
    }
  });

  it("keeps a web night's time and price, and says only the one line of risk", async () => {
    renderCard({ ...WEB, price_min: 12, price_currency: "EUR", start_time_known: true });
    await expand();
    expect(screen.getByText(en.cards.webTitle)).toBeInTheDocument();
    expect(screen.queryByText(/not stated/i)).toBeNull();
    expect(screen.getAllByText(/12/).length).toBeGreaterThan(0);
  });

  it("says the risk in red first when open, before any detail, with no source link", async () => {
    renderCard(WEB);
    await expand();
    expect(screen.getByLabelText(en.cards.webAria).className).toContain("text-mark-unverified");
    const note = screen.getByText(en.cards.webTitle);
    expect(note.className).toContain("text-mark-unverified");
    // First in the open body (owner, 2026-10-26): above the genre row.
    const genre = screen.getByText(en.cards.genre);
    expect(note.compareDocumentPosition(genre) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // The listing's page is the "source" action, not a link in the notice.
    expect(screen.queryByRole("link", { name: "ecodibergamo.it" })).toBeNull();
  });

  it("says in white what a verified night is, LAIIVE PRO a cyan door to a pro account", async () => {
    renderCard(WEB);
    await expand();
    const pro = screen.getByRole("link", { name: "LAIIVE PRO" });
    expect(pro.className).toContain("text-pro-accent");
    expect(pro.parentElement?.className).toContain("text-text");
    expect(pro.parentElement?.textContent).toBe(en.cards.webVerifiedNote);
    // Signed out (no claimTo passed): the promoter sign-up is the default.
    expect(pro.getAttribute("href")).toBe("/auth?kind=pro");
  });

  it("points LAIIVE PRO where the page says the reader belongs", async () => {
    renderCard(WEB, "/pro");
    await expand();
    expect(screen.getByRole("link", { name: "LAIIVE PRO" }).getAttribute("href")).toBe("/pro");
  });

  it("marks a promoter submission as confirmed instead", async () => {
    renderCard(BERGAMO); // source: pro_submission
    await expand();
    expect(screen.queryByLabelText(en.cards.webAria)).toBeNull();
    expect(screen.getByLabelText(en.cards.verifiedAria).className).toContain("text-mark-verified");
    expect(screen.getByText(/confirmed by a promoter/i)).toBeInTheDocument();
  });

  it("still renders a web card whose source was never recorded", async () => {
    // Every admin_search row written before the writer carried the URL.
    renderCard({ ...WEB, source_url: null, source_domain: null });
    await expand();
    // The notice and its pro door stay without a recorded page.
    expect(screen.getByText(en.cards.webTitle)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "LAIIVE PRO" })).toBeTruthy();
  });

  it("gives a seed row neither mark", async () => {
    renderCard({ ...BERGAMO, source: "seed" });
    await expand();
    expect(screen.queryByLabelText(en.cards.webAria)).toBeNull();
    expect(screen.queryByLabelText(en.cards.verifiedAria)).toBeNull();
  });
});

describe("where the claim invitation points", () => {
  it("sends a signed-out reader to the promoter sign-up", () => {
    expect(claimTarget(false, null)).toBe("/auth?kind=pro");
  });

  it("sends a signed-in reader to the account screen that grants the role", () => {
    expect(claimTarget(true, "user")).toBe("/account");
  });

  it("sends a promoter to their own surface", () => {
    expect(claimTarget(true, "pro")).toBe("/pro");
    expect(claimTarget(true, "admin")).toBe("/pro");
  });
});

describe("saving a card", () => {
  it("shows no save control at all when the page passes no handler", async () => {
    // What a signed-out reader gets. A pill that cannot save is a promise
    // broken once per card.
    renderCard(BERGAMO);
    await expand();
    expect(screen.queryByRole("button", { name: /^save$/i })).not.toBeInTheDocument();
  });

  it("asks the page to save, and says which card and which direction", async () => {
    const onToggleSave = vi.fn();
    renderCard(BERGAMO, undefined, { onToggleSave });
    const user = await expand();
    await user.click(screen.getByRole("button", { name: /^save$/i }));
    expect(onToggleSave).toHaveBeenCalledWith("e1", true);
  });

  it("carries the saved state in the label, not only in the colour", async () => {
    const onToggleSave = vi.fn();
    renderCard(BERGAMO, undefined, { saved: true, onToggleSave });
    const user = await expand();
    const pill = screen.getByRole("button", { name: /^saved$/i, pressed: true });
    await user.click(pill);
    expect(onToggleSave).toHaveBeenCalledWith("e1", false);
  });
});

describe("the verified mark", () => {
  it("shows the tick for a swept listing once its claim is verified", async () => {
    // The Phase C line: verified = pro_submission OR card.claimed — a swept
    // card flips to the tick the moment the admin verifies the claim,
    // whatever its source says.
    renderCard({ ...BERGAMO, source: "admin_search", claimed: true });
    await expand();
    expect(screen.getByLabelText(en.cards.verifiedAria)).toBeInTheDocument();
  });
});

describe("sharing a card", () => {
  const LINK = "https://laiive.com/?event=e1";

  /** The panel is closed until the card is open and the share pill tapped. */
  async function openShare(card: EventCard) {
    renderCard(card);
    const user = await expand();
    await user.click(screen.getByRole("button", { name: en.cards.share }));
    return user;
  }

  /** What the browser says about the pointer, which jsdom cannot. */
  function stubPointer(coarse: boolean) {
    Object.defineProperty(window, "matchMedia", {
      value: (query: string) => ({ matches: coarse && query === "(pointer: coarse)" }),
      configurable: true,
    });
    return () => {
      delete (window as { matchMedia?: unknown }).matchMedia;
    };
  }

  it("points the share at laiive, opening on this card", () => {
    expect(shareLink(BERGAMO)).toBe(LINK);
    // A uid is a uuid today, and still data on its way into a URL.
    expect(shareLink({ ...BERGAMO, uid: "a b&c" })).toBe("https://laiive.com/?event=a%20b%26c");
  });

  it("carries the night and one link, so WhatsApp previews laiive", () => {
    const ticketed = { ...BERGAMO, ticket_url: "https://dice.fm/event/bobsin" };
    const message = shareMessage(ticketed, "Ink Club, Bergamo", "Sat 22 Aug, 22:00");
    expect(message).toBe(`BobSin — Ink Club, Bergamo · Sat 22 Aug, 22:00\n${LINK}`);
    // WhatsApp previews the first URL in a message and only that one, so the
    // ticket link stays on the card rather than competing for the preview.
    expect(message.match(/https?:\/\/\S+/g)).toEqual([LINK]);
    // A card with no place and no date still says something and still links.
    expect(shareMessage(BERGAMO, "", null)).toBe(`BobSin\n${LINK}`);
  });

  it("makes WhatsApp a real link that carries the whole message", async () => {
    await openShare(BERGAMO);
    const href = screen.getByRole("link", { name: "WhatsApp" }).getAttribute("href") ?? "";
    // Not wa.me: that redirect turns emoji into U+FFFD.
    expect(href.startsWith("https://api.whatsapp.com/send?text=")).toBe(true);
    const lines = decodeURIComponent(href.slice(href.indexOf("text=") + 5)).split("\n");
    expect(lines).toEqual([
      expect.stringMatching(/^BobSin — train station square, Bergamo · Sat 22 Aug · 22:00$/),
      LINK,
    ]);
  });

  it("gives Facebook the link and nothing else, since it drops text", async () => {
    await openShare(BERGAMO);
    expect(screen.getByRole("link", { name: "Facebook" }).getAttribute("href")).toBe(
      `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(LINK)}`,
    );
  });

  it("sends Facebook through the sheet on a phone, where its share link fails", async () => {
    // sharer.php has errored on iPhones with the Facebook app since late 2025.
    // The sheet gets a bare url: a link is all Facebook's target accepts.
    const share = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "share", { value: share, configurable: true });
    const restorePointer = stubPointer(true);
    try {
      const user = await openShare(BERGAMO);
      expect(screen.queryByRole("link", { name: "Facebook" })).not.toBeInTheDocument();
      await user.click(screen.getByRole("button", { name: "Facebook" }));
      expect(share).toHaveBeenCalledWith({ url: LINK });
    } finally {
      delete (navigator as { share?: unknown }).share;
      restorePointer();
    }
  });

  it("keeps Facebook a link on a desktop that has a share sheet", async () => {
    // Desktop Chrome and Edge have navigator.share and a sheet that lists
    // almost nothing, so the sheet existing is not the test — the pointer is.
    Object.defineProperty(navigator, "share", { value: vi.fn(), configurable: true });
    const restorePointer = stubPointer(false);
    try {
      await openShare(BERGAMO);
      expect(screen.getByRole("link", { name: "Facebook" })).toBeInTheDocument();
    } finally {
      delete (navigator as { share?: unknown }).share;
      restorePointer();
    }
  });

  it("offers no sheet where the browser has none, even on a phone", async () => {
    // Android in-app browsers: a finger and no navigator.share. The sheet
    // button is absent, and Facebook must stay a link rather than become a
    // button that calls something undefined.
    const restorePointer = stubPointer(true);
    try {
      await openShare(BERGAMO);
      expect(screen.queryByRole("button", { name: en.cards.shareMore })).not.toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Facebook" })).toBeInTheDocument();
    } finally {
      restorePointer();
    }
  });

  it("says what the Instagram icon really does, and does it", async () => {
    // Instagram has no share link. The tap copies the message and the anchor
    // opens Instagram; the label must not promise more than that.
    await openShare(BERGAMO);
    const writeText = vi.spyOn(navigator.clipboard, "writeText");
    const instagram = screen.getByRole("link", { name: en.cards.shareInstagram });
    expect(instagram.getAttribute("href")).toBe("https://www.instagram.com/");

    // Synchronous on purpose: the copy starts inside the tap, and the tap
    // still reaches the anchor. A link into an app only opens on a direct tap.
    expect(fireEvent.click(instagram)).toBe(true);
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining(`\n${LINK}`));
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith(en.cards.sharePaste));
  });

  it("copies the link on the copy row, and only the link", async () => {
    const user = await openShare(BERGAMO);
    const writeText = vi.spyOn(navigator.clipboard, "writeText");
    // The row shows what it copies, without the scheme.
    expect(screen.getByText("laiive.com/?event=e1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: en.cards.shareCopy }));
    expect(writeText).toHaveBeenCalledWith(LINK);
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith(en.cards.shareCopied));
  });

  it("says so when the clipboard is refused", async () => {
    // In-app browsers and insecure contexts refuse it; the link stays on screen.
    const user = await openShare(BERGAMO);
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("denied"));
    await user.click(screen.getByRole("button", { name: en.cards.shareCopy }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(en.cards.shareCopyFailed));
    expect(toast.success).not.toHaveBeenCalled();
  });

  it("hands the sheet one string and no url, and stays quiet when it is closed", async () => {
    // Closing the sheet rejects with AbortError. The spy only records: a
    // vi.fn() that returned the promise would attach its own handler to it
    // and hide a missing catch, and an unhandled rejection is what fails this.
    const shared = vi.fn();
    Object.defineProperty(navigator, "share", {
      value: (data: ShareData) => {
        shared(data);
        return Promise.reject(new DOMException("closed", "AbortError"));
      },
      configurable: true,
    });
    try {
      const user = await openShare(BERGAMO);
      await user.click(screen.getByRole("button", { name: en.cards.shareMore }));

      // iOS hands `text` and `url` to each app separately and several keep
      // only one, so the link travels inside the text.
      expect(shared).toHaveBeenCalledTimes(1);
      const data = shared.mock.calls[0]?.[0] as ShareData;
      expect(Object.keys(data)).toEqual(["text"]);
      expect(data.text).toContain(LINK);
      expect(toast.error).not.toHaveBeenCalled();
    } finally {
      delete (navigator as { share?: unknown }).share;
    }
  });
});

describe("the tickets and the other nights the same day", () => {
  it("opens the ticket link, and says so when the night has none", async () => {
    const { rerender } = renderCard({ ...BERGAMO, ticket_url: "https://dice.fm/event/bobsin" });
    await expand();
    const link = screen.getByRole("link", { name: en.cards.tickets });
    expect(link).toHaveAttribute("href", "https://dice.fm/event/bobsin");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.className).toContain("h-12");
    rerender(<EventCardView card={{ ...BERGAMO, ticket_url: null }} language="en" claimTo="/auth?kind=pro" />);
    expect(screen.queryByRole("link", { name: en.cards.tickets })).toBeNull();
    expect(screen.getByText(en.cards.noTickets)).toBeInTheDocument();
  });

  it("lists up to two other nights the same day, nearest first, and a tap opens one", async () => {
    const onOpen = vi.fn();
    const same = (uid: string, name: string, lat: number, hour = "21"): EventCard => ({
      ...BERGAMO,
      uid,
      name,
      lat,
      lng: 9.67,
      start_at: `2026-08-22T${hour}:00:00Z`,
    });
    renderCard({ ...BERGAMO, lat: 45.7, lng: 9.67 }, undefined, {
      others: [
        same("far", "Far Gig", 45.9),
        same("near", "Near Gig", 45.71),
        same("mid", "Mid Gig", 45.75),
        { ...same("tomorrow", "Tomorrow Gig", 45.7), start_at: "2026-08-23T20:00:00Z" },
      ],
      onOpen,
    });
    const user = await expand();
    expect(screen.getByText(en.cards.alsoNearby("Saturday"))).toBeInTheDocument();
    const rows = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(rows).toHaveLength(2);
    expect(rows[0]).toContain("Near Gig");
    expect(rows[1]).toContain("Mid Gig");
    expect(screen.queryByText("Tomorrow Gig")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Near Gig" }));
    expect(onOpen).toHaveBeenCalledWith("near");
  });
});
