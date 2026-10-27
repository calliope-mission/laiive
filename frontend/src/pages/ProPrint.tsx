import { Link, Navigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthProvider";
import { Icon } from "@/components/Icon";
import { Mark } from "@/components/Mark";
import { LANGUAGES, useTranslation } from "@/i18n/useTranslation";

/** The A4 as kit.html draws it at 96 dpi: 210 x 297 mm. */
const A4 = { width: 794, height: 1123 };
const PREVIEW_WIDTH = 300;

/**
 * The print kit (plans/pro-welcome-and-print-kit.md): posters and stickers
 * with a QR code to laiive.com, one zip per language under /print, rendered
 * by frontend/scripts/print_kit.py from the same kit.html the preview shows.
 * The download follows the UI language; the other four are a tap away. The
 * welcome email links the zip straight; this page is where it lives after.
 */
export default function ProPrint() {
  const { user, role, isLoading } = useAuth();
  const { t, language } = useTranslation();

  if (isLoading) return null;
  // The same gate as /pro/org: a promoter's room, drawn only for one.
  if (!user) return <Navigate to="/auth?kind=pro" replace />;
  if (role !== "pro" && role !== "admin") return <Navigate to="/pro" replace />;

  const scale = PREVIEW_WIDTH / A4.width;
  const pack = (lang: string) => `/print/laiive-print-${lang}.zip`;

  return (
    <div className="min-h-[100dvh] bg-pro-bg">
      <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-pro-border bg-pro-chrome px-4 py-3 sm:px-6">
        <Link
          to="/pro"
          aria-label={t.org.back}
          className="flex h-11 w-11 items-center justify-center text-pro-dim transition-colors hover:text-pro-fg"
        >
          <Icon name="back" />
        </Link>
        <Mark size={27} />
        <span className="font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim">
          {t.menu.print}
        </span>
      </header>

      <main className="mx-auto flex max-w-3xl flex-col gap-6 p-4 sm:p-6">
        <p className="text-md text-pro-fg">{t.print.lead}</p>
        {/* The poster itself, scaled down: the same page the PDFs are printed
            from, so the preview can never drift from the pack. Not a control,
            so it takes no focus and no taps. */}
        <div
          className="overflow-hidden rounded-[14px] border border-pro-border"
          style={{ width: PREVIEW_WIDTH, height: Math.round(A4.height * scale) }}
        >
          <iframe
            src={`/print/kit.html?lang=${language}&size=a4`}
            title={t.print.preview}
            tabIndex={-1}
            style={{
              width: A4.width,
              height: A4.height,
              border: 0,
              transform: `scale(${scale})`,
              transformOrigin: "top left",
              pointerEvents: "none",
            }}
          />
        </div>
        <a
          href={pack(language)}
          download
          className="flex h-12 items-center justify-center gap-2 rounded-full bg-pro-accent px-6 text-md font-bold text-pro-bg hover:brightness-110 sm:self-start"
        >
          <Icon name="flyer" className="h-[18px] w-[18px]" />
          {t.print.download} · {language.toUpperCase()}
        </a>
        <p className="flex flex-wrap items-center gap-x-3 text-sm text-pro-muted">
          {t.print.also}
          {LANGUAGES.filter((lang) => lang !== language).map((lang) => (
            <a key={lang} href={pack(lang)} download className="font-mono text-pro-fg underline-offset-4 hover:underline">
              {lang.toUpperCase()}
            </a>
          ))}
        </p>
        <p className="text-sm text-pro-muted">{t.print.contents}</p>
      </main>
    </div>
  );
}
