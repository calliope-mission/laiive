import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProOrg from "./ProOrg";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const auth = vi.hoisted(() => ({
  state: { user: { id: "u1" } as { id: string } | null, role: "pro", isLoading: false },
}));
vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

// The whole data layer is stubbed: this spec is about which panels the screen
// decides to draw, and the queries themselves are covered in
// organizations.test.ts and the gateway's claims.test.ts.
const data = vi.hoisted(() => ({
  orgs: [] as unknown[],
  claims: [] as unknown[],
  roster: [] as unknown[],
  hits: [] as unknown[],
  events: [] as unknown[],
  /** The uids the page last asked for — the window, not the fixture. */
  requested: [] as string[],
  promoter: null as unknown,
  invitations: [] as unknown[],
  /** What the graph answers for the managed venue or artist being edited. */
  entities: [] as unknown[],
  /** People asking to join, as the roster lists them. */
  joinRequests: [] as unknown[],
  create: vi.fn(),
  setRelation: vi.fn(),
  invite: vi.fn(),
  revoke: vi.fn(),
  editEntity: vi.fn(),
  upload: vi.fn(),
  match: vi.fn(),
  decide: vi.fn(),
  setRole: vi.fn(),
  leave: vi.fn(),
  remove: vi.fn(),
}));

vi.mock("@/api/organizations", () => ({
  useMyOrgs: () => ({ data: data.orgs, isLoading: false }),
  useOrgClaims: () => ({ data: data.claims }),
  useEntitiesByUid: () => ({ data: data.entities }),
  usePendingJoinRequests: () => ({ data: data.joinRequests }),
  useDecideJoinRequest: () => ({ mutate: data.decide, isPending: false }),
  useSetRole: () => ({ mutate: data.setRole, isPending: false }),
  useLeaveOrg: () => ({ mutate: data.leave, isPending: false }),
  useRemoveMember: () => ({ mutate: data.remove, isPending: false }),
  // The identity step on the empty state.
  useOrgMatch: () => ({ mutateAsync: data.match, isPending: false }),
  useRequestJoin: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useMyJoinRequests: () => ({ data: [] }),
  useOrgEvents: (_orgId: string, uids: string[]) => {
    // Record the window: what the page chose to ask for is the behaviour under
    // test, and a mock that ignores its argument would pass either way.
    data.requested = uids;
    return { data: data.events };
  },
  useRoster: () => ({ data: data.roster }),
  useEntitySearch: () => ({ data: data.hits, isFetching: false }),
  useCreateOrg: () => ({ mutateAsync: data.create, isPending: false }),
  useUpdateOrg: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useSetRelation: () => ({ mutateAsync: data.setRelation, isPending: false }),
  useCreateClaim: () => ({ mutate: vi.fn(), mutateAsync: vi.fn(), isPending: false }),
  useWithdrawClaim: () => ({ mutate: vi.fn() }),
  usePendingInvitations: () => ({ data: data.invitations }),
  useInvite: () => ({ mutate: data.invite, isPending: false }),
  useRevokeInvitation: () => ({ mutate: data.revoke, isPending: false }),
}));
vi.mock("@/api/profile", () => ({
  usePromoterProfile: () => ({ data: data.promoter }),
}));
vi.mock("@/pro/api/push", () => ({ editEntity: data.editEntity }));
vi.mock("@/pro/api/media", () => ({
  IMAGE_ACCEPT: "image/jpeg,image/png,image/webp",
  IMAGE_MAX_BYTES: 2 * 1024 * 1024,
  uploadEntityImage: data.upload,
}));
// The identity step is the pro grant too; the founding itself is covered in
// OrgIdentity.test.tsx. Here it only has to not dial out.
vi.mock("@/api/becomePromoter", () => ({ becomePromoter: vi.fn() }));

const OWNED = {
  id: "org-1",
  kind: "venue",
  display_name: "Razzmatazz",
  address: null,
  website: null,
  phone: null,
  contact_email: null,
  role: "owner",
  relation: null,
};

/** A venue the organisation claimed, as the managed list shows it. */
const CLAIMED_VENUE = {
  id: "c1",
  org_id: "org-1",
  entity_type: "venue",
  entity_uid: "v1",
  entity_name: "Razzmatazz",
  basis: "claimed",
  verified: false,
  status: "active",
  created_at: "2026-09-01T00:00:00Z",
};

function renderPage(tab?: "scenes" | "artists" | "events") {
  return renderWith(<ProOrg />, { route: tab ? `/pro/org?tab=${tab}` : "/pro/org" });
}

beforeEach(() => {
  auth.state = { user: { id: "u1" }, role: "pro", isLoading: false };
  data.orgs = [];
  data.claims = [];
  data.roster = [];
  data.hits = [];
  data.events = [];
  data.requested = [];
  data.promoter = null;
  data.invitations = [];
  data.entities = [];
  data.joinRequests = [];
  data.create.mockReset().mockResolvedValue("org-1");
  data.setRelation.mockReset().mockResolvedValue(undefined);
  data.invite.mockReset();
  data.revoke.mockReset();
  data.match.mockReset().mockResolvedValue({ orgs: [], hits: [] });
  data.decide.mockReset();
  data.setRole.mockReset();
  data.leave.mockReset();
  data.remove.mockReset();
  data.editEntity
    .mockReset()
    .mockResolvedValue({ status: "updated", uid: "v1", changed: {}, warnings: [], message: "" });
  data.upload.mockReset().mockResolvedValue("https://x/media/venue/v1/r.png");
});

describe("/pro/org", () => {
  it("opens on the three questions when the promoter belongs to nothing", () => {
    renderPage();
    expect(screen.getByText(en.org.noneTitle)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: en.org.next })).toBeInTheDocument();
    // Nothing to claim for yet, so the picker is not offered.
    expect(screen.queryByText(en.org.searchVenue)).not.toBeInTheDocument();
  });

  it("seeds the first organisation's name from the old promoter profile", () => {
    // A promoter who typed their name into the old free-text profile should
    // not have to type it again to get an organisation.
    data.promoter = { org_name: "Sala Apolo", managed_venues: [], managed_artists: [] };
    renderPage();
    expect(screen.getByPlaceholderText(en.org.namePlaceholder)).toHaveValue("Sala Apolo");
  });

  it("lets the seeded name be cleared", async () => {
    // The seed used to be a fallback for an empty box, so deleting the last
    // character put it straight back and the field could not be emptied.
    data.promoter = { org_name: "Sala Apolo", managed_venues: [], managed_artists: [] };
    renderPage();
    const field = screen.getByPlaceholderText(en.org.namePlaceholder);
    await userEvent.clear(field);
    expect(field).toHaveValue("");
    expect(screen.getByRole("button", { name: en.org.next })).toBeDisabled();
  });

  it("founds the organisation with its kind, from the three answers", async () => {
    // kind was never asked before: orgs.ts filed every first publish as a
    // promoter, so a band that published first was a promoter for good. The
    // relation is no longer asked here; the roster edits it later.
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: en.org.askArtist }));
    await userEvent.type(screen.getByPlaceholderText(en.org.namePlaceholder), "Ana Beck Quartet");
    await userEvent.type(screen.getByPlaceholderText(en.org.cityPlaceholder), "Barcelona");
    await userEvent.click(screen.getByRole("button", { name: en.org.next }));
    await userEvent.click(await screen.findByRole("button", { name: en.org.create }));

    expect(data.create).toHaveBeenCalledWith({
      kind: "artist",
      display_name: "Ana Beck Quartet",
      website: null,
      phone: null,
      contact_email: null,
    });
  });

  it("will not continue without what you are and where you are", async () => {
    renderPage();
    await userEvent.type(screen.getByPlaceholderText(en.org.namePlaceholder), "Razzmatazz");
    expect(screen.getByRole("button", { name: en.org.next })).toBeDisabled();
  });

  it("shows your seat and lets you describe it", async () => {
    data.orgs = [OWNED];
    data.roster = [
      { user_id: "u1", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Oscar" },
      { user_id: "u2", role: "member", relation: null, created_at: "2026-09-02", display_name: "Ada" },
      // Migration 25 not applied, or a member who never set a name: the uid is
      // what the roster showed for everyone before, so it stays the fallback.
      { user_id: "u3", role: "member", relation: null, created_at: "2026-09-03", display_name: null },
    ];
    renderPage();

    // Every seat carries a name now, not just your own.
    expect(screen.getByText("Oscar")).toBeInTheDocument();
    expect(screen.getByText("Ada")).toBeInTheDocument();
    expect(screen.getByText("u3")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText(en.org.relation), "freelance");
    expect(data.setRelation).toHaveBeenCalledWith({ orgId: "org-1", relation: "freelance" });
  });

  it("lets an owner set every seat but their own, and decides who is asking in", async () => {
    data.orgs = [OWNED];
    data.roster = [
      { user_id: "u1", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Oscar" },
      { user_id: "u2", role: "member", relation: null, created_at: "2026-09-02", display_name: "Ada" },
    ];
    data.joinRequests = [
      {
        id: "jr-1",
        user_id: "u9",
        message: "I book the Tuesdays",
        created_at: "2026-10-16T00:00:00Z",
        display_name: "Ana",
      },
    ];
    renderPage();

    // One seat picker: Ada's. Your own role is never yours to set.
    const pickers = screen.getAllByRole("combobox", { name: en.org.role });
    expect(pickers).toHaveLength(1);
    await userEvent.selectOptions(pickers[0]!, "admin");
    expect(data.setRole).toHaveBeenCalledWith({ userId: "u2", role: "admin" }, expect.anything());

    expect(screen.getByText(en.org.joinRequestsTitle)).toBeInTheDocument();
    expect(screen.getByText("Ana")).toBeInTheDocument();
    expect(screen.getByText("I book the Tuesdays")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.joinAccept }));
    expect(data.decide).toHaveBeenCalledWith({ id: "jr-1", verb: "accept" }, expect.anything());
  });

  it("keeps the only owner from leaving, and nudges them to add a second", () => {
    data.orgs = [OWNED];
    data.roster = [
      { user_id: "u1", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Oscar" },
      { user_id: "u2", role: "member", relation: null, created_at: "2026-09-02", display_name: "Ada" },
    ];
    renderPage();
    expect(screen.getByRole("button", { name: en.org.leave })).toBeDisabled();
    expect(screen.getByText(en.org.secondOwnerNudge)).toBeInTheDocument();
  });

  it("lets a member leave, and offers them no seat controls", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.roster = [
      { user_id: "u1", role: "member", relation: null, created_at: "2026-09-02", display_name: "Oscar" },
      { user_id: "u2", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Ada" },
    ];
    renderPage();

    expect(screen.queryByRole("combobox", { name: en.org.role })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.org.remove })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.leave }));
    expect(data.leave).toHaveBeenCalledWith("org-1", expect.anything());
  });

  it("lets an admin seat remove members but not the owner", async () => {
    data.orgs = [{ ...OWNED, role: "admin" }];
    data.roster = [
      { user_id: "u1", role: "admin", relation: null, created_at: "2026-09-02", display_name: "Oscar" },
      { user_id: "u2", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Ada" },
      { user_id: "u3", role: "member", relation: null, created_at: "2026-09-03", display_name: "Bo" },
    ];
    renderPage();

    const removes = screen.getAllByRole("button", { name: en.org.remove });
    expect(removes).toHaveLength(1);
    await userEvent.click(removes[0]!);
    expect(data.remove).toHaveBeenCalledWith("u3", expect.anything());
  });

  it("opens on the recent events and keeps the rest one click away", async () => {
    // The uid list is claim order, which is newest-published first, so the
    // default window is the last five without a second query. Anything beyond
    // that is a button — the retriever refuses more than 50 uids per lookup,
    // so the page size cannot silently become a failed request.
    data.orgs = [OWNED];
    data.claims = Array.from({ length: 8 }, (_, i) => ({
      id: `c${i}`,
      org_id: "org-1",
      entity_type: "event",
      entity_uid: `e${i}`,
      entity_name: `Night ${i}`,
      basis: "created",
      verified: true,
      status: "active",
      created_at: `2026-09-0${i + 1}`,
    }));
    renderPage("events");

    expect(data.requested).toHaveLength(5);
    await userEvent.click(screen.getByRole("button", { name: en.org.eventsAll(8) }));
    expect(data.requested).toHaveLength(8);
  });

  it("splits the organisation into four tabs and opens on its details", async () => {
    // Owner, 2026-10-28: organisation, scenes, artists, events. The tab is in
    // the URL, so a reload or a shared link lands on the same one.
    data.orgs = [OWNED];
    data.roster = [
      { user_id: "u1", role: "owner", relation: null, created_at: "2026-09-01", display_name: "Oscar" },
    ];
    renderPage();

    for (const label of Object.values(en.org.tabs)) {
      expect(screen.getByRole("button", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByRole("button", { name: en.org.tabs.org })).toHaveAttribute("aria-pressed", "true");
    // Your seat is a fact about this organisation, so it sits on its tab.
    expect(screen.getByText(en.org.rosterTitle)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: en.org.tabs.artists }));
    expect(screen.queryByText(en.org.rosterTitle)).not.toBeInTheDocument();
    expect(screen.getByText(en.org.searchArtist)).toBeInTheDocument();
  });
  it("keeps published events out of the list you manage", async () => {
    // The two are different relationships: a venue is claimed and reviewed, an
    // event is yours because you published it. Rendering them in one list put a
    // "stop managing" button next to an event, which reads as unpublishing it.
    data.orgs = [OWNED];
    data.claims = [
      { ...CLAIMED_VENUE, verified: true },
      {
        id: "c2",
        org_id: "org-1",
        entity_type: "event",
        entity_uid: "e1",
        entity_name: "Techno Night",
        basis: "created",
        verified: true,
        status: "active",
        created_at: "2026-09-01T00:00:00Z",
      },
    ];
    data.events = [
      {
        uid: "e1",
        name: "Techno Night",
        start_at: "2026-10-01T22:00:00+02:00",
        venue: "Razzmatazz",
        city: "Barcelona",
        source: "pro_submission",
        artists: [],
        genres: [],
      },
    ];
    renderPage("scenes");

    // The scenes tab lists the venue alone; "stop managing" only appears
    // inside its opened form, never on a row.
    expect(screen.queryByText("Techno Night")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: en.org.editEvent })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: en.org.withdraw })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    expect(screen.getAllByRole("button", { name: en.org.withdraw })).toHaveLength(1);
    // The event is on its own tab, as a card.
    await userEvent.click(screen.getByRole("button", { name: en.org.tabs.events }));
    expect(screen.getByText("Techno Night")).toBeInTheDocument();
  });

  it("shows the org, its claims and the picker to an owner", async () => {
    data.orgs = [OWNED];
    data.claims = [CLAIMED_VENUE];
    renderPage();

    expect(screen.getByText("Razzmatazz", { selector: "span.font-bebas" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.tabs.scenes }));
    expect(screen.getByText(en.org.searchVenue)).toBeInTheDocument();
    // An unverified claim reads as in review, never as verified.
    expect(screen.getByText(en.org.pending)).toBeInTheDocument();
    expect(screen.queryByText(en.org.verified)).not.toBeInTheDocument();
    // Withdrawing is the last thing in the opened form, not a button on the row.
    expect(screen.queryByRole("button", { name: en.org.withdraw })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    expect(screen.getByRole("button", { name: en.org.withdraw })).toBeInTheDocument();
  });

  it("lets a member open a managed venue and sends only what changed", async () => {
    // The server lets any seat of the holding organisation edit, and the event
    // rows already offered it to everyone; the venue rows had no door at all.
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [
      {
        uid: "v1",
        name: "Razzmatazz",
        venue_type: "club",
        address: "Carrer dels Almogàvers 122",
        city: "Barcelona",
        capacity: 2000,
        description: null,
      },
    ];
    renderPage("scenes");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    const capacity = screen.getByLabelText(en.org.capacityField);
    expect(capacity).toHaveValue(2000);
    expect(screen.getByLabelText(en.org.address)).toHaveValue("Carrer dels Almogàvers 122");

    await userEvent.clear(capacity);
    await userEvent.type(capacity, "1500");
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.editEntity).toHaveBeenCalledWith("venues", "v1", { capacity: 1500 });
  });

  it("sends an artist's genres up as a list", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [
      { ...CLAIMED_VENUE, entity_type: "artist", entity_uid: "a1", entity_name: "Ana Beck Quartet" },
    ];
    data.entities = [
      { uid: "a1", name: "Ana Beck Quartet", genres: ["jazz"], city: null, description: null },
    ];
    renderPage("artists");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    await userEvent.type(screen.getByLabelText(en.org.genres), ", funk");
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.editEntity).toHaveBeenCalledWith("artists", "a1", { genres: ["jazz", "funk"] });
  });

  it("uploads a picked photo on save and sends its url with the edit", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [{ uid: "v1", name: "Razzmatazz", capacity: 2000 }];
    renderPage("scenes");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    await userEvent.upload(
      screen.getByLabelText(en.org.photo),
      new File(["x"], "a.png", { type: "image/png" }),
    );
    // Nothing is sent on pick alone: the photo rides the save like any field.
    expect(data.upload).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.upload).toHaveBeenCalledWith("venue", "v1", expect.any(File));
    expect(data.editEntity).toHaveBeenCalledWith("venues", "v1", {
      image_url: "https://x/media/venue/v1/r.png",
    });
  });

  it("refuses a photo over the bucket's cap before uploading anything", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [{ uid: "v1", name: "Razzmatazz", capacity: 2000 }];
    renderPage("scenes");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    await userEvent.upload(
      screen.getByLabelText(en.org.photo),
      new File([new Uint8Array(3 * 1024 * 1024)], "big.png", { type: "image/png" }),
    );
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.upload).not.toHaveBeenCalled();
    expect(data.editEntity).not.toHaveBeenCalled();
  });

  it("removes a photo with a null, and shows none meanwhile", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [{ uid: "v1", name: "Razzmatazz", image_url: "https://x/old.jpg" }];
    const { container } = renderPage("scenes");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    expect(container.querySelector("img[src='https://x/old.jpg']")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.photoRemove }));
    // The logo in the header is an <img> too: ask for the photo by its url.
    expect(container.querySelector("img[src='https://x/old.jpg']")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.upload).not.toHaveBeenCalled();
    expect(data.editEntity).toHaveBeenCalledWith("venues", "v1", { image_url: null });
  });

  it("closes without a call when nothing changed", async () => {
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [{ uid: "v1", name: "Razzmatazz", capacity: 2000 }];
    renderPage("scenes");

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    await userEvent.click(screen.getByRole("button", { name: en.org.save }));

    expect(data.editEntity).not.toHaveBeenCalled();
    expect(screen.queryByLabelText(en.org.capacityField)).not.toBeInTheDocument();
  });

  it("shows the details of the organisation whose tab is open", async () => {
    // The fields are copied into state on mount; without the key on the
    // details panel, switching tabs kept the first organisation's address on
    // screen and saved it into the second.
    data.orgs = [
      { ...OWNED, address: "Carrer dels Almogàvers 122" },
      { ...OWNED, id: "org-2", display_name: "Sala Apolo", address: "Carrer Nou de la Rambla 113" },
    ];
    renderPage();

    expect(screen.getByDisplayValue("Carrer dels Almogàvers 122")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Sala Apolo" }));
    expect(screen.getByDisplayValue("Carrer Nou de la Rambla 113")).toBeInTheDocument();
  });

  it("shows a verified claim as verified", () => {
    data.orgs = [OWNED];
    data.claims = [
      {
        id: "c1",
        org_id: "org-1",
        entity_type: "venue",
        entity_uid: "v1",
        entity_name: "Razzmatazz",
        basis: "created",
        verified: true,
        status: "active",
        created_at: "2026-09-01T00:00:00Z",
      },
    ];
    renderPage("scenes");
    expect(screen.getByText(en.org.verified)).toBeInTheDocument();
    expect(screen.queryByText(en.org.pending)).not.toBeInTheDocument();
  });

  it("gives a plain member no way to claim or withdraw", async () => {
    // The gateway refuses a member seat anyway; the screen should not offer
    // a button whose only outcome is a 403. Editing is the one thing it may do.
    data.orgs = [{ ...OWNED, role: "member" }];
    data.claims = [CLAIMED_VENUE];
    data.entities = [{ uid: "v1", name: "Razzmatazz", capacity: 2000 }];
    renderPage();

    expect(screen.getByText(en.org.readOnlyNote)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.org.save })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.tabs.scenes }));
    expect(screen.queryByText(en.org.searchVenue)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: en.org.editEvent }));
    expect(screen.getByLabelText(en.org.capacityField)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.org.withdraw })).not.toBeInTheDocument();
  });

  it("does not show the old free-text names at all any more", () => {
    // The section was a prompt to re-claim each name properly. It never moved
    // anybody to act, and it put dead text under a heading about what the
    // organisation manages.
    data.orgs = [OWNED];
    data.promoter = {
      org_name: "Razzmatazz",
      managed_venues: ["Sala Clamores"],
      managed_artists: ["Ana Beck Quartet"],
    };
    renderPage();

    expect(screen.queryByText("Sala Clamores")).not.toBeInTheDocument();
    expect(screen.queryByText("Ana Beck Quartet")).not.toBeInTheDocument();
  });

  it("offers the invite control to an admin, with no way to grant ownership", () => {
    data.orgs = [OWNED];
    renderPage();

    expect(screen.getByText(en.org.inviteTitle)).toBeInTheDocument();
    expect(screen.getByLabelText(en.org.inviteEmail)).toBeInTheDocument();
    // An address and a send button, nothing else. The seat picker made the
    // common case carry a decision nobody was asking to make.
    expect(
      screen.queryByRole("combobox", { name: en.org.inviteTitle }),
    ).not.toBeInTheDocument();
  });

  it("keeps the explanation behind the (i) rather than on screen always", async () => {
    data.orgs = [OWNED];
    renderPage();

    expect(screen.queryByText(en.org.inviteNote)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.inviteWhat }));
    expect(screen.getByText(en.org.inviteNote)).toBeInTheDocument();
  });

  it("invites as a member, sending no seat at all", async () => {
    data.orgs = [OWNED];
    renderPage();

    await userEvent.type(screen.getByLabelText(en.org.inviteEmail), "ana@sala.cat");
    await userEvent.click(screen.getByRole("button", { name: en.org.inviteSend }));

    expect(data.invite).toHaveBeenCalledWith({ email: "ana@sala.cat" }, expect.anything());
  });

  it("hides the invite control from a plain member seat", () => {
    // "admins read invitations" would give them an empty list anyway, and the
    // gateway 403s the POST: a control whose only outcome is a refusal.
    data.orgs = [{ ...OWNED, role: "member" }];
    renderPage();
    expect(screen.queryByText(en.org.inviteTitle)).not.toBeInTheDocument();
  });

  it("will not send an empty address", () => {
    data.orgs = [OWNED];
    renderPage();
    expect(screen.getByRole("button", { name: en.org.inviteSend })).toBeDisabled();
  });

  it("lists what is still pending, and revokes by id", async () => {
    data.orgs = [OWNED];
    data.invitations = [
      {
        id: "inv-1",
        email: "ana@sala.cat",
        role: "member",
        expires_at: "2026-09-22T00:00:00Z",
        created_at: "2026-09-08T00:00:00Z",
      },
    ];
    renderPage();

    expect(screen.getByText(en.org.invitePending)).toBeInTheDocument();
    expect(screen.getByText("ana@sala.cat")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: en.org.inviteRevoke }));
    expect(data.revoke).toHaveBeenCalledWith("inv-1", expect.anything());
  });

  it("says nothing about pending invitations when there are none", () => {
    data.orgs = [OWNED];
    renderPage();
    expect(screen.queryByText(en.org.invitePending)).not.toBeInTheDocument();
  });

  it("sends a signed-out visitor to the promoter door", () => {
    auth.state = { user: null, role: "user", isLoading: false };
    const { container } = renderPage();
    expect(container).toBeEmptyDOMElement();
  });
});
