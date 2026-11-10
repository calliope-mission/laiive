import { Link, NavLink, Outlet } from "react-router-dom";
import { A } from "@/admin/strings";
import { Panel } from "@/admin/ui";
import { Icon } from "@/components/Icon";
import { cn } from "@/lib/cn";

const WEBMAIL = "https://correo.piensasolutions.com/";

const TABS = [
  { to: "usage", label: A.console.tabs.usage },
  { to: "ai", label: A.console.tabs.ai },
  { to: "experiments", label: A.console.tabs.experiments },
  { to: "product", label: A.console.tabs.product },
  { to: "problems", label: A.console.tabs.problems },
  { to: "homework", label: A.console.tabs.homework },
  { to: "mail", label: A.console.tabs.mail },
] as const;

/**
 * The admin console (docs/plans/admin-console.md): seven tabs as nested routes
 * (AI and Product: docs/plans/admin-metrics.md; Experiments, with the model bench
 * inside: docs/plans/evals-and-monitoring.md),
 * the tab bar pinned on top under the header (owner, 2026-10-29; it was at the
 * bottom, for the thumb). Seven do not fit a phone's width, so the bar scrolls sideways. The old sweep
 * queue lives on at /admin/sweeps.
 */
export default function AdminConsole() {
  return (
    <div className="min-h-[100dvh] bg-pro-bg">
      <div className="sticky top-0 z-20 border-b border-pro-border bg-pro-chrome">
        <header className="flex items-center justify-between gap-3 border-b border-pro-border px-4 py-3">
          <h1 className="font-bebas text-3xl leading-none tracking-[0.03em] text-pro-fg">
            {A.title}
          </h1>
          <Link
            to="/"
            className="flex items-center gap-1.5 text-md text-pro-muted transition-colors hover:text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
          >
            <Icon name="back" className="h-4 w-4" />
            {A.nav.back}
          </Link>
        </header>

        <nav>
          <div className="mx-auto flex max-w-4xl overflow-x-auto">
            {TABS.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                className={({ isActive }) =>
                  cn(
                    "flex h-14 min-w-[4.5rem] flex-1 items-center justify-center whitespace-nowrap px-3 text-md font-medium transition-colors",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-pro-accent",
                    isActive
                      ? "text-pro-accent shadow-[inset_0_-2px_0_currentColor]"
                      : "text-pro-muted hover:text-pro-fg",
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </div>
        </nav>
      </div>

      <main className="mx-auto flex max-w-4xl flex-col gap-4 p-4">
        <Outlet />
      </main>
    </div>
  );
}

export function MailTab() {
  return (
    <>
      <a
        href={WEBMAIL}
        target="_blank"
        rel="noopener noreferrer"
        className="self-start rounded-full bg-pro-accent px-5 py-3 text-md font-medium text-pro-bg hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent"
      >
        {A.console.mail.open}
      </a>
      <Panel className="p-5 text-md leading-[1.5] text-pro-muted">
        {A.console.mail.later}
      </Panel>
    </>
  );
}
