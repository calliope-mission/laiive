import { apiFetch } from "@/api/client";

/**
 * Public speech-to-text (D7 — anonymous users get voice too), for both chats.
 * The transcript comes back as text and is then sent as an ordinary message:
 * there is no separate voice path through either pipeline. The service reads
 * the first 90 seconds, and tells the format by the file's name.
 */
export async function transcribe(recording: Blob, name = "recording.webm"): Promise<string> {
  const form = new FormData();
  form.append("file", recording, name);
  const response = await apiFetch("/api/transcribe", { method: "POST", body: form });
  const { text } = (await response.json()) as { text: string };
  return text;
}
