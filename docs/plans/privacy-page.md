---
status: active
step: launch
next: the owner merges, applies migration 41 and checks points 5, 7 and 8 of step 2; then release and deploy
---
# Privacy page

laiive gets a page that says what it keeps about people, why, for how long, and how to have it
deleted. Claude writes the text and the owner approves it (owner, 2026-12-31).

This plan and the page go out in the same pull request.

## The text (English, approved 2027-01-01)

The five languages are in `frontend/src/i18n/privacy.ts`. The date there, `CHANGED`, is set to the day
the page goes out.

### Privacy

Last changed: [date]

laiive tells you what live music is on tonight. This page says what we keep about you, why, for how
long, and how to have it deleted.

**In short**

- You can use the chat without an account, and without sharing where you are.
- We keep chats for 90 days, to see where laiive got it wrong. The few we study, we keep for up to
  one year.
- No ads, no trackers, no cookies. We never sell your data.
- Write to hola@laiive.com and we delete what we have about you.

**Who is responsible**

laiive.com, in Italy, is responsible for your data. For anything on this page, write to hola@laiive.com.

**When you use the chat, we keep**

- What you write and what laiive answers, with the time, your language and your time zone. If you are
  signed in, we note your account too.
- A random number for each chat, so that we can read its messages together.
- Where you are, only if your browser asks and you say yes. We round it to about 100 metres, use it to
  find what is near you, and keep it with your message.
- Your thumbs up or down, and your reason if you write one.

If you talk instead of typing, we turn the recording into text and do not keep the recording.

We read some chats to see where laiive went wrong. A question it got wrong can become a test,
rewritten so that nobody can be recognised. Please leave out anything you would not want us to read.

**When you have an account, we keep**

- Your email address, your name if you give one, and your password in a form that nobody can read. If
  you sign in with Google, Google gives us your name, your email address and a link to your picture.
- Your language, and your home town, your usual places and the music you like, if you fill them in. The
  nights you save.
- The time, IP address and browser of each sign-in, for security.

**When you publish nights, we also keep**

- Your organisation's name, kind, address, website, phone and email. People in the same organisation
  see each other's names. If you invite somebody, we keep the email address you type.
- What you write to us to publish a night, and who changed what on a listing. We read flyers, documents
  and recordings, and do not keep the files.

The nights you publish, and the photos you add, are public.

**If you play, run a venue or organise nights**

We collect the names of artists, venues and organisers from public pages and posts, such as venue
calendars and ticket sites, and from the people who publish their nights here. If something about you is
wrong, or you do not want to be listed, write to us.

**Why we are allowed to**

- To answer you and to run your account: you asked us to, and we cannot do it without this data (in the
  law's words, a contract).
- To use your position: you said yes in your browser. You can take that back there at any time.
- To fix wrong answers, stop misuse and list public nights: our legitimate interest, as the law calls
  it. You can object.

**Who else handles it**

These companies work for us:

- Supabase keeps accounts, chats and saved nights, in Frankfurt, Germany.
- Neo4j keeps the list of nights, venues and artists. It gets the place you ask about and, when you share
  it, your rounded position, to find what is near you. It does not learn who asked.
- Fly.io runs our servers, in Frankfurt.
- Cloudflare delivers the website.
- OpenAI and Anthropic are the AI. Anthropic works out what you are asking for. OpenAI writes the
  answers, turns speech into text and reads flyers. They get what you write, the last messages of the
  same chat, and the places and music in your account. They do not get your name, your email address or
  your position, only that you shared one. The nights near you can still tell them which area you are
  in. They do not train their models on any of it. OpenAI can keep it for up to 30 days, to check for
  misuse.
- OpenStreetMap looks up the places you name. It does not learn who asked.
- OpenFreeMap draws the map. When you open the map, it sees your IP address and the area you look at.
- Google, only if you sign in with Google.
- Piensa Solutions holds our mailbox, if you write to us.

Some of them are in the United States. They work under the European Union's standard contract terms or
the EU–US Data Privacy Framework. We give your data to nobody else, unless the law makes us.

**How long we keep it**

- Chats and answers: 90 days. Those with a thumbs down, and those we pick to check an answer: one year.
- What you write to publish a night: 90 days. If it could not be published, or was already listed: one
  year.
- Your IP address: one minute, to limit how fast one person can ask. After that only as a code, for two
  days.
- Your account, with its sign-ins: until you ask us to delete it.
- The email address of somebody you invited who never joined: until 90 days after the invitation ends.
- The nights you publish: as long as they are listed.

**In your browser**

laiive sets no cookies. Your browser itself remembers your language, light or dark, list or map, the
last position you shared, that you are signed in, and that you have seen the promoter's video. If you sign
up as a promoter, it also remembers your email address until you come back from the confirmation email.
The chat disappears when you close the tab. You can clear all of it in your browser's settings.

**Your rights**

You can ask us for a copy of what we have about you, and ask us to correct it, delete it, or stop using
it. Write to hola@laiive.com, from your account's email address if you have one. We answer within one
month.

A chat without an account carries no name. Tell us the day, the time and what you wrote, and we look for
it.

If our answer is not good enough, you can complain to the data protection authority of your country.
Ours is Italy's, the Garante per la protezione dei dati personali (garanteprivacy.it).

laiive takes no decisions about you on its own. What you save in your account only shapes your own
answers.

**Changes**

If we change something that matters to you, we say so at the top of this page before it starts.

## What must be true first

Read in the code on 2026-12-31. Each line is a sentence of the text that is not true yet, or that only
the owner can confirm.

1. **"About 100 metres."** Done 2027-01-01. The tap on "use my location" under an answer sent the exact
   position with that one message; it sends the rounded one (`Chat.tsx`, `Chat.location.test.tsx`).
2. **"No trackers."** Done 2027-01-01. Every page load fetched three font families from Google. The same
   files are in `frontend/public/fonts/` now; `styles/fonts.test.ts` fails when the page loads anything
   from another site.
3. **"One year."** Written and tested in Docker 2027-01-01, not applied: migration
   `20270101000041_retention_one_year.sql`. Chats, answers, feedback and publish records end after one
   year at most; a label goes with its turn. The oldest row is of August 2026, so that half deletes
   nothing more before August 2027. An invitation nobody took goes 90 days after it ends. The owner
   runs it: `npx supabase db push`.
4. **"90 days", on the laptop too.** Done 2027-01-01. `make traces` puts the two `prod-laiive-*`
   projects under a 90-day policy of their own, because that Phoenix also holds the evals and other
   projects. It is set there already; the first deletion is at the end of January.
5. **"We delete what we have about you."** Deleting the user in the Supabase dashboard takes the
   profile, the places, the saved nights and the seats with it. Chats, answers, feedback and publish
   records stay, with the account's id, because nothing ties them to the account. The recipe below
   removes them. Its lines were run in Docker on 2027-01-01: only the other people's rows were left.
   Still to do: the owner tries it once on a test account.
6. **"They do not train their models."** True: it is the default at both companies, and the owner
   looked on 2026-12-31: all data sharing is off in the OpenAI account.
7. **"The standard contract terms."** The owner checks that the data processing terms are accepted at
   Supabase, Neo4j, Fly.io, Cloudflare, OpenAI, Anthropic and Piensa Solutions. Read on their sites
   2027-01-01: they are part of the terms of use at all of them but Fly.io, which has a document to sign
   (https://fly.io/dashboard/compliance). At Piensa Solutions they are section 9 of its privacy policy.
8. **"Until you ask us to delete it", for sign-ins.** Supabase logs each sign-in. Check whether its log
   table keeps rows of a deleted account, and empty those too. This counts them, read only:
   ```sql
   select count(*) from auth.audit_log_entries a where not exists
     (select 1 from auth.users u where u.id::text = a.payload ->> 'actor_id');
   ```
   More than 0: the recipe gets a line for that table, or the log stops going to the database
   (Authentication, Audit Logs).

When the promoter's welcome email goes live (`pro-welcome-and-print-kit.md`, step 5), Resend joins the
list of companies.

### The recipe for a deletion request (the owner runs it, in Supabase's SQL editor)

The id is under Authentication, Users. First the traces, because they are found by what the lines below
delete:

1. `make traces` on the laptop, so that none waits in Supabase.
2. `select request_id, route, created_at from public.conversation_logs where user_id = '<id>';`
3. In Phoenix, project `prod-laiive-retriever`, filter `attributes['laiive']['request_id'] == '<request_id>'`
   and delete each trace. The traces of `prod-laiive-pusher` carry no id: find them by the time. Traces
   older than 90 days are gone already.

Then these lines, and then delete the user.

```sql
delete from public.eval_labels where request_id in
  (select request_id from public.conversation_logs where user_id = '<id>');
delete from public.eval_records where request_id in
  (select request_id from public.conversation_logs where user_id = '<id>');
delete from public.turn_feedback where user_id = '<id>' or request_id in
  (select request_id from public.conversation_logs where user_id = '<id>');
delete from public.push_records where user_id = '<id>';
delete from public.conversation_logs where user_id = '<id>';
delete from public.organization_invitations where accepted_by = '<id>' or lower(email) = lower('<email>');
```

If nobody else is in the person's organisation, delete the organisation too: it holds a phone and an
email address.

## Steps

- [x] 1. The owner answered the open questions, 2026-12-31 (Decisions), and asked for no change to the
      text.
- [ ] 2. Make the text true: points 1 to 4 in code and database, 5 tried once, 7 and 8 checked by the
      owner. Done 2027-01-01 but for the owner's part: the migration, 5, 7 and 8.
- [x] 3. The text in es, it, ca and fr. The owner read them, 2027-01-01. In
      `frontend/src/i18n/privacy.ts`; `Privacy.test.tsx` checks that every language has the same blocks,
      figures and names.
- [x] 4. The page at `/privacy`, open to everybody, in the five languages. A small link in the chat's
      first screen, the account menu, the sign-up form and `/promote`. The text lives in its own file
      in `i18n/` and loads with the page, so the chat's first load does not grow. Done
      2027-01-01. Seen in a browser, light and dark, and at 360 px in the five languages.
- [ ] 5. The owner approved the text and asked for the pull request, 2027-01-01. Left: release, deploy
      (set `CHANGED` to that day; on the preview, `/fonts/*` answers with the year-long cache header), and
      the owner's eyes on a phone.
- [x] 6. A rule for later in the root `CLAUDE.md`, with the owner's OK, 2027-01-01: a change that stores a
      new kind of personal data, adds a company or changes a time limit also changes this text.

## Decisions

- 2026-12-31, owner: Claude writes the privacy text.
- 2026-12-31, owner: the chats that are studied are kept for one year.
- 2026-12-31, owner: all data sharing is off in the OpenAI account.
- 2026-12-31, owner: step `launch`, done right after `gateway-proxy-upgrade.md`.
- 2027-01-01, owner: the page names laiive.com, in Italy, as responsible.
- 2027-01-01, owner: three changes to the text are right. Neo4j joins the companies, because it holds the
  nights and gets the rounded position; the random number of a chat is named; the browser paragraph names
  two more things.
- 2027-01-01, owner: the email address of somebody who was invited and never joined is deleted 90 days
  after the invitation ends. An accepted invitation stays, as the organisation's history.

Assumed until the owner says otherwise: requests go to hola@laiive.com; an account is deleted by writing
to it, and a delete button can come later; feedback and the publish records that failed are kept for the
same one year.

## Not in this plan

- Terms of use, and whether Italian law on online services (D.Lgs. 70/2003, article 7) also asks for an
  address on the site. For a lawyer.
- Whether the chat itself must say that an AI answers (the EU's AI Act, article 50). To check.

## Sources

- What a privacy text must say: article 13 of the GDPR, https://gdpr-info.eu/art-13-gdpr/
- OpenAI: no training by default, up to 30 days,
  https://developers.openai.com/api/docs/guides/your-data
- Anthropic: prompts and answers of the models used here are not kept by default,
  https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
