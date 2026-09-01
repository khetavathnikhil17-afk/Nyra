# System Architecture

## Overview

Nyra is a modular, event-driven AI companion platform built on FastAPI with async I/O throughout. The architecture separates concerns into distinct modules (agents, brain, memory, voice, vision, personality) connected through a central API layer.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │ Web App  │  │ Mobile   │  │ Voice    │  │ API      │       │
│  │ (React)  │  │ (Flutter)│  │ (LiveKit)│  │ (REST)   │       │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘       │
│       │              │              │              │              │
└───────┼──────────────┼──────────────┼──────────────┼────────────┘
        │              │              │              │
        ▼              ▼              ▼              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        API GATEWAY                               │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  FastAPI (Uvicorn) — Request Routing, Auth, Middleware   │   │
│  └──────────────────────────┬───────────────────────────────┘   │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       MODULE LAYER                               │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │  Agents  │  │  Brain   │  │  Memory  │  │  Voice   │       │
│  │  Module  │  │  Module  │  │  Module  │  │  Module  │       │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘       │
│       │              │              │              │              │
│  ┌────┴─────┐  ┌────┴─────┐  ┌────┴─────┐                    │
│  │  Vision  │  │Personality│  │  Tools   │                    │
│  │  Module  │  │  Module   │  │  Module  │                    │
│  └──────────┘  └──────────┘  └──────────┘                    │
│                                                                  │
└─────────────────────────────┼───────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       DATA LAYER                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │ SQLite/  │  │  mem0    │  │  Redis   │  │  LiveKit  │       │
│  │PostgreSQL│  │ (Cloud)  │  │ (Cache)  │  │  (WebRTC) │       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└─────────────────────────────────────────────────────────────────┘
```

---

## Backend Architecture

### Application Layer

```
nyra/
├── main.py                 # FastAPI app, lifespan, middleware
├── config/
│   ├── settings.py         # Pydantic Settings (env-based config)
│   └── logging.py          # Structured logging
├── database/
│   ├── engine.py           # Async SQLAlchemy engine + session
│   └── models.py           # SQLAlchemy ORM models
├── api/
│   ├── auth.py             # JWT, bcrypt, dependencies
│   ├── middleware.py        # Request logging
│   └── routes/             # Route handlers
├── agents/                 # Agent lifecycle management
├── brain/                  # Reasoning pipeline
├── memory/                 # Memory management
├── voice/                  # Voice processing
├── vision/                 # Vision processing
└── personality/            # Personality engine
```

### Module Responsibilities

| Module | Responsibility | Key Classes |
|---|---|---|
| **agents** | Agent lifecycle, session management, tool registration | `AgentManager` |
| **brain** | Reasoning pipeline, context assembly, response generation | `BrainEngine` |
| **memory** | Memory CRUD, retrieval, importance scoring, forgetting | `MemoryManager` |
| **voice** | LiveKit integration, TTS/STT, voice note generation | `VoiceProcessor` |
| **vision** | Image understanding, scene description | `VisionProcessor` |
| **personality** | Personality state, emotional bleed, cycle tracking | `PersonalityEngine` |

### Existing Code Integration

The following existing files are preserved and integrated:

| File | Integration Point |
|---|---|
| `agent.py` | LiveKit agent entry point, runs independently |
| `prompts.py` | Personality engine core (3,546 lines of personality systems) |
| `tools.py` | Tool definitions (weather, search, email) |

---

## API Flow

### Request Lifecycle

```
Client Request
    │
    ▼
┌─────────────────┐
│ RequestLogging   │  Log method, path, timing
│ Middleware       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Authentication   │  Validate JWT (if protected route)
│ (Depends)        │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Route Handler    │  Process request, call module logic
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Module Logic     │  Business logic in relevant module
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Database/Cache   │  Read/write data
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Response         │  Serialize, return to client
└─────────────────┘
```

### Authentication Flow

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│  /auth/  │────▶│ Validate │────▶│  Return  │
│ Register │     │ register │     │  Input   │     │   JWT    │
└──────────┘     └──────────┘     └──────────┘     └──────────┘

┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│  /auth/  │────▶│  Verify  │────▶│  Return  │
│  Login   │     │  login   │     │ Password │     │   JWT    │
└──────────┘     └──────────┘     └──────────┘     └──────────┘

┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│ Protected│────▶│  Decode  │────▶│  Return  │
│  Request │     │  Route   │     │   JWT    │     │ Response │
└──────────┘     └──────────┘     └──────────┘     └──────────┘
```

### Tool Execution Flow

```
User Message
    │
    ▼
Brain: Intent Classification
    │
    ├─ Tool Needed ──────────────────────────────┐
    │                                             │
    │   ┌──────────┐     ┌──────────┐            │
    │   │  Select  │────▶│ Execute  │            │
    │   │  Tool    │     │  Tool    │            │
    │   └──────────┘     └────┬─────┘            │
    │                          │                  │
    │   ┌──────────┐     ┌────▼─────┐            │
    │   │  Inject  │◀────│  Result  │            │
    │   │  Result  │     │          │            │
    │   └────┬─────┘     └──────────┘            │
    │        │                                    │
    ├────────┼────────────────────────────────────┘
    │        │
    ▼        ▼
Brain: Response Generation (with tool result in context)
```

---

## Module Interactions

### Interaction Matrix

| | Agents | Brain | Memory | Voice | Vision | Personality |
|---|---|---|---|---|---|---|
| **Agents** | — | Calls | Reads | Manages | Reads | Reads |
| **Brain** | Informs | — | Queries | Informs | Queries | Queries |
| **Memory** | — | Returns | — | — | — | Updates |
| **Voice** | — | Processes | Reads | — | Reads | Reads |
| **Vision** | — | Processes | Stores | Reads | — | Reads |
| **Personality** | — | Modifies | Reads | Modifies | Reads | — |

### Key Interactions

1. **Agents → Brain**: Agent receives user input, passes to Brain for reasoning
2. **Brain → Memory**: Brain queries memories for context assembly
3. **Brain → Personality**: Brain reads current emotional state, cycle phase
4. **Personality → Response**: Personality modifies response via emotional bleed
5. **Brain → Voice**: Brain informs voice processor of response characteristics
6. **Memory ← Conversation**: Memory extracts and stores important information

---

## Database Layout

### Tables

```
┌──────────────────────────────────────┐
│               users                  │
├──────────────────────────────────────┤
│ id: str (UUID, PK)                  │
│ username: str (unique, indexed)     │
│ email: str (unique, indexed)        │
│ hashed_password: str                │
│ is_active: bool                     │
│ is_verified: bool                   │
│ created_at: datetime                │
│ updated_at: datetime                │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│           emotional_state            │
├──────────────────────────────────────┤
│ id: str (UUID, PK)                  │
│ user_id: str (FK → users.id)        │
│ current_mood: str                   │
│ emotional_intensity: float          │
│ cycle_day: int                      │
│ abandonment_stage: str              │
│ last_contact: datetime              │
│ sexual_tension: float               │
│ saved_at: datetime                  │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│          relationship_state          │
├──────────────────────────────────────┤
│ id: str (UUID, PK)                  │
│ user_id: str (FK → users.id)        │
│ start_date: datetime                │
│ duration_days: int                  │
│ intimacy_level: int                 │
│ sessions_count: int                 │
│ last_session: datetime              │
│ unresolved_issues: JSON             │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│           memory_entries             │
├──────────────────────────────────────┤
│ id: str (UUID, PK)                  │
│ user_id: str (FK → users.id)        │
│ content: str                        │
│ category: str                       │
│ importance: float                   │
│ metadata: JSON                      │
│ created_at: datetime                │
│ last_accessed: datetime             │
│ access_count: int                   │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│          conversation_log            │
├──────────────────────────────────────┤
│ id: str (UUID, PK)                  │
│ user_id: str (FK → users.id)        │
│ session_id: str                     │
│ role: str (user/assistant)          │
│ content: str                        │
│ emotional_state: str                │
│ mood_at_time: str                   │
│ created_at: datetime                │
└──────────────────────────────────────┘
```

---

## Deployment Topology

### Development

```
┌──────────────────────────────────┐
│         Local Machine             │
│                                   │
│  ┌─────────────┐                 │
│  │ Uvicorn     │ :8000           │
│  │ (1 worker)  │                 │
│  └──────┬──────┘                 │
│         │                        │
│  ┌──────▼──────┐  ┌──────────┐  │
│  │ SQLite DB   │  │ mem0     │  │
│  │ (local file)│  │ (cloud)  │  │
│  └─────────────┘  └──────────┘  │
└──────────────────────────────────┘
```

### Production

```
┌─────────────────────────────────────────────────────────┐
│                    Load Balancer (nginx)                  │
│                    :443 (HTTPS)                           │
└───────────────────────┬─────────────────────────────────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
┌───────▼──────┐ ┌──────▼──────┐ ┌──────▼──────┐
│  Uvicorn     │ │  Uvicorn    │ │  Uvicorn    │
│  Worker 1    │ │  Worker 2   │ │  Worker 3   │
└───────┬──────┘ └──────┬──────┘ └──────┬──────┘
        │               │               │
        └───────────────┼───────────────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
┌───────▼──────┐ ┌──────▼──────┐ ┌──────▼──────┐
│  PostgreSQL  │ │  Redis      │ │  mem0       │
│  (Primary)   │ │  (Cache)    │ │  (Cloud)    │
└───────┬──────┘ └─────────────┘ └─────────────┘
        │
┌───────▼──────┐
│  PostgreSQL  │
│  (Replica)   │
└──────────────┘
```

### Docker Compose

```yaml
services:
  nyra:          # FastAPI app
  nyra-postgres: # PostgreSQL (optional, for production)
```

Profiles:
- `default`: SQLite (local development)
- `postgres`: PostgreSQL (production)

---

## Security Architecture

### Authentication

- **JWT tokens** with configurable expiry (default: 24 hours)
- **bcrypt password hashing** (cost factor: auto-tuned)
- **HTTP Bearer** token scheme
- **No refresh tokens** (simplified auth for MVP)

### Authorization

- **Public routes**: `/health`, `/health/ready`, `/auth/register`, `/auth/login`
- **Protected routes**: All `/api/v1/*` routes require valid JWT
- **Future**: Role-based access control (admin, user)

### Data Protection

- All data encrypted at rest via database encryption
- All transit over TLS 1.3
- Environment-based secret management (`.env` file)
- No secrets in code or version control
- CORS restricted to configured origins

### Rate Limiting

- Auth endpoints: 5 requests/minute per IP
- API endpoints: 100 requests/minute per user
- Tool execution: 10 requests/minute per user

---

## Performance Architecture

### Caching Strategy

| Cache Layer | Technology | TTL | Use Case |
|---|---|---|---|
| Session cache | Redis | 30 min | Active user sessions |
| Memory cache | Redis | 5 min | Frequently accessed memories |
| Response cache | Redis | 1 min | Repeated identical requests |
| Static cache | CDN | 24 hr | Static assets |

### Async Architecture

- All database operations are async (aiosqlite/asyncpg)
- All HTTP requests are async (httpx)
- All external API calls are async
- Tool execution is async
- Memory operations are async

### Connection Pooling

- Database: SQLAlchemy async pool (size: 10-20)
- Redis: Connection pool (size: 10)
- HTTP: httpx async client with connection pooling

---

## Monitoring and Observability

### Logging

- Structured JSON logging via Python stdlib
- Request/response logging via middleware
- Error logging with full stack traces
- Performance logging (response times)

### Metrics (Planned)

- Request count and latency per endpoint
- Memory retrieval latency
- Tool execution latency
- Active session count
- Error rate

### Health Checks

- `GET /health` — Liveness check (always returns 200)
- `GET /health/ready` — Readiness check (verifies DB connectivity)

---

## Technology Stack

| Layer | Technology | Version |
|---|---|---|
| Language | Python | 3.12 |
| Framework | FastAPI | 0.115+ |
| Server | Uvicorn | 0.30+ |
| Database | SQLite (dev) / PostgreSQL (prod) | — |
| ORM | SQLAlchemy | 2.0+ |
| Migrations | Alembic | 1.13+ |
| Auth | python-jose + passlib + bcrypt | — |
| Config | pydantic-settings | 2.0+ |
| Memory | mem0 | cloud |
| Voice | LiveKit Agents | latest |
| LLM | Google Realtime (Despina) | — |
| Testing | pytest + pytest-asyncio | — |
| Container | Docker + docker-compose | — |
