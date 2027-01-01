import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useMyOrgs } from "@/api/organizations";
import { useProfile } from "@/api/profile";
import { useAuth } from "@/components/AuthProvider";
import { Avatar } from "@/components/Avatar";
import { Icon, type IconName } from "@/components/Icon";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";

/**
 * Icons only, no labels — the chrome inventory allows the account icon and
 * nothing beside it. Language and every other preference live in settings,
 * inside this menu, never in the header.
 */
export function UserMenu() {
  const { t } = useTranslation();
  const { user, role, signOut } = useAuth();
  const { data: profile } = useProfile(user?.id);
  const [open, setOpen] = useState(false);
  // Back means back. /account's arrow returns to whatever page opened it, and
  // this menu is the way in from /pro — without telling it where we came from
  // a promoter is returned to the consumer chat, a different product.
  const { pathname } = useLocation();
  const wrapper = useRef<HTMLDivElement>(null);

  // Admin satisfies a pro gate everywhere else in the app; it does here too.
  const isPromoter = role === "pro" || role === "admin";
  const onPromoterSurface = pathname.startsWith("/pro") || pathname.startsWith("/admin");
  // The menu wears the palette of the surface it sits on.
  const pro = onPromoterSurface;

  // A menu that only closes on its own items strands the user on a phone,
  // where there is no Escape key and no obvious way back.
  useEffect(() => {
    if (!open) return;
    const dismiss = (event: MouseEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", dismiss);
    return () => document.removeEventListener("mousedown", dismiss);
  }, [open]);

  // Grey signed out, pink signed in (owner, 2026-10-15: pink means on), and
  // pink on the sign-in screen itself, where the icon says "you are here".
  // The chip carries its own fill; the colour here reaches the icon that
  // stands in for it when there are no initials.
  if (!user) {
    return (
      <Link
        to="/auth"
        aria-label={t.menu.signIn}
        className={cn(
          "flex h-11 w-11 items-center justify-center transition-colors",
          pathname.startsWith("/auth") ? "text-pink" : "text-text-muted hover:text-text",
        )}
      >
        <Icon name="account" />
      </Link>
    );
  }

  return (
    <div className="relative" ref={wrapper}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-label={t.menu.aria}
        aria-expanded={open}
        className={cn(
          "flex h-11 w-11 items-center justify-center transition-colors",
          pro ? "text-pro-dim hover:text-pro-fg" : "text-pink",
        )}
      >
        <Avatar displayName={profile?.display_name} email={user.email} pro={pro} />
      </button>

      {open && (
        <div
          className={cn(
            "absolute right-0 z-20 mt-1 w-60 overflow-hidden rounded-[26px] border p-2",
            pro ? "border-pro-border bg-pro-elevated" : "border-border bg-popover",
          )}
        >
          <div className="flex items-center gap-2.5 px-3 pb-2 pt-2">
            <Avatar displayName={profile?.display_name} email={user.email} pro={pro} />
            <div className="min-w-0">
              <p className={cn("truncate text-sm", pro ? "text-pro-fg" : "text-popover-foreground")}>
                {user.email}
              </p>
              <p
                className={cn(
                  "font-mono text-xs uppercase tracking-[0.11em]",
                  pro ? "text-pro-dim" : "text-ink-dim",
                )}
              >
                {role}
              </p>
            </div>
          </div>
          <MenuLink
            to="/account"
            icon="settings"
            pro={pro}
            state={{ from: pathname }}
            onNavigate={() => setOpen(false)}
          >
            {t.menu.settings}
          </MenuLink>
          {/* A promoter gets the same menu on both surfaces. It used to differ
              — the organisation screen only reachable from /pro, the crossing
              only offered in the direction you were not facing — which meant
              the way back to your own events depended on where you happened to
              be standing. Only a promoter sees these at all: to somebody who
              is not one, /pro is a refusal screen, and the ways to become one
              are on /account and the promoter door at /auth?kind=pro. */}
          {isPromoter && (
            <>
              <MenuLink to="/pro/org" icon="saved" pro={pro} onNavigate={() => setOpen(false)}>
                <OrgName userId={user.id} />
              </MenuLink>
              {/* Posters and stickers with the QR, one zip per language: the
                  welcome email links it once, this is where it lives after. */}
              <MenuLink to="/pro/print" icon="flyer" pro={pro} onNavigate={() => setOpen(false)}>
                {t.menu.print}
              </MenuLink>
              {/* The one coloured item in the list, and it wears the accent of
                  the place it leads to rather than the place it sits in: this
                  is the door between two products, and the colour is what says
                  which side you land on. */}
              <MenuLink
                to={onPromoterSurface ? "/" : "/pro"}
                icon={onPromoterSurface ? "back" : "flyer"}
                pro={pro}
                accent={onPromoterSurface ? "consumer" : "pro"}
                // Where the crossing came from; the Account page's back link
                // reads it.
                state={{ from: pathname }}
                onNavigate={() => setOpen(false)}
              >
                {onPromoterSurface ? t.menu.toLaiive : t.menu.pro}
              </MenuLink>
            </>
          )}
          {/* Untranslated on purpose — the admin surface behind it is
              English-only, and a translated door onto an English room is worse
              than neither. */}
          {role === "admin" && (
            <MenuLink to="/admin" icon="saved" pro={pro} onNavigate={() => setOpen(false)}>
              Admin
            </MenuLink>
          )}
          <MenuLink to="/privacy" icon="account" pro={pro} onNavigate={() => setOpen(false)}>
            {t.menu.privacy}
          </MenuLink>
          <button
            type="button"
            onClick={() => {
              setOpen(false);
              void signOut();
            }}
            className={cn(ITEM, pro ? ITEM_PRO : ITEM_CONSUMER)}
          >
            <Icon name="sign-out" className={cn("h-[18px] w-[18px]", pro ? "text-pro-dim" : "text-ink-dim")} />
            {t.menu.signOut}
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * The organisation by its own name (owner, 2026-10-28): the first one, which
 * is also the one its page opens on. Its own component so the seats are read
 * only once a promoter opens the menu.
 */
function OrgName({ userId }: { userId: string }) {
  const { t } = useTranslation();
  const { data: orgs } = useMyOrgs(userId);
  return <>{orgs?.[0]?.display_name ?? t.org.title}</>;
}

// `sm`, not `base`: this is a short list of destinations scanned at a glance,
// not copy anybody reads, and at body size five of them fill a phone.
const ITEM = "flex w-full items-center gap-2.5 rounded-full px-3 py-2.5 text-left text-sm transition-colors";
const ITEM_CONSUMER = "text-popover-foreground hover:bg-muted";
const ITEM_PRO = "text-pro-fg hover:bg-pro-control";
/** The crossing between the two products, in the colour of where it goes. */
const ITEM_TO_CONSUMER = "font-medium text-pink-text hover:bg-muted";
const ITEM_TO_PRO = "font-medium text-pro-accent hover:bg-pro-control";

function MenuLink({
  to,
  icon,
  pro,
  state,
  accent,
  onNavigate,
  children,
}: {
  to: string;
  icon: IconName;
  pro: boolean;
  state?: { from: string };
  /** Only the crossing sets this; every other item is the surface's own ink. */
  accent?: "consumer" | "pro";
  onNavigate: () => void;
  children: React.ReactNode;
}) {
  const tone = accent === "consumer" ? ITEM_TO_CONSUMER : accent === "pro" ? ITEM_TO_PRO : null;
  return (
    <Link
      to={to}
      state={state}
      onClick={onNavigate}
      className={cn(ITEM, pro ? ITEM_PRO : ITEM_CONSUMER, tone)}
    >
      <Icon
        name={icon}
        className={cn(
          "h-[18px] w-[18px]",
          // The crossing's icon takes the accent too, or the row reads as a
          // coloured label with somebody else's icon in front of it.
          accent ? "text-current" : pro ? "text-pro-dim" : "text-ink-dim",
        )}
      />
      {children}
    </Link>
  );
}
