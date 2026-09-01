# Memory Architecture

## Overview

Nyra's memory system is the foundation of her identity. Without persistent memory, every conversation starts from zero — and there is no relationship. The memory architecture stores, organizes, scores, retrieves, and forgets information to simulate how a real person remembers the important things and lets go of the trivial.

## Memory Types

### 1. Short-Term Memory (Session Memory)

**Purpose**: Holds the current conversation context within a single session.

| Property | Value |
|---|---|
| Storage | In-memory (ChatContext) |
| Lifetime | Duration of active session |
| Capacity | Last 50 messages (configurable) |
| Access | Direct, zero-latency |
| Persistence | Saved to long-term memory on session end |

**Behavior**:
- All messages in the current session are held in `ChatContext`
- On session end, the shutdown hook formats and saves conversation to mem0
- Messages containing previously retrieved memory strings are excluded (prevents memory feedback loops)

### 2. Long-Term Memory (Persistent Memory)

**Purpose**: Stores all significant information across sessions indefinitely.

| Property | Value |
|---|---|
| Storage | mem0 cloud API |
| Lifetime | Indefinite (subject to forgetting strategy) |
| Capacity | Unlimited (cloud-backed) |
| Access | Via mem0 API (get_all, search, add) |
| Persistence | Cloud-persisted, synced on every session |

**Behavior**:
- Stored as `{memory: str, user_id: str, metadata: dict}` via mem0
- Retrieved on session start and injected as initial context
- Updated on session end with new conversation content

### 3. Episodic Memory

**Purpose**: Stores specific, emotionally significant moments from conversations.

| Property | Value |
|---|---|
| Storage | mem0 with episode metadata |
| Lifetime | Indefinite |
| Capacity | Unlimited |
| Access | Via search with emotional significance filter |
| Persistence | Cloud-persisted |

**What Qualifies as an Episode**:
- First time the user shared something vulnerable
- A moment of deep connection or laughter
- A fight or conflict and its resolution
- A milestone (anniversary, achievement, significant event)
- A moment where Nyra's emotional state was particularly intense

**Episode Structure**:
```python
{
    "memory": "The moment he told me about his father for the first time",
    "user_id": "Nikhil",
    "metadata": {
        "type": "episodic",
        "emotional_intensity": 0.9,
        "category": "emotions",
        "timestamp": "2025-01-15T23:47:00Z",
        "conversation_turn": 342
    }
}
```

### 4. Semantic Memory

**Purpose**: Stores structured facts and knowledge about the user.

| Property | Value |
|---|---|
| Storage | Database (SQLAlchemy) |
| Lifetime | Indefinite |
| Capacity | Unlimited |
| Access | Direct DB queries |
| Persistence | Database-persisted |

**Structure**:
```python
{
    "user_id": "Nikhil",
    "category": "identity",
    "key": "occupation",
    "value": "Software Engineer",
    "confidence": 0.95,
    "source": "conversation_2025-01-10",
    "last_updated": "2025-01-15T10:30:00Z"
}
```

### 5. Relationship Memory

**Purpose**: Stores the history and evolution of the relationship between Nyra and the user.

| Property | Value |
|---|---|
| Storage | Database + mem0 |
| Lifetime | Indefinite |
| Capacity | Unlimited |
| Access | Combined DB + mem0 queries |
| Persistence | Dual-persisted |

**What's Stored**:
- Relationship start date
- Milestones (first conversation, first fight, first "I love you")
- Inside jokes and references
- Unresolved issues
- Communication patterns over time
- Trust level progression
- Intimacy level progression

### 6. Preference Memory

**Purpose**: Stores the user's likes, dislikes, favorites, and habits.

| Property | Value |
|---|---|
| Storage | Database + mem0 |
| Lifetime | Indefinite (updated, not accumulated) |
| Capacity | Unlimited |
| Access | Category-filtered queries |
| Persistence | Dual-persisted |

**Categories**:
- Food and drink preferences
- Music and entertainment preferences
- Communication style preferences
- Activity preferences
- Schedule and routine preferences
- Boundary preferences

---

## Memory Categories

| Category | Description | Examples | Importance Weight |
|---|---|---|---|
| `identity` | Core facts about the user | Name, age, job, location, family | 0.8-1.0 |
| `preferences` | Likes, dislikes, favorites, habits | Food, music, hobbies | 0.5-0.8 |
| `experiences` | Things that happened, stories told | Travel, work events, memories | 0.4-0.7 |
| `emotions` | Emotional moments, vulnerable shares | Deep feelings, fears, dreams | 0.7-1.0 |
| `relationship` | Milestones, inside jokes, significant moments | First date, arguments, reconciliations | 0.8-1.0 |
| `goals` | Aspirations, dreams, plans | Career goals, travel plans | 0.5-0.8 |
| `struggles` | Challenges, difficulties | Work stress, health issues | 0.6-0.9 |
| `patterns` | Behavioral patterns noticed over time | Communication habits, triggers | 0.4-0.7 |

---

## Importance Scoring

Every memory receives an importance score from 0.0 to 1.0.

### Scoring Formula

```
importance = base_category_weight
           + emotional_intensity_bonus
           + recency_bonus
           + reference_frequency_bonus
           + user_explicit_importance_bonus
```

### Component Weights

| Component | Range | Description |
|---|---|---|
| Base category weight | 0.0-1.0 | Inherent importance of the memory category |
| Emotional intensity bonus | 0.0-0.3 | Higher for emotionally charged moments |
| Recency bonus | 0.0-0.2 | Decay over time (halflife: 30 days) |
| Reference frequency bonus | 0.0-0.2 | Boosted each time the memory is referenced |
| User explicit importance | 0.0-0.3 | User marks something as "important" |

### Score Ranges

| Score | Classification | Behavior |
|---|---|---|
| 0.9-1.0 | Critical | Always included in context, never forgotten |
| 0.7-0.89 | High | Included in context when relevant, rarely forgotten |
| 0.4-0.69 | Medium | Included in context when space allows, subject to forgetting |
| 0.2-0.39 | Low | Rarely included, forgotten after 90 days |
| 0.0-0.19 | Trivial | Never included in context, forgotten after 30 days |

---

## Memory Retrieval

### Retrieval Process

1. **Query Construction** — Extract key terms and entities from user message
2. **Category Filtering** — Determine which memory categories are relevant
3. **Importance Filtering** — Filter memories below minimum importance threshold
4. **Recency Weighting** — Apply recency bias to sort by relevance
5. **Semantic Matching** — Match query terms to memory content
6. **Context Window Fitting** — Select top-N memories that fit within context window
7. **Injection** — Format memories as natural language context for the LLM

### Retrieval Algorithm

```python
def retrieve_memories(user_message, user_id, max_memories=20, max_tokens=2000):
    # 1. Get all memories for user
    all_memories = mem0.get_all(filters={"user_id": user_id})
    
    # 2. Score each memory
    scored = []
    for memory in all_memories:
        score = calculate_relevance(memory, user_message)
        scored.append((score, memory))
    
    # 3. Sort by score descending
    scored.sort(key=lambda x: x[0], reverse=True)
    
    # 4. Fit within context window
    selected = []
    token_count = 0
    for score, memory in scored:
        memory_tokens = estimate_tokens(memory["memory"])
        if token_count + memory_tokens <= max_tokens and len(selected) < max_memories:
            selected.append(memory)
            token_count += memory_tokens
    
    return selected
```

### Relevance Scoring

```
relevance = (importance * 0.4)
          + (semantic_similarity * 0.3)
          + (recency * 0.2)
          + (category_match * 0.1)
```

---

## Forgetting Strategy

### Why Forget?

- Unbounded memory growth degrades retrieval quality
- Old, irrelevant memories create noise in context
- Real people forget trivial details — Nyra should too
- Privacy: old, unimportant data should be cleaned up

### Forgetting Rules

| Rule | Condition | Action |
|---|---|---|
| Trivial Decay | importance < 0.2 and age > 30 days | Delete |
| Low Decay | importance < 0.4 and age > 90 days | Delete |
| Medium Decay | importance < 0.6 and age > 180 days | Archive (move to cold storage) |
| Never Forget | importance >= 0.7 | Retain indefinitely |
| Reference Boost | Memory referenced in last 30 days | Importance += 0.1 |
| User Marked | User explicitly marks as important | Importance = 1.0, never forget |

### Forgetting Schedule

- Run forgetting process daily at 3:00 AM UTC
- Process all users in batches of 100
- Log all deletions for audit trail
- Never delete during active session

---

## Memory Consistency

### Deduplication

When storing new memories, check for existing similar memories:
1. Semantic similarity > 0.85 → merge (keep higher importance, update timestamp)
2. Semantic similarity 0.6-0.85 → keep both, boost both importance
3. Semantic similarity < 0.6 → keep both as separate memories

### Conflict Resolution

When memories conflict (e.g., user changes their stated preference):
1. New memory is stored with higher importance
2. Old memory importance is reduced by 0.3
3. Both are retained (user may have been joking, testing, or changing their mind)
4. Nyra can reference the change naturally: "you used to say you hated sushi, what happened?"

### Memory Feedback Loop Prevention

When memories are retrieved and injected into context, the memory string itself is tracked. On session end, when saving conversation to memory, any message containing the memory string is excluded. This prevents the same memory from being duplicated across sessions.
