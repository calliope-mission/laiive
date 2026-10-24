import type { View } from "@/api/chat";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

/**
 * The List/Map segmented switch (spec §4): a pill holding two 36px segments,
 * the active one cream with dark ink. On the results row in list mode and
 * floating over the map in map mode, with a shadow there so it lifts off the
 * tiles.
 */
export function ViewSwitch({
  view,
  onChange,
  floating = false,
}: {
  view: View;
  onChange: (view: View) => void;
  floating?: boolean;
}) {
  const { t } = useTranslation();
  const segment = (value: View, label: string) => (
    <button
      type="button"
      onClick={() => onChange(value)}
      aria-pressed={view === value}
      className={cn(
        "h-9 rounded-pill px-3.5 text-[14px] leading-none transition-colors",
        view === value ? "bg-text font-bold text-background" : "text-text",
      )}
    >
      {label}
    </button>
  );
  return (
    <div
      className={cn(
        "inline-flex flex-none rounded-pill bg-pill p-1",
        floating && "absolute bottom-2 right-4 z-10 shadow-[0_6px_18px_rgba(0,0,0,.5)]",
      )}
    >
      {segment("list", t.chat.viewList)}
      {segment("map", t.chat.viewMap)}
    </div>
  );
}
