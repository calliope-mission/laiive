import type { View } from "@/api/chat";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

/**
 * The List/Map segmented switch: a pill holding two 36px segments, the active
 * one in the text colour with the ground's ink (cream on dark, black on light). In the header, left of the saved icon (owner,
 * 2026-10-26; it sat on the results row and over the map before), so it is
 * there before the first answer and never covers the map.
 */
export function ViewSwitch({ view, onChange }: { view: View; onChange: (view: View) => void }) {
  const { t } = useTranslation();
  const segment = (value: View, label: string) => (
    <button
      type="button"
      onClick={() => onChange(value)}
      aria-pressed={view === value}
      className={cn(
        "h-9 rounded-pill px-3.5 text-[15px] leading-none transition-colors",
        view === value ? "bg-segment-on font-bold text-segment-on-text" : "text-text",
      )}
    >
      {label}
    </button>
  );
  return (
    // The light edge is an inset ring, not a border, so the pill keeps its size.
    <div
      className={cn(
        "on-light mr-1 inline-flex flex-none rounded-pill bg-segment p-1",
        "ring-inset ring-[length:var(--border-w)] ring-segment-border",
      )}
    >
      {segment("list", t.chat.viewList)}
      {segment("map", t.chat.viewMap)}
    </div>
  );
}
