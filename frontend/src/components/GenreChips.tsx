import { useTranslation } from "@/i18n/useTranslation";
import { FAMILY_COLOR, GENRE_FAMILIES, neon, type GenreFamily } from "@/lib/genreFamily";
import { useTheme } from "@/lib/theme";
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
  const theme = useTheme();
  if (families.length === 0) return null;
  return (
    <div
      className="absolute inset-x-0 top-0 flex gap-2 overflow-x-auto px-3 pb-3.5 pt-2.5"
      style={{ background: "linear-gradient(var(--map-base), transparent)" }}
    >
      {GENRE_FAMILIES.filter((family) => families.includes(family)).map((family) => {
        const on = !hidden.has(family);
        const color = FAMILY_COLOR[theme][family];
        return (
          <button
            key={family}
            type="button"
            onClick={() => onToggle(family)}
            aria-pressed={on}
            className={cn(
              "flex h-9 flex-none items-center gap-2 rounded-pill border px-3.5 text-[14px] font-medium leading-none",
              on
                ? theme === "light"
                  ? "border-line bg-[rgba(255,255,255,.96)] text-text"
                  : "border-line bg-[rgba(33,25,25,.92)] text-text"
                : theme === "light"
                  ? "border-line bg-[rgba(255,255,255,.6)] text-text-muted"
                  : "border-pill bg-[rgba(11,9,9,.7)] text-text-muted",
            )}
          >
            <span
              aria-hidden="true"
              className="h-[9px] w-[9px] flex-none rounded-full"
              style={
                on
                  ? { backgroundColor: color, boxShadow: neon(color, "dot", false, theme) }
                  : { border: `2px solid ${color}` }
              }
            />
            {t.map.families[family]}
          </button>
        );
      })}
    </div>
  );
}
