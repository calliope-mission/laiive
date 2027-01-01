---
status: blocked
step: launch
next: owner answers the five questions, each with a proposal under "Proposed answers"
---
# Launch city and product questions

laiive answers "what can I do tonight?" for live music, instead of a list to scroll. Two
sides: people wanting a night out, and the small promoters, venues and artists who need to
be found. Strategy: win the small, community-scale end, city by city. AI-safe and anti-feed
are the difference. Brand rules: `docs/design/brand.md`.

## Open questions (owner)
- [ ] First real launch city, and its named supply source?
- [ ] Success metric for this phase: events ingested, promoters onboarded, or answers accepted?
- [ ] Monetisation: promoter paid visibility, ticketing affiliate, subscription, or none yet?
- [ ] How far to lead with the political framing in consumer copy?
- [ ] Which AI-safety claims can be made publicly today, with what evidence?

## Findings (2026-12-29, read only)
- Nothing in code blocks this plan. The questions above do.
- Upcoming events, next 30 days: London 2,055, Madrid 927, Barcelona 915, San Francisco 798, Milano
  377, Lisboa 227, Porto 135, Bergamo 43, Marseille 32, Torino 27.
- Bergamo with 30 km around it: 130 events in 30 days, at 65 venues in 39 towns; 43 in the next 7 days.
  No one source holds it: the largest, ecodibergamo.it, has 8 of the city's 43.
- An ordinary chat turn costs about $0.001, so 200 a day is about $6 a month.
- `www.laiive.com` has no DNS record; only `laiive.com` works.

## Proposed answers (Claude, not decided)
1. Bergamo and 30 km around it. Supply: the halls' own calendars, read weekly, and local promoters.
2. Promoters who publish an event in a month. Beside it, as a floor: how many asks find nothing.
3. None yet. Free for promoters until they come back on their own.
4. Not in the product. Small venues shown well say it; the words are for press and talks.
5. Only what the code proves: every card is an event in the database, with its source on it, and the
   replies are written by an AI. Not "never invents": the check on the reply's text is not built
   (`guardrails.md` part 1). Not "no ranking": promoters' events come first.
