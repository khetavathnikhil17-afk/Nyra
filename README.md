# Nyra — Voice-First AI Companion

A full-stack AI platform combining a Python backend (FastAPI), a React frontend (Next.js 15), real-time voice interaction (LiveKit + Gemini), a 45-module cognitive architecture, 6 built-in agent skills, a 16-module security framework, and production deployment infrastructure (Docker, Kubernetes, Helm, Terraform).

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Frontend (Next.js 15)                  │
│  React 19 · TypeScript · Tailwind CSS · LiveKit UI      │
├─────────────────────────────────────────────────────────┤
│                   REST API (FastAPI)                      │
│  36 endpoints · JWT auth · CSRF · Rate limiting          │
├─────────────────────────────────────────────────────────┤
│                Cognitive Architecture (45 modules)        │
│  Context Engine · Emotion Engine · Goal Engine            │
│  Memory Graph · Reasoning · Reflection · Personality      │
├─────────────────────────────────────────────────────────┤
│              Agent Skills (6 built-in)                    │
│  Weather · Web Search · News · Calculator · Email · Terminal │
├─────────────────────────────────────────────────────────┤
│              Security Framework (16 modules)              │
│  JWT · RBAC · CSRF · Rate Limiting · Threat Detection     │
│  Encryption · Session Mgmt · Audit Logging · Privacy      │
├─────────────────────────────────────────────────────────┤
│              Voice Layer (LiveKit + Gemini)               │
│  Real-time voice · STT/TTS · Voice cloning               │
├─────────────────────────────────────────────────────────┤
│              Database (SQLAlchemy + PostgreSQL)            │
│  12 models · Alembic migrations · Async                   │
└─────────────────────────────────────────────────────────┘
```

## Key Capabilities

- **Voice-first interaction** — Real-time voice conversations via LiveKit with Google Gemini
- **Cognitive architecture** — 45-module brain system with context tracking, emotion forecasting, goal management, memory graphs, and adaptive personality
- **6 agent skills** — Weather, web search, news, calculator, email, and terminal execution
- **16-module security** — JWT authentication, RBAC, CSRF protection, rate limiting, threat detection, encryption, session management, and audit logging
- **Production infrastructure** — Docker multi-stage builds, Kubernetes manifests, Helm charts, and Terraform configuration

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.10+, FastAPI, SQLAlchemy, Alembic |
| Frontend | Next.js 15, React 19, TypeScript 5, Tailwind CSS |
| Voice | LiveKit Agents, Google Gemini Realtime, ElevenLabs |
| Database | PostgreSQL (prod), SQLite (dev), Redis (cache) |
| AI/Memory | Mem0, ChromaDB, LangChain |
| Auth | JWT (access + refresh tokens), bcrypt, CSRF tokens |
| Infrastructure | Docker, Kubernetes, Helm, Terraform, NGINX |
| Monitoring | Prometheus, Grafana, OpenTelemetry, Sentry |

## Project Structure

```
Nyra/
├── api/                    # FastAPI routes (9 route modules)
│   └── routes/            # auth, admin, agents, brain, health, memory, metrics, personality, voice
├── brain/                  # Cognitive architecture (45 modules)
│   ├── orchestrator.py     # Main brain orchestrator
│   ├── context_engine.py   # Context tracking and management
│   ├── emotion_forecaster.py  # Emotion prediction
│   ├── goal_engine.py      # Goal management and tracking
│   ├── memory_graph.py     # Graph-based memory system
│   ├── reasoning_engine.py # Logical reasoning
│   ├── reflection_engine.py # Self-reflection
│   └── ...                 # 38 more cognitive modules
├── security/               # Security framework (16 modules)
│   ├── auth_manager.py     # Authentication
│   ├── rbac.py             # Role-based access control
│   ├── token_manager.py    # JWT token management
│   ├── rate_limiter.py     # Rate limiting
│   ├── threat_detection.py # Threat detection
│   ├── encryption.py       # Encryption utilities
│   └── ...                 # 10 more security modules
├── skills/                 # Agent skill system
│   └── builtin/           # 6 built-in skills
│       ├── weather_skill.py
│       ├── web_search_skill.py
│       ├── news_skill.py
│       ├── calculator_skill.py
│       ├── email_skill.py
│       └── terminal_skill.py
├── database/               # SQLAlchemy models (12 models)
├── services/               # Business logic services
├── emotion/                # Emotion engine
├── personality/            # Personality engine
├── memory/                 # Memory management
├── learning/               # Adaptive learning
├── voice/                  # Voice processing pipeline
├── vision/                 # Vision system
├── frontend/               # Next.js 15 frontend
│   ├── app/               # App Router pages (17 pages)
│   ├── components/        # React components (96 components)
│   ├── hooks/             # Custom React hooks
│   ├── lib/               # Utilities and API client
│   └── types/             # TypeScript types
├── tests/                  # Test suite (136 tests)
├── k8s/                    # Kubernetes manifests
├── helm/                   # Helm charts
├── terraform/              # Terraform configuration
├── docker-compose.yml      # Development Docker Compose
├── docker-compose.prod.yml # Production Docker Compose
├── Dockerfile              # Multi-stage Docker build
├── alembic/                # Database migrations
├── requirements.txt        # Python dependencies
└── pyproject.toml          # Project configuration
```

## REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe |
| POST | `/auth/register` | Register user |
| POST | `/auth/login` | Login |
| POST | `/auth/refresh` | Refresh JWT |
| POST | `/auth/logout` | Logout |
| POST | `/auth/csrf-token` | Get CSRF token |
| GET | `/auth/me` | Get current user |
| GET | `/api/v1/agents` | List agents |
| POST | `/api/v1/agents` | Create agent |
| GET | `/api/v1/agents/{id}` | Get agent |
| DELETE | `/api/v1/agents/{id}` | Delete agent |
| GET | `/api/v1/brain/status` | Brain status |
| GET | `/api/v1/brain/context` | Get context |
| GET | `/api/v1/memory` | List memories |
| POST | `/api/v1/memory` | Add memory |
| DELETE | `/api/v1/memory/{id}` | Delete memory |
| GET | `/api/v1/voice/sessions` | List voice sessions |
| POST | `/api/v1/voice/sessions` | Create voice session |
| GET | `/api/v1/personality/profile` | Get personality profile |
| GET | `/admin/health` | Admin health check |
| GET | `/admin/metrics` | System metrics |
| GET | `/admin/users` | List users |
| GET | `/admin/users/stats` | User statistics |
| GET | `/admin/analytics` | Analytics |
| GET | `/admin/audit` | Audit logs |
| GET | `/admin/feature-flags` | Feature flags |
| POST | `/admin/feature-flags` | Create feature flag |
| PUT | `/admin/feature-flags/{key}` | Update feature flag |
| GET | `/admin/diagnostics` | Diagnostics |
| GET | `/admin/performance` | Performance metrics |
| GET | `/admin/jobs` | Background jobs |
| GET | `/metrics` | Prometheus metrics |
| GET | `/metrics/performance` | Performance metrics |

**Total: 36 REST endpoints**

## SQLAlchemy Models (12)

1. `UserModel` — User accounts
2. `UserProfileModel` — User profiles
3. `UserSettingsModel` — User settings
4. `UserSessionModel` — Active sessions
5. `ConversationModel` — Conversations
6. `ConversationMessageModel` — Messages
7. `FileUploadModel` — File uploads
8. `NotificationModel` — Notifications
9. `FeatureFlagModel` — Feature flags
10. `AuditLogModel` — Audit logs
11. `AnalyticsEventModel` — Analytics events
12. `BackgroundJobModel` — Background jobs

## Security Framework (16 modules)

| Module | Purpose |
|--------|---------|
| `auth_manager.py` | Authentication management |
| `token_manager.py` | JWT token creation/verification |
| `rbac.py` | Role-based access control |
| `rate_limiter.py` | API rate limiting |
| `threat_detection.py` | Threat detection and response |
| `encryption.py` | Data encryption utilities |
| `session_manager.py` | Session lifecycle management |
| `security_headers.py` | HTTP security headers |
| `audit_logger.py` | Audit trail logging |
| `permissions.py` | Permission management |
| `privacy_manager.py` | Privacy controls |
| `consent_manager.py` | Consent management |
| `secret_manager.py` | Secret management |
| `redis_store.py` | Redis-backed storage |
| `interfaces.py` | Security interfaces |
| `__init__.py` | Package init |

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL (production) or SQLite (development)

### Backend

```bash
# Install dependencies
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env

# Run database migrations
alembic upgrade head

# Start the server
python agent.py
```

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

### Docker

```bash
# Development
docker compose up -d

# Production
docker compose -f docker-compose.prod.yml up -d
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/test_auth.py
```

## Environment Variables

See `.env.example` for all available configuration options.

| Variable | Description | Required |
|----------|-------------|----------|
| `SECRET_KEY` | JWT signing secret | Yes |
| `DATABASE_URL` | Database connection string | Yes |
| `LIVEKIT_URL` | LiveKit server URL | Yes |
| `LIVEKIT_API_KEY` | LiveKit API key | Yes |
| `LIVEKIT_API_SECRET` | LiveKit API secret | Yes |
| `GOOGLE_API_KEY` | Google Gemini API key | Yes |
| `MEM0_API_KEY` | Mem0 API key | No |
| `REDIS_URL` | Redis URL | No |

## Development Status

- Backend API: Production-ready
- Frontend: Production-ready
- Voice integration: Active development
- Cognitive architecture: Active development
- Security framework: Production-ready
- Infrastructure: Production-ready
