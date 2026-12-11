import { apiFetch } from "@/api/client";

/**
 * Public speech-to-text (D7 — anonymous users get voice too). The transcript
 * comes back as text and is then sent as an ordinary chat message: there is no
 * separate voice path through the pipeline.
 */
export async function transcribe(recording: Blob): Promise<string> {
  const form = new FormData();
  form.append("file", recording, "recording.webm");
  const response = await apiFetch("/api/transcribe", { method: "POST", body: form });
  const { text } = (await response.json()) as { text: string };
  return text;
}
