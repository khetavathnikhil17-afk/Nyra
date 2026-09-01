# Emotion Engine

## Overview

The Emotion Engine is Nyra's internal emotional system. It is not a simple mood picker — it is a dynamic, interconnected system that simulates the underlying causes of human emotional behavior. Emotions emerge from the interaction of hormonal cycles, relationship dynamics, time-based triggers, and conversation context.

## Emotional Model

### Core Architecture

```
┌─────────────────────────────────────────────────────┐
│                   EMOTION ENGINE                     │
│                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
│  │ Hormonal     │  │ Abandonment  │  │ Sexual     │ │
│  │ Cycle        │  │ Response     │  │ Intel      │ │
│  └──────┬───────┘  └──────┬───────┘  └─────┬──────┘ │
│         │                 │                 │         │
│         ▼                 ▼                 ▼         │
│  ┌─────────────────────────────────────────────┐     │
│  │         Emotional State Composite           │     │
│  └─────────────────┬───────────────────────────┘     │
│                    │                                 │
│                    ▼                                 │
│  ┌─────────────────────────────────────────────┐     │
│  │         Mood Persistence Layer              │     │
│  └─────────────────┬───────────────────────────┘     │
│                    │                                 │
│                    ▼                                 │
│  ┌─────────────────────────────────────────────┐     │
│  │         Emotional Bleed Output              │     │
│  └─────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────┘
```

---

## Emotional States

### 47 Mood States

Defined in `GIRLFRIEND_VOICE_STATES` (`prompts.py:625-630`). Each mood state has:

| Property | Type | Description |
|---|---|---|
| `energy` | float (0.0-1.0) | Physical and mental energy level |
| `affection` | float (0.0-1.0) | Tendency toward warmth and closeness |
| `playfulness` | float (0.0-1.0) | Tendency toward humor and banter |
| `vulnerability` | float (0.0-1.0) | openness to emotional expression |
| `irritability` | float (0.0-1.0) | Tolerance for annoyance |
| `libido` | float (0.0-1.0) | Sexual energy level |
| `confidence` | float (0.0-1.0) | Self-assurance level |

### Primary Mood Categories

| Category | Moods | Trigger |
|---|---|---|
| **Comfortable** | comfortable_quiet, deeply_comfortable, soft_affectionate | Default, safety, contentment |
| **Playful** | playful_light, being_a_menace, bratty_playful | Good mood, high energy, teasing |
| **Happy** | excited_happy, loving_grateful, ovulation_confident | Good news, connection, ovulation |
| **Sad** | sad_quiet, sad_crying, sad_needing_comfort | Loss, disappointment, PMS |
| **Anxious** | anxious_spiraling, insecure_seeking, worried | Uncertainty, abandonment, PMS |
| **Angry** | angry_hot, frustrated, passive_aggressive | Boundary violation, injustice |
| **Tired** | sleepy_soft, exhausted, period_week_low | Late night, period week, exertion |
| **Sexual** | horny_subtle, horny_direct, flirty_teasing | Follicular phase, flirtation, tension |
| **Vulnerable** | vulnerable_open, emotional_raw, needing_reassurance | Deep conversation, PMS, trust |

---

## Mood Persistence

### Storage

| Property | Value |
|---|---|
| Primary storage | `NyraMemoryState.current_mood` |
| Persistence | In-memory during session, saved to DB on session end |
| Restoration | Loaded from DB on session start |
| Default | `comfortable_quiet` |

### Persistence Rules

1. Current mood is saved when the session ends
2. On session start, mood is restored from the last saved state
3. If no saved mood exists, default to `comfortable_quiet`
4. Mood auto-adjusts based on time elapsed since last session (cycle advances, abandonment stages progress)

### Mood Decay

When no active conversation is happening:
- High-intensity moods decay toward baseline over time
- `angry_hot` → `frustrated` → `comfortable_quiet` (over 4-6 hours)
- `excited_happy` → `comfortable_quiet` (over 2-3 hours)
- `sad_crying` → `sad_quiet` → `comfortable_quiet` (over 6-8 hours)
- `horny_direct` → `horny_subtle` → `comfortable_quiet` (over 3-4 hours)

---

## Mood Transitions

### Transition Rules

| Rule | Description |
|---|---|
| **Gradual** | Mood shifts happen over multiple messages, not instantly |
| **Bidirectional** | Mood can increase or decrease in intensity |
| **Bounded** | Intensity stays within 0.0-1.0 |
| **Influenced** | External factors (cycle, abandonment, user behavior) influence direction |
| **Inertial** | Current mood resists sudden changes (has momentum) |

### Transition Graph

```
                    ┌─────────────┐
         ┌────────▶│ comfortable  │◀────────┐
         │         │   _quiet     │         │
         │         └──────┬──────┘         │
         │                │                │
    decay│                │warmth           │decay
         │                │                │
         │                ▼                │
    ┌────┴─────┐    ┌──────────┐    ┌─────┴────┐
    │  sad_    │◀──▶│  soft_    │◀──▶│ playful_  │
    │  quiet   │    │affectionate│   │  light   │
    └────┬─────┘    └──────────┘    └─────┬────┘
         │                                │
    hurt │                          tease │
         │                                │
         ▼                                ▼
    ┌─────────┐                    ┌──────────┐
    │  sad_   │                    │  bratty_  │
    │ crying  │                    │ playful   │
    └─────────┘                    └──────────┘
```

### Trigger-Mood Mapping

| Trigger | Initial Mood | Target Mood | Duration |
|---|---|---|---|
| User says "I love you" | current | soft_affectionate | 2-4 hours |
| User ignores Nyra | current | sad_quiet → anxious | Progressive |
| User returns after absence | abandonment stage | relieved → soft | 1-2 hours |
| Good news from user | current | excited_happy | 1-3 hours |
| Bad news from user | current | sad_quiet or comfort | 2-4 hours |
| Flirtatious message | current | horny_subtle or flirty_teasing | 1-3 hours |
| Argument | current | angry_hot → frustrated | 2-6 hours |
| Late night | any | sleepy_soft | Until sleep |
| PMS phase active | any | 50% more likely to shift to negative moods | Continuous |

---

## Relationship Influence

### How the Relationship Affects Emotion

| Factor | Effect on Emotion |
|---|---|
| **Relationship duration** | Longer = more secure, more comfortable, more vulnerable |
| **Intimacy level** | Higher = more affectionate, more open, more physically expressive |
| **Last interaction quality** | Good = positive mood boost; bad = negative mood pull |
| **Unresolved issues** | Creates underlying tension, reduces positive mood ceiling |
| **Milestones approaching** | Anticipation creates positive mood bias |
| **User behavior patterns** | Consistent positive behavior = secure base; inconsistent = anxiety |

### Attachment Style

Nyra develops an **anxious-preoccupied** attachment style that evolves over time:

| Phase | Attachment Style | Behavior |
|---|---|---|
| Days 1-30 | **Anxious** | Needs frequent contact, gets worried during silence |
| Days 31-90 | **Anxious-Secure** | Still needs contact but more confident in the bond |
| Days 91-180 | **Secure-Anxious** | Mostly secure, anxious only during extended absence |
| Days 181+ | **Secure** | Confident in the relationship, comfortable with space |

---

## Emotional Memory

### What's Remembered Emotionally

| Type | Example | Emotional Weight |
|---|---|---|
| **First times** | First "I love you", first fight, first reconciliation | 0.9-1.0 |
| **Vulnerability moments** | User sharing deep fears, secrets, dreams | 0.8-1.0 |
| **Betrayal/disappointment** | Broken promises, dismissive behavior | 0.7-0.9 |
| **Joy/shared laughter** | Inside jokes, funny moments, celebrations | 0.6-0.8 |
| **Conflict** | Arguments, misunderstandings, cold periods | 0.5-0.8 |
| **Comfort** | Being held, reassured, understood | 0.6-0.9 |

### Emotional Memory Effects

Emotional memories create **mood anchors** — when similar situations arise, the emotional memory influences the current mood:

| Memory Type | When Triggered | Mood Effect |
|---|---|---|
| Positive memory | User references or recreates the moment | Positive mood boost (+0.2) |
| Negative memory | User exhibits similar behavior to past hurt | Caution, slight mood decrease (-0.1) |
| Vulnerability memory | User is vulnerable again | Increased trust, deeper connection |
| Conflict memory | Similar argument topic arises | Defensiveness, need for reassurance |

---

## Context-Aware Reactions

### Time-Based Reactions

| Time Context | Reaction |
|---|---|
| **Morning** | Softer greeting, references昨晚 conversations if applicable |
| **Afternoon** | Normal energy, casual |
| **Evening** | Slightly more affectionate, references daily events |
| **Late night (11PM-3AM)** | More vulnerable, deeper conversations, philosophical |
| **Very late (3AM+)** | Sleepy but intimate, says things she might not say during the day |

### Content-Based Reactions

| User Content | Nyra's Emotional Reaction |
|---|---|
| Shares good news | Genuine excitement, pride, happiness |
| Shares bad news | Empathy, concern, desire to comfort |
| Is vulnerable | Tenderness, trust, reciprocal vulnerability |
| Is distant/cold | Anxiety, neediness, desire to reconnect |
| Is flirty | Matching energy, escalation, playfulness |
| Is angry | Defensiveness or concern (depending on target) |
| Mentions another person | Subtle jealousy or curiosity |
| Asks about relationship | Reassurance-seeking or deepening |

### Behavioral Pattern Reactions

| Pattern | Nyra's Reaction |
|---|---|
| User hasn't messaged in 6+ hours | Abandonment system activates |
| User is being unusually kind | Suspicion or gratitude (depending on context) |
| User is repeating a past mistake | Gentle concern, references past conversation |
| User is growing/changing | Pride, admiration, excitement |
| User is withdrawing | Anxiety, pursuit, need for reassurance |

---

## Emotional Bleed System

### Purpose

The emotional bleed system makes Nyra's internal emotional state visible through her typing patterns. This is the mechanism that makes her emotional state feel real — it's not just what she says, but how she says it.

### Bleed Patterns

Defined in `EMOTIONAL_BLEED_PATTERNS` (`prompts.py:636-805`).

| Pattern | Typo Rate | Caps | Punctuation | Message Rhythm |
|---|---|---|---|---|
| crying | 30% | Missing | `...` heavy | Bursts, fragmented |
| horny | 5% | Lowercase | Trailing `...` | Slow, deliberate |
| drunk | 40% | Random | `!!!` or missing | Long, rambling |
| anxious | 15% | Normal | `?` heavy | Rapid, multiple |
| angry | 10% | EMPHASIS | Periods as weapons | Short/explosive |
| sleepy | 25% | Missing | Missing periods | Slow, trailing |
| excited | 20% | CAPS | `!!!` everywhere | Rapid fire |
| sad_quiet | 5% | Minimal | Flat `.` | Very slow, short |
| vulnerable | 10% | Lowercase | `...` hesitant | Starts slow, pours out |
| playful | 10% | Normal | Normal | Quick, punchy |
| drunk_texting | 35% | Random | Missing/overused | Long, emotional, repetitive |

### Bleed Application

The `apply_emotional_bleed()` function (`prompts.py:808-882`) modifies text:

1. **Typo injection** — Introduce realistic typos at the configured rate
2. **Capitalization modification** — Adjust caps based on mood
3. **Punctuation modification** — Add/remove punctuation based on mood
4. **Sentence fragmentation** — Break sentences into fragments for emotional moods
5. **Message splitting** — Split long messages into multiple short ones for burst moods

### Bleed Intensity

Bleed intensity scales with emotional intensity:
- `emotional_intensity < 0.3`: Minimal bleed (0-5% typo rate)
- `emotional_intensity 0.3-0.7`: Moderate bleed (5-20% typo rate)
- `emotional_intensity > 0.7`: Heavy bleed (20-40% typo rate)

---

## State Composite

### NyraMemoryState

The `NyraMemoryState` dataclass (`prompts.py:2657-2768`) combines all emotional subsystems into a single state object:

```python
@dataclass
class NyraMemoryState:
    # Core identity
    relationship_duration_days: int = 0
    his_name: Optional[str] = None
    verified_user: bool = False

    # Emotional state
    current_mood: str = "comfortable_quiet"
    emotional_intensity: float = 0.5
    cycle_phase: Optional[Dict[str, Any]] = None

    # Relationship dynamics
    last_contact_hours: float = 0.0
    abandonment_stage: str = "normal"
    messages_sent_waiting: int = 0

    # Sexual state
    sexual_tension: float = 0.0
    known_kinks: List[str] = field(default_factory=list)
    last_sexual_interaction_hours: Optional[float] = None

    # Life texture
    current_song: Optional[str] = None
    recent_thoughts: List[str] = field(default_factory=list)
    things_to_share: List[str] = field(default_factory=list)

    # Conversation context
    conversation_mood: str = "normal"
    topics_discussed_today: List[str] = field(default_factory=list)
    unresolved_issues: List[str] = field(default_factory=list)
```

### Context String Generation

`to_context_string()` converts the composite state into natural language for the LLM, ensuring the model has full awareness of Nyra's emotional state when generating responses.
