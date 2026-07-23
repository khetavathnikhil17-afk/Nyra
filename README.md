# Nyra — AI Voice Companion

> "She already knows."

Nyra is a voice-first AI companion built with LiveKit Agent Framework, Google Gemini Realtime, and Mem0 persistent memory. She understands context, remembers conversations, and adapts over time.

---

## Features

- **Voice Interaction** — Real-time voice conversations via LiveKit + Google Gemini Realtime
- **Persistent Memory** — Mem0-powered memory that survives across sessions
- **Emotional Intelligence** — Mood tracking, emotional valence scoring, biometric signals
- **Proactive Engine** — Context-aware nudges and ambient awareness
- **Home Automation** — Smart home control via voice commands
- **Screen Vision** — Analyzes screen content for contextual assistance
- **Voice Security** — Identity verification via voice fingerprinting
- **Scheduled Messages** — Timed notifications and reminders
- **Calendar Integration** — Google Calendar sync
- **System Control** — Open apps, check system status via voice
- **Spotify Control** — Play/pause/skip music via voice
- **Tactical Intelligence** — Weather, news, search capabilities
- **Mood Journaling** — Tracks emotional patterns over time
- **Photo Memory Album** — Simulated photo descriptions and memories
- **Milestones & Achievements** — Tracks relationship milestones
- **Culture Engine** — Cultural references and context awareness
- **Ambient Awareness** — Monitors activity and provides contextual nudges
- **Voice Clone** — Voice synthesis capabilities
- **Screen Macros** — Automated screen actions via voice
- **Telegram Bridge** — Chat via Telegram as an alternative interface

---

## Architecture

```
User (Voice/Text)
    │
    ▼
LiveKit Agent Framework
    │
    ├──▶ Google Gemini Realtime (LLM + STT + TTS)
    │
    ├──▶ Mem0 (Persistent Memory)
    │
    ├──▶ Personality Engine (7 behavioral systems)
    │     ├── Emotional Intelligence
    │     ├── Context Awareness
    │     ├── Security Layer
    │     ├── Behavioral Patterns
    │     ├── Cycle Tracking
    │     ├── Response Texture
    │     └── Mood States
    │
    ├──▶ Voice Pipeline (Silero VAD + LiveKit)
    │
    ├──▶ Safety Layer
    │     ├── Action Guard (prevents unsafe operations)
    │     ├── Constitutional Router (decision routing)
    │     └── Dependency Governor (resource management)
    │
    └──▶ Feature Modules
          ├── Vision System (screen analysis)
          ├── Home Automation (smart home control)
          ├── Calendar Integration (Google Calendar)
          ├── Mood Journaling (emotional tracking)
          ├── Tactical Intelligence (weather, search)
          ├── Ambient Awareness (contextual nudges)
          ├── Voice Security (identity verification)
          ├── Spotify Control (music management)
          ├── Photo Memory Album (photo descriptions)
          ├── Milestones & Achievements (relationship tracking)
          ├── Culture Engine (cultural references)
          ├── Scheduled Messages (timed notifications)
          ├── Voice Clone (voice synthesis)
          ├── Screen Macros (automated actions)
          └── Telegram Bridge (alternative interface)
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Agent Framework | LiveKit Agents 1.4 |
| LLM / Voice | Google Gemini Realtime |
| Memory | Mem0 + ChromaDB (local fallback) |
| VAD | Silero VAD |
| Language | Python 3.10+ |
| Fallback LLM | OpenAI GPT-4o |
| Vision | Google Generative AI |
| Home Automation | Mock Bridge (extensible to Home Assistant/Hue) |
| Safety | Action Guard + Constitutional Router |

---

## Getting Started

### Prerequisites

- Python 3.10+
- Google AI API key (Gemini) — **Required for all modes**

For **Voice Mode** (full experience):
- LiveKit Cloud account (or self-hosted server)
- Mem0 API key (optional, for persistent memory)

For **Console Mode** (text-only, no LiveKit needed):
- No additional requirements (uses Gemini directly)

### Quick Start — Console Mode (No LiveKit Required)

```bash
git clone https://github.com/khetavathnikhil17-afk/Nyra.git
cd Nyra
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt

# Create .env with at least your Google API key
cp .env.example .env
# Edit .env and add: GOOGLE_API_KEY=your_key_here

# Run in console mode
python main.py console
```

### Full Installation (Voice Mode)

```bash
git clone https://github.com/khetavathnikhil17-afk/Nyra.git
cd Nyra
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt

# For optional features (ChromaDB, Calendar, Biometrics):
pip install -r requirements-optional.txt

# Set up environment
cp .env.example .env
# Edit .env with your API keys

# Run voice agent
python main.py
```

### Voice Mode with LiveKit Playground

1. Start the agent: `python main.py`
2. Go to https://agents-playground.livekit.io
3. Enter your LiveKit credentials
4. Connect and say **"NECROMANCER"** to unlock girlfriend mode

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `LIVEKIT_URL` | Voice mode | LiveKit server URL |
| `LIVEKIT_API_KEY` | Voice mode | LiveKit API key |
| `LIVEKIT_API_SECRET` | Voice mode | LiveKit API secret |
| `GOOGLE_API_KEY` | Yes | Google AI (Gemini) API key |
| `MEM0_API_KEY` | No | Mem0 API key for persistent memory |
| `OPENAI_API_KEY` | No | OpenAI key for fallback LLM |
| `OPENWEATHER_API_KEY` | No | Weather tool API key |
| `SENDER_EMAIL` | No | Gmail address for email tool |
| `SENDER_PASSWORD` | No | Gmail app password |
| `USER_NAME` | No | User's name (default: "Nikhil") |
| `SECRET_CODE_NAME` | No | Verification code (default: "NECROMANCER") |
| `VOICE_MODEL` | No | Voice model name (default: "Aoede") |
| `TEMPERATURE` | No | LLM temperature (default: 0.8) |
| `VIDEO_ENABLED` | No | Enable video features (default: true) |
| `NYRA_MODE` | No | Set to "console" for text-only mode |

---

## Project Structure

```
Nyra/
├── main.py                     # Entry point
├── nyra_launch.py              # Constitutional routing for actions
├── config/
│   ├── __init__.py
│   └── settings.py             # Voice configs, feature flags
├── core/
│   ├── __init__.py
│   ├── agent.py                # Main voice agent (LiveKit + Gemini)
│   ├── prompts.py              # Personality engine & system prompts (3500+ lines)
│   ├── memory.py               # Memory management
│   ├── handlers.py             # Command handlers
│   ├── decision_loop.py        # Executive decision loop
│   ├── constitutional_router.py # Decision routing
│   ├── action_guard.py         # Safety layer for actions
│   └── dependency_governor.py  # Resource management
├── features/
│   ├── __init__.py
│   ├── ambient_awareness.py    # Contextual activity monitoring
│   ├── calendar_integration.py # Google Calendar sync
│   ├── continuous_vision.py    # Background screen analysis
│   ├── culture_engine.py       # Cultural references
│   ├── home_automation.py      # Smart home control
│   ├── integrations.py         # Health data integration
│   ├── local_memory.py         # ChromaDB local memory
│   ├── milestones.py           # Relationship milestones
│   ├── mood_journaling.py      # Emotional pattern tracking
│   ├── nyra_telegram.py        # Telegram bridge
│   ├── photo_memory_album.py   # Photo descriptions
│   ├── proactive_engine.py     # Context-aware nudges
│   ├── scheduled_messages.py   # Timed notifications
│   ├── screen_macros.py        # Automated screen actions
│   ├── senses.py               # Audio/biometric sensing
│   ├── spotify_control.py      # Music management
│   ├── system_control.py       # OS-level commands
│   ├── tactical_intelligence.py # Weather, search, news
│   ├── tray_manager.py         # System tray integration
│   ├── vision_camera.py        # Camera integration
│   ├── vision_system.py        # Screen capture & analysis
│   ├── voice_clone.py          # Voice synthesis
│   ├── voice_fingerprint.py    # Voice identity verification
│   ├── voice_processing.py     # Audio processing
│   ├── voice_security.py       # Authentication & modes
│   ├── voice_system_control.py # Voice-activated system commands
│   └── wake_word.py            # Wake word detection
├── utils/
│   ├── __init__.py
│   └── tools.py                # Weather, web search, email
├── voice/
│   └── constitutional_pipeline.py # Voice pipeline
├── scratch/                    # Development/testing scripts
├── data/                       # Session data, caches
├── logs/                       # Application logs
├── requirements.txt            # Core dependencies
├── requirements-optional.txt   # Optional feature dependencies
├── .env.example                # Environment template
└── README.md                   # This file
```

---

## How It Works

1. **Connection** — Nyra connects to a LiveKit room and starts listening
2. **Voice Processing** — Silero VAD detects speech, Gemini handles STT + LLM + TTS
3. **Memory** — Conversations are stored in Mem0 for cross-session persistence
4. **Personality** — 7 behavioral systems shape responses (emotion, context, security, etc.)
5. **Safety** — Action Guard and Constitutional Router prevent unsafe operations
6. **Features** — Voice commands trigger vision, home automation, calendar, etc.

---

## Security Features

- **Voice Fingerprinting** — Verifies identity through voice patterns
- **Verification Code** — Requires secret code to unlock full features
- **Conversation Modes** — Unverified, verified, and trusted modes
- **Action Guard** — Prevents dangerous system operations
- **Constitutional Router** — Routes decisions through safety checks

---

## Personality System

Nyra's personality is driven by 7 behavioral systems:

1. **Emotional Intelligence** — Tracks mood, emotional weight, and valence
2. **Context Awareness** — Time of day, day of week, conversation history
3. **Security Layer** — Verification status affects response style
4. **Behavioral Patterns** — Jealousy, neediness, playfulness, sadness
5. **Cycle Tracking** — Mood variations over time
6. **Response Texture** — Varies length, tone, and style based on context
7. **Mood States** — 47 distinct mood states affecting behavior

---

## License

Private — All rights reserved.
