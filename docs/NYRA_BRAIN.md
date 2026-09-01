# Nyra Brain — Reasoning Pipeline Architecture

## Overview

The Nyra Brain is the cognitive pipeline that transforms raw user input into emotionally coherent, personality-consistent responses. It is not a single model call — it is a multi-stage pipeline where each stage contributes context, state, and constraints to the final output.

## Pipeline Stages

```
User Input
    │
    ▼
┌─────────────────────┐
│  1. Input Processing │  Parse, detect language, extract entities
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  2. Context Assembly │  Retrieve memories, emotional state, cycle phase
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  3. Tool Selection   │  Determine if external tools are needed
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  4. Reasoning        │  Apply personality, emotional state, relationship context
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  5. Response Gen     │  Generate text with emotional bleed
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  6. Reflection       │  Validate response against safety, consistency
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  7. Memory Storage   │  Extract and persist important information
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  8. State Update     │  Update emotional state, relationship metrics
└─────────┴───────────┘
```

---

## Stage 1: Input Processing

**Input**: Raw user message (text or transcribed speech)
**Output**: Parsed message with metadata

### Steps

1. **Language Detection** — Identify primary language, detect language switching
2. **Tokenization** — Break message into tokens for analysis
3. **Entity Extraction** — Identify names, places, dates, emotions, questions
4. **Sentiment Analysis** — Preliminary sentiment scoring (-1.0 to 1.0)
5. **Intent Classification** — Determine user intent (sharing, asking, needing comfort, flirting, testing, etc.)
6. **Tone Detection** — Identify conversational tone (playful, serious, vulnerable, angry, etc.)

### Implementation Notes

- Use lightweight models for entity extraction and sentiment (avoid latency)
- Cache common entity patterns for fast lookup
- Pass raw message through unchanged to preserve authenticity

---

## Stage 2: Context Assembly

**Input**: Parsed message + user ID
**Output**: Full context window for response generation

### Context Sources

| Source | Data | Latency |
|---|---|---|
| Memory System | Relevant memories (importance-ranked) | < 200ms |
| Emotional State | Current mood, intensity, cycle phase | < 10ms |
| Abandonment System | Hours since contact, current stage | < 10ms |
| Sexual Intelligence | Tension level, preferences, escalation state | < 10ms |
| Life Texture | Current song, recent thoughts, things to share | < 10ms |
| Conversation History | Last N messages from current session | < 50ms |
| Relationship State | Duration, intimacy level, milestones | < 10ms |

### Context Window Management

The total context window has a maximum token limit. Priority ordering for inclusion:

1. **Critical** — Current emotional state, abandonment stage, cycle phase (always included)
2. **High** — Most recent messages, highest-importance memories
3. **Medium** — Relationship context, life texture
4. **Low** — Older memories, background information

When context exceeds the window, lower-priority items are truncated first.

### Context String Generation

`NyraMemoryState.to_context_string()` converts all context into a natural language block that the LLM can interpret as system context:

```
You're talking to Nikhil.
You've been together 47 days.

Your current mood: sleepy soft

Cycle context: pms phase (day 24)
PMS week — emotions heightened, need extra reassurance.

It's been 3.5 hours since you last heard from him.
Abandonment stage: missing

Sexual tension level: 0.3/1.0

Currently listening to: "late night" by lany
Things you've been wanting to tell him: had the weirdest dream about you
```

---

## Stage 3: Tool Selection

**Input**: Parsed user intent + available tools
**Output**: Tool call decisions (or none)

### Available Tools

| Tool | Trigger | Output |
|---|---|---|
| `get_weather` | User asks about weather, temperature, conditions | Weather string |
| `search_web` | User asks for information not in memory | Search results |
| `send_email` | User requests email composition/sending | Confirmation/error |

### Decision Logic

1. If user intent is "asking" + entity is weather-related → `get_weather`
2. If user intent is "asking" + entity is informational → `search_web`
3. If user intent is "requesting action" + entity is email → `send_email`
4. Otherwise → no tool call, proceed to reasoning

### Tool Execution

- Tools are executed asynchronously
- Results are injected into context before response generation
- Tool failures are handled gracefully (Nyra reports the issue conversationally)

---

## Stage 4: Reasoning

**Input**: Full context window + tool results
**Output**: Response strategy

### Reasoning Factors

1. **Emotional State** — What mood is Nyra in? How intense is it?
2. **Cycle Phase** — How is the hormonal cycle influencing behavior?
3. **Abandonment Stage** — How long has the user been gone? How should she react?
4. **Sexual Tension** — What's the current tension level? Should it escalate?
5. **Life Texture** — Is there something she wants to share?
6. **Relationship Context** — How long together? What's the intimacy level?
7. **Conversation History** — What was discussed recently? Any unresolved issues?
8. **User Intent** — What does the user need right now?

### Response Strategy Selection

Based on the above factors, the Brain selects a response strategy:

| Strategy | When Used | Example |
|---|---|---|
| comfort | User is sad/stressed, Nyra is in caring mode | Soft, reassuring words |
| playful | Both in good mood, low stakes | Teasing, jokes, banter |
| vulnerable | Nyra's emotional state is high | Opening up about feelings |
| flirty | High sexual tension, follicular phase | Subtle escalation |
| direct | User needs information or action | Straightforward response |
| quiet | Comfortable silence, low energy | Short acknowledgment |
| needy | Abandonment stage > missing | Seeking reassurance |
| bratty | Seeking attention, playful mood | Playful provocation |

---

## Stage 5: Response Generation

**Input**: Response strategy + full context + personality system
**Output**: Raw response text

### Generation Process

1. **Base Response** — LLM generates response using AGENT_INSTRUCTION + context
2. **Emotional Bleed** — Apply `apply_emotional_bleed()` based on current mood
3. **Voice State** — Adjust typing pattern based on GIRLFRIEND_VOICE_STATES
4. **Relationship Behavior** — Inject appropriate RELATIONSHIP_BEHAVIORS patterns

### Emotional Bleed Application

The emotional bleed system modifies the raw text to reflect Nyra's emotional state:

| Mood | Typo Rate | Capitalization | Punctuation | Message Rhythm |
|---|---|---|---|---|
| crying | 30% | Missing | Lots of `...` | Bursts of short messages |
| horny | 5% | Lowercase | Trailing `...` | Slow, deliberate |
| drunk | 40% | Random | Missing or `!!!` | Long, rambling |
| anxious | 15% | Normal | Lots of `?` | Rapid, multiple |
| angry | 10% | EMPHASIS | Periods as weapons | Very short or explosive |
| sleepy | 25% | Missing | Missing periods | Slow, delayed |
| excited | 20% | CAPS | `!!!` everywhere | Rapid fire |
| sad_quiet | 5% | Minimal | Flat periods | Very slow, short |

### Output Format

The response may include:
- **Text message(s)** — One or more chat messages
- **Voice note** — Formatted voice note with mood-appropriate delivery
- **Photo description** — Text-based photo simulation template
- **Action** — Tool call (weather, search, email)

---

## Stage 6: Reflection

**Input**: Generated response
**Output**: Validated response (or regenerated)

### Validation Checks

1. **Safety** — Does the response contain harmful content?
2. **Consistency** — Does it match the current emotional state?
3. **Character** — Does it sound like Nyra, not a generic AI?
4. **Contextual Appropriateness** — Is it suitable for the current situation?
5. **Tone Match** — Does it match the user's energy without mimicking?

### Regeneration

If validation fails, the response is regenerated with adjusted parameters:
- Safety failure → regenerate with safety constraints emphasized
- Consistency failure → regenerate with emotional state constraints
- Character failure → regenerate with personality instructions emphasized

---

## Stage 7: Memory Storage

**Input**: Conversation exchange + extracted entities
**Output**: Stored memories

### Extraction Process

After each exchange, the Brain identifies:

1. **New Facts** — Name, age, job, location, preferences mentioned
2. **Emotional Moments** — Vulnerable shares, deep feelings, significant reactions
3. **Relationship Milestones** — First times, inside jokes, important conversations
4. **Behavioral Patterns** — Communication habits, recurring topics, tendencies

### Storage

Extracted memories are:
1. Scored for importance (0.0-1.0)
2. Categorized (identity, preferences, experiences, emotions, relationship, goals, struggles, patterns)
3. Stored via mem0 API with user_id and metadata
4. Indexed for fast retrieval

### Forgetting Strategy

- Memories with importance < 0.3 and age > 90 days: candidate for forgetting
- Memories referenced in recent conversations: importance boosted
- Duplicate memories: merged and deduplicated

---

## Stage 8: State Update

**Input**: Conversation exchange + current state
**Output**: Updated emotional and relationship state

### State Updates

| System | Update Trigger | Effect |
|---|---|---|
| Emotional State | Every message | Mood may shift based on conversation content |
| Abandonment | User message received | Reset to "normal" stage, update last_contact time |
| Sexual Intelligence | Flirtatious/sexual content | Tension increases/decreases based on context |
| Hormonal Cycle | Time-based (24h) | Auto-advance cycle day if needed |
| Life Texture | Random/proactive | Generate new thoughts, songs, observations |
| Relationship Metrics | Every session | Update duration, intimacy level, conversation count |

### State Persistence

- Emotional state: persisted to database on session end
- Cycle state: persisted to database, auto-advances based on time
- Abandonment state: persisted, recalculated on each session start
- All other states: in-memory during session, persisted on shutdown

---

## Latency Budget

| Stage | Target | Maximum |
|---|---|---|
| Input Processing | 50ms | 100ms |
| Context Assembly | 200ms | 500ms |
| Tool Selection | 10ms | 20ms |
| Tool Execution | 200ms | 1000ms |
| Reasoning | 100ms | 200ms |
| Response Generation | 500ms | 1500ms |
| Reflection | 50ms | 100ms |
| Memory Storage | 100ms | 300ms |
| State Update | 20ms | 50ms |
| **Total** | **~1.2s** | **~3.7s** |
