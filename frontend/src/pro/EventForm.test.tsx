import type { EventDraft } from "@shared/protocol";
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EventForm } from "./EventForm";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({
  apiFetch: api.fetch,
  ApiError: class extends Error {},
}));

const RAZZ = {
  uid: "v1",
  name: "Razzmatazz",
  venue_type: "club",
  address: "Carrer dels Almogàvers 122",
  city: "Barcelona",
};
const NO_ADDRESS = {
  uid: "v2",
  name: "Sala Nova",
  venue_type: null,
  address: null,
  city: "Barcelona",
};

function jsonResponse(body: unknown): Response {
  return { json: async () => body } as Response;
}

/** Complete except the venue and address — what each spec is about. */
const DRAFT: EventDraft = {
  name: "Jazz Night",
  artists: ["Ana Beck Quartet"],
  start_at: "2026-09-01T21:00",
  city: "Barcelona",
  price_min: 12,
};

function renderForm(onSave = vi.fn()) {
  const form = (draft: EventDraft) => (
    <EventForm draft={draft} missing={[]} onSave={onSave} saving={false} />
  );
  const { rerender } = renderWith(form(DRAFT));
  return { onSave, refresh: (draft: EventDraft) => rerender(form(draft)) };
}

/** The correction receipt and the doubt marker, rendered on their own. */
function renderWithChecks(
  corrections: { field: string; before: string; after: string; why: string }[],
  doubted: string[] = [],
) {
  renderWith(
    <EventForm
      draft={DRAFT}
      missing={[]}
      corrections={corrections}
      doubted={doubted}
      onSave={vi.fn()}
      saving={false}
    />,
  );
}

beforeEach(() => {
  api.fetch.mockReset();
  api.fetch.mockResolvedValue(jsonResponse({ venues: [RAZZ, NO_ADDRESS] }));
});

describe("the venue combobox", () => {
  it("offers graph venues while typing, and a pick answers the address itself", async () => {
    const user = userEvent.setup();
    const { onSave } = renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "razz");
    const listbox = await screen.findByRole("listbox", {
      name: en.form.venueSuggestionsAria,
    });
    await user.click(within(listbox).getByRole("option", { name: /Razzmatazz/ }));

    expect(screen.getByLabelText(/^venue/i)).toHaveValue("Razzmatazz");
    // The graph already knows the street: no address input, the on-file line.
    expect(screen.queryByLabelText(/^address/i)).toBeNull();
    expect(screen.getByText(new RegExp(en.form.addressOnFile))).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: en.form.publish }));
    // The on-file address rides the draft (the walk must see it as settled);
    // the uid rides beside it. What kind of hall it is comes from the graph.
    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({
        venue: "Razzmatazz",
        address: RAZZ.address,
        venue_type: RAZZ.venue_type,
      }),
      "v1",
    );

    // The lookup carried the fragment and the city scope.
    const calledUrl = api.fetch.mock.calls[0]![0] as string;
    expect(calledUrl).toContain("/api/venues?q=razz");
    expect(calledUrl).toContain("city=Barcelona");
  });

  it("can be driven by keyboard alone", async () => {
    const user = userEvent.setup();
    renderForm();

    const input = screen.getByLabelText(/^venue/i);
    await user.type(input, "sala");
    await screen.findByRole("listbox", { name: en.form.venueSuggestionsAria });

    await user.keyboard("{ArrowDown}{Enter}");
    expect(input).toHaveValue("Sala Nova");
    // Enter picked instead of submitting — the address is still open.
    expect(screen.getByLabelText(/^address/i)).toBeInTheDocument();
  });

  it("keeps asking for the address when the picked venue has none on file", async () => {
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "sala");
    await user.click(await screen.findByRole("option", { name: /Sala Nova/ }));

    expect(screen.getByLabelText(/^address/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: en.form.publish })).toBeDisabled();
  });

  it("keeps the pick when the server merely respells the venue", async () => {
    // Every turn re-extracts the whole conversation, and the server never saw
    // the pick — it respells freely. A casing change must not cost the uid
    // and re-ask an address the graph already answered.
    const user = userEvent.setup();
    const { refresh } = renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "razz");
    await user.click(await screen.findByRole("option", { name: /Razzmatazz/ }));
    refresh({ ...DRAFT, venue: "  RAZZMATAZZ " });

    expect(screen.queryByLabelText(/^address/i)).toBeNull();
    expect(screen.getByText(new RegExp(en.form.addressOnFile))).toBeInTheDocument();
  });

  it("keeps the pick when the server re-emits only the fragment that found it", async () => {
    // "razz" is what the promoter chatted, so it is what re-extraction keeps
    // emitting; the pick's canonical name wins the field back.
    const user = userEvent.setup();
    const { refresh } = renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "razz");
    await user.click(await screen.findByRole("option", { name: /Razzmatazz/ }));
    refresh({ ...DRAFT, venue: "razz" });

    expect(screen.getByLabelText(/^venue/i)).toHaveValue("Razzmatazz");
    expect(screen.getByText(new RegExp(en.form.addressOnFile))).toBeInTheDocument();
  });

  it("drops the pick when the server names a different venue", async () => {
    const user = userEvent.setup();
    const { refresh } = renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "razz");
    await user.click(await screen.findByRole("option", { name: /Razzmatazz/ }));
    refresh({ ...DRAFT, venue: "Sala Apolo" });

    expect(screen.getByLabelText(/^address/i)).toBeInTheDocument();
  });

  it("gives back the typed address when the promoter un-picks", async () => {
    // A pick with an on-file address replaces whatever was typed; dropping
    // the pick must return the promoter's own words, not an empty field.
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText(/^address/i), "Via Roma 1");
    await user.type(screen.getByLabelText(/^venue/i), "razz");
    await user.click(await screen.findByRole("option", { name: /Razzmatazz/ }));
    expect(screen.queryByLabelText(/^address/i)).toBeNull();

    await user.type(screen.getByLabelText(/^venue/i), "!");
    expect(screen.getByLabelText(/^address/i)).toHaveValue("Via Roma 1");
  });

  it("publishes a hand-typed venue with no uid at all", async () => {
    api.fetch.mockResolvedValue(jsonResponse({ venues: [] }));
    const user = userEvent.setup();
    const { onSave } = renderForm();

    await user.type(screen.getByLabelText(/^venue/i), "Nuovo Posto");
    await user.type(screen.getByLabelText(/^address/i), "Via Roma 1");
    await user.click(screen.getByRole("button", { name: en.form.publish }));

    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({ venue: "Nuovo Posto", address: "Via Roma 1" }),
      null,
    );
  });
});


describe("a flyer with a day and no hour", () => {
  const hour = () => screen.getByLabelText<HTMLInputElement>(en.form.hour);
  const publish = () => screen.getByRole("button", { name: en.form.publish });

  it("shows the day, asks for the hour, and publishes with both", async () => {
    const onSave = vi.fn();
    const { refresh } = renderForm(onSave);
    refresh({ ...DRAFT, venue: "Nuovo Posto", address: "Via Roma 1", start_at: "2026-09-01" });
    expect(screen.getByLabelText(/^starts at/i)).toHaveValue("2026-09-01");
    expect(hour()).toHaveValue("");
    expect(publish()).toBeDisabled();
    expect(screen.getByText(en.form.fillHint(en.form.hour))).toBeInTheDocument();

    fireEvent.change(hour(), { target: { value: "21:30" } });
    await userEvent.click(publish());
    expect(onSave.mock.calls[0]![0].start_at).toBe("2026-09-01T21:30");
  });

  it("keeps an hour typed before its day, until the chat brings the day", () => {
    const { refresh } = renderForm();
    const open = { ...DRAFT, venue: "Nuovo Posto", address: "Via Roma 1" };
    refresh({ ...open, start_at: null });
    fireEvent.change(hour(), { target: { value: "21:00" } });
    refresh({ ...open, start_at: null, price_min: 12 });
    expect(hour()).toHaveValue("21:00");
    refresh({ ...open, start_at: "2026-09-01" });
    expect(screen.getByLabelText(/^starts at/i)).toHaveValue("2026-09-01");
    expect(hour()).toHaveValue("21:00");
    expect(publish()).toBeEnabled();
  });

  it("takes midnight when somebody types it", () => {
    const { refresh } = renderForm();
    refresh({ ...DRAFT, venue: "Nuovo Posto", address: "Via Roma 1", start_at: "2026-09-01" });
    fireEvent.change(hour(), { target: { value: "00:00" } });
    expect(publish()).toBeEnabled();
  });
});

describe("a kind of hall guessed from the flyer", () => {
  it("is not published: nobody saw it on the form", async () => {
    const onSave = vi.fn();
    const { refresh } = renderForm(onSave);
    refresh({ ...DRAFT, venue: "Nuovo Posto", address: "Via Roma 1", venue_type: "arena" });
    await userEvent.click(screen.getByRole("button", { name: en.form.publish }));
    expect(onSave.mock.calls[0]![0]).toMatchObject({ venue: "Nuovo Posto", venue_type: null });
  });
});

describe("what the form tells the page", () => {
  const CLAIMED: EventDraft = { ...DRAFT, start_at_claim: "Tuesday 1 September" };

  function renderTold() {
    const onChange = vi.fn();
    renderWith(
      <EventForm
        draft={CLAIMED}
        missing={[]}
        onSave={vi.fn()}
        onChange={onChange}
        saving={false}
      />,
    );
    return () => onChange.mock.lastCall![0] as EventDraft;
  }
  const date = () => screen.getByLabelText(new RegExp("^" + en.form.labels.start_at, "i"));

  it("is the draft as given, until somebody edits it", () => {
    expect(renderTold()()).toEqual(CLAIMED);
  });

  it("carries an edit, and no blank artist row", async () => {
    const told = renderTold();
    await userEvent.click(screen.getByRole("button", { name: en.form.addArtist }));
    fireEvent.change(screen.getByLabelText(/^venue/i), { target: { value: "la casa di alex" } });
    expect(told()).toEqual({ ...CLAIMED, venue: "la casa di alex" });
  });

  it("drops the flyer's wording of the date when the day is changed by hand", () => {
    const told = renderTold();
    fireEvent.change(date(), { target: { value: "2026-09-02" } });
    expect(told()).toMatchObject({ start_at: "2026-09-02T21:00", start_at_claim: null });
  });

  it("keeps it when only the hour is changed", () => {
    // The weekday still describes that day, and may still contradict it.
    const told = renderTold();
    fireEvent.change(screen.getByLabelText(en.form.hour), { target: { value: "22:30" } });
    expect(told()).toMatchObject({
      start_at: "2026-09-01T22:30",
      start_at_claim: "Tuesday 1 September",
    });
  });
});

describe("what the correction layer changed", () => {
  it("shows the old value beside the new one", () => {
    // The old value is the whole point: a receipt saying only "we changed the
    // city" gives the promoter nothing to disagree with.
    renderWithChecks([
      { field: "city", before: "barcelona", after: "Barcelona", why: "spelling from the map" },
    ]);
    expect(screen.getByText("barcelona")).toBeInTheDocument();
    expect(screen.getByText("Barcelona")).toBeInTheDocument();
    expect(screen.getByText(en.form.correctedTitle)).toBeInTheDocument();
  });

  it("says nothing when nothing was changed", () => {
    renderWithChecks([]);
    expect(screen.queryByText(en.form.correctedTitle)).not.toBeInTheDocument();
  });

  it("marks a field the chat asked about", () => {
    renderWithChecks([], ["start_at"]);
    // The class, not just the text: the mark shipped on `status-waiting`, a
    // token that never existed, and the text assertion passed while nothing
    // was visible.
    expect(screen.getByText(en.form.checkThis).className).toContain("text-status-review");
    expect(screen.getByLabelText(/^starts at/i).className).toContain("border-status-review");
  });

  it("marks nothing when there is no doubt", () => {
    renderWithChecks([]);
    expect(screen.queryByText(en.form.checkThis)).not.toBeInTheDocument();
  });
});

describe("edit mode", () => {
  const EDIT_DRAFT: EventDraft = {
    name: "Jazz Night",
    artists: ["Ana Beck Quartet"],
    start_at: "2026-09-01T21:00",
    venue: "Quasimodo",
    address: "Kantstrasse 12a",
    city: "Berlin",
    price_min: 12,
  };

  function renderEdit(onSave = vi.fn()) {
    renderWith(
      <EventForm draft={EDIT_DRAFT} missing={[]} onSave={onSave} saving={false} mode="edit" />,
    );
    return { onSave };
  }

  it("locks the identity fields and the lineup", () => {
    renderEdit();
    expect(screen.getByLabelText(/^venue/i)).toBeDisabled();
    expect(screen.getByLabelText(/^address/i)).toBeDisabled();
    expect(screen.getByLabelText(/^city/i)).toBeDisabled();
    expect(screen.getByDisplayValue("Ana Beck Quartet")).toBeDisabled();
    expect(screen.queryByText(en.form.addArtist)).not.toBeInTheDocument();
  });

  it("says save, not publish", async () => {
    const { onSave } = renderEdit();
    expect(screen.getByText(en.form.editTitle)).toBeInTheDocument();
    const save = screen.getByRole("button", { name: en.form.saveChanges });
    await userEvent.click(save);
    expect(onSave).toHaveBeenCalled();
  });

  it("still edits the open fields", async () => {
    const { onSave } = renderEdit();
    const price = screen.getByLabelText(new RegExp("^" + en.form.labels.price_min, "i"));
    await userEvent.clear(price);
    await userEvent.type(price, "15");
    await userEvent.click(screen.getByRole("button", { name: en.form.saveChanges }));
    expect(onSave.mock.calls[0]![0].price_min).toBe(15);
  });
});

describe("the festival line", () => {
  it("publishes the festival a promoter names, with its kind", async () => {
    api.fetch.mockResolvedValue(jsonResponse({ venues: [] }));
    const user = userEvent.setup();
    const { onSave } = renderForm();
    const kind = screen.getByRole("combobox", { name: en.form.groupKind });
    expect(kind).toBeDisabled();

    await user.type(screen.getByLabelText(/^venue/i), "Nuovo Posto");
    await user.type(screen.getByLabelText(/^address/i), "Via Roma 1");
    await user.type(screen.getByLabelText(en.form.groupLabel), "Club to Club");
    await user.selectOptions(kind, "season");
    await user.click(screen.getByRole("button", { name: en.form.publish }));

    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({ group: { name: "Club to Club", kind: "season" } }),
      null,
    );
  });

  it("shows the festival the chat found, and an emptied name is a single night", async () => {
    api.fetch.mockResolvedValue(jsonResponse({ venues: [] }));
    const user = userEvent.setup();
    const { onSave, refresh } = renderForm();
    refresh({ ...DRAFT, venue: "Nuovo Posto", address: "Via Roma 1", group: { name: "C2C", kind: "festival" } });
    const name = screen.getByLabelText(en.form.groupLabel);
    expect(name).toHaveValue("C2C");

    await user.clear(name);
    await user.click(screen.getByRole("button", { name: en.form.publish }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ group: null }), null);
  });
});
