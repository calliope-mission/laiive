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
  extra: { saved?: boolean; onToggleSave?: (uid: string, next: boolean) => void } = {},
) {
  return renderWith(
    <EventCardView card={card} language="en" claimTo={claimTo} {...extra} />,
  );
}

describe("the time a card prints", () => {
  it("shows the hour at the venue, not on the reader's clock", () => {
    // jsdom runs on this machine's zone; the card must ignore it. Read in UTC
    // this is 20:00 on the 22nd, and in New York 16:00 — neither is the answer.
    renderCard(BERGAMO);
    // "en" formats 12-hour: 22:00 in Rome reads as 10:00 PM on the 22nd.
    // \s rather than a literal space: ICU 72+ separates the time from the
    // meridiem with U+202F, a narrow no-break space, and JS \s matches it.
    expect(screen.getByText(/Sat 22 Aug · 22:00/)).toBeTruthy();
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
    expect(screen.getByText(/Sat 22 Aug · 23:30/)).toBeTruthy();
  });

  it("falls back to the reader's clock when the row carries no zone", () => {
    // Rows written before the writer resolved zones. A card with no date at
    // all would be worse than one on the wrong clock.
    const { container } = renderCard({ ...BERGAMO, timezone: null });
    expect(container.textContent).toMatch(/2[123] Aug/);
  });

  it("does not throw on a zone Intl does not know", () => {
    const { container } = renderCard({ ...BERGAMO, timezone: "Mars/Olympus" });
    expect(container.textContent).toContain("BobSin");
  });

  it("leads the third line with up to two genres, then place and date", () => {
    renderCard({ ...BERGAMO, genres: ["blues", "indie-rock", "jazz"] });
    expect(
      screen.getByText(/^blues, indie rock · train station square, Bergamo · /),
    ).toBeInTheDocument();
    expect(screen.queryByText(/jazz/)).toBeNull();
  });

  it("puts the kind of night before the genre, and never prints a concert", () => {
    renderCard({ ...BERGAMO, format: "tribute", genres: ["rock"] });
    expect(screen.getByText(/^tribute - rock · /)).toBeInTheDocument();
    renderCard({ ...BERGAMO, name: "Gig", format: "concert", genres: ["rock"] });
    expect(screen.getByText(/^rock · train station square/)).toBeInTheDocument();
  });

  it("puts the festival's name first on the tag line", () => {
    renderCard({ ...BERGAMO, group: "Club to Club", format: "festival", genres: ["electronic"] });
    expect(screen.getByText(/^Club to Club - festival - electronic · /)).toBeInTheDocument();
  });

  it("lists only the artists the event name does not already say", () => {
    renderCard({ ...BERGAMO, artists: ["BobSin", "Ana Beck Quartet"] });
    expect(screen.getByText("Ana Beck Quartet")).toBeInTheDocument();
    renderCard({ ...BERGAMO, name: "Night Out", artists: ["bobsin"] });
    expect(screen.getByText("bobsin")).toBeInTheDocument();
  });

  it("names its icon-only controls for screen readers", () => {
    renderCard(
      { ...BERGAMO, lat: 45.7, lng: 9.67, ticket_url: "https://t.example" },
      undefined,
      { saved: false, onToggleSave: () => undefined },
    );
    const names = screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"));
    expect(names).toEqual(expect.arrayContaining([en.cards.save, en.cards.share]));
    // No tickets pill (owner, 2026-10-15): the night's page is a link in the
    // read-more. The row is the filled secondary, 44px tall, the share a 44px
    // circle.
    expect(screen.queryByRole("link", { name: en.cards.tickets })).toBeNull();
    const share = screen.getByRole("button", { name: en.cards.share });
    expect(share.className).toContain("h-11 w-11");
    expect(share.className).toContain("bg-pill");
    expect(screen.getByRole("button", { name: en.cards.readMore }).className).toContain("h-11");
  });

  it("shows a description cut on a boundary, and the whole of it on read more", async () => {
    const description =
      "A tribute to the Pink Floyd albums, played in full with lights and video. " +
      "Doors open at nine, the band is on at ten, tickets at the door or in advance online. " +
      "The bar stays open until two, and the last bus into town leaves at half past one.";
    renderCard({ ...BERGAMO, description, artists: ["SHINE ON PROJECT"] });
    // The shouted lineup reads in title case.
    expect(screen.getByText("Shine On Project")).toBeInTheDocument();
    // The first two sentences fit the cut; the third does not, and no word is split.
    expect(
      screen.getByText(
        "A tribute to the Pink Floyd albums, played in full with lights and video. " +
          "Doors open at nine, the band is on at ten, tickets at the door or in advance online.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(description)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(screen.getByText(description)).toBeInTheDocument();
  });

  it("wears the magenta edge at rest, in hand and when picked alike", async () => {
    // Coordinates give the card a read-more (the directions live there).
    const { rerender } = renderCard({ ...BERGAMO, lat: 45.7, lng: 9.67 });
    const card = () => screen.getByRole("article");
    // Every card (owner, 2026-10-16): a day of lime at rest before, and a
    // neutral hairline with pink for the card in hand before that.
    expect(card().className).toContain("border-pink");
    await userEvent.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(card().className).toContain("border-pink");
    rerender(
      <EventCardView card={BERGAMO} language="en" claimTo="/auth?kind=pro" selected />,
    );
    expect(card().className).toContain("border-pink");
    expect(card().className).not.toContain("border-lime");
  });

  it("puts the way there in the read-more text, in lime, with no map of its own", async () => {
    const user = userEvent.setup();
    renderCard({ ...BERGAMO, lat: 45.7, lng: 9.67 });
    // The card's map went (owner, 2026-10-15); so did its button.
    expect(screen.queryByRole("button", { name: /map/i })).toBeNull();
    // No description, and still a read-more: the directions live there.
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    const way = screen.getByRole("link", { name: en.cards.openMaps });
    expect(way.getAttribute("href")).toContain("query=45.7,9.67");
    // Lime, not the brand pink (owner, 2026-10-16).
    expect(way.className).toContain("text-lime");
    // The map icon comes before the words (owner, 2026-10-15).
    expect(way.firstElementChild?.querySelector("use")?.getAttribute("href")).toBe("#map");
  });

  it("links the night's page under the directions: the ticket link, else the listing", async () => {
    const user = userEvent.setup();
    const listing = "https://www.ecodibergamo.it/agenda/bobsin";
    const both = { ...BERGAMO, ticket_url: "https://dice.fm/event/bobsin", source_url: listing };
    const { rerender } = renderCard(both);
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    const page = () => screen.getByRole("link", { name: en.cards.source });
    expect(page().getAttribute("href")).toBe("https://dice.fm/event/bobsin");
    expect(page().firstElementChild?.querySelector("use")?.getAttribute("href")).toBe("#share");
    // White, so the directions above it are the one lime line (owner, 2026-10-16).
    expect(page().className).toContain("text-text");
    rerender(
      <EventCardView card={{ ...both, ticket_url: null }} language="en" claimTo="/auth?kind=pro" />,
    );
    expect(page().getAttribute("href")).toBe(listing);
    rerender(<EventCardView card={BERGAMO} language="en" claimTo="/auth?kind=pro" />);
    expect(screen.queryByRole("link", { name: en.cards.source })).toBeNull();
  });

  it("sends an approximate card's directions to the venue's name, not the city's centre", async () => {
    const user = userEvent.setup();
    renderCard({ ...BERGAMO, lat: 45.69, lng: 9.67, geocode_precision: "city_centroid" });
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(screen.getByRole("link", { name: en.cards.openMaps }).getAttribute("href")).toContain(
      `query=${encodeURIComponent("train station square, Bergamo")}`,
    );
  });

  it("sends a venue without a pin to its name", async () => {
    const user = userEvent.setup();
    renderCard(BERGAMO);
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(screen.getByRole("link", { name: en.cards.openMaps }).getAttribute("href")).toContain(
      `query=${encodeURIComponent("train station square, Bergamo")}`,
    );
  });

  it("has no directions when the listing named only the town, and says so", async () => {
    // The pin is the town's own point; a link there would send the reader to
    // the middle of Bergamo (owner, 2026-10-15).
    const user = userEvent.setup();
    renderCard({ ...BERGAMO, venue: "Bergamo", lat: 45.69, lng: 9.67 });
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(screen.queryByRole("link", { name: en.cards.openMaps })).toBeNull();
    expect(screen.getByText(en.cards.noDirections)).toBeInTheDocument();
  });

  it("has no directions without a venue at all", async () => {
    const user = userEvent.setup();
    renderCard({ ...BERGAMO, venue: null });
    await user.click(screen.getByRole("button", { name: en.cards.readMore }));
    expect(screen.queryByRole("link", { name: en.cards.openMaps })).toBeNull();
    expect(screen.getByText(en.cards.noDirections)).toBeInTheDocument();
  });

  it("hides the hour when the listing never stated one", () => {
    renderCard({
      ...BERGAMO,
      start_at: "2026-08-22T00:00:00+02:00",
      start_time_known: false,
    });
    expect(screen.queryByText(/AM|PM/)).toBeNull();
    expect(screen.getByText(/Sat 22 Aug · time tbc/)).toBeTruthy();
  });
});

describe("where a card says it came from", () => {
  const WEB: EventCard = {
    ...BERGAMO,
    source: "admin_search",
    source_url: "https://www.ecodibergamo.it/agenda/bobsin",
    source_domain: "ecodibergamo.it",
  };

  it("marks a web-found listing and names the page behind it", async () => {
    const user = userEvent.setup();
    renderCard(WEB);
    // The mark is the affordance; the source is one tap away, not hidden.
    await user.click(screen.getByRole("button", { name: /where did this come from/i }));
    const link = screen.getByRole("link", { name: "ecodibergamo.it" });
    expect(link.getAttribute("href")).toBe(WEB.source_url);
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("invites the promoter to take the listing over, and the invitation is a door", async () => {
    const user = userEvent.setup();
    renderCard(WEB);
    await user.click(screen.getByRole("button", { name: /where did this come from/i }));
    const claim = screen.getByRole("link", { name: /promoter account/i });
    // Signed out (no claimTo passed): the promoter sign-up is the default.
    expect(claim.getAttribute("href")).toBe("/auth?kind=pro");
    // The mark's red, on the call to action itself.
    expect(claim.className).toContain("text-mark-unverified");
  });

  it("points the invitation where the page says the reader belongs", async () => {
    const user = userEvent.setup();
    renderCard(WEB, "/pro");
    await user.click(screen.getByRole("button", { name: /where did this come from/i }));
    expect(screen.getByRole("link", { name: /promoter account/i }).getAttribute("href")).toBe(
      "/pro",
    );
  });

  it("marks a promoter submission as confirmed instead", async () => {
    const user = userEvent.setup();
    renderCard(BERGAMO); // source: pro_submission
    expect(screen.queryByRole("button", { name: /where did this come from/i })).toBeNull();
    await user.click(screen.getByRole("button", { name: /who confirmed this/i }));
    expect(screen.getByText(/confirmed by a promoter/i)).toBeTruthy();
  });

  it("still renders a web card whose source was never recorded", async () => {
    // Every admin_search row written before the writer carried the URL.
    const user = userEvent.setup();
    renderCard({ ...WEB, source_url: null, source_domain: null });
    await user.click(screen.getByRole("button", { name: /where did this come from/i }));
    // No source link, since the page was never recorded. The claim door stays.
    expect(screen.queryByRole("link", { name: /ecodibergamo|original listing/i })).toBeNull();
    expect(screen.getByRole("link", { name: /promoter account/i })).toBeTruthy();
  });

  it("gives a seed row neither mark", () => {
    renderCard({ ...BERGAMO, source: "seed" });
    expect(screen.queryByRole("button", { name: /where did this come from/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /who confirmed this/i })).toBeNull();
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
  it("shows no save control at all when the page passes no handler", () => {
    // What a signed-out reader gets. A pill that cannot save is a promise
    // broken once per card.
    renderCard(BERGAMO);
    expect(screen.queryByRole("button", { name: /^save$/i })).not.toBeInTheDocument();
  });

  it("asks the page to save, and says which card and which direction", async () => {
    const user = userEvent.setup();
    const onToggleSave = vi.fn();
    renderCard(BERGAMO, undefined, { onToggleSave });

    await user.click(screen.getByRole("button", { name: /^save$/i }));
    expect(onToggleSave).toHaveBeenCalledWith("e1", true);
  });

  it("carries the saved state in the label, not only in the colour", async () => {
    const user = userEvent.setup();
    const onToggleSave = vi.fn();
    renderCard(BERGAMO, undefined, { saved: true, onToggleSave });

    const pill = screen.getByRole("button", { name: /^saved$/i, pressed: true });
    await user.click(pill);
    expect(onToggleSave).toHaveBeenCalledWith("e1", false);
  });
});

describe("the verified mark", () => {
  it("shows the tick for a swept listing once its claim is verified", () => {
    // The Phase C line: verified = pro_submission OR card.claimed — a swept
    // card flips to the tick the moment the admin verifies the claim,
    // whatever its source says.
    renderCard({ ...BERGAMO, source: "admin_search", claimed: true });
    expect(screen.getByLabelText(en.cards.verifiedAria)).toBeInTheDocument();
  });
});

describe("sharing a card", () => {
  const LINK = "https://laiive.com/?event=e1";

  /** The panel is closed until the icon is tapped. */
  async function openShare(card: EventCard) {
    const user = userEvent.setup();
    renderCard(card);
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
