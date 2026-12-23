---
status: blocked
step: supply
next: the owner adds their flyers, voice notes and documents from the console and labels them; `make evals-pusher` once the set has a few; one open decision below (the search comments' box)
---
# Admin: a clearer shell and one Reviews tab

Owner, 2026-11-12: "do a more clear design for the admin panel. Instead of homework tab
rename it as reviews, and it will host any kind of reviews tagged with service (search,
retriever, publisher), name of the review (topic it covers or kind of review, eg tool use,
thumbs down...) and date. The reviews should be easy to read and review, dont worry about
the brand design. Now I have 2 sets to review: A thumbs down answers at the retriever
service, and B the search service to review events and sources. This second one is not
clear and has very narrow columns for text content. If it is a conversation try to make it
fit in a screen size (admin is always opened in a laptop) to read one at a time (smaller
text, and clear design, maybe 2 columns)."

## Today
- `/admin` (`admin/AdminConsole.tsx`): seven tabs in a top bar, the content in an 896 px
  column under two header rows (~110 px), the app's text sizes (body 18 px, small 15 px),
  Bebas titles. It was built for the phone (owner, 2026-10-28).
- Homework (`admin/HomeworkTab.tsx`): the retriever's answers to label, thumbs down,
  pipeline errors and no events mixed in one queue (`admin_homework`, 20 items), one
  card with the verdict form under the conversation.
- The search reviews are separate pages with their own headers and back links:
  `/admin/review` (`admin/reviews/AdminReview.tsx`: queue, runs, sources) and `/admin/sweeps` with
  `/admin/reports/:id`. The console only links to sweeps ("sweeps waiting").
- Events review: the field table (field, value, from, sure, three buttons) shares a
  1,152 px page with the item list and the flyer, so the value column is a few words wide.
  Sources: a six-column table, the notes capped at 320 px.

## Proposal
1. One admin shell for every admin page (the console tabs, the reviews, the sweeps and
   their reports): a left sidebar on the laptop (Usage, AI, Experiments, Product,
   Problems, Reviews with its waiting count, Mail), content up to ~1,400 px wide, smaller
   text (body 15 px, small 13 px: the shell overrides the two size variables the app's
   `text-md`/`text-xs` read, so every admin screen shrinks at once), plain headings
   instead of Bebas. Below a laptop's width the sidebar folds into today's scrolling bar.
2. Homework becomes Reviews (`/admin/reviews`; `/admin/homework` redirects). It opens on
   an inbox: one row per review set, tagged service, name and date (its newest item), with
   how many wait:
   - retriever: thumbs down, pipeline errors, no events (the homework queue split by kind);
   - search: events (the discovery queue), sources (the registry), sweep reports;
   - publisher: none yet. A new set is one entry in a list (service, name, route, count).
   The search sets need the local stack (`make search-up`); on production their rows say
   so instead of failing.
3. One review screen shape for every set: a top bar (the tags, "3 of 12", previous and
   next, the set's status filter), then two columns that fit the laptop screen, each
   scrolling on its own: left the thing under review, right the decision. The position is
   in the URL (`?i=3`), so a reload keeps the place.
   - Thumbs down: left the conversation (the last six turns), the answer, the events found,
     the user's reason; right the verdict form as today and what the classifier understood.
   - Events: left the flyer (its height capped to the screen) and the caption; right the
     fields as a list, each a full-width block: the field's name with ok / change / comment
     on one line, the value under it across the whole column, origin and confidence small
     under that; then the doubts; the reject reason and approve pinned at the column's
     foot. The missed-event form opens from a button.
   - Sources: left name, town, kind, domain and the notes in full; right the channels
     (link, chosen, posts a month, last post), the status as four buttons, trusted.
   - Sweep reports: the report page inside the shell, its layout unchanged here.
4. Runs and the month budget are not a review: they stay a page of the search set,
   linked from the events screen's top bar.
5. One small backend change, in the search service: saving a source's review stamps
   `last_reviewed_at` (the column exists, nothing sets it, and `prune` already leaves a
   reviewed row alone), and "keep as is" saves the stamp alone. The sources set then counts
   the active sources nobody has looked at. Everything else comes from what the screens
   already load; the gateway asks `admin_homework` for 100 items instead of 20, so the
   per-kind counts hold up to 100.

## Steps
- [x] 1. Owner answers (2026-11-13): step `supply`, a left sidebar, two columns.
- [x] 2. The shell: sidebar, width, smaller text; `/admin/review`, `/admin/sweeps` and
      `/admin/reports/:id` inside it. The smaller text: `text-sm` and `text-2xs` now read
      two variables too (`--size-secondary`, `--size-tiny`, unset in the app so nothing
      else moves), and the shell sets all four. Frontend tests 376 passed.
- [x] 3. Reviews: the inbox, the route and its redirect, the sets list. Tests.
      `/admin/reviews` lists the sets (`admin/reviews/reviews.ts`); the sidebar shows the sum of
      what waits. The old addresses redirect: `/admin/homework`, `/admin/sweeps`,
      `/admin/reports/:id`, `/admin/review`. The sweep reports live at
      `/admin/reviews/sweeps`.
- [x] 4. The review screen shape, and thumbs down in it. `ReviewFrame` (top bar, two
      columns of the screen's height, `?i=` in the URL); `AnswersReview` at
      `/admin/reviews/answers/:kind` (down, error, empty), the old Homework card split into
      the conversation and the verdict. Frontend tests 378 passed.
- [x] 5. Events and sources in it. `EventsReview` (`/admin/reviews/events`): the flyer and
      caption left; right each field a full-width block (ok / change / comment, the comment
      typed inline instead of a browser prompt), the doubts, reject and approve at the foot;
      the status and the city filters and the missed-event form on the top bar.
      `SourcesReview` (`/admin/reviews/sources`, "active, not reviewed" first): facts and
      notes left; right the channels as links, the status as four buttons, trusted, and
      "Keep as is". Every save stamps `last_reviewed_at` (search `review.update_source`,
      `reviewed`). `RunsPage` (`/admin/reviews/runs`). Frontend 379 passed, search 482.
- [x] 6. `make check`, the owner's look on the local stack, PR #313 (merged 2026-11-17).

## Part 2: the owner's language, the publisher's set, a batch back (owner, 2026-11-18)
Owner: "can you upload the pusher set (with flyers, voice notes, and documents) I have to
label to the admin console? so I can review it. Then, in the last examples that I have
reviewed in the admin console (retriever) I have written reviews with grammar mistakes,
also I have done some mistakes on the review, so can you put them again there to review.
And to avoid this, in the writing boxes (for comments and other texts, not for entity
names) I would like to write in Spanish; then if the set is in another language, the
system will suggest a translation and I will approve or edit."

- [x] 7. Spanish in the boxes. `admin/reviews/ReviewBox.tsx`: a writing box of a review (the
      answers' "what should it have said" and note, the events' field comments, the missed
      event's note) asks for its text in the set's language when the owner leaves the box,
      and shows the answer under it with "Use it" and "Keep mine"; nothing is replaced on
      its own. The set's language is `en` for every note and comment (the datasets and the
      rules are English) and the asker's language for "what should it have said"
      (`asked.language`: it is a reply). A box whose set reads Spanish asks nothing. The
      text comes from the pusher's extraction model (`POST /translate`,
      `agent/converters.translate`: translate, or correct the grammar when the text is
      already in that language, keep every name) through the gateway's admin-only
      `/api/admin/push/translate`. Pusher, gateway and frontend tests.
- [x] 8. The publisher's set in the console. Supabase `extraction_cases` (migration 40, the
      `extraction` bucket for the files; `supabase/tests/extraction_cases.test.sql`): one
      row per case, the input, what the pusher read, the owner's label. Gateway
      `GET /api/admin/console/extraction` (each file by its public URL) and
      `POST /api/admin/console/extraction/:id` (the label, who and when). Frontend
      `admin/reviews/ExtractionReview.tsx` at `/admin/reviews/extraction`, the publisher's row in
      the Reviews inbox (waiting = unlabelled): left the input (a flyer shown, a voice note
      played, a document opened, the text as the pusher read it), right each extracted
      field pinned ok or changed, the count of events, a note (a ReviewBox); a saved label
      comes back as given, so the owner re-checks the eight text cases labelled by hand.
      The road in and out is `pusher/agent/scripts/extraction_cases.py` (`seed` the file's
      cases read live, `add FILE` a flyer, voice note or document through the pusher's own
      reader, `export` the labelled rows back into `test_cases.json` with the files under
      `media/`); the suite reads a media case through the same reader, live. The set has
      no flyers, voice notes or documents yet: the owner adds theirs with `add`.
- [x] 9. The 2026-11-17 answer labels back in the queue. `eval_labels` is append-only and
      the queue skips any labelled turn, so the owner deletes that day's rows (ids 5-24,
      20 labels; the SQL is in the hand-off of 2026-11-18). The turns come back as
      "no events found" and "thumbs down"; the September ones leave with the 90-day
      retention in mid-December unless labelled again. Done by the owner, 2026-11-18.
- [x] 10. Add from the console, export by itself (owner, 2026-11-18: "steps 2 and 3 seem
      too complicated to be a routine, can it be a button in the admin console"). The
      extraction set screen has "Add a flyer, voice note or document" above its list: the
      file, its language, where it comes from, the day it is read as of. The form goes as
      multipart through the gateway's admin-only `/api/admin/push/extraction-cases` (an
      upload route, capped like `/api/push/ingest`) to the pusher's `POST /extraction-cases`,
      which does what `add` did (`scripts/extraction_cases.add_case` serves both): its own
      reader, the `extraction` bucket, the drafts, the row waiting; the case shows up in the
      list. `make evals-pusher` runs `export` first, so the suite measures what the owner
      labelled and the committed file is the fallback offline. Pusher, gateway and frontend
      tests. Migration 40 pushed, the set seeded and the gateway and pusher deployed by the
      owner the same day.

## Decisions
- Roadmap step `supply` (owner, 2026-11-13): it unblocks GATE 5, the review of the
  Bergamo queue and the new bar sources.
- A left sidebar, not top tabs (owner, 2026-11-13): a review gets the screen's full height.
- Two columns, one item at a time, previous and next on top; no list rail (owner,
  2026-11-13): each column keeps its width. Changed the same day (owner: "when inside a
  review batch, it should show all (depending on the category: all, waiting, approved...)
  the reviews entries at the left, in a column"): a list of the set's entries down the
  left, its category on top (events gain "all"), the entry on screen marked and kept in
  view, a click opens one. Three columns from a laptop's width (lg); below it they stack.
  The answers have one category: the queue holds only the turns still to label.
- Description, price and ticket link have a row on every event, "not in the post" when the
  post gave none, and the ticket link opens (owner, 2026-11-13: "review should include event
  description if it is in the post. and price and link to ticket"). The extraction side is
  in `city-discovery-pipeline.md`.
- Skipped for now: keyboard shortcuts (next, approve, reject); add when the owner asks.
- The suggestion comes when the owner leaves a box, not while typing (one call per box,
  not per keystroke), and is never applied by itself (owner, 2026-11-18: approve or
  edit). The entity-name inputs ("change" on a field, the missed event's name, venue and
  town) stay plain boxes: a name is not translated.
- The extraction cases live in Supabase, not in the gateway or the repo alone (2026-11-18):
  the console needs a place for the labels, and one table holding the input, the reading
  and the label keeps one truth; the dataset file is its export, committed. The files go
  to a public bucket like the flyers: the console shows them by URL. The owner's files were
  to be added from their laptop (`add`), not through the console; changed the same day
  (owner: a button, the commands are too much for a routine). The upload still ends in the
  pusher, where the readers and the key are: the gateway only names one more upload route.
- A label pins only the fields the owner decided (ok: what the pusher read, so an empty
  field must stay empty; change: the typed value, "any" for filled); the count of events is
  separate. What the pusher read is the starting point, never the truth: the owner corrects
  it, as the events review does.
- The translation runs on the pusher's extraction model through a named admin-only proxy;
  the gateway holds no model key, and the pusher's write stays off the admin surface.
- Notes and comments stay in English, as set in step 7 (owner, 2026-11-20: "go with
  english"): the datasets and the rules are English, and an English suggestion is one the
  owner can check; a French or Italian one would have to be trusted. Still open: whether
  the search service's own review comments get the ReviewBox; they sit inside the search
  service's flow and were left out of step 7.
