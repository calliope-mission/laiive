import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useSavedUids } from "@/api/savedEvents";
import { useAuth } from "@/auth/AuthProvider";
import { Icon } from "@/components/Icon";
import { Mark } from "@/components/Mark";
import { UserMenu } from "@/components/UserMenu";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

/**
 * The app's one header: the mark and wordmark, then the nav. Whatever the page
 * adds comes first (the chat's map toggle), then the bookmark and the account.
 * On the chat and on both auth doors alike (owner, 2026-10-15), so signing in
 * happens inside the shell and nothing shifts between the two doors.
 *
 * Pink means on: the bookmark once something is saved, the account when
 * signed in or on its own screen (UserMenu), the page's item on its own terms.
 */
export function AppHeader({ children }: { children?: ReactNode }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  // The same query the chat's cards read; react-query hands both one fetch.
  const { data: savedUids } = useSavedUids(user?.id);
  const hasSaved = (savedUids?.length ?? 0) > 0;
  return (
    <header className="on-dark flex-shrink-0 border-b border-rule bg-chrome px-4 pb-2 pt-3 sm:px-5">
      <div className="mx-auto flex max-w-3xl items-center justify-between">
        <Link to="/">
          <Mark size={30} live />
        </Link>
        <div className="flex items-center">
          {children}
          {/* Visible signed out too: the route sends you to /auth and back,
              and a header control that appears on sign-in makes the bar jump. */}
          <Link
            to="/saved"
            aria-label={t.menu.saved}
            className={cn(
              "flex h-11 w-11 items-center justify-center transition-colors",
              hasSaved ? "text-pink" : "text-text-muted hover:text-text",
            )}
          >
            <Icon name="saved" />
          </Link>
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
