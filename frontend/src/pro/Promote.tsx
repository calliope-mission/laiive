import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { AppHeader } from "@/components/AppHeader";
import { Icon, type IconName } from "@/components/Icon";
import { PrivacyLink } from "@/components/PrivacyLink";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { LINK } from "@/lib/link";

/**
 * How an event gets on laiive, in three steps, for a reader who is not a
 * promoter yet: the welcome's "do you promote live music?" line lands here.
 * Pictures and a few words, no paragraphs. The pro door at the foot is the
 * same free sign-up the auth page offers, in the same words.
 */
export default function Promote() {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-[100dvh] flex-col bg-background">
      <AppHeader />
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col gap-4 px-4 py-8 sm:px-5">
        <h1 className="font-bebas text-2xl leading-none tracking-[0.04em] text-text">
          {t.promote.title}
        </h1>
        <ol className="flex flex-col gap-3">
          <Step n={1} label={t.promote.step1}>
            <ul className="grid grid-cols-3 gap-2">
              <Tile label={t.promote.photo}>
                <Icon name="flyer" className="h-7 w-7" />
              </Tile>
              <Tile label={t.promote.audio}>
                <Icon name="mic" className="h-7 w-7" />
              </Tile>
              {/* The icon set is closed (brand.md) and has no text
                  glyph: two letters say "write". */}
              <Tile label={t.promote.text}>
                <span className="text-xl font-bold leading-7">Aa</span>
              </Tile>
            </ul>
          </Step>
          <Step n={2} label={t.promote.step2} icon="done" />
          <Step n={3} label={t.promote.step3} icon="send" />
        </ol>

        <div className="mt-4 flex flex-col items-center gap-1 text-center">
          <p className="text-sm leading-[1.4] text-text-muted">{t.auth.proInvite}</p>
          <Link
            to="/auth?kind=pro"
            className={cn("inline-flex min-h-11 items-center text-md leading-[1.4]", LINK)}
          >
            {t.auth.proCta}
          </Link>
        </div>

        <Link to="/" className={cn("inline-flex min-h-11 items-center self-center text-sm", LINK)}>
          {t.notFound.back}
        </Link>
        <PrivacyLink />
      </main>
    </div>
  );
}

/** One numbered card: the number in cyan with dark ink (the colour of where the
 *  steps lead, the pro side — owner, 2026-10-16), the words, an icon or the
 *  step's own content. */
function Step({
  n,
  label,
  icon,
  children,
}: {
  n: number;
  label: string;
  icon?: IconName;
  children?: ReactNode;
}) {
  return (
    <li className="flex flex-col gap-3 rounded-[20px] border-[0.8px] border-rule bg-card p-4">
      <div className="flex items-center gap-3">
        <span className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-pro-accent text-md font-bold text-background">
          {n}
        </span>
        <span className="text-md leading-[1.4] text-text">{label}</span>
        {icon && <Icon name={icon} className="ml-auto h-7 w-7 flex-none text-pro-accent" />}
      </div>
      {children}
    </li>
  );
}

/** One of the three ways to hand over an event: a picture over a few words. */
function Tile({ label, children }: { label: string; children: ReactNode }) {
  return (
    <li className="flex flex-col items-center gap-2 rounded-[20px] bg-muted p-3 text-center text-sm leading-[1.3] text-text">
      <span className="flex h-10 items-center text-pro-accent">{children}</span>
      {label}
    </li>
  );
}
