---
status: done
step: urgent-product-fix
next: nothing; live since 2026-12-26 (v0.27.1)
---
# A link to our sign-in page can send people to another site

Found 2026-12-26 while reading the frontend's 5 "high" Dependabot alerts.

## Problem

- `/auth?next=/\evil.example` passed our check, which only refused `//` and absolute addresses.
- After an email sign-in the router (react-router 6, GHSA-wrjc-x8rr-h8h6) then leaves for
  `https://evil.example`. A tab, a newline or a dot segment did the same.
- With Google the page does not leave the site, but the router throws.
- It gives away no session. It helps phishing: the link is really on laiive.com.
- Seen with the real router in a simulated browser window.

## Steps

- [x] Tests: seven addresses of another site are refused (all red on the old check), and a path
      inside the app keeps its query and fragment.
- [x] `safeNext` in `auth/Auth.tsx` lets the browser's parser resolve the address, and refuses
      another origin or a path that starts with two slashes.
- [x] `dompurify` updated inside its range (GHSA-hrxw-jjj6-2g2j). We do not use the option it
      needs; the update closes the alert.
- [x] Released (2026-12-26, v0.27.1). In Chrome on laiive.com three bad links now keep `/` as the
      place to go after a Google sign-in, and an invitation path is kept whole. The build before
      it kept the bad link. The login service was blocked in that test, so nobody signed in.

## Decisions

- Our own check closes this. react-router 7 stays in `frontend-major-upgrades.md`.
- The other "high" alerts (`cross-spawn`, `vite`) are build tools and wait for that plan.
