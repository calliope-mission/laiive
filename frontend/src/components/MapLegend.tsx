import { useTranslation } from "@/i18n/useTranslation";
import { FAMILY_COLOR, GENRE_FAMILIES, type GenreFamily } from "@/lib/genreFamily";

/** The colour key for the families on the map, in legend order; nothing when there are none. */
export function MapLegend({ families }: { families: GenreFamily[] }) {
  const { t } = useTranslation();
  if (families.length === 0) return null;
  return (
    <ul
      aria-label={t.map.legend}
      className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-xs uppercase tracking-[0.1em] text-text-muted"
    >
      {GENRE_FAMILIES.filter((family) => families.includes(family)).map((family) => (
        <li key={family} className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="inline-block h-2.5 w-2.5 rounded-full"
            style={{ backgroundColor: FAMILY_COLOR[family] }}
          />
          {t.map.families[family]}
        </li>
      ))}
    </ul>
  );
}
