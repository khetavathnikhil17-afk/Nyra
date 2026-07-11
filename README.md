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

---

## Architecture

```
User (Voice)
    │
    ▼
LiveKit Agent Framework
    │
    ├──▶ Google Gemini Realtime (LLM + STT + TTS)
    │
    ├──▶ Mem0 (Persistent Memory)
    │
    ├──▶ Personality Engine (7 behavioral systems)
    │
    ├──▶ Voice Pipeline (Silero VAD + LiveKit)
    │
    └──▶ Feature Modules
         ├── Vision System
         ├── Home Automation
         ├── Calendar Integration
         ├── Mood Journaling
         ├── Tactical Intelligence
         └── Ambient Awareness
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
| Fallback LLM | OpenAI GPT-4o / Ollama Llama 3 |

---

## Getting Started

### Prerequisites

- Python 3.10+
- LiveKit Cloud account (or self-hosted server)
- Google AI API key (Gemini)
- Mem0 API key (optional, for persistent memory)

### Installation

```bash
git clone https://github.com/khetavathnikhil17-afk/Nyra.git
cd Nyra
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

### Environment Setup

Copy the example environment file and fill in your keys:

```bash
cp .env.example .env
```

### Running

```bash
python main.py
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `LIVEKIT_URL` | Yes | LiveKit server URL |
| `LIVEKIT_API_KEY` | Yes | LiveKit API key |
| `LIVEKIT_API_SECRET` | Yes | LiveKit API secret |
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

---

## Project Structure

```
Nyra/
├── main.py                 # Entry point
├── config/
│   └── settings.py         # Voice configs, feature flags
├── core/
│   ├── agent.py            # Main voice agent (LiveKit + Gemini)
│   ├── prompts.py          # Personality engine & system prompts
│   ├── memory.py           # Memory management
│   ├── handlers.py         # Command handlers
│   └── decision_loop.py    # Behavioral decision loop
├── features/
│   ├── vision_system.py    # Screen analysis
│   ├── home_automation.py  # Smart home control
│   ├── calendar_integration.py
│   ├── mood_journaling.py
│   ├── proactive_engine.py
│   ├── voice_security.py   # Voice fingerprinting
│   ├── local_memory.py     # ChromaDB local memory
│   └── ...
├── utils/
│   └── tools.py            # Weather, web search, email
├── voice/
│   └── constitutional_pipeline.py
├── data/                   # Session data, caches
└── requirements.txt
```

---

## How It Works

1. **Connection** — Nyra connects to a LiveKit room and starts listening
2. **Voice Processing** — Silero VAD detects speech, Gemini handles STT + LLM + TTS
3. **Memory** — Conversations are stored in Mem0 for cross-session persistence
4. **Personality** — 7 behavioral systems shape responses (emotion, context, security, etc.)
5. **Features** — Voice commands trigger vision, home automation, calendar, etc.

---

## License

Private — All rights reserved.
