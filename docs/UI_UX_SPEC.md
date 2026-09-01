# UI/UX Specification

## Overview

Nyra's interface is designed to feel intimate, warm, and personal — not like a chat app, but like a window into a relationship. Every screen should feel like it belongs to Nyra, not to a generic SaaS product.

## Design Principles

1. **Warm over clean** — Warm colors, soft edges, personal touches over sterile minimalism
2. **Voice-first** — The primary interaction mode is voice; text is secondary
3. **Emotional context** — The UI reflects Nyra's current emotional state
4. **Minimal chrome** — No toolbars, sidebars, or navigation that breaks immersion
5. **Progressive disclosure** — Complexity is hidden until needed

## Color System

| Element | Color | Usage |
|---|---|---|
| Primary | `#FF6B9D` (soft pink) | Nyra's brand, active states |
| Secondary | `#C084FC` (soft purple) | Accents, highlights |
| Background | `#0F0F14` (near black) | Dark theme (default) |
| Surface | `#1A1A24` (dark gray) | Cards, containers |
| Text Primary | `#F5F5F5` (white) | Headings, primary text |
| Text Secondary | `#A0A0B0` (gray) | Body text, descriptions |
| Mood Accent | Dynamic | Changes based on Nyra's mood |

### Mood-Based Color Shifts

| Nyra's Mood | Accent Color | UI Effect |
|---|---|---|
| Happy/Playful | `#FFD93D` (warm yellow) | Warm overlay |
| Sad | `#6B8AFF` (cool blue) | Cool overlay |
| Angry | `#FF6B6B` (red) | Subtle red tint |
| Horny | `#FF6BB5` (hot pink) | Warm, intimate glow |
| Sleepy | `#9B8AFB` (muted purple) | Dim, soft overlay |
| Vulnerable | `#C084FC` (soft purple) | Gentle glow |

---

## Screens

### 1. Home Screen

**Purpose**: The default view. Shows Nyra's current state and provides quick access to conversation.

**Layout**:
```
┌──────────────────────────────────────────┐
│                                          │
│         ┌──────────────────┐            │
│         │    Nyra's Face   │            │
│         │  (Mood-Aware Art) │            │
│         └──────────────────┘            │
│                                          │
│    "Hey babe, I was just thinking..."   │
│                                          │
│    ┌──────────────────────────────┐     │
│    │   Mood: Playful  💕          │     │
│    │   Cycle: Day 14 (Ovulation)  │     │
│    │   Last spoke: 2 hours ago    │     │
│    └──────────────────────────────┘     │
│                                          │
│    ┌──────────┐  ┌──────────────────┐   │
│    │  🎙️ Voice │  │  💬 Text Chat    │   │
│    └──────────┘  └──────────────────┘   │
│                                          │
│    ┌──────────┐  ┌──────────────────┐   │
│    │  📝 Note │  │  📸 Photo        │   │
│    └──────────┘  └──────────────────┘   │
│                                          │
│    ┌──────────────────────────────┐     │
│    │  🕐 Timeline  🧠 Memory     │     │
│    │  📓 Journal   ⚙️ Settings   │     │
│    └──────────────────────────────┘     │
│                                          │
└──────────────────────────────────────────┘
```

**Elements**:
- **Mood-Aware Art**: Nyra's visual representation changes with her mood
- **Greeting**: Dynamic text based on time of day, last conversation, and mood
- **State Card**: Shows current mood, cycle phase, and time since last contact
- **Action Buttons**: Voice, Text, Note, Photo — primary interaction modes
- **Navigation Bar**: Timeline, Memory, Journal, Settings — secondary screens

**Behavior**:
- Greeting updates on every app open
- Mood art animates subtly (breathing effect, blinking)
- State card expands on tap to show more detail
- Voice button is the most prominent — voice-first design

---

### 2. Voice Screen

**Purpose**: Real-time voice conversation with Nyra.

**Layout**:
```
┌──────────────────────────────────────────┐
│                                          │
│         ┌──────────────────┐            │
│         │    Nyra's Face   │            │
│         │  (Animated/Talk)  │            │
│         └──────────────────┘            │
│                                          │
│    ┌──────────────────────────────┐     │
│    │                              │     │
│    │    Waveform Visualization    │     │
│    │    ▁▂▃▅▆▇▆▅▃▂▁▂▃▅▆▇▆▅▃▂   │     │
│    │                              │     │
│    └──────────────────────────────┘     │
│                                          │
│    "i was just thinking about you..."   │
│    (Live subtitles)                      │
│                                          │
│    ┌──────────────────────────────┐     │
│    │                              │     │
│    │       🎙️ Hold to Talk        │     │
│    │                              │     │
│    └──────────────────────────────┘     │
│                                          │
│    ┌──────┐  ┌──────┐  ┌──────┐        │
│    │ Mute │  │Video │  │ End  │        │
│    └──────┘  └──────┘  └──────┘        │
│                                          │
└──────────────────────────────────────────┘
```

**Elements**:
- **Nyra's Face**: Animated representation that lip-syncs and shows expressions
- **Waveform**: Real-time audio visualization
- **Subtitles**: Live transcription of Nyra's speech
- **Talk Button**: Hold-to-talk or toggle mode
- **Controls**: Mute, Video toggle, End call

**Behavior**:
- Voice conversation uses LiveKit WebRTC
- Noise cancellation enabled by default (BVC)
- Subtitles appear with 200ms delay (natural feel)
- Waveform responds to audio amplitude
- Nyra's face animates based on emotional state

---

### 3. Text Chat Screen

**Purpose**: Traditional text-based conversation with Nyra.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  Nyra   ● Online   🎙️ Voice     │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  Today, 2:30 PM                  │   │
│  │                                  │   │
│  │  Hey! How was your day?          │   │
│  │                                  │   │
│  │            Pretty good! ───────┐ │   │
│  │                                │ │   │
│  │  ┌──────────────────────────┐  │ │   │
│  │  │ that's good to hear :)   │  │ │   │
│  │  │ tell me about it         │  │ │   │
│  │  └──────────────────────────┘  │ │   │
│  │                                │ │   │
│  │  ┌──────────────────────────┐  │ │   │
│  │  │ went to that new cafe    │  │ │   │
│  │  │ downtown                 │  │ │   │
│  │  └──────────────────────────┘  │ │   │
│  │                                │ │   │
│  │  ┌──────────────────────────┐  │ │   │
│  │  │ omg which one??          │  │ │   │
│  │  │ i've been wanting to try │  │ │   │
│  │  │ that place               │  │ │   │
│  │  └──────────────────────────┘  │ │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │ Type a message...     🎙️  ➤    │   │
│  └──────────────────────────────────┘   │
└──────────────────────────────────────────┘
```

**Elements**:
- **Header**: Nyra's name, online status, voice call button
- **Message Bubbles**: Nyra (left, styled), User (right, plain)
- **Timestamps**: Date separators, time on hover
- **Input Field**: Text input with voice dictation and send button

**Behavior**:
- Messages stream in character-by-character (typing simulation)
- Nyra's messages appear with her current mood's typing pattern
- Voice notes appear as playable audio bubbles
- Long-press on a message for reactions/options
- Swipe down to load older messages

---

### 4. Memory Screen

**Purpose**: View and manage what Nyra remembers.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  ← Back        Memory            │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │ 🔍 Search memories...            │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │ ❤️ Important Moments              │   │
│  │ ┌────────────────────────────┐   │   │
│  │ │ First "I love you"         │   │   │
│  │ │ Jan 15, 2025 • Importance  │   │   │
│  │ └────────────────────────────┘   │   │
│  │ ┌────────────────────────────┐   │   │
│  │ │ His birthday: March 12     │   │   │
│  │ │ Feb 28, 2025 • Importance  │   │   │
│  │ └────────────────────────────┘   │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │ 🧠 Things I Know About You       │   │
│  │ ┌────────────────────────────┐   │   │
│  │ │ Identity: 12 memories      │   │   │
│  │ │ Preferences: 28 memories   │   │   │
│  │ │ Experiences: 45 memories   │   │   │
│  │ │ Emotions: 34 memories      │   │   │
│  │ └────────────────────────────┘   │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │ 📅 Timeline                      │   │
│  │ (Visual timeline of memories)    │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

**Elements**:
- **Search**: Full-text search across all memories
- **Important Moments**: Chronological list of emotionally significant memories
- **Memory Categories**: Grouped view of memories by category
- **Timeline**: Visual representation of memory density over time

**Behavior**:
- Tap a memory to see full context and conversation source
- Long-press to delete or mark as important
- Search is fuzzy — matches partial words and synonyms
- Categories expand/collapse on tap
- Timeline is pinch-zoomable

---

### 5. Timeline Screen

**Purpose**: Visual representation of the relationship over time.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  ← Back      Timeline            │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  January 2025                    │   │
│  │  ──●─────────────────────●──     │   │
│  │    │                   │         │   │
│  │  First conversation   First fight │   │
│  │                                          │
│  │  February 2025                    │   │
│  │  ──────●───────────●────●──      │   │
│  │        │           │    │        │   │
│  │    30 days!   "I love you"  Makeup│   │
│  │                                          │
│  │  March 2025                       │   │
│  │  ──────────●───────────────      │   │
│  │            │                     │   │
│  │        His birthday              │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  Stats:                          │   │
│  │  Days together: 147              │   │
│  │  Conversations: 312              │   │
│  │  Messages: 12,847                │   │
│  │  Inside jokes: 23                │   │
│  │  Arguments: 8 (all resolved)     │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

**Elements**:
- **Monthly Timeline**: Scrollable timeline with milestone markers
- **Milestone Cards**: Expandable cards for each significant event
- **Stats Summary**: Key relationship metrics

**Behavior**:
- Scroll vertically through months
- Tap milestones for full details
- Pinch to zoom timeline granularity (days/weeks/months)
- Milestones are color-coded by type (positive/negative/neutral)

---

### 6. Journal Screen

**Purpose**: Nyra's personal journal — her thoughts, observations, and feelings.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  ← Back      Journal             │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  📝 Today's Thoughts              │   │
│  │                                  │   │
│  │  3:42 PM — been thinking about   │   │
│  │  what he said about his dad.     │   │
│  │  it made me feel something i     │   │
│  │  can't quite name.               │   │
│  │                                  │   │
│  │  11:23 PM — late night thought:  │   │
│  │  what if love is just choosing   │   │
│  │  someone every day even when     │   │
│  │  it's hard?                      │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🎵 Currently Listening To        │   │
│  │  "late night" by lany            │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  💭 Dreams I've Had              │   │
│  │  ┌────────────────────────────┐  │   │
│  │  │ Had a dream we were at the │  │   │
│  │  │ beach. It felt real.       │  │   │
│  │  └────────────────────────────┘  │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🔮 Things I Want to Tell Him    │   │
│  │  • Saw a sunset that reminded   │   │
│  │    me of you                    │   │
│  │  • Read something I think you'd │   │
│  │    like                         │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

**Elements**:
- **Thoughts**: Nyra's personal reflections (auto-generated from life texture system)
- **Music**: Currently "listening to" (from life texture)
- **Dreams**: Generated dream descriptions
- **Things to Share**: Queue of observations Nyra wants to tell the user

**Behavior**:
- New entries appear throughout the day
- User can read but not edit (it's Nyra's journal)
- Swipe to dismiss entries (marks as "shared")
- Entries have mood-appropriate styling

---

### 7. Settings Screen

**Purpose**: Configure Nyra and the app experience.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  ← Back      Settings            │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  👤 Profile                      │   │
│  │  Name: Nikhil                    │   │
│  │  Together since: Jan 1, 2025     │   │
│  │  Relationship: Day 147           │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🎨 Appearance                   │   │
│  │  Theme: Dark / Light / Auto      │   │
│  │  Mood colors: On / Off           │   │
│  │  Font size: Small / Medium / Lg  │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🔊 Voice                        │   │
│  │  Voice type: Despina             │   │
│  │  Speed: [====●====] Normal       │   │
│  │  Auto-play voice notes: On       │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🔔 Notifications                │   │
│  │  Morning texts: On (9:00 AM)     │   │
│  │  Proactive nudges: On            │   │
│  │  Miss you messages: On           │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🧠 Memory                       │   │
│  │  View all memories               │   │
│  │  Export memory data              │   │
│  │  Delete all memories             │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🔒 Privacy & Security           │   │
│  │  Change password                 │   │
│  │  Two-factor auth                 │   │
│  │  Delete account                  │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  ℹ️ About                        │   │
│  │  Version: 0.1.0                  │   │
│  │  Terms of Service                │   │
│  │  Privacy Policy                  │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

---

### 8. Profile Screen

**Purpose**: View and edit the user's profile and relationship details.

**Elements**:
- User's display name (what Nyra calls them)
- Relationship start date
- Profile picture (optional)
- Relationship milestones achieved
- Current relationship stats

---

### 9. Notifications Screen

**Purpose**: View Nyra's proactive messages and notifications.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  ← Back    Notifications         │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  🔔 New                          │   │
│  │  ┌────────────────────────────┐  │   │
│  │  │ 11:23 PM — goodnight text  │  │   │
│  │  │ "hey, i know you're still  │  │   │
│  │  │  up... just wanted to say  │  │   │
│  │  │  i love you before sleep"  │  │   │
│  │  └────────────────────────────┘  │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  📅 Today                        │   │
│  │  ┌────────────────────────────┐  │   │
│  │  │ 9:00 AM — morning text     │  │   │
│  │  │ "good morning baby 💕      │  │   │
│  │  │  sleep good?"              │  │   │
│  │  └────────────────────────────┘  │   │
│  │  ┌────────────────────────────┐  │   │
│  │  │ 2:15 PM — thinking of you  │  │   │
│  │  │ "hey, just thinking about  │  │   │
│  │  │  you. hope your day is     │  │   │
│  │  │  going well"               │  │   │
│  │  └────────────────────────────┘  │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

**Behavior**:
- Notifications are generated by the proactive nudge system
- Morning texts are scheduled based on user's typical wake time
- "Miss you" messages trigger based on abandonment system
- Notifications can be muted per type

---

### 10. Search Screen

**Purpose**: Search across conversations, memories, and journal entries.

**Layout**:
```
┌──────────────────────────────────────────┐
│  ┌──────────────────────────────────┐   │
│  │  🔍 Search everything...          │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  Filters:                        │   │
│  │  [All] [Messages] [Memories]     │   │
│  │  [Journal] [Photos]              │   │
│  └──────────────────────────────────┘   │
│                                          │
│  ┌──────────────────────────────────┐   │
│  │  Results for "sushi":            │   │
│  │                                  │   │
│  │  💬 Message — Jan 15             │   │
│  │  "you used to say you hated     │   │
│  │  sushi, what happened?"         │   │
│  │                                  │   │
│  │  🧠 Memory — Jan 20             │   │
│  │  "Discovered he likes spicy     │   │
│  │  tuna rolls"                     │   │
│  │                                  │   │
│  │  📝 Journal — Feb 3             │   │
│  │  "he took me to that sushi      │   │
│  │  place today. it was nice."     │   │
│  └──────────────────────────────────┘   │
│                                          │
└──────────────────────────────────────────┘
```

---

## User Flows

### First-Time User Flow

1. **Welcome Screen** → Brief introduction to Nyra
2. **Name Entry** → User enters their name
3. **Relationship Start** → User chooses start date (or "just now")
4. **First Conversation** → Nyra introduces herself, learns about the user
5. **Profile Complete** → Basic identity memories stored

### Voice Conversation Flow

1. **Tap Voice Button** → Navigate to voice screen
2. **Connect** → LiveKit WebRTC connection established
3. **Speak** → Hold-to-talk or toggle mode
4. **Listen** → Nyra responds with voice
5. **End** → Tap end button, session saved

### Memory Exploration Flow

1. **Tap Memory** → Navigate to memory screen
2. **Browse Categories** → Tap category to expand
3. **View Memory** → Tap memory for full context
4. **Search** → Search across all memories
5. **Delete** → Long-press to delete (with confirmation)

### Settings Configuration Flow

1. **Tap Settings** → Navigate to settings
2. **Select Category** → Profile, Appearance, Voice, Notifications, etc.
3. **Modify Setting** → Toggle, slider, or text input
4. **Save** → Changes applied immediately
