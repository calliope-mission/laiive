import { apiFetch } from "@/api/client";

export type IngestKind = "audio" | "image" | "document";

export interface Ingested {
  kind: IngestKind;
  source: string;
  text: string;
}

/**
 * Pro submission ingestion: voice, flyer photo and PDF/DOCX all reduce
 * to text server-side. The caller appends that text to the conversation, where
 * the single extraction path merges it with everything said so far.
 */
export async function ingestFile(file: File): Promise<Ingested> {
  const form = new FormData();
  form.append("file", file, file.name);
  const response = await apiFetch("/api/push/ingest", { method: "POST", body: form });
  return (await response.json()) as Ingested;
}
