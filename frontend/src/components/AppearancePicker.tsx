import { Label } from "@/components/ui/Label";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { phoneIsDark, setAppearance, useAppearance, type Appearance } from "@/lib/theme";

// Pictures of the two themes, so fixed colours: each card shows its theme
// whatever the page is wearing (the mockup's "Appearance" board).
const LOOK = {
  light: { ground: "#FBF7F1", chrome: "#FFFFFF", line: "#E3D8CA", card: "#FFFFFF", pink: "#C8006E", ink: "#1A1414", meta: "#CBBFB0", pill: "#F1EAE0" },
  dark: { ground: "#0B0909", chrome: "#1A1414", line: "#3A2E2E", card: "#211919", pink: "#FF4FB2", ink: "#F4EDE1", meta: "#5A4A4A", pill: "#2C2121" },
} as const;

/** Each card is both pictures, clipped: all of one, all of the other, or half and half. */
const OPTIONS: { value: Appearance; light: string; dark: string }[] = [
  { value: "light", light: "inset(0)", dark: "inset(0 0 0 100%)" },
  { value: "dark", light: "inset(0 100% 0 0)", dark: "inset(0)" },
  { value: "system", light: "polygon(0 0, 100% 0, 0 100%)", dark: "polygon(100% 0, 100% 100%, 0 100%)" },
];

function Preview({ look, clip }: { look: keyof typeof LOOK; clip: string }) {
  const c = LOOK[look];
  return (
    <div aria-hidden="true" className="absolute inset-0" style={{ background: c.ground, clipPath: clip }}>
      <div
        className="flex h-[18px] items-center border-b pl-2 font-bebas text-[12px] leading-none"
        style={{ background: c.chrome, borderColor: c.line, color: c.ink }}
      >
        <span style={{ color: c.pink }}>L</span>AIIVE
      </div>
      <div
        className="m-2 flex flex-col gap-[5px] rounded-[8px] border p-1.5"
        style={{ background: c.card, borderColor: c.line }}
      >
        <div className="h-1 w-[26px] rounded-full" style={{ background: c.pink }} />
        <div className="flex items-center gap-[5px]">
          <div className="h-1.5 flex-1 rounded-full" style={{ background: c.ink }} />
          <div className="h-2 w-4 rounded-full bg-lime" />
        </div>
        <div className="h-1 w-[70%] rounded-full" style={{ background: c.meta }} />
      </div>
      <div className="absolute inset-x-2 bottom-2 flex h-3.5 justify-end rounded-full" style={{ background: c.pill }}>
        <div className="h-3.5 w-3.5 rounded-full bg-pink" />
      </div>
    </div>
  );
}

/**
 * Light, dark or the phone's (owner, 2026-10-28), in settings rather than in a
 * sheet over the chat. Native radios under the cards: the keyboard and a
 * screen reader get a real radio group for nothing. The choice applies at once.
 */
export function AppearancePicker({ pro }: { pro: boolean }) {
  const { t } = useTranslation();
  const appearance = useAppearance();
  const label: Record<Appearance, string> = {
    light: t.account.appearanceLight,
    dark: t.account.appearanceDark,
    system: t.account.appearanceSystem,
  };

  return (
    <fieldset className="flex flex-col gap-3">
      <legend className="mb-3">
        <Label pro={pro}>{t.account.appearance}</Label>
      </legend>
      <div className="grid grid-cols-3 gap-2.5">
        {OPTIONS.map((option) => {
          const on = option.value === appearance;
          return (
            <label key={option.value} className="flex cursor-pointer flex-col items-stretch gap-2">
              <input
                type="radio"
                name="appearance"
                value={option.value}
                checked={on}
                onChange={() => setAppearance(option.value)}
                className="peer sr-only"
              />
              <div
                className={cn(
                  "relative h-28 overflow-hidden rounded-[14px]",
                  "peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-4 peer-focus-visible:outline-pink",
                  on
                    ? cn("ring-2 ring-offset-2", pro ? "ring-pro-fg ring-offset-pro-card" : "ring-foreground ring-offset-card")
                    : pro
                      ? "ring-1 ring-pro-border"
                      : "ring-1 ring-border",
                )}
              >
                <Preview look="light" clip={option.light} />
                <Preview look="dark" clip={option.dark} />
              </div>
              <span
                className={cn(
                  "text-center text-md",
                  on ? "font-bold" : "font-medium",
                  pro ? "text-pro-fg" : "text-foreground",
                )}
              >
                {label[option.value]}
              </span>
            </label>
          );
        })}
      </div>
      <p className={cn("text-sm leading-[1.45]", pro ? "text-pro-muted" : "text-muted-foreground")}>
        {t.account.appearanceNote(appearance, phoneIsDark())}
      </p>
    </fieldset>
  );
}
