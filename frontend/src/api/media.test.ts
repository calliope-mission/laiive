import { beforeEach, describe, expect, it, vi } from "vitest";
import { uploadEntityImage } from "./media";

const storage = vi.hoisted(() => ({
  upload: vi.fn(),
  getPublicUrl: vi.fn(),
}));
vi.mock("@/auth/supabase", () => ({
  supabase: {
    storage: {
      from: () => ({ upload: storage.upload, getPublicUrl: storage.getPublicUrl }),
    },
  },
}));

beforeEach(() => {
  storage.upload.mockReset().mockResolvedValue({ error: null });
  storage.getPublicUrl.mockReset().mockImplementation((path: string) => ({
    data: { publicUrl: `https://x.supabase.co/storage/v1/object/public/media/${path}` },
  }));
  vi.stubGlobal("crypto", { randomUUID: () => "r-1" });
});

describe("uploadEntityImage", () => {
  it("files the photo under the entity's own folder and answers its public url", async () => {
    // The folder is what storage's policy and the gateway's check both key on.
    const file = new File(["x"], "a.png", { type: "image/png" });
    const url = await uploadEntityImage("venue", "v-1", file);

    expect(storage.upload).toHaveBeenCalledWith("venue/v-1/r-1.png", file, {
      contentType: "image/png",
      upsert: false,
    });
    expect(url).toBe("https://x.supabase.co/storage/v1/object/public/media/venue/v-1/r-1.png");
  });

  it("throws the storage error, so the form can say so", async () => {
    storage.upload.mockResolvedValue({
      error: { message: "new row violates row-level security policy" },
    });
    await expect(
      uploadEntityImage("artist", "a-1", new File(["x"], "a.jpg", { type: "image/jpeg" })),
    ).rejects.toThrow("row-level security");
  });
});
