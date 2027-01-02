---
status: active
step: urgent-product-fix
next: release step 8, then this plan is done
---
# The promoter's form keeps hand edits

On the promoter page the chat fills in a form and the promoter corrects it by hand. The next
message replaces the whole form with the server's own draft. Every hand edit is lost and nothing
says so. A reload loses them too.

Owner, 2026-12-30: after a hand edit the chat may still change that field, but it starts from the
edited form. The page sends the form's values with each message. It is not a lock.

## Why it happens

- The form takes each new draft whole (`frontend/src/pro/EventForm.tsx:160-177`). Only a hall picked
  from the list survives.
- The page never sends the form. For a single event the server reads the whole conversation again
  each turn (`services/pusher/agent/conversation.py:174`). In a walk (several events, one form after
  the other) the page sends back the server's drafts, not the edited one (`ProSubmit.tsx:216`).
- `sessionStorage` keeps the server's draft, so a reload brings that one back
  (`ProSubmit.tsx:94-108`).
- An empty answer from the model wipes the form. `refine_draft` means to keep the old draft
  (`converters.py:139`), but `entry_to_draft({})` returns an empty draft, which counts as a good
  one. Proven on 2026-12-30.

## The rule

1. The form open on the page is the draft.
2. A message changes only the fields it speaks of. "There is no ticket link" empties that one.
3. An empty or unreadable answer from the model changes nothing.
4. What the promoter set by hand is not corrected back.

## How

- The page sends the open form in the shape a walk already uses (`walk: {drafts, cursor}`,
  `conversation.py:111-119`), with one draft for a single event. The protocol does not change.
- `refine_draft` asks the model only for the fields the message changes, with null for one to empty,
  and code lays them over the draft. Today it asks for the whole draft again, so a slip of the model
  can touch a field nobody spoke of.
- Until a form is open nothing changes: the server reads the whole conversation, as today.
- Cost accepted: once the form is open, a detail the first reading missed is not picked up later
  unless it is said again. Walks work like that already.

## Steps

- [x] 1. The cases first: `services/pusher/evals/datasets/refine/test_cases.json`, read live by
      `tests/test_refine_cases.py` (marked `integration`, added to `make evals-pusher`). About
      twelve: small talk after a hand edit; a message on another field; one on the edited field;
      "take the price off"; a flyer that repeats the old hour; a second event once the form is open;
      the date said again with its weekday; the five languages between them. Three runs on today's
      code are the baseline. A second event is a known gap there: today's prompt drops it.
      Done 2027-01-02: 18 cases, 13 pass, the same five fail in all three runs. They are the two
      that bring a second event; "12" after the chat asked for the price, which changes nothing
      because this step never sees the question; "8 euro", which also fills the highest price; and
      "the date is right", which leaves the wording that raised the doubt.
- [x] 2. The pusher merges only what was said (`refine_draft`, `REFINE_PROMPT`). Tests in
      `test_conversation.py`: `{}` and an unreadable reply leave the draft as it was; a field the
      reply does not name stays; null empties it; a value that cannot be read leaves the field; a
      new date without its words drops the old `start_at_claim`.
      Done 2027-01-02: 18 of 18 cases in five rounds. Two things the plan did not have: the prompt
      also gets the chat's last line, or "12" means nothing; and the message is everything written
      since that line, so what a failed turn left unread is not lost.
- [x] 3. One open form is a set of one (`_walk_turn`): no "event 1 of 1", no `walk.state` frame, and
      the reply asks about a mismatch first. A message that brings other events adds them behind the
      open form, and the walk starts or grows. Without this a second event would be lost, which
      works today for a single form and fails silently in a walk (`converters.py:79-81`). Tests: one
      draft in, one form out; a second event gives a walk of two with the edited form first; past 25
      the reply says so.
      Done 2027-01-02. An event we already have (same artists, same start) is not added again.
- [x] 4. The page. `EventForm` tells the page its values; `ProSubmit` sends them with every message
      and keeps them in `sessionStorage`. A date changed by hand drops `start_at_claim`, the date as
      the flyer worded it. If it stays, the chat asks again about the weekday the promoter has just
      settled (proven). Tests in `EventForm.test.tsx` and `ProSubmit.test.tsx`: the edit is in the
      request and still on the form after the reply; a reply that names the field changes it; a
      reload keeps it; a picked hall still survives; the same on the second event of a walk.
      Done 2027-01-02. Also: what the promoter types while a reply is on its way is kept, unless the
      reply changes that field. Only another day drops the flyer's wording; another hour keeps it,
      here and in the pusher, because the weekday may still be wrong.
- [x] 5. A correction is not put back. `check_draft` runs over the whole draft every turn, so a hall
      the promoter set back to lower case is capitalised again. Correct only the fields the message
      changed. Test: a hall retyped by hand comes back as typed after a message about the price.
- [x] 6. Compare: the cases three times against step 1, `make evals-pusher`, then by hand in the
      browser (one event, a walk of three, a reload, a phone's width), and `make check`.
      Done 2027-01-02. The set is 20 cases now: 20 of 20 in three runs, against 13 of 18 before.
      Messages kept apart from it found what it missed: a correction to a night that waits behind
      the form added that night again, and a sheet lost the row of the open event. Both are fixed
      and are the two new cases. Over the set and 23 such messages, 2 misses in 258 calls. The
      extraction set has two red cases, `es-free-gig-wrong-weekday` and `es-tomorrow`; they are red
      on `develop` too, and its prompt did not change. In the browser, with the real model and a
      faked sign-in and publish: hand edits stay after a message, a reload and a publish, at 360 px
      too. The chat used to answer "I am updating it" when asked to change a night that is not on
      the form, and nothing changed. It says so now.
- [x] 7. Release, on the owner's word: the pusher first, then the page. An open page of the old
      version sends no form and gets today's behaviour.
      Done 2027-01-02, v0.30.1 (#415): pusher v30, then the site. One turn on the live pusher kept a
      hand-typed title, hour and hall through a price change.
- [x] 8. A message about a night that waits behind the form changes that night (owner, 2027-01-02),
      after the release. The model already names the night and the change; code lays it over that
      draft, and the promoter sees it when its form opens. A night already published is not touched:
      the chat points to the organisation page. Tests: the waiting draft changes and the open form
      does not; a published one stays; two nights of the same artist change neither, and the chat
      asks which.
      Done 2027-01-02 (refine prompt v3, chat prompt v10). Each night goes by its number in the set,
      so "the third one" and "all of them are 10 euros" work. Nine new cases, 29 in the set: 29 of 29
      in two runs. The sheet case had failed in the two runs before: it swapped the date's wording for
      the sheet's own. Code now keeps a wording that agrees with its date. Whole exchanges on the real model found what the set could
      not: the chat asked "which one?" without saying the change, so the answer had nothing to
      apply, and it said "done" when nothing had moved. It is now told what each message changed and
      what to ask: 24 of 24 exchanges. Known: "her two gigs start at eight" is often asked back
      instead of done.

## Seen on the way, for session 2

In `promoter-limits.md`, "Also for the session": a field published without being shown, a flyer with
no hour, a walk that stops on a night that already exists.

## Left open

- When a message moves the event to another hall and gives no street, the old hall's address stays on
  the form, as before this plan.

## Decisions

- Owner, 2026-12-30: second in line, step `urgent-product-fix`; not a lock (above). Cost accepted: a
  message can still overwrite a hand edit when the model reads it as speaking of that field.
- Owner, 2027-01-02: the chat may change a night that waits behind the form (step 8), after the
  release of steps 1 to 6.
