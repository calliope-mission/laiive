import { useEffect } from "react";
import { Link } from "react-router-dom";
import { AppHeader } from "@/components/AppHeader";
import { CHANGED, privacy } from "@/i18n/privacy";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { LINK } from "@/lib/link";

/**
 * What laiive keeps about people, why, for how long, and how to have it
 * deleted. Open to everybody, in the reader's language. Loaded on demand
 * (App.tsx), because the text is long and most visits never open it.
 */
export default function Privacy() {
  const { t, language } = useTranslation();
  const text = privacy[language];
  // The English here is British: "1 January", as in "metres".
  const day = new Intl.DateTimeFormat(language === "en" ? "en-GB" : language, {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(CHANGED));

  // The router keeps the last page's scroll, and a phone reaches this link at
  // the foot of the sign-up form.
  useEffect(() => window.scrollTo(0, 0), []);

  return (
    <div className="flex min-h-[100dvh] flex-col bg-background">
      <AppHeader />
      <main className="mx-auto flex w-full max-w-xl flex-1 flex-col gap-8 px-4 py-8 sm:px-5">
        <div className="flex flex-col gap-3">
          <h1 className="font-bebas text-2xl leading-none tracking-[0.04em] text-text">
            {text.title}
          </h1>
          <p className="text-sm text-text-muted">{text.changed(day)}</p>
          <p className="text-md leading-[1.5] text-text">{text.intro}</p>
        </div>

        {text.sections.map(({ title, body }) => (
          <section key={title} className="flex flex-col gap-3">
            <h2 className="text-md font-bold text-text">{title}</h2>
            {body.map((block, index) =>
              typeof block === "string" ? (
                <p key={index} className="text-md leading-[1.5] text-text">
                  <Linked text={block} />
                </p>
              ) : (
                <ul
                  key={index}
                  className="flex list-disc flex-col gap-2 pl-5 text-md leading-[1.5] text-text marker:text-text-muted"
                >
                  {block.map((point) => (
                    <li key={point}>
                      <Linked text={point} />
                    </li>
                  ))}
                </ul>
              ),
            )}
          </section>
        ))}

        <Link to="/" className={cn("inline-flex min-h-11 items-center self-center text-sm", LINK)}>
          {t.notFound.back}
        </Link>
      </main>
    </div>
  );
}

/** The two addresses the text names, as links. */
const ADDRESSES: Record<string, string> = {
  "hola@laiive.com": "mailto:hola@laiive.com",
  "garanteprivacy.it": "https://www.garanteprivacy.it",
};

function Linked({ text }: { text: string }) {
  return (
    <>
      {text.split(/(hola@laiive\.com|garanteprivacy\.it)/).map((part, index) => {
        const href = ADDRESSES[part];
        return href ? (
          <a key={index} href={href} className={LINK} rel="noopener noreferrer">
            {part}
          </a>
        ) : (
          part
        );
      })}
    </>
  );
}
