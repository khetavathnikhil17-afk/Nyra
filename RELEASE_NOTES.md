# Nyra Core v1.0 Release Notes

**Release Date:** July 31, 2026
**Test Suite:** 2169 passed, 0 failed (1 flaky: test-ordering dependent)

---

## What's New

### Factual Reliability Upgrade
Complete rewrite of the learning pipeline for robust fact management:

- **Contradiction Detection** (`learning/contradiction_detector.py`) — 5-strategy contradiction detection: direct negation, semantic opposition, attribute conflict, temporal, and embedding-based
- **Confidence Scorer** (`learning/confidence_scorer.py`) — Multi-factor confidence scoring with source reliability, recency decay, and corroboration
- **Conflict Resolver** (`learning/conflict_resolver.py`) — Resolution strategies: newest wins, higher confidence, keep both, ask user
- **Provenance Tracker** (`learning/provenance.py`) — Full fact lineage tracking with evidence chains
- **False Memory Prevention** (`learning/false_memory_prevention.py`) — Guards against fabricated, hallucinated, and unsupported facts
- **Fact Validator** (`learning/fact_validator.py`) — Rewritten with integrated validation pipeline (backward-compatible API)

### Emotional Realism Upgrade
Major rewrite of the emotion engine for authentic emotional behavior:

- **Negation-Aware Sentiment** — "I'm not happy" correctly reduces positive valence
- **Memory-Emotion Integration** (`emotion/emotion_memory.py`) — Emotions influence memory encoding strength; memories influence emotional state
- **Conversation-Influenced Emotion** — Emotion adapts to conversation context (topic, intent, emotional cues)
- **Mood Carryover** — Mood persists and decays between interactions instead of resetting
- **Adaptive Regulation** (`emotion/regulation.py`) — Regulation strategies adapt to user patterns over time
- **Relationship Time Regression** (`emotion/relationship.py`) — Relationships decay naturally when contact is infrequent; trust can be repaired

### AI Evaluation Framework
77-test evaluation suite (`tests/test_ai_evaluation.py`) covering:

1. Emotion consistency (valence, energy, phase regression, serialization)
2. Memory recall accuracy (retrieval, forgetting, classifier, consolidation)
3. Personality consistency (style, humor, curiosity, formality)
4. Hallucination detection (fact contradictions, knowledge graph, feedback, preference learning)
5. Tool selection accuracy (planner, tool chaining)
6. Input analysis quality (intent, sentiment, entities)
7. Response quality (empathy, tools, emotion tags)
8. Multi-session continuity (memory isolation, per-user adaptation, preference persistence)
9. Long conversation stability (history trimming, many memories)
10. Regression tests (documented limitations, edge cases)

---

## Bug Fixes

- Fixed `_suggest_resolution` crash when `fact.source` is a string (not `LearningSource` enum)
- Fixed `ContextEngine.test_history_trimming` — updated to use token-budget trimming
- Fixed `test_classifier_distinguishes_types` — now properly awaits async `MemoryClassifier.classify`
- Fixed test passwords containing `"123"` (sequential character check)
- Fixed rate limiter cascade in test suite (added `reset_rate_limiter` fixture)
- Fixed CSP header test to match implementation (API gets restrictive CSP, not no CSP)

---

## Infrastructure

- `.gitignore` updated: added `.venv/`, `env/`, `test_uploads/`
- Removed stale `test_mem0.py` and `test_uploads/` directory
- Removed `@pytest.mark.asyncio` from sync test classes
- Added rate limiter reset fixture for test isolation

---

## Test Coverage

| Module | Tests | Status |
|--------|-------|--------|
| `test_ai_evaluation.py` | 77 | All pass |
| `test_emotion_realism.py` | 52 | All pass |
| `test_factual_reliability.py` | 85 | All pass |
| Full suite | 2169 | All pass |
