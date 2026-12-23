import { Link, NavLink, Outlet } from "react-router-dom";
import { useReviewSets } from "@/admin/reviews/reviews";
import { A } from "@/admin/strings";
import { Panel } from "@/components/ui/Panel";
import { Icon } from "@/components/Icon";
import { cn } from "@/lib/cn";

const WEBMAIL = "https://correo.piensasolutions.com/";

const TABS = [
  { to: "usage", label: A.console.tabs.usage },
  { to: "ai", label: A.console.tabs.ai },
  { to: "experiments", label: A.console.tabs.experiments },
  { to: "product", label: A.console.tabs.product },
  { to: "problems", label: A.console.tabs.problems },
  { to: "reviews", label: A.console.tabs.reviews },
  { to: "mail", label: A.console.tabs.mail },
] as const;

// Smaller type for a screen read on a laptop (owner, 2026-11-13): the app's
// size variables, overridden for the admin only (tailwind.config.ts).
const SIZES = {
  "--size-body": "15px",
  "--size-small": "13px",
  "--size-secondary": "14px",
  "--size-tiny": "12px",
} as React.CSSProperties;

/**
 * The admin shell (docs/plans/admin-reviews.md): the tabs in a sidebar on the
 * laptop, folded into a scrolling bar on a narrow screen, and every admin page
 * inside it, the sweep reports and the discovery review too. The console tabs
 * read in a column (`Narrow`); the reviews take the whole width.
 */
export default function AdminConsole() {
  const waiting = useReviewSets().reduce((sum, set) => sum + (set.waiting ?? 0), 0);
  return (
    <div className="min-h-[100dvh] bg-pro-bg text-pro-fg md:flex" style={SIZES}>
      <nav
        aria-label={A.title}
        className={cn(
          "sticky top-0 z-20 flex items-center gap-1 overflow-x-auto border-b border-pro-border bg-pro-chrome px-3 py-2",
          "md:h-[100dvh] md:w-44 md:flex-none md:flex-col md:items-stretch md:gap-0.5 md:overflow-y-auto md:border-b-0 md:border-r md:py-5",
        )}
      >
        <span className="mr-2 whitespace-nowrap px-3 text-md font-semibold md:mb-3 md:mr-0">{A.title}</span>
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            className={({ isActive }) =>
              cn(
                "flex items-center justify-between gap-2 whitespace-nowrap rounded-[10px] px-3 py-2 text-md transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent",
                isActive ? "bg-pro-elevated font-medium text-pro-fg" : "text-pro-muted hover:bg-pro-elevated/60 hover:text-pro-fg",
              )
            }
          >
            {tab.label}
            {tab.to === "reviews" && waiting > 0 && (
              <span className="rounded-full bg-pro-accent px-1.5 font-mono text-2xs tabular-nums text-pro-bg">{waiting}</span>
            )}
          </NavLink>
        ))}
        <Link
          to="/"
          className="flex items-center gap-1.5 whitespace-nowrap rounded-[10px] px-3 py-2 text-sm text-pro-muted transition-colors hover:text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent md:mt-auto"
        >
          <Icon name="back" className="h-4 w-4" />
          {A.nav.back}
        </Link>
      </nav>

      <main className="flex min-w-0 flex-1 flex-col gap-4 px-4 py-5 md:px-8">
        <Outlet />
      </main>
    </div>
  );
}

/** The console tabs: one readable column. */
export function Narrow() {
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4">
      <Outlet />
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
