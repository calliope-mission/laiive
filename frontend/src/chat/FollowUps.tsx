import type { FollowUp } from "@/chat/followUpRules";
import { useTranslation } from "@/i18n/useTranslation";

/**
 * The follow-up chips, one row pinned above the message box that scrolls
 * sideways (owner, 2026-12-25): what the reader could ask next, one tap each.
 * Question chips, so they wear the pink outline of "look further" (see the
 * two kinds of chip in Chat). A chip sends the words it shows, in the
 * reader's language, as the next question. Nothing when there is nothing to
 * offer.
 */
export function FollowUps({
  items,
  onAsk,
}: {
  items: FollowUp[];
  onAsk: (sentence: string) => void;
}) {
  const { t } = useTranslation();
  if (items.length === 0) return null;
  const words = t.chat.followUps;
  return (
    // As wide as the message box under it, and lined up with it.
    <div
      role="group"
      aria-label={words.label}
      className="mx-auto mb-2.5 flex max-w-3xl gap-2 overflow-x-auto"
    >
      {items.map((item) => {
        const sentence = item.kind === "genre" ? words.genre(item.genre) : words[item.kind];
        return (
          <button
            key={sentence}
            type="button"
            onClick={() => onAsk(sentence)}
            className="h-9 flex-none whitespace-nowrap rounded-pill border-[0.8px] border-pink/80 px-4 text-md lowercase text-text transition-colors hover:bg-muted"
          >
            {sentence}
          </button>
        );
      })}
    </div>
  );
}
