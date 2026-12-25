---
status: active
step: urgent-product-fix
next: step 5, the owner checks the map view on a phone
---
# Follow-up chips and the map layout

Owner, 2026-12-25, three asks in one message:

1. The starter questions must cover Madrid, Barcelona, Milano, Bergamo, Lisboa and San Francisco.
2. After an answer, one-click follow-up questions that show what the chat can be asked
   ("this Saturday", "just jazz", "free ones" after a city search with thousands of rows).
3. In map view the header is lost and the chat is often not visible: it hides behind the map.

## What was measured (2026-12-25, Chromium at 390 px wide)

- The map is a fixed 384 px. On a 664 px screen the chat under it gets 144 px. On a 480 px
  screen (a keyboard that resizes the page, a short window) it gets 0 px.
- After every message the chat calls `scrollIntoView()` on its end marker. The default
  aligns the marker with the top of the box, and in map view the 50vh of padding under it
  makes that possible. So the conversation scrolls up out of the box and the reader sees
  the empty padding: scroll position 328 of a 660 px list in a 144 px box.
- The header loss did not reproduce on a desktop browser. Two causes are likely on a phone.
  `html, body, #root` are `min-height: 100vh` while the chat is `100dvh`, so the page is
  taller than the chat by the browser's toolbar and `scrollIntoView` may scroll the page
  itself. And an open keyboard pans the page up on iOS. The fix covers both; a phone has
  to confirm it.

## Decisions (owner, 2026-12-25)

- The chips are rules in the web app, read off the last answer: what it searched
  (`context`) and the cards it got. No model call, no protocol change. Known limit: a
  capped answer holds 50 cards of maybe thousands, so the day chips come from the
  calendar and the searched range, not from real counts. Rejected: counts by the
  retriever in a new frame (exact, but a protocol change and days of work) and a model
  call per answer (cost and delay on every turn).
- The chips sit in one row pinned above the message box, scrolling sideways, in list and
  map view. Rejected: under the last answer, which in list view is below all the cards.
- The map takes at most 45% of the space between the header and the message box, and
  never more than 384 px. Rejected: a strip while typing only, and half and half.
- A chip sends its own words as the next question, like the starter questions and "look
  further", so the classifier reads a plain refinement and the follow-up context
  (`docs/plans/done/follow-up-context.md`) keeps the city.

## Steps

- [x] 1. Starter questions for the six cities, five languages (micro, commit 6a851e1).
- [x] 2. Map layout.
  - The map's height is `min(384px, 45%)` of the middle region.
  - The chat scrolls only its own box: the end of the conversation to the bottom of the
    box, an opened card to its top. No `scrollIntoView`, which also scrolls every ancestor.
  - The shell is fixed to the visible screen (`visualViewport`), so neither a page scroll
    nor the keyboard moves the header.
- [x] 3. Follow-up chips: `chat/followUpRules.ts` (the rules), `chat/FollowUps.tsx` (the row),
      strings in five languages.
  - Under a finished search with 6 cards or more: up to two day chips (tonight, tomorrow,
    this Saturday) inside the searched range, up to two genre chips from the cards when no
    genre was asked, "only free ones" when the search had no price and a card is free or
    the answer is capped, "other ones" when capped.
  - Under a search that found nothing: "any genre" when one was asked, "the next 30 days"
    when dates were.
- [x] 4. Check the chip sentences against the live classifier (a refinement that keeps the
      city), in the five languages. Done 2026-12-25, see "Found on the way".
- [x] 4b. No empty box under the map (owner, 2026-12-25, after the PR opened: "no black
      under the map, but the chat"). The 50vh of padding at the end of the chat is gone.
- [ ] 5. Owner checks on a phone: header stays, chat visible under the map, keyboard open.

## Found on the way (2026-12-25)

- The live classifier read every chip sentence as a refinement that keeps the city, in the
  five languages: 45 calls, then 31 more on the two problems below.
- A follow-up never kept "free". `merge_previous` tested `value not in (None, False)`, and
  `0 in (None, False)` is true in Python, so `price_max 0` counted as left out and the
  previous search's empty price went back over it. "Free concerts in Madrid" as a first
  question worked; "only free ones" after it did not, typed or tapped. Fixed by identity
  checks, with a unit test. No prompt change, so no eval run.
- Italian "solo jazz" came back as genre jazz plus free text "solo" (a solo set), 3 of 3.
  The Italian genre chip says "soltanto jazz", right 3 of 3. Spanish "solo jazz" was right
  4 of 4 and stays.
- Day chips: tonight, then the coming Saturday, then tomorrow, two at most. So Monday to
  Thursday the pair is tonight and Saturday, the owner's own example.
- A tap on a point with several nights now brings their list to the top of the box. They
  stay closed (owner, 2026-10-25); before, the list could sit below the conversation, out
  of sight.
- The 45% rule also holds on a laptop: the map is 384 px only when the window is about
  990 px tall or more. At 800 px it is 278 px.
- `MapView` fits the points with less padding on a short map: padding taller than the map
  made MapLibre refuse to move.
- Measured after the change, 390 px wide: at 664 px tall the map is 217 px and the chat
  265 px, with the chip row shown; at 420 px tall, 107 px and 131 px. The header stays at
  the top in both, and an opened card lands at the top of the chat box.
- The 50vh of padding at the end of the chat under the map is gone (owner, 2026-12-25).
  It was there so the last card could scroll up to the map, and it let the reader scroll
  the whole conversation away: 265 px of empty box at 664 px tall. Without it the box
  never shows less than a boxful of chat. An opened card still reaches the top whenever it
  is taller than the box (427 px in the check); a shorter one at the end of the list is in
  full view lower down. This relaxes "its header sits right under the map" (2026-10-25)
  for that one case.
- The owner keeps the 45% map on a laptop too (2026-12-25, as I read the answer).
