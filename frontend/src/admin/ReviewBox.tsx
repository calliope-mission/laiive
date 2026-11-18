import { useState } from "react";
import { A } from "@/admin/strings";
import { AdminButton } from "@/admin/ui";
import { apiFetch } from "@/api/client";
import { cn } from "@/lib/cn";

/** The language the owner writes a review in (owner, 2026-11-18). */
export const OWN_LANGUAGE = "es";

const B = A.reviews.box;

/** The text in the set's language, by the pusher's extraction model. */
export async function translate(text: string, to: string): Promise<string> {
  const response = await apiFetch("/api/admin/push/translate", {
    method: "POST",
    body: JSON.stringify({ text, to }),
  });
  return ((await response.json()) as { text: string }).text;
}

interface BoxProps {
  value: string;
  onChange: (value: string) => void;
  /** The set's language. A box in the owner's own language asks nothing. */
  to: string;
  /** A textarea of this many rows; an input when absent. */
  rows?: number;
  id?: string;
  placeholder?: string;
  "aria-label"?: string;
  className?: string;
}

/**
 * A writing box of a review: a comment, a note, what the answer should have
 * said. Never an entity's name. The owner writes in their own language; when
 * the set reads another one, leaving the box asks for the text in that
 * language and shows the answer under the box, to take as written or to edit
 * after taking. Nothing is replaced on its own (owner, 2026-11-18: "the system
 * will suggest a translation and I will approve or edit").
 */
export function ReviewBox({ value, onChange, to, rows, className, ...props }: BoxProps) {
  // The text the suggestion answers, so leaving the box twice asks once.
  const [asked, setAsked] = useState("");
  const [suggestion, setSuggestion] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const language = B.languages[to] ?? to;

  const suggest = async () => {
    const text = value.trim();
    if (!text || to === OWN_LANGUAGE || text === asked) return;
    setAsked(text);
    setBusy(true);
    try {
      const answer = (await translate(text, to)).trim();
      setSuggestion(answer && answer !== text ? answer : null);
    } catch {
      // The box saves what the owner wrote; a failed suggestion is no suggestion.
      setSuggestion(null);
    } finally {
      setBusy(false);
    }
  };

  const take = () => {
    if (suggestion === null) return;
    onChange(suggestion);
    setAsked(suggestion);
    setSuggestion(null);
  };

  const box = cn(
    "w-full rounded-[10px] border border-pro-border bg-pro-elevated px-3 py-2 text-md text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent",
    className,
  );
  return (
    <div className="flex flex-col gap-1">
      {rows ? (
        <textarea {...props} rows={rows} className={box} value={value} onChange={(e) => onChange(e.target.value)} onBlur={suggest} />
      ) : (
        <input {...props} className={box} value={value} onChange={(e) => onChange(e.target.value)} onBlur={suggest} />
      )}
      {busy && <span className="text-xs text-pro-dim">{B.asking(language)}</span>}
      {suggestion !== null && (
        <div className="flex flex-col gap-2 rounded-[10px] border border-pro-accent/40 bg-pro-accent/[0.06] px-3 py-2">
          <span className="font-mono text-2xs uppercase tracking-[0.08em] text-pro-dim">{B.suggested(language)}</span>
          <p className="whitespace-pre-wrap text-sm leading-[1.5] text-pro-fg [overflow-wrap:anywhere]">{suggestion}</p>
          <span className="flex gap-2">
            <AdminButton type="button" variant="primary" className="!px-3 !py-1 !text-xs" onClick={take}>
              {B.use}
            </AdminButton>
            <AdminButton type="button" className="!px-3 !py-1 !text-xs" onClick={() => setSuggestion(null)}>
              {B.keep}
            </AdminButton>
          </span>
        </div>
      )}
    </div>
  );
}
