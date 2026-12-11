import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProPrint from "./ProPrint";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const auth = vi.hoisted(() => ({
  state: { user: { id: "u1" } as { id: string } | null, role: "pro", isLoading: false },
}));
vi.mock("@/components/AuthProvider", () => ({ useAuth: () => auth.state }));

beforeEach(() => {
  auth.state = { user: { id: "u1" }, role: "pro", isLoading: false };
});

describe("ProPrint", () => {
  it("downloads the pack in the UI language, shows that pack's preview, and offers the other four", () => {
    renderWith(<ProPrint />);
    const download = screen.getByRole("link", { name: `${en.print.download} · EN` });
    expect(download.getAttribute("href")).toBe("/print/laiive-print-en.zip");
    expect(download.hasAttribute("download")).toBe(true);
    expect(screen.getByRole("img", { name: en.print.preview }).getAttribute("src")).toBe("/print/preview-en.webp");
    const others = ["ES", "IT", "CA", "FR"].map(
      (code) => screen.getByRole("link", { name: code }).getAttribute("href"),
    );
    expect(others).toEqual([
      "/print/laiive-print-es.zip",
      "/print/laiive-print-it.zip",
      "/print/laiive-print-ca.zip",
      "/print/laiive-print-fr.zip",
    ]);
  });

  it("sends somebody who is not a promoter to /pro, and nobody signed in to the pro door", () => {
    auth.state.role = "user";
    const { unmount } = renderWith(
      <Routes>
        <Route path="/pro/print" element={<ProPrint />} />
        <Route path="/pro" element={<p>pro</p>} />
        <Route path="/auth" element={<p>auth</p>} />
      </Routes>,
      { route: "/pro/print" },
    );
    expect(screen.getByText("pro")).toBeInTheDocument();
    unmount();
    auth.state.user = null;
    renderWith(
      <Routes>
        <Route path="/pro/print" element={<ProPrint />} />
        <Route path="/auth" element={<p>auth</p>} />
      </Routes>,
      { route: "/pro/print" },
    );
    expect(screen.getByText("auth")).toBeInTheDocument();
  });
});
