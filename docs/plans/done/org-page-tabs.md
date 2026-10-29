---
status: done
step: launch
next: none, released in v0.18.0
---
# Organisation page in tabs

Owner, 2026-10-28: in the user menu, "your organisation" shows the organisation's own
name. Its page splits into four tabs: 1 organisation (details and people), 2 scenes
(venues, festivals, stages), 3 artists and bands, 4 events.

## Today
- `pages/ProOrg.tsx`: three folding bands, details (with the roster), "your venues and
  artists" (one list for both, plus one search with a venue/artist toggle), and the
  events you published. An organisation switcher on top when you hold more than one seat.
- The menu item reads `t.org.title` ("your organisation").

## Design
- Menu and page header: the organisation's `display_name` (the first one, as the page
  opens on it); `t.org.title` stays as the fallback with no organisation.
- Tabs as the page's switcher already does them (toggle buttons, `aria-pressed`, no ARIA
  tab roles; see the comment there). One `Tabs` component for both rows. The tab sits in
  the URL (`?tab=`) so a reload or a shared link keeps it.
- Scenes and artists each show their own claims and their own search, the kind fixed by
  the tab; the venue/artist toggle goes. Festivals are not claimable yet, so Scenes holds
  venues until they are.
- Tab names (owner: tab 2 is "Scenes"): organisation, scenes, artists, events in
  en/es/it/ca/fr. The folding bands and their three titles go.

## Steps
- [x] 1. Translations: `org.tabs.*`, `org.searchVenue`, `org.searchArtist`; drop the band
      titles and `searchTitle`.
- [x] 2. `ProOrg.tsx`: tabs, the per-kind lists and search, the name in the header.
- [x] 3. `UserMenu.tsx`: the organisation's name.
- [x] 4. Tests, `make check`, PR #242.

## Decisions
- 2026-10-28: step `launch`; tab 2 is "Scenes" (owner).
- 2026-10-28: the menu reads the seats only once a promoter opens it (`OrgName`), not on
  every page that shows the header.
- 2026-10-29: merged (#242) and released in v0.18.0.
