import type { EventCard } from "@shared/protocol";
import { lazy, Suspense } from "react";
import { useTranslation } from "@/i18n/useTranslation";

const MapView = lazy(() => import("./MapView").then((m) => ({ default: m.MapView })));

const FRAME = "h-48 w-full overflow-hidden rounded-[16px] border border-hairline/[0.07]";

/**
 * The card's map: its one night on the same map as map mode (the brand's dark
 * tiles, the genre-coloured glow), as a still picture (owner, 2026-10-15). It
 * replaced OpenStreetMap's embed iframe (D9), which could not wear the brand.
 * MapLibre loads on the first map a reader opens, in a card or in the chat.
 */
export function EventMap({ card, label }: { card: EventCard; label: string }) {
  const { t } = useTranslation();
  return (
    <Suspense fallback={<div className={FRAME} />}>
      <MapView
        events={[card]}
        position={null}
        still
        label={t.map.of(label)}
        className={FRAME}
      />
    </Suspense>
  );
}
