/**
 * Where to land once a session exists.
 *
 * OAuth leaves the app entirely and comes back as a fresh document, so nothing
 * in component state survives the round trip. `redirectTo` is the proper way to
 * carry the intent, but Supabase only honours a value its Redirect URLs
 * allow-list matches and silently substitutes the Site URL when it does not —
 * which is invisible from the client and cannot be checked from outside the
 * dashboard. This is the belt to that pair of braces: the intent is written
 * down before leaving and read back on return, so a promoter reaches /pro
 * whether or not the allow-list has been widened.
 *
 * sessionStorage rather than localStorage: the OAuth redirect returns to the
 * same tab, and an intent that outlived the tab would ambush a later sign-in.
 * The one exception is the pending promoter at the bottom of this file, which
 * has to survive a mail client — see the note there.
 */
const KEY = "laiive-post-auth";

/** The page OAuth returns to. It exists so that nothing role-gated renders
 *  before the re-minted token has landed. */
export const CALLBACK_PATH = "/auth/callback";

/** Remember a destination across the OAuth round trip. "/" is stashed like any
 *  other: the return now lands on CALLBACK_PATH, which is a waiting room and
 *  never a destination, so it always needs somewhere to send the visitor on. */
export function rememberDestination(path: string): void {
  try {
    sessionStorage.setItem(KEY, path);
  } catch {
    // Private mode and blocked storage both throw. The redirectTo path still
    // works, and losing the fallback is not worth failing the sign-in over.
  }
}

/** Read the destination and forget it, so it can only ever be honoured once. */
export function takeDestination(): string | null {
  try {
    const path = sessionStorage.getItem(KEY);
    if (path) sessionStorage.removeItem(KEY);
    return path;
  } catch {
    return null;
  }
}

/** The round-trip stash, for the screen that clears an abandoned attempt.
 *  Deliberately not the pending promoter below: that one is not a round trip
 *  in flight, and reaching /auth again is exactly what happens while waiting
 *  for the confirmation mail. */
export function clearPostAuth(): void {
  takeDestination();
}

/**
 * A promoter who signed up while "Confirm email" is on.
 *
 * The confirmation link is opened from a mail client — a different tab, often
 * a different window — so sessionStorage is gone by the time a session exists.
 * Without this the person who came through the promoter's door signs in and
 * lands on the chat, with /pro and its three questions nowhere in sight.
 *
 * localStorage, therefore, keyed to the address it was typed for: it is spent
 * only when a session appears for that same person. It also expires, because
 * an intent with no lifetime is an ambush waiting for whoever signs in next.
 * It carries no organisation any more — the questions on /pro ask for that.
 */
const PENDING_KEY = "laiive-pending-promoter";
const PENDING_TTL_MS = 24 * 60 * 60 * 1000;

interface PendingPromoter {
  email: string;
  at: number;
}

export function rememberPendingPromoter(email: string): void {
  const who = email.trim().toLowerCase();
  if (!who) return;
  try {
    const pending: PendingPromoter = { email: who, at: Date.now() };
    localStorage.setItem(PENDING_KEY, JSON.stringify(pending));
  } catch {
    // Same trade as everything above: never fail a sign-up over a stash.
  }
}

/**
 * Whether this address came through the promoter's door and has not been sent
 * on to /pro yet — read once and forgotten. A mismatch is left in place: it
 * belongs to someone else's confirmation, and this sign-in has no business
 * spending it.
 */
export function takePendingPromoter(email: string | undefined): boolean {
  const who = email?.trim().toLowerCase();
  try {
    const raw = localStorage.getItem(PENDING_KEY);
    if (!raw) return false;
    const pending = JSON.parse(raw) as PendingPromoter;
    if (Date.now() - pending.at > PENDING_TTL_MS) {
      localStorage.removeItem(PENDING_KEY);
      return false;
    }
    if (!who || pending.email !== who) return false;
    localStorage.removeItem(PENDING_KEY);
    return true;
  } catch {
    // Unreadable or malformed: drop it rather than let it sit and re-throw
    // on every sign-in for the rest of the browser's life.
    try {
      localStorage.removeItem(PENDING_KEY);
    } catch {
      // Nothing left to do; the caller treats this as "no pending intent".
    }
    return false;
  }
}
