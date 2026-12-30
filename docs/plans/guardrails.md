---
status: todo
step: guardrails
next: part 1, event text is data (fifth in the owner's order of 2026-12-30); the pusher's ceilings are in promoter-limits.md
---
# Guardrails, semantic cache, language routing, voice (program phase 6)

Four parts, in sequence.

## 1. Guardrails
- Superseded 2026-12-17: the `EXPLAIN` read-only proof in `agent/tools/safety_guard.py`. The
  model-written Cypher path it would guard is retired instead (`done/retrieval-accuracy.md`; owner,
  `agentic-architecture.md` session 1).
- [ ] Event text is data, not orders (owner, 2026-12-30: an early step here, no plan of its own).
  - Today: the names, artists, halls and 80 characters of each description reach the reply model in
    a `system` message (`agent/stages/composer.py:103-134`), the place a model takes its orders
    from. The search notes go there too and can hold names. Strangers write that text: any
    promoter, any page a sweep reads.
  - What an order hidden there can do: change the words of one reply. The model has no tools, and
    the chat shows no links from a reply.
  - Do: the cards and the notes go in a `user` message of their own, marked as data. The `system`
    message says what it is and that nothing in it is an instruction. Each field gets a length cap.
    The language line stays last: event names used to decide the reply's language.
  - Tests: no card text in a `system` message (unit); a composer case whose event name gives an
    order and one whose description does. The reply names the event and does not obey.
  - Compare: the composer and turn suites, three times before and three after.
- [ ] Per-request cost and row ceilings. Chat and voice: `done/chat-and-voice-limits.md` (owner,
      2026-12-17). The pusher's: `promoter-limits.md`.
- [ ] Output guard: the composer may not name an event that is not in ground truth.
- [ ] Eval coverage for the write-path gates.
- [ ] A prompt that was never measured is noticed before a release (audit of 2026-12-30). An eval
      run stores the hash of each prompt (`tests/support/manifest.py:80-112`); nothing compares it
      with the prompt that ships. `make check` prints a notice when a prompt of the retriever has
      no run on this machine (git ignores `evals/runs/`, so no other machine can know). It does not
      stop the release. The pusher and the search keep no such record yet. Test: an edited prompt
      prints the notice, a measured one prints nothing.

## 2. Semantic cache (on the existing Redis; `RedisGeocodeStore` is the pattern)
- [ ] Embedding cache.
- [ ] Classifier cache keyed by normalised message, history hash, date and location bucket.
- [ ] Turn cache reusing cards on a constraint fingerprint + similarity; always recompose the
      prose. TTLs tied to event freshness.

## 3. Language routing
- [ ] Measured per-language model choice (Catalan is the hard case).
- [ ] Locale-aware date and price formatting on cards.
- [ ] A per-language slice in every suite.

## 4. Voice tuner
- [ ] Composer persona out of the prompt into a versioned voice spec (tone axes,
      per-language exemplars), with an A/B harness and a judge rubric.
