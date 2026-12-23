import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Account, { splitList } from "./Account";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const auth = vi.hoisted(() => ({
  state: { user: { id: "u1", email: "p@example.com" }, role: "pro", isLoading: false },
}));
vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

const data = vi.hoisted(() => ({ orgs: [] as unknown[] }));
vi.mock("@/api/organizations", () => ({
  useMyOrgs: () => ({ data: data.orgs }),
  useOrgClaims: () => ({ data: [] }),
}));
const profile = vi.hoisted(() => ({
  mutateAsync: vi.fn(async () => undefined),
  row: {
    id: "u1",
    display_name: "Oscar",
    home_place: "Bergamo",
    usual_places: ["Torino", "Girona"],
    interests: ["techno"],
  },
}));
vi.mock("@/api/profile", () => ({
  useProfile: () => ({ data: profile.row, isLoading: false }),
  useUpdateProfile: () => ({ mutateAsync: profile.mutateAsync, isPending: false }),
}));

function renderFrom(from?: string) {
  return renderWith(<Account />, {
    route: { pathname: "/account", state: from ? { from } : null },
  });
}

beforeEach(() => {
  auth.state = { user: { id: "u1", email: "p@example.com" }, role: "pro", isLoading: false };
  data.orgs = [];
});

describe("/account and the promoter", () => {
  it("lists every organisation and your seat in it, and links to none of them", () => {
    // Personal settings are personal. Where you belong is stated here; what an
    // organisation is and what it manages belongs to /pro/org, reached from
    // the account menu. Two doors made this page half of that screen.
    data.orgs = [
      { id: "org-1", display_name: "Razzmatazz", role: "owner" },
      { id: "org-2", display_name: "Various Mgmt", role: "member" },
    ];
    renderFrom("/pro");
    expect(screen.getByText("Razzmatazz")).toBeInTheDocument();
    // The second one used to be invisible: the summary read orgs[0] only.
    expect(screen.getByText("Various Mgmt")).toBeInTheDocument();
    expect(screen.getByText(en.org.seatOwner)).toBeInTheDocument();
    expect(screen.getByText(en.org.seatMember)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /pro\/org/ })).not.toBeInTheDocument();
  });

  it("sends a plain user to /pro, where the question is asked once", () => {
    auth.state.role = "user";
    renderFrom();
    expect(screen.getByRole("link", { name: en.account.becomePromoterCta })).toHaveAttribute(
      "href",
      "/pro",
    );
  });

  it("shows the places the chat keeps in mind and saves them as lists", async () => {
    // docs/plans/done/user-places.md: typed with commas, stored as arrays; a genre as
    // the chat names it, a town as typed, five places at most.
    renderFrom();
    expect(screen.getByLabelText(en.account.homePlace)).toHaveValue("Bergamo");
    expect(screen.getByLabelText(en.account.usualPlaces)).toHaveValue("Torino, Girona");
    expect(screen.getByLabelText(en.account.interests)).toHaveValue("techno");

    fireEvent.change(screen.getByLabelText(en.account.usualPlaces), {
      target: { value: "Torino, Girona, Marseille, , Girona" },
    });
    fireEvent.change(screen.getByLabelText(en.account.interests), {
      target: { value: "Techno, Indie Rock" },
    });
    fireEvent.click(screen.getByRole("button", { name: en.account.save }));

    await waitFor(() => expect(profile.mutateAsync).toHaveBeenCalled());
    expect(profile.mutateAsync).toHaveBeenCalledWith({
      display_name: "Oscar",
      home_place: "Bergamo",
      usual_places: ["Torino", "Girona", "Marseille"],
      interests: ["techno", "indie-rock"],
    });
  });

  it("splits a typed list on commas, trimmed, without empties or repeats", () => {
    expect(splitList(" Torino ,Girona,, torino ")).toEqual(["Torino", "Girona"]);
    expect(splitList("")).toEqual([]);
  });

  it("switches the appearance at once", () => {
    renderFrom();
    const light = screen.getByRole("radio", { name: en.account.appearanceLight });
    // Dark until the reader chooses: the brand stays dark-first.
    expect(screen.getByRole("radio", { name: en.account.appearanceDark })).toBeChecked();
    fireEvent.click(light);
    expect(light).toBeChecked();
    expect(document.documentElement.dataset.theme).toBe("light");

    fireEvent.click(screen.getByRole("radio", { name: en.account.appearanceSystem }));
    // jsdom has no prefers-color-scheme, so the phone reads as light.
    expect(document.documentElement.dataset.theme).toBe("light");
    fireEvent.click(screen.getByRole("radio", { name: en.account.appearanceDark }));
  });

  it("reads personal info, organisation and role, language, appearance (owner, 2026-10-29)", () => {
    const { container } = renderFrom();
    const sections = container.querySelectorAll("section");
    expect(sections).toHaveLength(4);
    expect(sections[0]).toHaveTextContent(en.account.displayName);
    expect(sections[1]).toHaveTextContent(en.account.promoter);
    expect(sections[2]).toHaveTextContent(en.account.language);
    expect(sections[3]).toHaveTextContent(en.account.appearance);
  });

  it("wears the promoter ground when opened from /pro, and not from the chat", () => {
    const { container, unmount } = renderFrom("/pro");
    expect(container.firstElementChild?.className).toContain("bg-pro-bg");
    unmount();
    const consumer = renderFrom();
    expect(consumer.container.firstElementChild?.className).toContain("bg-background");
  });
});
