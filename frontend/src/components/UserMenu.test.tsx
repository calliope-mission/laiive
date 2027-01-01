import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { UserMenu } from "./UserMenu";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

// The chip reads the profile for its initials; every spec here mocks the
// Supabase client, so this keeps the menu from reaching for one.
vi.mock("@/api/profile", () => ({
  useProfile: () => ({ data: { id: "u1", display_name: "Oscar Arroyo" } }),
}));

const auth = vi.hoisted(() => ({
  state: {
    user: { id: "user-1", email: "promoter@example.com" } as unknown,
    role: "pro",
    signOut: () => Promise.resolve(),
  },
}));

vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

const seats = vi.hoisted(() => ({ orgs: [] as { display_name: string }[] }));
vi.mock("@/api/organizations", () => ({ useMyOrgs: () => ({ data: seats.orgs }) }));

beforeEach(() => {
  auth.state.role = "pro";
  seats.orgs = [];
});

/** Stands in for /account, which reads exactly this to point its back arrow. */
function AccountStub() {
  const location = useLocation() as { state?: { from?: string } };
  return <p>came from: {location.state?.from ?? "(nothing)"}</p>;
}

function renderMenuAt(path: string) {
  return renderWith(
    <Routes>
      <Route path={path} element={<UserMenu />} />
      <Route path="/account" element={<AccountStub />} />
    </Routes>,
    { route: path },
  );
}

const en = translations.en;

describe("the account menu", () => {
  it("tells /account it was opened from /pro", async () => {
    const user = userEvent.setup();
    renderMenuAt("/pro");

    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    await user.click(screen.getByRole("link", { name: en.menu.settings }));

    // Without this the promoter's back arrow lands on the consumer chat,
    // which is a different product wearing the same header.
    expect(screen.getByText(/came from: \/pro/)).toBeInTheDocument();
  });

  it("tells it the chat when that is where it was opened", async () => {
    const user = userEvent.setup();
    renderMenuAt("/");

    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    await user.click(screen.getByRole("link", { name: en.menu.settings }));

    expect(screen.getByText(/came from: \//)).toBeInTheDocument();
  });
});

describe("the way to the privacy page", () => {
  it.each(["user", "pro", "admin"])("is in the menu of a %s", async (role) => {
    auth.state.role = role;
    const user = userEvent.setup();
    renderMenuAt("/");

    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    expect(screen.getByRole("link", { name: en.menu.privacy })).toHaveAttribute("href", "/privacy");
  });
});

describe("who sees a door to the other surface", () => {
  /** Opens the menu and returns every link label inside it. */
  async function openMenuAt(path: string) {
    const user = userEvent.setup();
    renderMenuAt(path);
    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    return screen.getAllByRole("link").map((link) => link.textContent);
  }

  it("offers a promoter the promoter surface from the chat", async () => {
    const labels = await openMenuAt("/");
    expect(labels).toContain(en.menu.pro);
    expect(labels).not.toContain(en.menu.toLaiive);
  });

  it("offers the way back once the promoter is on /pro", async () => {
    const labels = await openMenuAt("/pro");
    expect(labels).toContain(en.menu.toLaiive);
    // Both at once would be one of them pointing at the page you are on.
    expect(labels).not.toContain(en.menu.pro);
  });

  // It used to be reachable only from /pro, which made the way back to your
  // own events depend on where you happened to be standing. The two surfaces
  // now offer the same five, differing only in which way the crossing points.
  // Links only — sign out is a button, and it is on both.
  it("gives a promoter the same destinations from the chat", async () => {
    expect(await openMenuAt("/")).toEqual([
      en.menu.settings,
      en.org.title,
      en.menu.print,
      en.menu.pro,
      en.menu.privacy,
    ]);
  });

  it("gives a promoter the same destinations from the promoter surface", async () => {
    expect(await openMenuAt("/pro")).toEqual([
      en.menu.settings,
      en.org.title,
      en.menu.print,
      en.menu.toLaiive,
      en.menu.privacy,
    ]);
  });

  it("names the organisation by its own name", async () => {
    seats.orgs = [{ display_name: "Sala Apolo" }, { display_name: "Razzmatazz" }];
    expect(await openMenuAt("/")).toEqual([
      en.menu.settings,
      "Sala Apolo",
      en.menu.print,
      en.menu.pro,
      en.menu.privacy,
    ]);
  });

  it("shows a plain user neither door, nor the admin one", async () => {
    auth.state.role = "user";
    const labels = await openMenuAt("/");
    expect(labels).not.toContain(en.menu.pro);
    expect(labels).not.toContain(en.menu.toLaiive);
    expect(labels).not.toContain("Admin");
  });

  it("shows an admin the review queue as well", async () => {
    auth.state.role = "admin";
    const labels = await openMenuAt("/");
    expect(labels).toContain("Admin");
    expect(labels).toContain(en.menu.pro);
  });
});

describe("which palette the menu wears", () => {
  it("wears the promoter one on /pro", async () => {
    const user = userEvent.setup();
    renderMenuAt("/pro");
    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    const item = screen.getByRole("link", { name: en.menu.settings });
    expect(item.className).toContain("text-pro-fg");
    expect(item.closest("div")?.className).toContain("bg-pro-elevated");
  });

  it("wears the consumer one on the chat", async () => {
    const user = userEvent.setup();
    renderMenuAt("/");
    await user.click(screen.getByRole("button", { name: en.menu.aria }));
    expect(screen.getByRole("link", { name: en.menu.settings }).className).not.toContain(
      "text-pro-fg",
    );
  });
});
