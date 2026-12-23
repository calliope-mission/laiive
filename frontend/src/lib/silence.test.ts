import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { onceSilent } from "./silence";

let level = 0;
const close = vi.fn(async () => undefined);

class FakeAudioContext {
  state = "running";
  resume = async () => undefined;
  close = close;
  createMediaStreamSource = () => ({ connect: () => undefined });
  createAnalyser = () => ({
    fftSize: 8,
    getFloatTimeDomainData: (out: Float32Array) => out.fill(level),
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("AudioContext", FakeAudioContext);
  close.mockClear();
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const listen = () => {
  const heard = vi.fn();
  return { heard, stop: onceSilent({} as MediaStream, 1, heard) };
};
const hear = (rms: number, ms: number) => {
  level = rms;
  vi.advanceTimersByTime(ms);
};

describe("a second of silence", () => {
  it("counts only after somebody has spoken, and fires once", () => {
    const { heard } = listen();
    hear(0.001, 20_000);
    expect(heard).not.toHaveBeenCalled();
    hear(0.2, 2_000);
    hear(0.001, 900);
    expect(heard).not.toHaveBeenCalled();
    hear(0.001, 100);
    expect(heard).toHaveBeenCalledTimes(1);
    expect(close).toHaveBeenCalledTimes(1);
    hear(0.2, 1_000);
    hear(0.001, 5_000);
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it("starts again when the speaker goes on after a short pause", () => {
    const { heard } = listen();
    hear(0.001, 500);
    hear(0.2, 500);
    hear(0.001, 700);
    hear(0.2, 500);
    hear(0.001, 700);
    expect(heard).not.toHaveBeenCalled();
    hear(0.001, 300);
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it("hears somebody who speaks the moment the mic opens", () => {
    const { heard } = listen();
    hear(0.2, 1_500);
    hear(0.001, 900);
    expect(heard).not.toHaveBeenCalled();
    hear(0.001, 100);
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it("follows a noisy room", () => {
    const { heard } = listen();
    hear(0.05, 1_000);
    hear(0.3, 1_000);
    hear(0.06, 1_000);
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it("stops listening when told, and does nothing without Web Audio", () => {
    const { heard, stop } = listen();
    hear(0.001, 500);
    hear(0.2, 500);
    stop();
    hear(0.001, 5_000);
    expect(heard).not.toHaveBeenCalled();

    vi.stubGlobal("AudioContext", undefined);
    expect(() => listen().stop()).not.toThrow();
  });
});
