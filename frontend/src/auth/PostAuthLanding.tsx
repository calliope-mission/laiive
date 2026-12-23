import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/components/AuthProvider";
import { CALLBACK_PATH, takeDestination, takePendingPromoter } from "@/auth/postAuth";

/**
 * OAuth comes back to whichever URL Supabase's allow-list permitted, which is
 * not necessarily where the promoter started. Once a session exists, honour
 * what they left with: the destination, or — for somebody who came through the
 * promoter's door and confirmed by mail — /pro, where the three questions make
 * them a promoter. Both stashes are spent once, and the destination only if we
 * are not already on it.
 *
 * Renders nothing; it exists to be inside the router, where `navigate` works.
 */
export function PostAuthLanding() {
  const { user, isLoading } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();

  useEffect(() => {
    if (isLoading || !user) return;
    const destination = takeDestination();
    const wantedPro = takePendingPromoter(user.email);
    // The callback route is a waiting room, never somewhere to be left: if the
    // stash was lost, the chat is still a place to be.
    const target =
      destination ?? (wantedPro ? "/pro" : pathname === CALLBACK_PATH ? "/" : null);
    if (target && target !== pathname) navigate(target, { replace: true });
    // pathname is read, not tracked: re-running on navigation would re-enter
    // with the stashes already spent, and only risks a second navigate.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isLoading, user, navigate]);

  return null;
}
