# Changelog

All notable changes to Nyra Core are documented here.

## [1.0.0] - 2026-07-31

### Added
- **Contradiction detection** with 5 strategies (negation, opposition, attribute, temporal, embedding)
- **Confidence scoring** with multi-factor scoring (source reliability, recency, corroboration)
- **Conflict resolution** with 4 strategies (newest, higher confidence, keep both, ask user)
- **Provenance tracking** for full fact lineage
- **False memory prevention** (fabrication guards, hallucination detection, unsupported fact filtering)
- **Negation-aware sentiment** in emotion engine
- **Memory-emotion integration** (bidirectional influence)
- **Conversation-influenced emotion** (context-aware emotional adaptation)
- **Mood carryover** between interactions
- **Adaptive emotion regulation** (learns user patterns)
- **Relationship time regression** (natural trust decay with infrequent contact)
- **AI evaluation framework** (77 tests across 10 domains)

### Changed
- `learning/fact_validator.py` — rewritten with integrated validation pipeline
- `emotion/engine.py` — rewritten with 18-step update pipeline
- `emotion/interfaces.py` — extended with AdaptationMode, ConversationContext, EmotionalMemoryTag, EmotionalMemoryInfluence, NegationResult, EmotionalRealismMetrics
- `emotion/emotion_memory.py` — new bidirectional emotion-memory system
- `emotion/evaluation.py` — new 8-metric evaluation framework
- `emotion/relationship.py` — rewritten with time regression and repair
- `emotion/regulation.py` — rewritten with adaptive regulation

### Fixed
- `_suggest_resolution` crash when `fact.source` is a string
- Test passwords failing sequential character check
- Rate limiter cascade in test suite
- Context engine test referencing removed constant
- Async/sync mismatch in MemoryClassifier test

### Security
- API endpoints now receive restrictive CSP (`default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'`)
- Rate limiter state reset between tests for proper isolation
