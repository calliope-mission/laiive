---
status: active
step: promote
next: step 5, the owner's hands (Resend, DNS, Fly secrets, the Database Webhook); owner's eyes on the A4 and sticker PDFs
---
# Pro welcome email and the print kit

Owner's ask, 2026-10-27, three parts:
1. The card's calendar button opens a calendar service (Google, Apple, ...), never a
   file; where no service can be opened, no button. Done as a micro change
   (`fix/calendar-link`): Google Calendar's "add event" page, a plain link that opens
   the app where it is installed. Apple's calendar has no link, only a file, so it is
   not offered.
2. A brief automated welcome email to every new pro account: the goal of laiive, the
   focus on small venues and communities, pulling people out of the infinite scroll,
   and the benefits (appear first, appear validated, stay correct, own the information).
3. In that email, a link to artwork to print (A4, A3, smaller, stickers; European
   formats) with a QR to laiive.com, for the venue door or the ticket table. The
   artwork is always reachable from the pro account menu: one download in the chosen
   language, every format inside, ready to hand to a print shop. Fresh.

## Context (read 2026-10-27)

- An account becomes pro in exactly one place: `public.user_roles.role` flips
  `user → pro`. Two triggers do it: `grant_pro_on_promoter_profile` (migration 12,
  when the three questions save `promoter_profiles`) and `grant_pro_on_org_membership`
  (migration 26, when a seat lands by invitation or join request). The frontend sees
  only the first path; the row sees both.
- There is no mail provider ("No email (no mail provider)", `done/pro-account.md`).
  Supabase's own mailer sends auth mails only. `laiive.com` mail lives at
  `mx.buzondecorreo.com` (DEPLOY.md §4b): the apex MX must not move.
- `profiles.ui_language` defaults to `en` and is written only when the person picks a
  language in settings (`frontend/src/i18n/useLanguagePreference.ts`). A Spanish pro
  who never opened settings has `en` in the row while seeing Spanish.
- The gateway holds the service key (`services/gateway/src/supabaseAdmin.ts`, PostgREST
  only). The email of a user comes from the auth admin API,
  `GET /auth/v1/admin/users/{id}` with the same key. Node 22 has `fetch`: an HTTP mail
  API needs no library.
- Brand for print (`assets/brand/brand-rules.md`): the mark is a 477 px PNG, never
  redrawn (keep it under 4 cm on paper, so it stays at 300 dpi); wordmark `laiive` in
  Bebas Neue; fuchsia `#FF2AA0` on ground `#0C0A0A`; cream `#F4EDE2`; no gradients.
  Fonts come from Google Fonts (`frontend/index.html`).
- Tooling on this machine, no new dependency: Playwright Chromium runs in
  `services/search` (`page.pdf` makes a vector PDF of an HTML page); `uvx segno` makes
  a QR as SVG without touching any pyproject; Python's `zipfile` makes the packs.
- Pro pages: `frontend/src/pages/ProOrg.tsx` is the shell to copy (header
  `bg-pro-chrome`, `Mark`, `UserMenu`); the promoter block of
  `frontend/src/components/UserMenu.tsx` is where the menu item goes; every string
  through `translations.ts` (en/es/it/ca/fr).

## Decisions (owner, 2026-10-27)

1. Mail provider: Resend. Free 3,000 mails a month, one HTTP call from the gateway, no
   dependency; its DNS adds two TXT records and one MX on `send.laiive.com`, the apex
   MX stays.
2. Sender: `laiive <hola@laiive.com>`, replies to the same address.
3. QR target: `https://laiive.com`, plain. The shortest QR has the biggest modules and
   scans from farther; a printed QR cannot change later.
4. Formats: posters A3, A4, A5, A6 (portrait), one 70 mm round sticker with 3 mm bleed
   (for a sticker printer), one A4 sheet of six stickers (home sticker paper). No table
   tent.
5. Calendar: Google only. Apple has no link; Outlook not offered.
6. Roadmap step: `promote`.

## Steps

- [x] 1. Print kit source: `frontend/public/print/kit.html` (one page, `?lang=&size=`,
  the poster, the sticker and the sheet; 1rem is 10 mm on A4 and the other sizes scale
  the unit), `qr-laiive.svg` beside it (segno, level Q, 25 modules, black on the cream
  card), `frontend/scripts/print_kit.py` (Playwright renders every size in every
  language to vector PDF, checks the fonts loaded and nothing spills past the page,
  `zipfile` packs them with a `README.txt` in the language, into
  `frontend/public/print/laiive-print-<lang>.zip`, about 230 KB each), `make print-kit`.
  The zips are committed; they change only when the artwork does. The sticker carries
  no words, so one file serves every language.
- [x] 2. `/pro/print` (`frontend/src/pages/ProPrint.tsx`): the A4 at 300 px wide, an
  iframe of the very `kit.html` the PDFs come from, one button "download the kit · ES"
  for the UI language, the other four as small links, a line on what is inside. Menu
  item "print kit" in the promoter block of `UserMenu`. Strings in five languages.
- [x] 3. Welcome email in the gateway (`services/gateway/src/welcome.ts`):
  `POST /api/hooks/pro-welcome`, guarded by the `x-hook-secret` header against
  `WELCOME_HOOK_SECRET` (unset: refuses everything); takes the Supabase Database
  Webhook payload (`type, table, record, old_record`); sends only when
  `record.role === 'pro'` and `old_record.role !== 'pro'`; reads the email from the
  auth admin API and `display_name, ui_language` from `profiles`; the text in five
  languages; one `fetch` to Resend (`RESEND_API_KEY`, `RESEND_URL` for tests). Answers
  204 whatever happened, a warn line if the send fails, no retries and no table: the
  transition happens once per account. `test/welcome.test.ts` against the stubs.
- [x] 4. The language follows the person: `becomePromoter(userId, org, language)` writes
  `profiles.ui_language` from the UI language right before the grant, best effort, so
  the row says what they see when the trigger fires.
- [ ] 5. Owner's hands, in this order:
  1. resend.com: sign up, *Domains → Add domain* `laiive.com`, region EU. It lists the
     records to add in Cloudflare DNS: two `TXT` (`resend._domainkey` DKIM and the SPF
     on `send`) and one `MX` on `send.laiive.com`. The apex `MX 10 mx.buzondecorreo.com`
     stays untouched. Press *Verify* once they are in.
  2. resend.com → *API keys → Create*, "sending access" only, copy it.
  3. Root `.env`: `RESEND_API_KEY=<the key>` and `WELCOME_HOOK_SECRET=<openssl rand -hex 24>`.
     Then `make fly-secrets` (gateway only is enough: `sh deploy/fly/set-secrets.sh gateway`).
     The gateway restarts on its own.
  4. Supabase dashboard → *Database → Webhooks → Create a new hook*: name
     `pro-welcome`, table `public.user_roles`, event *Update* only, type *HTTP
     request*, method POST, URL `https://laiive-gateway.fly.dev/api/hooks/pro-welcome`,
     timeout 5000, HTTP headers `x-hook-secret: <the same WELCOME_HOOK_SECRET>`.
  5. One fresh sign-up through `/auth?kind=pro` on production, answer the three
     questions, and the mail arrives within a minute. If not: Supabase → *Logs → Postgres*
     for the webhook's `net.http_post`, Fly → gateway logs for "welcome mail not sent".
- [ ] 6. Release.

## The email (draft, en; the other four come in code)

Subject: welcome to laiive pro

> hi {name},
>
> laiive answers one question: what's on tonight, live, near me. we put small venues,
> bands and their communities first, and pull people out of the infinite scroll and
> into a room with music in it.
>
> as a pro account your nights:
> - appear first in every answer that fits them
> - show a tick: confirmed by you, not scraped
> - stay correct: you edit the night, the place, the names
> - are yours: you own the information
>
> put laiive on your door. your print kit (A3, A4, A5, A6 posters and stickers, with a
> QR to laiive.com) is ready for the print shop: {kit link}
> it is always in your account menu, under "print kit".
>
> publish your first night: https://laiive.com/pro
>
> laiive

## Decisions

- Google Calendar only for the card's calendar action (2026-10-27): a link, never a
  file; Apple has no link.
- The pro moment is the `user_roles` row, not the frontend: a webhook on the row covers
  the three questions, invitations and join requests alike with one route.
- The hook secret and the provider key live in Supabase's webhook settings and in Fly
  secrets, never in a migration: a pg_net trigger written in SQL would put the key in
  the repo.
