import { useTranslation } from "@/i18n/useTranslation";
import type { CSSProperties } from "react";
import { familyColor, GENRE_FAMILIES, type GenreFamily } from "@/lib/genreFamily";
import { cn } from "@/lib/cn";

/**
 * The genre chips over the top of the map (spec §5): one per family in the
 * answer, in spec order, scrolling sideways under a fade from the map base.
 * A tap hides that family from the map and the cards; a hidden chip goes dim
 * with a hollow dot. Nothing when the answer has no families.
 */
export function GenreChips({
  families,
  hidden,
  onToggle,
}: {
  families: GenreFamily[];
  hidden: Set<GenreFamily>;
  onToggle: (family: GenreFamily) => void;
}) {
  const { t } = useTranslation();
  if (families.length === 0) return null;
  return (
    <div
      className="absolute inset-x-0 top-0 flex gap-2 overflow-x-auto px-3 pb-3.5 pt-2.5 [background:var(--map-fade)]"
    >
      {GENRE_FAMILIES.filter((family) => families.includes(family)).map((family) => {
        const on = !hidden.has(family);
        return (
          <button
            key={family}
            type="button"
            onClick={() => onToggle(family)}
            aria-pressed={on}
            className={cn(
              "flex h-9 flex-none items-center gap-2 rounded-pill border-[length:var(--border-w)] px-3.5 text-[14px] font-medium leading-none",
              on
                ? "border-chip-on-border bg-chip-on text-text"
                : "border-chip-off-border bg-chip-off text-text-muted",
            )}
          >
            <span
              aria-hidden="true"
              className={cn(
                "h-[9px] w-[9px] flex-none rounded-full",
                on ? "genre-dot" : "border-2 border-[color:var(--g)]",
              )}
              style={{ "--g": familyColor(family) } as CSSProperties}
            />
            {t.map.families[family]}
          </button>
        );
      })}
    </div>
  );
}
