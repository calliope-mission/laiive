import { useState } from "react";
import { useTranslation } from "@/i18n/useTranslation";
import { FAMILY_COLOR, GENRE_FAMILIES, type GenreFamily } from "@/lib/genreFamily";
import { cn } from "@/lib/cn";

/** The legend's plate: the surface at 92%, a hairline, 14px corners (owner, 2026-10-15). */
const PLATE = "border border-[#2C2121] bg-[rgba(26,20,20,.92)]";

/**
 * The colour key for the families on the map, in legend order; nothing when
 * there are none. The dots are the exact map colours (lib/genreFamily.ts).
 *
 * On a desk it sits bottom-left on a plate. On a phone the plate would cover
 * the map, so one chip top-left ("genres · 5") opens it on tap (owner,
 * 2026-10-15, option A on desktop and B on a phone). Positioned here, inside
 * the map's box, so the chat places it with nothing but the box.
 */
export function MapLegend({ families }: { families: GenreFamily[] }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  if (families.length === 0) return null;
  const list = (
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
  return (
    <>
      <div className={cn("absolute bottom-3 left-4 hidden rounded-[14px] px-3 py-2 md:block", PLATE)}>
        {list}
      </div>
      <div className="absolute left-4 top-3 flex flex-col items-start gap-2 md:hidden">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className={cn("min-h-11 rounded-pill px-3 text-[14px] text-text", PLATE)}
        >
          {`${t.map.legend.toLowerCase()} · ${families.length}`}
        </button>
        {open && <div className={cn("rounded-[14px] px-3 py-2", PLATE)}>{list}</div>}
      </div>
    </>
  );
}
