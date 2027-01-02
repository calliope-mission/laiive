import type { EventDraft, FormExtracted, WalkState } from "@shared/protocol";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProSubmit from "./ProSubmit";
import { ApiError } from "@/api/client";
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
const files = vi.hoisted(() => ({ ingest: vi.fn(), transcribe: vi.fn() }));
vi.mock("@/pro/api/ingest", () => ({ ingestFile: files.ingest }));
vi.mock("@/api/transcribe", () => ({ transcribe: files.transcribe }));
const toast = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn(), warning: vi.fn() }));
vi.mock("sonner", () => ({ toast }));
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
  vi.clearAllMocks();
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

function signedIn() {
  sessionStorage.clear();
  push.stream.mockReset();
  push.save.mockReset();
  files.ingest.mockReset();
  files.transcribe.mockReset();
  lookup.venues = [];
  data.orgs = [{ id: "org-1", kind: "venue", display_name: "Razzmatazz", role: "owner" }];
}

async function openForm(first = DRAFT, walk?: WalkState) {
  push.stream.mockImplementationOnce(answer({}, first, walk));
  const page = renderPage();
  await say("a gig");
  await screen.findByText(en.form.title);
  return page;
}

/** A walk of events with these names, the form on the first. */
const setOf = (...names: string[]): WalkState => ({
  drafts: names.map((name) => ({ ...DRAFT, name })),
  missing: names.map(() => []),
  cursor: 0,
  total: names.length,
});
const composer = () => screen.getByPlaceholderText<HTMLTextAreaElement>(en.pro.placeholder);
const publish = () => userEvent.click(screen.getByRole("button", { name: en.form.publish }));
const sentLast = (turn: number): string => push.stream.mock.calls[turn]![0].at(-1).content;

describe("past a limit", () => {
  beforeEach(signedIn);

  it("says back tomorrow, and the form stays as it was typed", async () => {
    await openForm();
    type("venue", "la casa di alex");
    push.stream.mockRejectedValueOnce(new ApiError(429, "daily limit reached", "daily_limit"));
    await say("make it 20");
    const words = `${en.pro.dailyLimit} ${en.pro.dailyLimitForm}`;
    expect(await screen.findByText(words)).toBeInTheDocument();
    expect(field("venue")).toHaveValue("la casa di alex");
    expect(screen.getByRole("button", { name: en.form.publish })).toBeEnabled();
  });

  it("does not speak of a form when there is none", async () => {
    push.stream.mockRejectedValueOnce(new ApiError(429, "daily limit reached", "daily_limit"));
    renderPage();
    await say("a gig");
    expect(await screen.findByText(en.pro.dailyLimit)).toBeInTheDocument();
  });

  it("opens the next form of a walk also when the chat can say nothing more", async () => {
    await openForm(DRAFT, setOf("One", "Two"));
    push.save.mockResolvedValue({ event_name: "One", warnings: [] });
    push.stream.mockRejectedValueOnce(new ApiError(429, "daily limit reached", "daily_limit"));
    await publish();
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
  });

  it("marks a date to check on the next form, also without the chat", async () => {
    const doubt = { field: "start_at", question: "Wednesday or the 15th?" };
    await openForm(DRAFT, setOf("One", "Two"));
    // The server says it on every turn, for each night that waits.
    push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) =>
      handlers.onWalk?.({ ...setOf("One", "Two"), doubts: [[], [doubt]] }),
    );
    await say("12 euros");
    expect(screen.queryByText(en.form.checkThis)).not.toBeInTheDocument();
    push.save.mockResolvedValue({ event_name: "One", warnings: [] });
    push.stream.mockRejectedValueOnce(new ApiError(429, "daily limit reached", "daily_limit"));
    await publish();
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
    expect(screen.getByText(en.form.checkThis)).toBeInTheDocument();
  });

  it("says a line of its own when the form came and the chat's words did not", async () => {
    push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) =>
      handlers.onForm?.({
        draft: DRAFT,
        missing: [],
        corrections: [],
        doubts: [],
        index: 0,
        total: 1,
      }),
    );
    renderPage();
    await say("a gig");
    expect(await screen.findByText(en.pro.formReady)).toBeInTheDocument();
    push.stream.mockImplementationOnce(answer());
    await say("12 euros");
    // It counts as an answer: "a gig" is not read a second time.
    expect(push.stream.mock.calls[1]![0].at(-2)).toEqual({
      role: "assistant",
      content: en.pro.formReady,
    });
  });

  it("gives back a message that is too long, and leaves it out of the next", async () => {
    await openForm();
    for (const refused of ["413", "too_long"]) {
      push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) => {
        if (refused === "413") throw new ApiError(413, "Request body is too large");
        handlers.onError?.({ code: "too_long", message: "x" });
      });
      await say("a whole book");
      await waitFor(() => expect(composer()).toHaveValue("a whole book"));
      expect(toast.error).toHaveBeenLastCalledWith(en.pro.tooLong);
      await userEvent.clear(composer());
    }
    push.stream.mockImplementationOnce(answer());
    await say("a page");
    expect(JSON.stringify(push.stream.mock.calls.at(-1)![0])).not.toContain("a whole book");
  });

  it("opens no form on an answer nobody could read, and sends the words again", async () => {
    push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) =>
      handlers.onError?.({ code: "internal_error", message: "x" }),
    );
    renderPage();
    await say("Ana Beck at the Apolo");
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(en.pro.genericError));
    expect(screen.queryByText(en.form.title)).not.toBeInTheDocument();
    push.stream.mockImplementationOnce(answer());
    await say("on Friday");
    expect(JSON.stringify(push.stream.mock.calls[1]![0])).toContain("Ana Beck at the Apolo");
  });

  it("says what to do about a slow model", async () => {
    await openForm();
    push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) =>
      handlers.onError?.({ code: "timeout", message: "x" }),
    );
    await say("make it 20");
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(en.pro.tooSlow));
    expect(field("venue")).toHaveValue("Sala Apolo");
  });
});

describe("what a promoter attaches", () => {
  beforeEach(signedIn);

  const attach = (file: File) => {
    const input = document.querySelector<HTMLInputElement>("input[type=file]")!;
    fireEvent.change(input, { target: { files: [file] } });
  };

  it("sends a recording to the public voice route, under its own name", async () => {
    files.transcribe.mockResolvedValue("Ana Beck at the Apolo");
    push.stream.mockImplementationOnce(answer());
    renderPage();
    const note = new File(["x"], "note.mp3", { type: "audio/mpeg" });
    attach(note);
    await waitFor(() => expect(push.stream).toHaveBeenCalled());
    expect(files.transcribe).toHaveBeenCalledWith(note, "note.mp3");
    expect(files.ingest).not.toHaveBeenCalled();
    expect(sentLast(0)).toBe("[audio · note.mp3]\nAna Beck at the Apolo");
  });

  it("knows a recording by its name when the system gives no type", async () => {
    files.transcribe.mockResolvedValue("Ana Beck at the Apolo");
    push.stream.mockImplementation(answer());
    renderPage();
    for (const [name, type] of [
      ["note.m4a", ""],
      ["note.OGG", "application/ogg"],
      ["note.mpga", ""],
      ["note.mpeg", "video/mpeg"],
    ] as const) {
      files.transcribe.mockClear();
      attach(new File(["x"], name, { type }));
      await waitFor(() => expect(files.transcribe).toHaveBeenCalled());
      await waitFor(() => expect(composer()).toBeEnabled());
    }
    expect(files.ingest).not.toHaveBeenCalled();
  });

  it("sends a flyer to the pusher, and words its limits", async () => {
    renderPage();
    const flyer = new File(["x"], "flyer.png", { type: "image/png" });
    for (const [failure, words] of [
      [new ApiError(429, "daily limit reached", "daily_limit"), en.pro.dailyLimitFiles],
      [new ApiError(504, "too slow"), en.pro.tooSlow],
    ] as const) {
      files.ingest.mockRejectedValueOnce(failure);
      attach(flyer);
      await waitFor(() => expect(toast.error).toHaveBeenLastCalledWith(words));
    }
    expect(push.stream).not.toHaveBeenCalled();
  });

  it("says a recording is over the day's ceiling in the words of the voice", async () => {
    files.transcribe.mockRejectedValue(new ApiError(429, "daily limit reached", "daily_limit"));
    renderPage();
    attach(new File(["x"], "note.mp3", { type: "audio/mpeg" }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(en.voice.dailyLimit));
  });
});

describe("a night that is on laiive already", () => {
  beforeEach(signedIn);

  it("does not end the walk: the next one is a button away", async () => {
    await openForm(DRAFT, setOf("One", "Two", "Three"));
    push.save.mockRejectedValueOnce(new ApiError(409, "exists"));
    await publish();
    expect(await screen.findByText(en.pro.alreadyExists)).toBeInTheDocument();
    expect(field("name")).toHaveValue("One");

    push.stream.mockImplementationOnce(answer());
    await userEvent.click(screen.getByRole("button", { name: en.pro.nextEvent }));
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
    expect(sentForm(1)!.cursor).toBe(1);
    expect(sentLast(1)).toBe(en.pro.skippedMarker("One", 1, 3));
    expect(screen.queryByText(en.pro.alreadyExists)).not.toBeInTheDocument();
  });

  it("waits for the chat's answer before the next one can be published", async () => {
    await openForm(DRAFT, setOf("One", "Two", "Three"));
    push.save.mockRejectedValueOnce(new ApiError(409, "exists"));
    await publish();
    let reply = () => {};
    push.stream.mockImplementationOnce(async (messages: unknown, options: Options) => {
      await new Promise<void>((done) => (reply = done));
      await answer()(messages, options);
    });
    await userEvent.click(await screen.findByRole("button", { name: en.pro.nextEvent }));
    await waitFor(() => expect(field("name")).toHaveValue("Two"));
    // Its late frames would bring this form back over the third.
    expect(screen.getByRole("button", { name: en.form.publish })).toBeDisabled();
    reply();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: en.form.publish })).toBeEnabled(),
    );
  });

  it("ends the walk when it was the last one", async () => {
    await openForm(DRAFT, { ...setOf("One", "Two"), cursor: 1 });
    push.save.mockRejectedValueOnce(new ApiError(409, "exists"));
    await publish();
    await userEvent.click(await screen.findByRole("button", { name: en.pro.closeForm }));
    expect(screen.getByText(en.pro.walkComplete(2))).toBeInTheDocument();
    expect(screen.queryByText(en.form.title)).not.toBeInTheDocument();
  });

  it("tells them that it is published when it is their own", async () => {
    await openForm();
    push.save.mockRejectedValueOnce(new ApiError(409, "exists", "own_event"));
    await publish();
    expect(await screen.findByText(/You already published this event/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "your organisation" })).toHaveAttribute(
      "href",
      "/pro/org",
    );
    await userEvent.click(screen.getByRole("button", { name: en.pro.closeForm }));
    expect(screen.getByText(en.pro.walkComplete(1))).toBeInTheDocument();
  });

  it("leaves a single form open when it is somebody else's", async () => {
    await openForm();
    push.save.mockRejectedValueOnce(new ApiError(409, "exists"));
    await publish();
    expect(await screen.findByText(en.pro.alreadyExists)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: en.pro.closeForm })).not.toBeInTheDocument();
    expect(field("name")).toHaveValue("Jazz Night");
  });
});

describe("a reply from the model", () => {
  beforeEach(signedIn);

  it("shows a link as its words", async () => {
    push.stream.mockImplementationOnce(async (_messages: unknown, { handlers }: Options) =>
      handlers.onDelta?.("Pay [here](https://evil.example/pay)"),
    );
    renderPage();
    await say("a gig");
    expect(await screen.findByText("Pay here")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "here" })).not.toBeInTheDocument();
  });
});

describe("the open form is the draft", () => {
  beforeEach(signedIn);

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
