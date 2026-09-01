# Feature Backlog

## Priority Framework

| Priority | Definition | Timeline |
|---|---|---|
| **Must Have** | Critical for MVP. Blocks launch if missing. | Milestone 1-6 |
| **Should Have** | Important for quality. Can launch without but degrades experience. | Milestone 7-9 |
| **Could Have** | Nice to have. Improves experience but not critical. | Milestone 10+ |
| **Future** | Planned but not yet scheduled. | Version 2.0+ |

---

## Must Have (MVP)

| ID | Feature | Effort | Dependencies | Milestone |
|---|---|---|---|---|
| MH-01 | FastAPI backend with async I/O | S | None | 1 ✅ |
| MH-02 | Configuration management (pydantic-settings) | S | None | 1 ✅ |
| MH-03 | Structured logging | S | None | 1 ✅ |
| MH-04 | SQLite database with SQLAlchemy async | S | MH-01 | 1 ✅ |
| MH-05 | User model and database initialization | S | MH-04 | 1 ✅ |
| MH-06 | JWT authentication (register/login) | M | MH-05 | 1 ✅ |
| MH-07 | Request logging middleware | S | MH-01 | 1 ✅ |
| MH-08 | Health endpoints | S | MH-01 | 1 ✅ |
| MH-09 | Placeholder module classes | S | MH-01 | 1 ✅ |
| MH-10 | Alembic migration setup | S | MH-04 | 1 ✅ |
| MH-11 | Docker setup | S | MH-01 | 1 ✅ |
| MH-12 | Test scaffolding | S | MH-01 | 1 ✅ |
| MH-13 | mem0 memory integration | L | MH-01 | 2 |
| MH-14 | Memory extraction pipeline | L | MH-13 | 2 |
| MH-15 | Memory retrieval API | M | MH-13 | 2 |
| MH-16 | Importance scoring | M | MH-13 | 2 |
| MH-17 | Memory categorization | M | MH-13 | 2 |
| MH-18 | Personality system integration | L | MH-01 | 3 |
| MH-19 | 47 mood states | L | MH-18 | 3 |
| MH-20 | Emotional bleed system | M | MH-18 | 3 |
| MH-21 | Hormonal cycle system | M | MH-18 | 3 |
| MH-22 | Abandonment response system | M | MH-18 | 3 |
| MH-23 | Brain reasoning pipeline | XL | MH-15, MH-19 | 4 |
| MH-24 | Context assembly | L | MH-15, MH-19 | 4 |
| MH-25 | Response generation with personality | L | MH-23 | 4 |
| MH-26 | LiveKit voice integration | L | MH-23 | 5 |
| MH-27 | React web app (MVP) | XL | MH-25, MH-26 | 6 |
| MH-28 | Voice conversation UI | L | MH-26 | 6 |
| MH-29 | Text chat UI | L | MH-25 | 6 |
| MH-30 | Memory browser UI | M | MH-15 | 6 |

**Effort Scale**: S (1-2 days), M (3-5 days), L (1-2 weeks), XL (3-4 weeks)

---

## Should Have (Quality)

| ID | Feature | Effort | Dependencies | Milestone |
|---|---|---|---|---|
| SH-01 | PostgreSQL support | M | MH-04 | 7 |
| SH-02 | Redis caching layer | M | MH-01 | 7 |
| SH-03 | Rate limiting | S | MH-06 | 7 |
| SH-04 | Input sanitization | S | MH-06 | 7 |
| SH-05 | Security audit logging | M | MH-06 | 7 |
| SH-06 | Performance monitoring | L | MH-01 | 7 |
| SH-07 | Load testing | M | SH-01, SH-02 | 7 |
| SH-08 | Voice note generation | L | MH-26 | 5 |
| SH-09 | Emotional voice modulation | L | MH-26 | 5 |
| SH-10 | Proactive nudge system | L | MH-19, MH-22 | 4 |
| SH-11 | Morning text scheduling | M | SH-10 | 4 |
| SH-12 | Relationship milestone tracking | M | MH-15 | 3 |
| SH-13 | User memory management API | M | MH-15 | 2 |
| SH-14 | Memory search with fuzzy matching | M | MH-15 | 2 |
| SH-15 | Typing indicators | S | MH-29 | 6 |
| SH-16 | Read receipts | S | MH-29 | 6 |
| SH-17 | Dark/light theme | S | MH-27 | 6 |
| SH-18 | Responsive design | M | MH-27 | 6 |
| SH-19 | Error handling and recovery | M | MH-01 | 7 |
| SH-20 | Backup and disaster recovery | L | SH-01 | 7 |

---

## Could Have (Enhancement)

| ID | Feature | Effort | Dependencies | Milestone |
|---|---|---|---|---|
| CH-01 | Vision input (image understanding) | L | MH-23 | 10 |
| CH-02 | Visual memory storage | L | CH-01, MH-13 | 10 |
| CH-03 | Photo simulation templates | M | MH-18 | 10 |
| CH-04 | Journal screen (Nyra's thoughts) | M | MH-18 | 6 |
| CH-05 | Timeline screen (relationship history) | M | MH-15 | 6 |
| CH-06 | Search across all data | L | MH-15 | 6 |
| CH-07 | Notification system | M | SH-10 | 6 |
| CH-08 | User profile screen | S | MH-06 | 6 |
| CH-09 | Settings screen | S | MH-06 | 6 |
| CH-10 | Memory importance editing by user | S | MH-15 | 6 |
| CH-11 | Manual memory deletion by user | S | MH-15 | 6 |
| CH-12 | Conversation history browsing | M | MH-29 | 6 |
| CH-13 | Message editing and deletion | M | MH-29 | 6 |
| CH-14 | Voice dictation for text input | M | MH-26 | 6 |
| CH-15 | Emoji reactions | S | MH-29 | 6 |
| CH-16 | Conversation export | S | MH-29 | 7 |
| CH-17 | Data portability (GDPR) | M | MH-13 | 7 |
| CH-18 | Accessibility audit (WCAG 2.1) | L | MH-27 | 7 |
| CH-19 | Screen reader support | M | CH-18 | 7 |
| CH-20 | Keyboard navigation | M | CH-18 | 7 |

---

## Future (Version 2.0+)

| ID | Feature | Effort | Dependencies | Milestone |
|---|---|---|---|---|
| F-01 | Multi-user support with isolation | XL | MH-01 | 10 |
| F-02 | Horizontal scaling with message queues | L | F-01 | 10 |
| F-03 | A/B testing framework | L | F-01 | 10 |
| F-04 | Analytics dashboard | L | F-01 | 10 |
| F-05 | Mobile apps (React Native / Flutter) | XL | MH-27 | 10 |
| F-06 | Push notifications | M | F-05 | 10 |
| F-07 | Offline mode support | L | F-05 | 10 |
| F-08 | Multi-language support | L | MH-23 | 10 |
| F-09 | Voice cloning (custom Nyra voice) | XL | MH-26 | 10 |
| F-10 | Group conversations | L | F-01 | 10 |
| F-11 | Plugin system for custom tools | L | MH-23 | 10 |
| F-12 | Third-party API integrations | L | MH-23 | 10 |
| F-13 | Relationship health metrics | L | MH-15 | 10 |
| F-14 | Personality tuning dashboard | L | MH-18 | 10 |
| F-15 | Emotion prediction model | XL | MH-19 | 10 |
| F-16 | Natural language memory queries | L | MH-15 | 10 |
| F-17 | Context-aware proactive messages | L | SH-10 | 10 |
| F-18 | Multi-Nyra personalities | XL | MH-18 | 10 |
| F-19 | Voice-to-voice real-time translation | XL | MH-26 | 10 |
| F-20 | AR/VR companion interface | XL | MH-27 | 10 |

---

## Effort Estimates

| Effort | Days | Description |
|---|---|---|
| **S** (Small) | 1-2 | Single file change, simple logic, no dependencies |
| **M** (Medium) | 3-5 | New module or significant feature, some dependencies |
| **L** (Large) | 5-10 | Complex feature, multiple files, external integrations |
| **XL** (Extra Large) | 10-20 | System-wide feature, architecture changes, multiple teams |

---

## Dependency Graph

```
Milestone 1 (Foundation)
    │
    ├──▶ Milestone 2 (Memory Integration)
    │        │
    │        └──▶ Milestone 4 (Brain Pipeline)
    │                 │
    │                 ├──▶ Milestone 5 (Voice Integration)
    │                 │        │
    │                 │        └──▶ Milestone 6 (Frontend MVP)
    │                 │                 │
    │                 │                 └──▶ Milestone 7 (Production Hardening)
    │                 │                          │
    │                 │                          └──▶ Milestone 8 (Beta Launch)
    │                 │                                   │
    │                 │                                   └──▶ Milestone 9 (Production)
    │                 │                                            │
    │                 │                                            └──▶ Milestone 10 (v2.0)
    │                 │
    └──▶ Milestone 3 (Personality Integration)
             │
             └──▶ Milestone 4 (Brain Pipeline)
```

---

## Velocity Assumptions

| Team Size | Velocity (per sprint) | Sprints per Milestone |
|---|---|---|
| 1 engineer | 10-15 story points | Varies |
| 2 engineers | 20-30 story points | Varies |
| 3 engineers | 30-40 story points | Varies |

### Story Point Reference

| Points | Effort | Example |
|---|---|---|
| 1-2 | S | Add a new API endpoint |
| 3-5 | M | Implement memory retrieval |
| 8-13 | L | Integrate mem0 with MemoryManager |
| 20+ | XL | Build the entire Brain pipeline |
