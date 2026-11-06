"""A genre for an event whose page gave none (plans/genres.md, step 7).

Owner, 2026-11-06: every event should sit in a genre, even a loose fit, but a
guess is kept only when the link is strong. So the model answers with how sure
it is and why, and only a "high" with a reason is kept. What counts as strong
is the act being known for the style, or the name or description saying it; a
venue alone, or a vague word ("live", "party"), is not.

The genre is free words, as a page would write them ("italian pop", "tech
house"): the card shows it as is, and the map's eight colour families are
derived from it (frontend lib/genreFamily.ts).

Used by the search sweep (new events) and the retriever's backfill script
(events already written). The caller passes its own OpenAI client, so this
package does not depend on one.
"""

import json
import logging

from .normalize import genre_slug

logger = logging.getLogger(__name__)

GENRE_PROMPT = """For each live music event below, name its style of music.

Return JSON {{"genres": [{{"i": number, "genre": string, "confidence": "high" | "low", "why": string}}, ...]}}

- genre: the style in one to three plain words, lowercase, as a listings page
  would write it ("techno", "italian pop", "opera", "heavy metal", "jazz").
  The closest style, even when the act mixes several: the one the act is best
  known for, as specific as you are sure of ("trip hop", "art pop", "gothic
  rock"), not the broad family ("electronic", "experimental") when you know more.
  A tribute act plays the style of the act it covers: a tribute to El Último de
  la Fila is "spanish rock", whatever language its name is in.
- confidence "high" ONLY when one of these holds, and "why" says which:
  "known act: <style it is known for>" when the performer, band or DJ is one
  you know well; or "stated: <the words>" when the name or description says
  the style ("jazz night", "tributo ai Metallica", "Il Musical", an opera's
  title, "DJ set techno").
- Otherwise "low". A venue's name alone, a word like "live", "party" or
  "concert", or an act you do not know is never "high". Never guess a style
  from a name's sound or language.
JSON only.

Events:
{events}"""

BATCH = 25


def guess_genres(client, model: str, events: list[dict]) -> dict[int, str]:
    """{index: genre} for the events whose style is known for sure.

    `events` are dicts with any of name, artists, venue, description, url.
    Best effort: a failed batch guesses nothing, because an event without a
    genre is still an event.
    """
    found: dict[int, str] = {}
    for start in range(0, len(events), BATCH):
        batch = events[start : start + BATCH]
        lines = "\n".join(
            json.dumps({"i": start + n, **e}, ensure_ascii=False)
            for n, e in enumerate(batch)
        )
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": GENRE_PROMPT.format(events=lines)}
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            rows = json.loads(response.choices[0].message.content)["genres"]
        except Exception as e:  # noqa: BLE001 - genres are optional
            logger.warning("Genre guessing failed: %s", e)
            continue
        for row in rows:
            try:
                i = int(row["i"])
            except (KeyError, TypeError, ValueError):
                continue
            genre = str(row.get("genre") or "")
            sure = row.get("confidence") == "high" and str(row.get("why") or "").strip()
            if sure and start <= i < start + len(batch) and genre_slug(genre):
                found[i] = genre.strip().lower()
    return found
