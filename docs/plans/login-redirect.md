---
status: active
step: urgent-product-fix
next: ship it with the next release, then try one bad link on the live site
---
# A link to our sign-in page can send people to another site

Found 2026-12-26 while reading the frontend's 5 "high" Dependabot alerts.

## Problem

- `/auth?next=/\evil.example` passed our check, which only refused `//` and absolute addresses.
- After an email sign-in the router (react-router 6, GHSA-wrjc-x8rr-h8h6) then leaves for
  `https://evil.example`. A tab, a newline or a dot segment did the same.
- With Google the page does not leave the site, but the router throws.
- It gives away no session. It helps phishing: the link is really on laiive.com.
- Seen with the real router in a simulated browser window. Not tried on production.

## Steps

- [x] Tests: seven addresses of another site are refused (all red on the old check), and a path
      inside the app keeps its query and fragment.
- [x] `safeNext` in `auth/Auth.tsx` lets the browser's parser resolve the address, and refuses
      another origin or a path that starts with two slashes.
- [x] `dompurify` updated inside its range (GHSA-hrxw-jjj6-2g2j). We do not use the option it
      needs; the update closes the alert.
- [ ] Released, and one bad link tried on the live site.

## Decisions

- Our own check closes this. react-router 7 stays in `frontend-major-upgrades.md`.
- The other "high" alerts (`cross-spawn`, `vite`) are build tools and wait for that plan.
