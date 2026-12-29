---
status: todo
step: guardrails
next: part 1, the output guard; the pusher's cost ceilings wait for agentic-architecture session 2
---
# Guardrails, semantic cache, language routing, voice (program phase 6)

Four parts, in sequence.

## 1. Guardrails
- Superseded 2026-12-17: the `EXPLAIN` read-only proof in `agent/tools/safety_guard.py`. The
  model-written Cypher path it would guard is retired instead (`done/retrieval-accuracy.md`; owner,
  `agentic-architecture.md` session 1).
- [ ] Per-request cost and row ceilings. Chat and voice: `done/chat-and-voice-limits.md` (owner,
      2026-12-17). The pusher's: `agentic-architecture.md` session 2.
- [ ] Output guard: the composer may not name an event that is not in ground truth.
- [ ] Eval coverage for the write-path gates.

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
