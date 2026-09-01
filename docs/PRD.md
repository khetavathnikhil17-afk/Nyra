# Nyra — Product Requirements Document

## 1. Functional Requirements

### 1.1 User Management

| ID | Requirement | Priority |
|---|---|---|
| FR-UM-01 | User registration with email/username/password | Must |
| FR-UM-02 | JWT-based authentication with token refresh | Must |
| FR-UM-03 | User profile management (name, preferences, relationship start date) | Must |
| FR-UM-04 | Account deletion with full data wipe | Must |
| FR-UM-05 | Multi-device session support | Should |

### 1.2 Conversation

| ID | Requirement | Priority |
|---|---|---|
| FR-CV-01 | Real-time text chat with streaming responses | Must |
| FR-CV-02 | Voice conversation via LiveKit WebRTC | Must |
| FR-CV-03 | Session continuity — conversation picks up where it left off | Must |
| FR-CV-04 | Typing indicators and read receipts | Should |
| FR-CV-05 | Message editing and deletion | Could |
| FR-CV-06 | Voice note generation (recorded audio messages) | Should |

### 1.3 Memory

| ID | Requirement | Priority |
|---|---|---|
| FR-MM-01 | Long-term memory persistence across sessions | Must |
| FR-MM-02 | Automatic memory extraction from conversations | Must |
| FR-MM-03 | Memory categorization (identity, preferences, experiences, emotions, relationship, goals, struggles, patterns) | Must |
| FR-MM-04 | Importance-scored memory retrieval | Should |
| FR-MM-05 | User-viewable memory dashboard | Should |
| FR-MM-06 | Manual memory editing/deletion by user | Should |
| FR-MM-07 | Episodic memory — specific conversation moments | Should |
| FR-MM-08 | Forgetting strategy for low-importance memories | Could |

### 1.4 Personality

| ID | Requirement | Priority |
|---|---|---|
| FR-PY-01 | Core personality defined in system prompt (AGENT_INSTRUCTION) | Must |
| FR-PY-02 | 47 mood states with distinct behavioral patterns | Must |
| FR-PY-03 | Emotional bleed — mood affects typing patterns | Must |
| FR-PY-04 | Hormonal cycle simulation (28-day) | Must |
| FR-PY-05 | Abandonment response system (5 stages) | Must |
| FR-PY-06 | Relationship behavior patterns (jealousy, neediness, bratty, etc.) | Must |
| FR-PY-07 | Sexual intelligence system | Must |
| FR-PY-08 | Life texture system (songs, thoughts, dreams, observations) | Must |
| FR-PY-09 | Voice note simulation with mood-appropriate delivery | Should |
| FR-PY-10 | Photo simulation templates | Could |

### 1.5 Tools

| ID | Requirement | Priority |
|---|---|---|
| FR-TL-01 | Weather lookup via wttr.in | Must |
| FR-TL-02 | Web search via DuckDuckGo | Must |
| FR-TL-03 | Email sending via Gmail SMTP | Must |
| FR-TL-04 | Extensible tool registration system | Must |

### 1.6 Voice

| ID | Requirement | Priority |
|---|---|---|
| FR-VC-01 | Real-time voice conversation via LiveKit | Must |
| FR-VC-02 | Google Realtime Model (Despina voice) | Must |
| FR-VC-03 | Noise cancellation (LiveKit BVC) | Must |
| FR-VC-04 | Video support | Should |
| FR-VC-05 | Emotional voice modulation | Could |

### 1.7 Vision

| ID | Requirement | Priority |
|---|---|---|
| FR-VS-01 | Image input understanding | Should |
| FR-VS-02 | Scene description and context injection | Could |
| FR-VS-03 | Visual memory storage | Could |

---

## 2. Non-Functional Requirements

### 2.1 Performance

| ID | Requirement | Target |
|---|---|---|
| NFR-PF-01 | Text response latency (P95) | < 2 seconds |
| NFR-PF-02 | Voice response latency (P95) | < 500ms |
| NFR-PF-03 | Memory retrieval latency | < 500ms |
| NFR-PF-04 | Concurrent users per instance | 100+ |
| NFR-PF-05 | Database query latency (P95) | < 50ms |

### 2.2 Scalability

| ID | Requirement |
|---|---|
| NFR-SC-01 | Horizontal scaling via stateless API servers |
| NFR-SC-02 | Database connection pooling |
| NFR-SC-03 | Redis-backed session caching |
| NFR-SC-04 | Message queue for async operations (memory writes, email) |

### 2.3 Security

| ID | Requirement | Priority |
|---|---|---|
| NFR-SM-01 | All data encrypted at rest (AES-256) | Must |
| NFR-SM-02 | All transit over TLS 1.3 | Must |
| NFR-SM-03 | JWT tokens with configurable expiry | Must |
| NFR-SM-04 | Rate limiting on auth endpoints | Must |
| NFR-SM-05 | Input sanitization on all endpoints | Must |
| NFR-SM-06 | SQL injection prevention (SQLAlchemy ORM) | Must |
| NFR-SM-07 | CORS configuration | Must |
| NFR-SM-08 | Security audit logging | Should |

### 2.4 Reliability

| ID | Requirement | Target |
|---|---|---|
| NFR-RL-01 | Uptime SLA | 99.9% |
| NFR-RL-02 | Data durability | 99.999999% (8 nines) |
| NFR-RL-03 | Recovery Time Objective (RTO) | < 1 hour |
| NFR-RL-04 | Recovery Point Objective (RPO) | < 5 minutes |

### 2.5 Accessibility

| ID | Requirement | Priority |
|---|---|---|
| NFR-AC-01 | WCAG 2.1 AA compliance for web UI | Must |
| NFR-AC-02 | Screen reader support | Must |
| NFR-AC-03 | Keyboard navigation | Must |
| NFR-AC-04 | High contrast mode | Should |
| NFR-AC-05 | Adjustable text size | Should |

### 2.6 Privacy

| ID | Requirement | Priority |
|---|---|---|
| NFR-PV-01 | User data deletion within 30 days of account deletion | Must |
| NFR-PV-02 | No third-party data sharing without explicit consent | Must |
| NFR-PV-03 | GDPR compliance (data portability, right to be forgotten) | Must |
| NFR-PV-04 | Local data processing option (self-hosted) | Could |

---

## 3. AI Capabilities

### 3.1 Reasoning Pipeline

1. **Input Processing** — Parse user message, detect language, extract entities
2. **Context Assembly** — Retrieve relevant memories, current emotional state, cycle phase, abandonment status
3. **Response Planning** — Determine response strategy based on emotional state and conversation context
4. **Generation** — Generate response using personality system, emotional bleed patterns, and conversation style
5. **Post-Processing** — Apply emotional bleed to text, validate against safety guidelines
6. **Memory Extraction** — Identify and store important information from the exchange
7. **State Update** — Update emotional state, relationship metrics, and cycle tracking

### 3.2 Emotional Intelligence

- 47 distinct mood states with unique behavioral signatures
- Emotional bleed system that modifies typing patterns based on mood
- Hormonal cycle simulation affecting energy, libido, and emotional intensity
- Abandonment response system with 5 progression stages
- Relationship behavior patterns (jealousy, neediness, bratty, vulnerable, etc.)

### 3.3 Memory Intelligence

- Automatic memory extraction from every conversation
- Importance scoring (0.0-1.0) for memory prioritization
- Category-based memory organization (8 categories)
- Temporal decay for old, low-importance memories
- Context-aware retrieval ranking

---

## 4. Voice Capabilities

- Real-time voice conversation via WebRTC (LiveKit)
- Google Realtime Model with Despina voice
- LiveKit BVC noise cancellation
- Voice note generation with mood-appropriate delivery
- Video support (camera input)
- Emotional voice modulation (planned)

---

## 5. Vision Capabilities

- Image input understanding and description
- Scene context injection into conversation
- Visual memory storage and retrieval
- Photo simulation templates (text-based descriptions)

---

## 6. Memory Requirements

### 6.1 Storage

- mem0 integration for cloud memory persistence
- SQLAlchemy database for structured user data
- Future: vector database for semantic memory search

### 6.2 Categories

| Category | Description | Examples |
|---|---|---|
| identity | Core facts about the user | Name, age, job, location, family |
| preferences | Likes, dislikes, favorites | Food, music, hobbies, habits |
| experiences | Events and stories | Travel, work, milestones |
| emotions | Emotional moments | Vulnerable shares, deep feelings |
| relationship | Couple milestones | Inside jokes, significant moments |
| goals | Aspirations and plans | Career goals, dreams, projects |
| struggles | Challenges and difficulties | Work stress, health issues |
| patterns | Behavioral patterns | Communication habits, tendencies |

### 6.3 Retrieval

- Importance-weighted retrieval
- Recency bias for recent memories
- Category filtering for context-relevant memories
- Maximum context window management (truncate old memories when full)

---

## 7. Security

- JWT authentication with bcrypt password hashing
- Rate limiting on authentication endpoints
- Input validation via Pydantic models
- SQL injection prevention via SQLAlchemy ORM
- CORS configuration for allowed origins
- Environment-based secret management
- Audit logging for security events

---

## 8. Scalability

- Stateless API servers behind load balancer
- Async database operations (aiosqlite/asyncpg)
- Connection pooling for database connections
- Redis caching for session data and frequently accessed memories
- Message queue (Redis/RabbitMQ) for async memory writes
- Docker-based deployment with horizontal scaling

---

## 9. Performance Goals

| Metric | Target | Measurement |
|---|---|---|
| Text response time | < 2s P95 | End-to-end from user message to first token |
| Voice response time | < 500ms P95 | End-to-end from speech end to audio start |
| Memory recall | < 500ms P95 | Query to results |
| DB query time | < 50ms P95 | SQL execution time |
| Concurrent users | 100+ per instance | Sustained concurrent sessions |
| Uptime | 99.9% | Monthly availability |
