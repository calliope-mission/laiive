import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Chat, { LookFurther, ShareLocation, widerKm } from "./Chat";
import { type ChatMessage, rememberLocation, storedLocation } from "@/chat/api/chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const mocks = vi.hoisted(() => ({ streamChat: vi.fn() }));
vi.mock("@/chat/api/chat", async (original) => ({
  ...(await original<typeof import("@/chat/api/chat")>()),
  sendFeedback: vi.fn(),
  streamChat: mocks.streamChat,
}));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

const geolocation = (answer: (ok: PositionCallback, fail: PositionErrorCallback) => void) =>
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { getCurrentPosition: answer },
  });

describe("ShareLocation", () => {
  afterEach(() => {
    Object.defineProperty(navigator, "geolocation", { configurable: true, value: undefined });
  });

  it("hands the position over when the browser shares it", () => {
    geolocation((ok) => ok({ coords: { latitude: 45.7, longitude: 9.67 } } as GeolocationPosition));
    const onShared = vi.fn();
    renderWith(<ShareLocation onShared={onShared} />);

    fireEvent.click(screen.getByRole("button", { name: en.chat.shareLocation }));
    expect(onShared).toHaveBeenCalledWith({ latitude: 45.7, longitude: 9.67 });
  });

  it("words the once-per-session offer as an offer", () => {
    geolocation((ok) => ok({ coords: { latitude: 45.7, longitude: 9.67 } } as GeolocationPosition));
    const onShared = vi.fn();
    renderWith(<ShareLocation onShared={onShared} />);

    fireEvent.click(screen.getByRole("button", { name: en.chat.shareLocation }));
    expect(onShared).toHaveBeenCalledOnce();
  });

  it("says to type a city when the browser refuses", () => {
    geolocation((_, fail) => fail({ code: 1 } as GeolocationPositionError));
    const onShared = vi.fn();
    renderWith(<ShareLocation onShared={onShared} />);

    fireEvent.click(screen.getByRole("button", { name: en.chat.shareLocation }));
    expect(onShared).not.toHaveBeenCalled();
    expect(screen.getByText(en.chat.locationDenied)).toBeInTheDocument();
  });
});

// The privacy page says the position is rounded to about 100 metres.
describe("the position that is sent", () => {
  const EXACT = { coords: { latitude: 45.69812, longitude: 9.67734 } } as GeolocationPosition;
  const ROUNDED = { latitude: 45.698, longitude: 9.677 };

  afterEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    Object.defineProperty(navigator, "geolocation", { configurable: true, value: undefined });
  });

  it("is rounded when the reader shares it under an answer", async () => {
    mocks.streamChat.mockReset().mockReturnValue(new Promise(() => undefined));
    const turns: ChatMessage[] = [
      { role: "user", content: "what is on near me" },
      { role: "assistant", content: "Where are you?", needsLocation: true, requestId: "r1" },
    ];
    sessionStorage.setItem("laiive-chat", JSON.stringify(turns));
    // The browser's own question on page load is dismissed; the tap is answered.
    const ask = vi.fn((_: PositionCallback, fail: PositionErrorCallback) =>
      fail({ code: 1 } as GeolocationPositionError),
    );
    geolocation(ask);
    renderWith(<Chat />);
    ask.mockImplementation((ok: PositionCallback) => ok(EXACT));

    const share = screen.getByRole("button", { name: en.chat.shareLocation });
    await act(async () => void fireEvent.click(share));

    const sent = JSON.stringify(mocks.streamChat.mock.calls);
    expect(sent).toContain(JSON.stringify(ROUNDED).slice(1, -1));
    expect(sent).not.toContain("45.69812");
    expect(sent).not.toContain("9.67734");
  });
});

describe("LookFurther", () => {
  it("asks for the next ring with the sentence it shows", () => {
    const onAsk = vi.fn();
    renderWith(<LookFurther km={5} onAsk={onAsk} />);
    fireEvent.click(screen.getByRole("button", { name: en.chat.lookFurther(5) }));
    expect(onAsk).toHaveBeenCalledWith(en.chat.lookFurther(5));
  });

  it("reads the offered ring off the search context, and nothing else", () => {
    expect(widerKm([{ near_me: true, found_within_km: 3, wider_km: 5 }])).toBe(5);
    expect(widerKm([{ near_me: true, found_within_km: 15 }])).toBeNull();
    expect(widerKm([{ wider_km: "5" }])).toBeNull();
    expect(widerKm(undefined)).toBeNull();
  });
});

describe("the remembered location", () => {
  it("survives to the next visit, to about 100 m", () => {
    expect(storedLocation()).toBeNull();
    rememberLocation({ latitude: 45.69812, longitude: 9.67734 });
    expect(storedLocation()).toEqual({ latitude: 45.698, longitude: 9.677 });
  });

  it("is replaced by a newer one", () => {
    rememberLocation({ latitude: 45.7, longitude: 9.67 });
    rememberLocation({ latitude: 41.39, longitude: 2.17 });
    expect(storedLocation()).toEqual({ latitude: 41.39, longitude: 2.17 });
  });

  it("ignores a broken entry", () => {
    localStorage.setItem("laiive-location", "{not json");
    expect(storedLocation()).toBeNull();
  });
});
