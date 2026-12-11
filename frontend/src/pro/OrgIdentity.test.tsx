import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OrgIdentity } from "./OrgIdentity";
import { becomePromoter } from "@/api/becomePromoter";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const auth = vi.hoisted(() => ({
  state: { user: { id: "u1", email: "p@example.com" } as { id: string; email?: string }, role: "user" },
}));
vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

const api = vi.hoisted(() => ({
  create: vi.fn(),
  update: vi.fn(),
  claim: vi.fn(),
  match: vi.fn(),
  requestJoin: vi.fn(),
  waiting: [] as unknown[],
}));
vi.mock("@/api/organizations", () => ({
  useCreateOrg: () => ({ mutateAsync: api.create, isPending: false }),
  useUpdateOrg: () => ({ mutateAsync: api.update, isPending: false }),
  useCreateClaim: () => ({ mutateAsync: api.claim, isPending: false }),
  useOrgMatch: () => ({ mutateAsync: api.match, isPending: false }),
  useRequestJoin: () => ({ mutateAsync: api.requestJoin, isPending: false }),
  useMyJoinRequests: () => ({ data: api.waiting }),
}));
vi.mock("@/api/profile", () => ({ usePromoterProfile: () => ({ data: null }) }));
vi.mock("@/api/becomePromoter", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/becomePromoter")>();
  return { ...actual, becomePromoter: vi.fn() };
});
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));

const grant = vi.mocked(becomePromoter);
const NOTHING = { orgs: [], hits: [] };

beforeEach(() => {
  auth.state = { user: { id: "u1", email: "p@example.com" }, role: "user" };
  api.create.mockReset().mockResolvedValue("org-1");
  api.update.mockReset().mockResolvedValue(undefined);
  api.claim.mockReset().mockResolvedValue({});
  api.match.mockReset().mockResolvedValue(NOTHING);
  api.requestJoin.mockReset().mockResolvedValue({ id: "jr-1", org_id: "org-9", status: "pending" });
  api.waiting = [];
  grant.mockReset().mockResolvedValue(undefined);
});

function renderStart() {
  return renderWith(
    <Routes>
      <Route path="/pro" element={<OrgIdentity />} />
      <Route path="/pro/org" element={<p>your organisation</p>} />
    </Routes>,
    { route: "/pro" },
  );
}

/** The three questions, answered as a band from Barcelona, then continue. */
async function answer(name = "Razzmatazz") {
  await userEvent.click(screen.getByRole("button", { name: en.org.askArtist }));
  await userEvent.type(screen.getByPlaceholderText(en.org.namePlaceholder), name);
  await userEvent.type(screen.getByPlaceholderText(en.org.cityPlaceholder), "Barcelona");
  await userEvent.click(screen.getByRole("button", { name: en.org.next }));
}

async function found() {
  await userEvent.click(await screen.findByRole("button", { name: en.org.create }));
}

describe("the three questions", () => {
  it("continues only once what you are, the name and the city are answered", async () => {
    renderStart();
    const next = screen.getByRole("button", { name: en.org.next });
    expect(next).toBeDisabled();
    await userEvent.type(screen.getByPlaceholderText(en.org.namePlaceholder), "Razzmatazz");
    await userEvent.type(screen.getByPlaceholderText(en.org.cityPlaceholder), "Barcelona");
    expect(next).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: en.org.askVenue }));
    expect(next).toBeEnabled();
    // The name's label follows the answer: a venue is asked for its venue's name.
    expect(screen.getByLabelText(en.org.nameVenue)).toBeInTheDocument();
  });

  it("checks the name, then founds with the answers prefilled, and lands on /pro/org", async () => {
    renderStart();
    await answer();
    expect(api.match).toHaveBeenCalledWith({ kind: "artist", name: "Razzmatazz", city: "Barcelona" });
    // The contact email is the sign-in's; the address starts from the city.
    expect(screen.getByLabelText(en.org.contactEmail)).toHaveValue("p@example.com");
    expect(screen.getByLabelText(en.org.address)).toHaveValue("Barcelona");
    await found();

    // Order matters: create_organization refuses a caller whose user_roles
    // row still says 'user', and the grant is what flips that row.
    // The UI language rides along: the welcome mail is written in it.
    expect(grant).toHaveBeenCalledWith("u1", "Razzmatazz", "en");
    expect(grant.mock.invocationCallOrder[0]).toBeLessThan(api.create.mock.invocationCallOrder[0]!);
    expect(api.create).toHaveBeenCalledWith({
      kind: "artist",
      display_name: "Razzmatazz",
      website: null,
      phone: null,
      contact_email: "p@example.com",
    });
    expect(api.update).toHaveBeenCalledWith({ orgId: "org-1", patch: { address: "Barcelona" } });
    expect(api.claim).not.toHaveBeenCalled();
    expect(await screen.findByText("your organisation")).toBeInTheDocument();
  });

  it("skips the grant for an account that already is a promoter", async () => {
    auth.state = { user: { id: "u1", email: "p@example.com" }, role: "pro" };
    renderStart();
    await answer();
    await found();
    expect(grant).not.toHaveBeenCalled();
    expect(api.create).toHaveBeenCalledTimes(1);
  });

  it("founds nothing when the grant fails", async () => {
    grant.mockRejectedValue(new Error("no"));
    renderStart();
    await answer();
    await found();
    expect(api.create).not.toHaveBeenCalled();
  });
});

describe("what the name match turns up", () => {
  it("offers to join a same-name organisation, and the request leads to the waiting note", async () => {
    api.match.mockResolvedValue({
      orgs: [{ id: "org-9", display_name: "Razzmatazz", kind: "artist" }],
      hits: [],
    });
    renderStart();
    await answer();

    expect(await screen.findByText(en.org.orgExists("Razzmatazz"))).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.askJoin }));
    expect(api.requestJoin).toHaveBeenCalledWith("org-9");
    expect(await screen.findByText(en.org.joinWaiting)).toBeInTheDocument();
    expect(api.create).not.toHaveBeenCalled();

    // The way out of waiting is back to the questions, not straight to a form.
    await userEvent.click(screen.getByRole("button", { name: en.org.joinOwnInstead }));
    expect(screen.getByRole("button", { name: en.org.next })).toBeInTheDocument();
  });

  it("claims a graph hit nobody manages, after founding", async () => {
    api.match.mockResolvedValue({
      orgs: [],
      hits: [{ uid: "a1", name: "Razzmatazz", city: "Barcelona", managed_by: null }],
    });
    renderStart();
    await answer();

    expect(await screen.findByText(en.org.isThisYou)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.thatsMe }));
    await found();
    expect(api.claim).toHaveBeenCalledWith({ org_id: "org-1", entity_type: "artist", entity_uid: "a1" });
    expect(await screen.findByText("your organisation")).toBeInTheDocument();
  });

  it("offers to join the organisation behind a managed hit, never to claim it", async () => {
    api.match.mockResolvedValue({
      orgs: [],
      hits: [
        {
          uid: "a1",
          name: "Razzmatazz",
          city: "Barcelona",
          managed_by: { org_id: "org-9", display_name: "Razz Management" },
        },
      ],
    });
    renderStart();
    await answer();

    expect(await screen.findByText(en.org.runBy("Razz Management"))).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.org.thatsMe })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: en.org.askJoinThem }));
    expect(api.requestJoin).toHaveBeenCalledWith("org-9");
  });

  it("lets 'none of these' go on to found a new one", async () => {
    api.match.mockResolvedValue({
      orgs: [{ id: "org-9", display_name: "Razzmatazz", kind: "artist" }],
      hits: [],
    });
    renderStart();
    await answer();
    await userEvent.click(await screen.findByRole("button", { name: en.org.noneOfThese }));
    await found();
    expect(api.create).toHaveBeenCalledTimes(1);
  });

  it("goes straight to the form when the check itself fails", async () => {
    api.match.mockRejectedValue(new Error("gateway down"));
    renderStart();
    await answer();
    expect(await screen.findByRole("button", { name: en.org.create })).toBeInTheDocument();
  });
});

describe("a request already waiting", () => {
  it("opens on the waiting note", () => {
    api.waiting = [{ id: "jr-1", org_id: "org-9", status: "pending" }];
    renderStart();
    expect(screen.getByText(en.org.joinWaiting)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.org.next })).not.toBeInTheDocument();
  });
});
