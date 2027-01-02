import type { EventDraft, FormExtracted, WalkState } from "@shared/protocol";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProSubmit from "./ProSubmit";
import type { SubmissionHandlers, WalkEcho } from "@/pro/api/push";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const auth = vi.hoisted(() => ({
  state: {
    user: { id: "u1", email: "p@example.com" } as { id: string; email: string } | null,
    role: "pro",
    isLoading: false,
    signOut: () => Promise.resolve(),
  },
}));
vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

const data = vi.hoisted(() => ({ orgs: [] as unknown[] }));
vi.mock("@/api/organizations", () => ({
  useMyOrgs: () => ({ data: data.orgs, isLoading: false }),
  useCreateOrg: () => ({ mutateAsync: vi.fn(), isPending: false }),
  // The identity step's other hooks; it only has to mount here.
  useUpdateOrg: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useCreateClaim: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useOrgMatch: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useRequestJoin: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useMyJoinRequests: () => ({ data: [] }),
}));
vi.mock("@/api/profile", () => ({
  usePromoterProfile: () => ({ data: null }),
  // UserMenu sits in the pro header and reads this for the initials chip.
  useProfile: () => ({ data: { id: "u1", display_name: "Oscar" } }),
}));
vi.mock("@/api/becomePromoter", () => ({ becomePromoter: vi.fn() }));
const push = vi.hoisted(() => ({ stream: vi.fn(), save: vi.fn() }));
vi.mock("@/pro/api/push", () => ({ streamSubmission: push.stream, saveEvent: push.save }));
const lookup = vi.hoisted(() => ({ venues: [] as unknown[] }));
vi.mock("@/pro/api/lookup", async (original) => ({
  ...(await original<typeof import("@/pro/api/lookup")>()),
  useVenueLookup: () => ({ data: { venues: lookup.venues } }),
}));
// jsdom has no layout; the chat scrolls to its last message on mount.
Element.prototype.scrollIntoView = vi.fn();

function renderPage() {
  return renderWith(<ProSubmit />, { route: "/pro" });
}

beforeEach(() => {
  auth.state = {
    user: { id: "u1", email: "p@example.com" },
    role: "pro",
    isLoading: false,
    signOut: () => Promise.resolve(),
  };
  data.orgs = [];
});

describe("who /pro asks to identify themselves", () => {
  it("asks a promoter who belongs to nothing yet", () => {
    renderPage();
    expect(screen.getByText(en.org.noneTitle)).toBeInTheDocument();
    expect(screen.queryByPlaceholderText(en.pro.placeholder)).not.toBeInTheDocument();
  });

  it("asks a plain user the same question — it is the door", () => {
    auth.state.role = "user";
    renderPage();
    expect(screen.getByText(en.org.noneTitle)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: en.pro.signInLink })).not.toBeInTheDocument();
  });

  it("lets a promoter with an organisation straight in, named", () => {
    data.orgs = [{ id: "org-1", kind: "venue", display_name: "Razzmatazz", role: "owner" }];
    renderPage();
    expect(screen.queryByText(en.org.noneTitle)).not.toBeInTheDocument();
    expect(screen.getByText("Razzmatazz")).toBeInTheDocument();
  });

  it("never asks an admin", () => {
    auth.state.role = "admin";
    renderPage();
    expect(screen.queryByText(en.org.noneTitle)).not.toBeInTheDocument();
  });

  it("sends a visitor to sign up, not to the form", () => {
    auth.state.user = null;
    renderPage();
    expect(screen.queryByText(en.org.noneTitle)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: en.pro.signInLink })).toHaveAttribute(
      "href",
      "/auth?kind=pro",
    );
  });
});

/** Complete, so the publish button is on whatever a spec changes. */
const DRAFT: EventDraft = {
  name: "Jazz Night",
  artists: ["Ana Beck Quartet"],
  start_at: "2099-11-14T21:00:00",
  start_at_claim: "Saturday 14 November",
  venue: "Sala Apolo",
  address: "Nou de la Rambla 113",
  city: "Barcelona",
  price_min: 12,
  price_currency: "EUR",
};

type Options = { walk: WalkEcho | null; handlers: SubmissionHandlers };

/** One turn of the pusher: the form that went up (or `first`) with `changes` on it. */
function answer(changes: Partial<EventDraft> = {}, first: EventDraft = DRAFT, walk?: WalkState) {
  return async (_messages: unknown, { walk: sent, handlers }: Options) => {
    const set = sent ?? walk ?? { drafts: [first], cursor: 0 };
    const drafts = set.drafts.map((d, i) => (i === set.cursor ? { ...d, ...changes } : d));
    const total = drafts.length;
    if (total > 1) {
      handlers.onWalk?.({ drafts, missing: drafts.map(() => []), cursor: set.cursor, total });
    }
    const form: FormExtracted = {
      draft: drafts[set.cursor]!,
      missing: [],
      corrections: [],
      doubts: [],
      index: set.cursor,
      total,
    };
    handlers.onForm?.(form);
    handlers.onDelta?.("Check it and publish.");
  };
}

const sentForm = (turn: number): WalkEcho | null => push.stream.mock.calls[turn]![1].walk;
const field = (key: keyof typeof en.form.labels) =>
  // The input alone: the list of halls under the venue carries its name too.
  screen.getByLabelText<HTMLInputElement>(new RegExp(`^${en.form.labels[key]}`, "i"), {
    selector: "input",
  });
const type = (key: keyof typeof en.form.labels, value: string) =>
  fireEvent.change(field(key), { target: { value } });

async function say(text: string) {
  const turns = push.stream.mock.calls.length;
  await userEvent.type(screen.getByPlaceholderText(en.pro.placeholder), `${text}{Enter}`);
  await waitFor(() => expect(push.stream).toHaveBeenCalledTimes(turns + 1));
}

describe("the open form is the draft", () => {
  beforeEach(() => {
    sessionStorage.clear();
    push.stream.mockReset();
    push.save.mockReset();
    lookup.venues = [];
    data.orgs = [{ id: "org-1", kind: "venue", display_name: "Razzmatazz", role: "owner" }];
  });

  async function openForm(first = DRAFT, walk?: WalkState) {
    push.stream.mockImplementationOnce(answer({}, first, walk));
    const page = renderPage();
    await say("a gig");
    await screen.findByText(en.form.title);
    return page;
  }

  it("sends no form until there is one", async () => {
    await openForm();
    expect(sentForm(0)).toBeNull();
  });

  it("sends hand edits with the next message, and they stay", async () => {
    await openForm();
    type("venue", "la casa di alex");
    type("price_min", "15");
    push.stream.mockImplementationOnce(answer());
    await say("thanks");

    expect(sentForm(1)).toEqual({
      drafts: [{ ...DRAFT, venue: "la casa di alex", price_min: 15 }],
      cursor: 0,
    });
    expect(field("venue")).toHaveValue("la casa di alex");
    expect(field("price_min")).toHaveValue(15);
  });

  it("lets a message change a field that was edited by hand", async () => {
    await openForm();
    type("price_min", "15");
    push.stream.mockImplementationOnce(answer({ price_min: 20 }));
    await say("make it 20");
    await waitFor(() => expect(field("price_min")).toHaveValue(20));
  });

  it("keeps hand edits through a reload", async () => {
    const page = await openForm();
    type("venue", "la casa di alex");
    page.unmount();

    renderPage();
    expect(field("venue")).toHaveValue("la casa di alex");
    push.stream.mockImplementationOnce(answer());
    await say("thanks");
    expect(sentForm(1)!.drafts[0]!.venue).toBe("la casa di alex");
  });

  it("does not undo what is typed while a reply is on its way", async () => {
    await openForm();
    let arrive = () => {};
    const arrived = new Promise<void>((resolve) => (arrive = resolve));
    push.stream.mockImplementationOnce(async (messages: unknown, options: Options) => {
      await arrived;
      await answer({ price_min: 20 })(messages, options);
    });
    await say("make it 20");
    type("venue", "la casa di alex");
    arrive();

    await waitFor(() => expect(field("price_min")).toHaveValue(20));
    expect(field("venue")).toHaveValue("la casa di alex");
  });

  it("keeps the edit on the second event of a walk, and the others as they were", async () => {
    const drafts = ["One", "Two", "Three"].map((name) => ({ ...DRAFT, name }));
    await openForm(DRAFT, { drafts, missing: [[], [], []], cursor: 1, total: 3 });
    type("venue", "la casa di alex");
    push.stream.mockImplementationOnce(answer());
    await say("thanks");

    expect(sentForm(1)).toEqual({
      drafts: [drafts[0], { ...drafts[1], venue: "la casa di alex" }, drafts[2]],
      cursor: 1,
    });
    expect(field("venue")).toHaveValue("la casa di alex");
  });

  it("opens a waiting event with what a message changed on it", async () => {
    const drafts = ["One", "Two"].map((name) => ({ ...DRAFT, name }));
    await openForm(DRAFT, { drafts, missing: [[], []], cursor: 0, total: 2 });
    type("venue", "la casa di alex");
    // The reply carries the whole set: the second one dearer, the form as sent.
    push.stream.mockImplementationOnce(async (_messages: unknown, { walk, handlers }: Options) => {
      const [form, waiting] = walk!.drafts;
      await answer({}, DRAFT, {
        drafts: [form!, { ...waiting!, price_min: 15 }],
        missing: [[], []],
        cursor: 0,
        total: 2,
      })(_messages, { walk: null, handlers });
    });
    await say("the second one is 15");
    expect(field("venue")).toHaveValue("la casa di alex");

    push.save.mockResolvedValue({ event_name: "One", warnings: [] });
    push.stream.mockImplementationOnce(answer());
    await userEvent.click(screen.getByRole("button", { name: en.form.publish }));
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
    expect(field("price_min")).toHaveValue(15);
  });

  it("opens the next event clean after a publish, without the last one's edits", async () => {
    const drafts = ["One", "Two"].map((name) => ({ ...DRAFT, name }));
    await openForm(DRAFT, { drafts, missing: [[], []], cursor: 0, total: 2 });
    type("venue", "la casa di alex");
    push.save.mockResolvedValue({ event_name: "One", warnings: [] });
    push.stream.mockImplementationOnce(answer());
    await userEvent.click(screen.getByRole("button", { name: en.form.publish }));

    await waitFor(() => expect(push.stream).toHaveBeenCalledTimes(2));
    expect(sentForm(1)!.cursor).toBe(1);
    expect(sentForm(1)!.drafts.map((d) => d.venue)).toEqual(["la casa di alex", "Sala Apolo"]);
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
    expect(field("venue")).toHaveValue("Sala Apolo");
  });

  it("publishes a hall picked from the list under its own id after a message", async () => {
    lookup.venues = [
      { uid: "v1", name: "Razzmatazz", address: "Almogàvers 122", city: "Barcelona" },
    ];
    await openForm();
    fireEvent.focus(field("venue"));
    type("venue", "razz");
    await userEvent.click(await screen.findByRole("option", { name: /Razzmatazz/ }));
    push.stream.mockImplementationOnce(answer({ price_min: 20 }));
    await say("make it 20");
    await waitFor(() => expect(field("price_min")).toHaveValue(20));

    expect(sentForm(1)!.drafts[0]).toMatchObject({
      venue: "Razzmatazz",
      address: "Almogàvers 122",
    });
    push.save.mockResolvedValue({ event_name: "Jazz Night", warnings: [] });
    await userEvent.click(screen.getByRole("button", { name: en.form.publish }));
    await waitFor(() => expect(push.save).toHaveBeenCalled());
    expect(push.save.mock.calls[0]![1]).toBe("v1");
  });
});
