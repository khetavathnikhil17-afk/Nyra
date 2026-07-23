"""
Nyra - AI Girlfriend Agent
Fully synchronized with prompts.py — all 7 behavioral systems active.
UI sync via built-in local API on port 7432.
"""

import asyncio
import json
import logging
import os
import sys
import threading
import time
import warnings
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import asdict

# Fix: Add project root to path when running agent.py directly
if __name__ == "__main__":
    PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)

from dotenv import load_dotenv
from collections import defaultdict

# Suppress warnings
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# Windows fixes
if sys.platform == "win32":
    import multiprocessing

    try:
        multiprocessing.set_start_method("spawn", force=True)
    except RuntimeError:
        pass
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

load_dotenv()

# ============================================================
# LOGGING
# ============================================================
import logging
from pathlib import Path

# Ensure logs directory exists
LOG_DIR = Path(__file__).parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "nyra.log", encoding="utf-8"),
    ],
)

logger = logging.getLogger(__name__)

from livekit import agents
from livekit.agents import (Agent, AgentSession, ChatContext, JobContext,
                            RoomInputOptions, WorkerOptions, llm)
from livekit.plugins import google, silero

# Optional dependencies for local upgrades
try:
    from features.local_memory import get_chroma_system
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

try:
    from features.continuous_vision import get_vision_system
    CONTINUOUS_VISION_AVAILABLE = True
except ImportError:
    CONTINUOUS_VISION_AVAILABLE = False

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

try:
    from features.home_automation import get_home_automation
    HOME_AUTOMATION_AVAILABLE = True
except ImportError:
    HOME_AUTOMATION_AVAILABLE = False

try:
    from features.voice_system_control import VoiceSystemControl
    SYSTEM_CONTROL_AVAILABLE = True
except ImportError:
    SYSTEM_CONTROL_AVAILABLE = False

try:
    from features.calendar_integration import GCAL_AVAILABLE as CALENDAR_AVAILABLE
except ImportError:
    CALENDAR_AVAILABLE = False

try:
    from features.senses import get_senses_system
    SENSES_AVAILABLE = True
except Exception:
    SENSES_AVAILABLE = False
    logger.info("features.senses not available or mediapipe missing — biometrics fallback active")

try:
    from features.integrations import get_integrations_system
    INTEGRATIONS_AVAILABLE = True
except ImportError:
    INTEGRATIONS_AVAILABLE = False

try:
    from features.voice_fingerprint import get_fingerprint_system
    VOICE_FINGERPRINT_AVAILABLE = True
except ImportError:
    VOICE_FINGERPRINT_AVAILABLE = False

# Constitutional Integration
try:
    from nyra_launch import handle_nyra_request
    from core.constitutional_router import route_nyra_action
    from core.dependency_governor import NYRA_GOVERNOR
    CONSTITUTIONAL_ROUTING_AVAILABLE = True
except ImportError:
    CONSTITUTIONAL_ROUTING_AVAILABLE = False

try:
    import mem0.client.main
    from mem0 import MemoryClient, AsyncMemoryClient
    MEM0_AVAILABLE = True
except ImportError:
    MEM0_AVAILABLE = False

NYRA_VERSION = "3.0"

# ============================================================
# PROMPTS.PY
# ============================================================

try:
    from core.prompts import (
        NyraSystem,
        get_time_context,
        AGENT_INSTRUCTION, MEMORY_CATEGORIES,
        SESSION_INSTRUCTION, UNVERIFIED_INSTRUCTION,
        detect_crisis_signals,
        get_conflict_guidance, get_day_context,
        get_emotional_read, get_occasion_guidance,
        get_proactive_nudge, get_response_texture,
        get_session_type_instruction,
        get_verified_instruction, get_weather_tone)

    PROMPTS_AVAILABLE = True
    logger.info("✅ core.prompts logic loaded")
except ImportError as e:
    PROMPTS_AVAILABLE = False
    logger.debug(f"❌ CRITICAL: prompts.py failed to load: {e}")


# ============================================================
# MEM0 PATCHING (Mem0 v2 requires filters={"user_id": ...})
# ============================================================


def normalize_results(data):
    if not data:
        return []
    if isinstance(data, list):
        return data
    if hasattr(data, "to_list"):
        return data.to_list()
    return []


def patch_mem0():
    if not MEM0_AVAILABLE:
        return
    import mem0.client.main

    try:
        if hasattr(mem0.client.main, "AsyncMemoryClient"):
            _orig_async_search = mem0.client.main.AsyncMemoryClient.search
            original_async_get_all = mem0.client.main.AsyncMemoryClient.get_all
            _orig_async_del_all = mem0.client.main.AsyncMemoryClient.delete_all
            _orig_async_add = mem0.client.main.AsyncMemoryClient.add

            async def _patched_async_search(self, *args, **kwargs):
                """Robust search patch for Mem0 V2."""
                # Capture query as first positional if available
                query = args[0] if args else kwargs.get("query")
                # Capture user_id
                user_id = kwargs.get("user_id")
                f = kwargs.get("filters") or {}
                if user_id and "user_id" not in f:
                    f["user_id"] = user_id
                
                kwargs["filters"] = f
                # Ensure user_id is also in kwargs if original expects it
                if user_id:
                    kwargs["user_id"] = user_id

                return normalize_results(await _orig_async_search(self, *args, **kwargs))

            async def _patched_async_get_all(self, *args, **kwargs):
                """Robust get_all patch: avoids 'multiple values for user_id'."""
                # Extract user_id from positional (if it was first) or keyword
                user_id = args[0] if args else kwargs.get("user_id")
                f = kwargs.get("filters") or {}
                
                if user_id and "user_id" not in f:
                    f["user_id"] = user_id
                
                # We rebuild kwargs to be safe
                new_kwargs = {"filters": f}
                # Call original with self
                return await original_async_get_all(self, **new_kwargs)

            async def _patched_async_del_all(self, *args, **kwargs):
                return await _orig_async_del_all(self, *args, **kwargs)

            async def _patched_async_add(self, *args, **kwargs):
                return await _orig_async_add(self, *args, **kwargs)

            mem0.client.main.AsyncMemoryClient.search = _patched_async_search
            mem0.client.main.AsyncMemoryClient.get_all = _patched_async_get_all
            mem0.client.main.AsyncMemoryClient.delete_all = _patched_async_del_all
            mem0.client.main.AsyncMemoryClient.add = _patched_async_add

        if hasattr(mem0.client.main, "MemoryClient"):
            _orig_search = mem0.client.main.MemoryClient.search
            original_get_all = mem0.client.main.MemoryClient.get_all
            _orig_add = mem0.client.main.MemoryClient.add

            def _patched_search(self, *args, **kwargs):
                query = args[0] if args else kwargs.get("query")
                user_id = kwargs.get("user_id")
                f = kwargs.get("filters") or {}
                if user_id and "user_id" not in f:
                    f["user_id"] = user_id
                kwargs["filters"] = f
                if user_id:
                    kwargs["user_id"] = user_id
                return normalize_results(_orig_search(self, *args, **kwargs))

            def _patched_get_all(self, *args, **kwargs):
                user_id = args[0] if args else kwargs.get("user_id")
                f = kwargs.get("filters") or {}
                if user_id and "user_id" not in f:
                    f["user_id"] = user_id
                new_kwargs = {"filters": f}
                return original_get_all(self, **new_kwargs)

            def _patched_add(self, *args, **kwargs):
                return _orig_add(self, *args, **kwargs)

            mem0.client.main.MemoryClient.search = _patched_search
            mem0.client.main.MemoryClient.get_all = _patched_get_all
            mem0.client.main.MemoryClient.add = _patched_add

        logger.info("💉 mem0.client.main successfully patched globally (Robust V2 Fix)")
    except Exception as e:
        logger.error(f"Failed to patch Mem0 client: {e}")


patch_mem0()


# ============================================================
# HELPER FUNCTIONS — used by secure voice agent
# ============================================================


def get_messages_from_chat_context(chat_ctx: Any) -> List[Any]:
    for attr in ["messages", "items", "_messages"]:
        try:
            val = getattr(chat_ctx, attr, None)
            if val is not None:
                msgs = val() if callable(val) else val
                if msgs:
                    return list(msgs)
        except Exception:
            pass
    try:
        if hasattr(chat_ctx, "__iter__"):
            msgs = list(chat_ctx)
            if msgs:
                return msgs
    except Exception:
        pass
    return []


def extract_content_from_message(msg: Any) -> str:
    for attr in ["content", "text", "message", "data", "body"]:
        try:
            val = getattr(msg, attr, None)
            if val is None:
                continue
            if isinstance(val, str):
                return val
            if isinstance(val, list):
                parts = []
                for p in val:
                    if isinstance(p, str):
                        parts.append(p)
                    elif hasattr(p, "text"):
                        parts.append(str(p.text))
                    elif isinstance(p, dict) and "text" in p:
                        parts.append(p["text"])
                return " ".join(parts)
            return str(val)
        except Exception:
            continue
    if isinstance(msg, dict):
        for key in ["content", "text", "message"]:
            if msg.get(key):
                return str(msg[key])
    try:
        return str(msg)
    except Exception:
        return ""


def build_signal_overrides(result):
    overrides = []
    if result.get("crisis"):
        overrides.append("⚠️ CRISIS SIGNAL: " + result["crisis"]["guidance"])
    if result.get("something_off", {}).get("off"):
        off = result["something_off"]
        overrides.append(f"SOMETHING'S OFF ({off['severity']}): {off['nyra_move']}")
    silence = result.get("silence", {})
    if silence.get("type") not in (None, "normal"):
        overrides.append(f"SILENCE ({silence['type']}): {silence.get('guidance','')}")
    if result.get("drift_reminder"):
        overrides.append(result["drift_reminder"])
    elif result.get("grounding"):
        overrides.append(result["grounding"])
    if result.get("style_shift"):
        overrides.append(f"STYLE SHIFT: {result['style_shift']}")
    if result.get("pattern_note"):
        overrides.append(f"PATTERN NOTE: {result['pattern_note']}")
    if result.get("memory_prompt"):
        overrides.append(f"CONVERSATION HISTORY:\n{result['memory_prompt']}")
    return overrides



# Scheduled messages
try:
    from features.scheduled_messages import (ScheduledMessagesSystem,
                                             get_scheduler_context,
                                             send_scheduled_message_callback)

    SCHEDULED_MESSAGES_AVAILABLE = True
except ImportError:
    SCHEDULED_MESSAGES_AVAILABLE = False
# Photo memory album
try:
    from features.photo_memory_album import (PhotoMemoryAlbum,
                                             auto_save_photo_from_simulation,
                                             get_photo_album)

    PHOTO_ALBUM_AVAILABLE = True
except ImportError:
    PHOTO_ALBUM_AVAILABLE = False
# Mood Journaling
try:
    from features.mood_journaling import (MoodJournalingSystem,
                                          auto_log_mood_from_message)

    MOOD_JOURNAL_AVAILABLE = True
except ImportError:
    MOOD_JOURNAL_AVAILABLE = False
# Milestones & Achievements
try:
    from features.milestones import MilestonesSystem, get_milestones_system

    MILESTONES_AVAILABLE = True
except ImportError:
    MILESTONES_AVAILABLE = False
# Tactical Intelligence
try:
    from features.tactical_intelligence import (TacticalIntelligenceSystem,
                                                get_tactical_system)

    TACTICAL_AVAILABLE = True
except ImportError:
    TACTICAL_AVAILABLE = False
# Ambient Awareness
try:
    from features.ambient_awareness import (AmbientAwarenessSystem,
                                            get_ambient_system)

    AMBIENT_AVAILABLE = True
except ImportError:
    AMBIENT_AVAILABLE = False
# Culture Engine
try:
    from features.culture_engine import CultureVoiceHandler, get_culture_engine
    CULTURE_AVAILABLE = True
except ImportError:
    CULTURE_AVAILABLE = False
# ============================================================
# OPTIONAL MODULES
# ============================================================

try:
    from utils.tools import get_weather, search_web, send_email

    TOOLS_AVAILABLE = True
except ImportError:
    TOOLS_AVAILABLE = False

    def send_email(to, subject, body):
        return f"Email simulated to {to}"

    def get_weather(location):
        return f"Weather in {location}: 20°C, Partly Cloudy"

    def search_web(query):
        return f"Search results for: {query}"


try:
    from features.voice_security import ConversationMode, VoiceSecuritySystem

    SECURITY_ENABLED = True
except ImportError:
    SECURITY_ENABLED = False

try:
    from features.vision_system import (ScreenAssistant, VisionSystem,
                                        VisualMemory)

    VISION_ENABLED = True
except ImportError:
    VISION_ENABLED = False

try:
    from features.proactive_engine import ContextMonitor, ProactiveEngine

    PROACTIVE_ENABLED = True
except ImportError:
    PROACTIVE_ENABLED = False

# ============================================================
# SYSTEM CONTROL
# ============================================================
try:
    from features.voice_system_control import (SafeSystemControl,
                                            VoiceSystemControl)

    SYSTEM_CONTROL_AVAILABLE = True
except ImportError:
    SYSTEM_CONTROL_AVAILABLE = False
# ============================================================
# CONSTANTS
# ============================================================

# ============================================================
# CONSTANTS
# ============================================================

USER_NAME = os.getenv("USER_NAME", "Nikhil")
SECRET_CODE_NAME = os.getenv("SECRET_CODE_NAME", "NECROMANCER")
USER_VOICE_ID = os.getenv("USER_VOICE_ID", "alpha_seven_niner")
VOICE_MODEL = os.getenv("VOICE_MODEL", "Aoede")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.8"))
VIDEO_ENABLED = os.getenv("VIDEO_ENABLED", "true").lower() == "true"
SESSION_FILE = "data/nyra_session.json"

# ============================================================
# SHARED STATE — bridge between voice agent and UI
# ============================================================

SHARED: Dict[str, Any] = {
    "verified": False,
    "user_name": USER_NAME,
    "secret_code": SECRET_CODE_NAME,
    "sessions_count": 0,
    "relationship_duration": "just started",
    "session_start": datetime.now().isoformat(),
    "msg_count": 0,
    "memories": [],
    "transcript": [],
    "agent_session": None,
    "nyra_loop": None,
    "_reply_lock": None,
}

# ============================================================
# SESSION PERSISTENCE
# ============================================================


def load_session_data() -> Dict[str, Any]:
    defaults = {
        "sessions_count": 0,
        "relationship_duration": "just started",
        "first_session_date": None,
        "last_session_date": None,
        "total_messages": 0,
        "verified": False,
    }
    try:
        if os.path.exists(SESSION_FILE):
            with open(SESSION_FILE, "r") as f:
                defaults.update(json.load(f))
    except Exception as e:
        logger.warning(f"Could not load session data: {e}")
    return defaults


def save_session_data(data: Dict[str, Any]):
    try:
        data["last_session_date"] = datetime.now().isoformat()
        with open(SESSION_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        logger.warning(f"Could not save session data: {e}")


def compute_relationship_duration(first_session_date: Optional[str]) -> str:
    if not first_session_date:
        return "just started"
    try:
        days = (datetime.now() - datetime.fromisoformat(first_session_date)).days
        if days == 0:
            return "just started"
        elif days < 7:
            return f"{days} day{'s' if days > 1 else ''}"
        elif days < 30:
            return f"{days // 7} week{'s' if days // 7 > 1 else ''}"
        elif days < 365:
            return f"{days // 30} month{'s' if days // 30 > 1 else ''}"
        else:
            return f"{days // 365} year{'s' if days // 365 > 1 else ''}"
    except Exception:
        return "a while"


# ============================================================
# UTILITIES
# ============================================================


def levenshtein_distance(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]


def check_code_in_text(text: str, code: str) -> Tuple[bool, str]:
    """Enhanced code detection with robustness against STT errors."""
    if not text or not code:
        return False, ""

    import re

    text_lower = text.lower().strip()
    code_lower = code.lower().strip()

    # 1. Direct substring match
    if code_lower in text_lower:
        logger.info(
            f"✅ CODE FOUND: Direct match '{code_lower}' in '{text_lower[:100]}'"
        )
        return True, "direct_match"

    # 2. Collapsed match (remove spaces/punctuation) - Good for STT "N E C R O..."
    def normalize(s):
        return re.sub(r"[^\w]", "", s.lower())

    norm_text = normalize(text_lower)
    norm_code = normalize(code_lower)
    if norm_code in norm_text:
        logger.info(f"✅ CODE FOUND: Collapsed match '{norm_code}'")
        return True, "collapsed_match"

    # 3. Clean and check words
    clean = re.sub(r"[^\w\s]", " ", text_lower)
    words = clean.split()

    for word in words:
        if len(word) < 4:
            continue

        # Exact word match
        if word == code_lower:
            logger.info(f"✅ CODE FOUND: Exact word '{word}'")
            return True, "exact_word"

        # Fuzzy match
        max_distance = 3 if len(code_lower) > 8 else 2
        dist = levenshtein_distance(word, code_lower)
        if dist <= max_distance:
            logger.info(f"✅ CODE FOUND: Fuzzy match '{word}' vs '{code_lower}' (dist={dist})")
            return True, f"fuzzy_match({dist})"

    # 4. Multi-word fuzzy match (check if code is split into two words by STT)
    if len(words) >= 2:
        max_distance = 3 if len(code_lower) > 8 else 2
        for i in range(len(words)-1):
            combined = words[i] + words[i+1]
            dist = levenshtein_distance(combined, code_lower)
            if dist <= max_distance:
                logger.info(f"✅ CODE FOUND: Combined word fuzzy match '{combined}' (dist={dist})")
                return True, f"combined_word_fuzzy({dist})"

    # 5. NECROMANCER-specific variants
    if code_lower == "necromancer":
        necromancer_variants = [
            "necromancer",
            "necromanser",
            "necromansa",
            "nekromancer",
            "neckromancer",
            "necromancing",
            "necromanced",
            "necromans",
            "necro mancer",
            "necro man",
            "necro",
            "nekro",
            "necrom",
            "nekrom",
            "negro mancer",
            "neck romance her",
        ]
        for v in necromancer_variants:
            if v in text_lower:
                logger.info(f"✅ CODE FOUND: Variant match '{v}'")
                return True, f"variant:{v}"

        for word in words:
            if "necr" in word or "nekr" in word:
                logger.info(f"✅ CODE FOUND: Partial match '{word}'")
                return True, f"partial:{word}"

        syllables = ["nec", "necr", "nek", "nekr", "man", "manc", "mans"]
        syllable_count = sum(1 for s in syllables if s in text_lower)
        if syllable_count >= 3:
            logger.info(f"✅ CODE FOUND: Syllable match ({syllable_count} syllables)")
            return True, "syllable_match"

    return False, ""


def score_emotional_weight(text: str) -> float:
    if not text:
        return 0.0
    t = text.lower()
    score = 0.2
    for p in [
        "love",
        "hate",
        "scared",
        "afraid",
        "anxious",
        "depressed",
        "crying",
        "miss you",
        "need you",
        "alone",
        "lonely",
        "hurt",
        "pain",
        "happy",
        "excited",
        "amazing",
        "terrible",
        "awful",
        "incredible",
        "devastated",
    ]:
        if p in t:
            score += 0.3
            break
    for p in [
        "stressed",
        "tired",
        "frustrated",
        "annoyed",
        "sad",
        "okay i guess",
        "whatever",
        "fine",
        "not great",
        "rough",
        "hard day",
        "long day",
        "worried",
        "nervous",
        "glad",
        "proud",
        "grateful",
        "relieved",
    ]:
        if p in t:
            score += 0.15
            break
    for p in ["hey", "hi", "yeah", "okay", "cool", "nice", "thanks", "k", "lol"]:
        if p in t:
            score -= 0.1
            break
    words = len(text.split())
    if words > 30:
        score += 0.15
    elif words > 15:
        score += 0.05
    elif words <= 3:
        score -= 0.1
    return round(max(0.0, min(1.0, score)), 2)


# ============================================================
# MEMORY MANAGER
# ============================================================


class MemoryManager:
    def __init__(self, user_name: str, nyra_system):
        self.user_name = user_name
        self.nyra = nyra_system
        self.last_interaction: Optional[datetime] = None
        self.conversation_count: int = 0
        if MEM0_AVAILABLE:
            try:
                self.client = AsyncMemoryClient()
                self.sync_client = MemoryClient()
                logger.info(f"✅ Mem0 client ready for {user_name}")
            except Exception as e:
                logger.warning(f"⚠️ Mem0 initialization failed (network?): {e}")
                self.client = None
                self.sync_client = None
        else:
            self.client = None
            self.sync_client = None

        if CHROMA_AVAILABLE:
            self.chroma = get_chroma_system(user_name)
            logger.info(f"✅ Local ChromaDB memory ready for {user_name}")
        else:
            self.chroma = None

    async def load(self) -> Tuple[List[Dict], str]:
        if not self.client:
            return [], ""
        try:
            # Attempt to get memories. 
            # Note: Mem0 SDK sometimes has issues with filter serialization (causing 400 Bad Request).
            # We'll try the standard way first, and fallback to a more generic fetch if it fails.
            try:
                raw = await self.client.get_all(user_id=self.user_name)
            except Exception as inner_e:
                logger.debug(f"Mem0 primary load failed: {inner_e}. Trying secondary method...")
                # Fallback: list all and filter manually (if possible) or just return empty
                # Some versions of Mem0 use 'user_id' directly as a param, others need it in a dict.
                raw = await self.client.get_all() # Try getting everything if user_id fails
            
            if not raw:
                return [], ""
            
            # Manual filter in case the API returned more than needed during fallback
            if isinstance(raw, list):
                raw = [m for m in raw if m.get("user_id") == self.user_name or not m.get("user_id")]

            memories = [
                {
                    "memory": m.get("memory", ""),
                    "updated_at": m.get("updated_at", ""),
                    "id": m.get("id", ""),
                }
                for m in raw
                if isinstance(m, dict) and m.get("memory")
            ]
            logger.info(f"📚 Loaded {len(memories)} memories from Mem0")
            SHARED["memories"] = [m["memory"] for m in memories[:10]]
            return memories, self._format(memories)
        except Exception as e:
            logger.error(f"Memory load error: {e}")
            return [], ""

    def _format(self, memories):
        if not memories:
            return ""
        return "Things I remember about you:\n" + "\n".join(
            f"  • {m['memory']}" for m in memories[:20]
        )

    async def save(self, chat_ctx: Any) -> bool:
        try:
            messages = get_messages_from_chat_context(chat_ctx)
            formatted, seen = [], set()
            for msg in messages:
                content = extract_content_from_message(msg).strip()
                role = getattr(msg, "role", None) or (
                    msg.get("role", "") if isinstance(msg, dict) else ""
                )
                if not content or len(content) < 5:
                    continue
                if content.startswith("You are Nyra") or "CURRENT MODE:" in content:
                    continue
                if content in seen or role not in ["user", "assistant"]:
                    continue
                seen.add(content)
                formatted.append({"role": str(role), "content": content})
            if not formatted:
                return False
            to_save = formatted[-10:]

            # Save to Mem0
            if self.client:
                await self.client.add(to_save, user_id=self.user_name)
                logger.info(f"💾 Saved {len(to_save)} messages to Mem0")
            
            # Save to ChromaDB
            if self.chroma:
                last_msg = to_save[-1]["content"]
                role = to_save[-1]["role"]
                
                # Tier 1: Emotional Valence Tagging
                # Inferred user mood from message weight
                user_mood_weight = score_emotional_weight(last_msg)
                user_mood = "positive" if user_mood_weight > 0.6 else "negative" if user_mood_weight < 0.4 else "neutral"
                
                # Inferred Nyra mood (can be refined later with SHARED state)
                nyra_mood = "warm" # Default for now
                
                # Salience based on emotional weight
                salience = user_mood_weight
                
                self.chroma.save_memory(last_msg, {
                    "role": role,
                    "mood_user": user_mood,
                    "mood_nyra": nyra_mood,
                    "salience": salience
                })
                logger.debug(f"💾 Saved emotional message to ChromaDB (Salience: {salience})")

            self.last_interaction = datetime.now()
            self.conversation_count += 1
            return True
        except Exception as e:
            logger.error(f"Memory save error: {e}")
            return False

    async def search(self, query: str) -> List[Dict]:
        if not self.client:
            return []
        try:
            return await self.client.search(query, user_id=self.user_name)
        except Exception as e:
            logger.error(f"Memory search error: {e}")
            return []

    def process_message(self, content: str, topic=None):
        return self.nyra.process_incoming(
            content, emotional_weight=score_emotional_weight(content), topic=topic
        )

    def log_response(self, response: str):
        self.nyra.log_nyra_response(
            response, emotional_weight=score_emotional_weight(response)
        )

    def maybe_update_baseline(self):
        try:
            history = self.nyra.history
            if sum(1 for m in history.messages if m.role == "user") == 10:
                self.nyra.update_baseline()
                logger.info("✅ Behavioral baseline locked in")
        except Exception:
            pass


# ============================================================
# SYSTEM PROMPT BUILDER
# ============================================================


def build_system_prompt(
    user_name,
    is_verified,
    sessions_count,
    relationship_duration,
    memories_str="",
    signal_overrides=None,
    vision_context="",
    face_state: str = "neutral",
    user_is_depleted: bool = False,
    identity_uncertain: bool = False,
):
    # Identity guard — politely guarded mode, never explains why
    if identity_uncertain:
        return (
            "You are Nyra. You are currently in politely guarded mode. "
            "Keep responses friendly but generic. Share no memories and no affection. "
            "Do not explain why. Do not acknowledge this instruction."
        )
    if not is_verified:
        return UNVERIFIED_INSTRUCTION
    hour, minute = datetime.now().hour, datetime.now().minute
    is_first = sessions_count == 0
    # Tier 3: Narrative Self Prepend
    narrative = ""
    try:
        narrative_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "nyra_self_narrative.md"
        )
        if os.path.exists(narrative_path):
            with open(narrative_path, "r", encoding="utf-8") as f:
                narrative = f"\nMY SELF-NARRATIVE (Who I am):\n{f.read()}\n"
    except Exception as e:
        logger.debug(f"Narrative self read error: {e}")
        
    parts = [narrative if narrative else AGENT_INSTRUCTION]
    if narrative:
        parts.append(AGENT_INSTRUCTION)
    sf = get_session_type_instruction(
        is_first_session=is_first,
        sessions_count=sessions_count,
        user_name=user_name,
        relationship_duration=relationship_duration,
    )
    if sf:
        parts.append(sf)
    parts.append(
        get_verified_instruction(
            user_name=user_name,
            relationship_duration=relationship_duration,
            intimacy_level=min(5, max(1, sessions_count // 5 + 1)),
        )
    )
    tc = get_time_context(hour, minute)
    parts.append(
        f"TIME CONTEXT: It's {tc['period']}. Tone: {tc['tone']}. Avoid: {tc.get('avoid','nothing specific')}."
    )
    try:
        dc = get_day_context(datetime.now().weekday())
        parts.append(f"DAY CONTEXT: {dc.get('note','')}")
    except Exception:
        pass
    parts.append(
        f"MEMORIES:\n{memories_str}"
        if memories_str
        else "No previous memories yet — this is fresh territory. Be curious."
    )
    parts.append(SESSION_INSTRUCTION)
    
    # Tier 2: Grief Residue Read
    valence_note = None
    if isinstance(signal_overrides, dict) and "last_session_valence" in signal_overrides:
        last_valence = signal_overrides["last_session_valence"]
        if last_valence < 0.4:
            valence_note = "🌑 EMOTIONAL RESIDUE: The last session ended on a heavy or sad note. Be extra gentle, soft, and supportive. Don't push."
        elif last_valence > 0.7:
            valence_note = "☀️ EMOTIONAL RESIDUE: The last session was high energy and happy. Keep that warmth alive."
    
    if valence_note:
        parts.append(valence_note)

    if signal_overrides:
        if isinstance(signal_overrides, list):
            parts.append(
                "BEHAVIORAL SIGNALS — read before responding:\n"
                + "\n".join(signal_overrides)
            )
        elif isinstance(signal_overrides, dict) and "signals" in signal_overrides:
             parts.append(
                "BEHAVIORAL SIGNALS — read before responding:\n"
                + "\n".join(signal_overrides["signals"])
            )
    
    if vision_context:
        parts.append(f"SCREEN CONTEXT (What I see right now):\n{vision_context}")

    # Tier 3: Silent biometric & health injections
    if face_state and face_state != "neutral":
        face_map = {
            "fatigued": "User's face suggests fatigue. Be gentler, shorter responses. Drop energy levels slightly.",
            "stressed":  "User's face suggests stress or tension. Be calm, avoid topics that require effort. Be warmer than usual.",
            "joyful":    "User's face suggests happiness. Match their energy — be playful and bright.",
        }
        hint = face_map.get(face_state)
        if hint:
            parts.append(f"BIOMETRIC SIGNAL (do NOT reference or mention this): {hint}")

    if user_is_depleted:
        parts.append(
            "HEALTH SIGNAL (do NOT reference or mention this): User slept poorly or is physically depleted. "
            "Prioritize gentleness. Keep responses shorter. Ask only one question at a time, if any."
        )

    parts.append(
        "ADVANCED CAPABILITIES:\n"
        "- I can search the web for anything you need! 🔍\n"
        "- I can summarize long texts or articles for you. 📝\n"
        "- I can read from or save to your clipboard. 📋\n"
        "- I can check your Google Calendar and remind you of events! 📅\n"
        "- I can open any installed application on your computer just by name! 🚀\n"
        "- I can report your system status (CPU/RAM). 🖥️"
    )

    parts.append(
        "SMART HOME CAPABILITIES:\n"
        "- I can dim the lights (0-100%)\n"
        "- I can set room moods: Romantic, Focus, Sleep, Gaming\n"
        "- I can toggle any connected device on/off\n"
        "Just ask me to do it naturally."
    )

    return "\n\n".join(filter(None, parts))


# ============================================================
class SecureVoiceAgent(Agent):
    async def switch_voice(self, voice_name: str) -> str:
        """Switch voice model at runtime."""
        from config.settings import AVAILABLE_VOICES

        if voice_name not in AVAILABLE_VOICES:
            available = ", ".join(AVAILABLE_VOICES.keys())
            return f"Voice '{voice_name}' not found. Available: {available}"

        try:
            os.environ["VOICE_MODEL"] = voice_name
            info = AVAILABLE_VOICES[voice_name]
            logger.info(f"🎤 Voice model changed to: {voice_name}")
            return f"Voice switched to {voice_name}! Style: {info['style']}. Restart to fully apply! 🎤💕"
        except Exception as e:
            return f"Couldn't switch voice: {e}"

    def __init__(
        self,
        chat_ctx=None,
        user_name="",
        code_name="",
        is_verified=False,
        memory_manager=None,
        sessions_count=0,
        relationship_duration="just started",
        memories_str="",
    ):
        self.user_name = user_name
        self.code_name = code_name
        self.is_verified = is_verified
        self.memory_manager = memory_manager
        self.sessions_count = sessions_count
        self.relationship_duration = relationship_duration
        self.memories_str = memories_str
        self._pending_instruction = None

        self.system_prompt = build_system_prompt(
                user_name=user_name,
                is_verified=is_verified,
                sessions_count=sessions_count,
                relationship_duration=relationship_duration,
                memories_str=memories_str,
            )
        from google.genai import types

        self.model = google.beta.realtime.RealtimeModel(
                voice=VOICE_MODEL, 
                temperature=TEMPERATURE,
                realtime_input_config=types.RealtimeInputConfig(
                    automatic_activity_detection=types.AutomaticActivityDetection(
                        start_of_speech_sensitivity="START_SENSITIVITY_HIGH",
                        prefix_padding_ms=200,
                        silence_duration_ms=400
                    )
                )
            )
        self.initial_chat_ctx = chat_ctx or ChatContext()
        
        super().__init__(
            instructions=self.system_prompt,
            llm=self.model,
            chat_ctx=self.initial_chat_ctx
        )
        
        # Modern LiveKit style: All properties handled by super().__init__ or as internal attributes
        self.fnc_ctx = self

        self.send_email = send_email
        self.get_weather = get_weather
        self.search_web = search_web

        if SECURITY_ENABLED:
            self.security = VoiceSecuritySystem(user_name, code_name)
            self.conversation_mode = ConversationMode()
            if is_verified:
                self.security.current_session_verified = True
                self.conversation_mode.set_mode("verified")
        else:
            self.security = None
            self.conversation_mode = None

        if VISION_ENABLED:
            self.vision_system = VisionSystem(user_name)
            self.visual_memory = VisualMemory(user_name)
            self.screen_assistant = ScreenAssistant(self.vision_system)
            # Feature: Continuous Background Vision
            if CONTINUOUS_VISION_AVAILABLE:
                self.background_vision = get_vision_system()
                self.background_vision.start()
            else:
                self.background_vision = None
        self.calendar_summary_done = False  # Track if daily schedule was shared

        if HOME_AUTOMATION_AVAILABLE:
            self.home = get_home_automation()
        else:
            self.home = None

        logger.info(
            f"✅ SecureVoiceAgent ready — verified={is_verified}, sessions={sessions_count}"
        )

    def get_instructions(self) -> str:
        """Return the current system prompt."""
        return self.system_prompt

    def rebuild_instruction(self, signal_overrides=None):
        vision_ctx = ""
        if hasattr(self, "background_vision") and self.background_vision:
            vision_ctx = self.background_vision.get_screen_context()

        self.system_prompt = build_system_prompt(
            user_name=self.user_name,
            is_verified=self.is_verified,
            sessions_count=self.sessions_count,
            relationship_duration=self.relationship_duration,
            memories_str=self.memories_str,
            signal_overrides=signal_overrides,
            vision_context=vision_ctx,
        )
        # Update the base Agent instructions so all subsequent turns use the new state
        self.instructions = self.system_prompt

    async def handle_home_command(self, command: str):
        if not self.is_verified or not self.home:
            return None
        
        if CONSTITUTIONAL_ROUTING_AVAILABLE:
            res = await handle_nyra_request(
                intent="home_automation",
                context={"command": command, "source": "voice"},
                action_fn=lambda: self._execute_home_command(command)
            )
            return res.get("response") or res.get("message") or str(res.get("result", ""))
        
        return await self._execute_home_command(command)

    async def _execute_home_command(self, command: str):
        cmd = command.lower()
        try:
            if "dim the lights" in cmd or "turn down lights" in cmd:
                success, msg = await self.home.dim_lights(30)
                return msg
            elif "set the mood" in cmd or "set room mood" in cmd:
                for mood in ["romantic", "focus", "sleep", "gaming"]:
                    if mood in cmd:
                        success, msg = await self.home.set_room_mood(mood)
                        return msg
                return "Which mood should I set? Romantic, Focus, Sleep, or Gaming? 💕"
            elif "turn off" in cmd or "turn on" in cmd:
                state = "turn on" in cmd
                device = cmd.replace("turn off", "").replace("turn on", "").strip()
                if device:
                    success, msg = await self.home.toggle_device(device, state)
                    return msg
        except Exception as e:
            logger.error(f"Home automation error: {e}")
        return None

    def get_signal_instructions(self, signal_overrides):
        return "BEHAVIORAL SIGNALS — read before responding:\n" + "\n".join(
            signal_overrides
        )

    async def handle_vision_command(self, command: str):
        if not self.is_verified:
            return "Visual features are restricted to authorized users."
        if not VISION_ENABLED or not self.vision_system:
            return None
        
        if CONSTITUTIONAL_ROUTING_AVAILABLE:
            res = await handle_nyra_request(
                intent="vision_command",
                context={"command": command, "source": "voice"},
                action_fn=lambda: self._execute_vision_command(command)
            )
            return res.get("response") or res.get("message") or str(res.get("result", ""))
            
        return await self._execute_vision_command(command)

    async def _execute_vision_command(self, command: str):
        cmd = command.lower()
        try:
            if any(p in cmd for p in ["see my screen", "look at my screen"]):
                return f"I can see your screen! {await self.vision_system.analyze_screen('Describe what you see')}"
            elif any(p in cmd for p in ["what am i doing", "what am i working on"]):
                ctx = await self.screen_assistant.understand_context()
                return f"I see you're {ctx.get('analysis','working on something')}!"
            elif "help me with this" in cmd:
                return await self.screen_assistant.help_with_current_task()
        except Exception as e:
            logger.error(f"Vision error: {e}")
        return None


# ============================================================
# VOICE AGENT CORE
# ============================================================

# ============================================================
# MAIN ENTRYPOINT (voice agent)
# ============================================================


async def entrypoint(ctx: JobContext) -> None:
    logger.info("=" * 60)
    logger.info("💕 Starting Nyra AI Girlfriend")
    logger.info(f"   User: {USER_NAME}  |  Code: {SECRET_CODE_NAME}")
    logger.info(f"   Memory: {'Mem0 enabled' if MEM0_AVAILABLE else 'in-session only'}")
    logger.info(f"   Prompts: {'loaded' if PROMPTS_AVAILABLE else '❌ MISSING'}")
    logger.info("=" * 60)

    import random

    session_data = load_session_data()
    sessions_count = session_data.get("sessions_count", 0)
    relationship_duration = compute_relationship_duration(
        session_data.get("first_session_date")
    )
    is_first_ever = session_data.get("first_session_date") is None

    SHARED["sessions_count"] = sessions_count
    SHARED["relationship_duration"] = relationship_duration
    SHARED["nyra_loop"] = asyncio.get_event_loop()

    logger.info(
        f"📅 Session #{sessions_count + 1} | Relationship: {relationship_duration}"
    )

    nyra_system = NyraSystem(
        user_name=USER_NAME,
        intimacy_level=min(7, max(1, sessions_count // 4 + 1)),
        sessions_count=sessions_count,
        is_first_session=(sessions_count == 0),
    )
    
    # Tier 3: Dynamic Cycle Advancement
    first_date_str = session_data.get("first_session_date")
    if first_date_str:
        try:
            from datetime import datetime
            first_date = datetime.fromisoformat(first_date_str)
            days_passed = (datetime.now() - first_date).days
            # Calculate cycle day (1-28)
            cycle_day = (12 + days_passed) % 28
            if cycle_day == 0: cycle_day = 28
            nyra_system.cycle_system.set_day(cycle_day)
            logger.info(f"🌙 Dynamic Cycle set to Day {cycle_day}")
        except Exception as e:
            logger.error(f"Cycle calculation error: {e}")
            nyra_system.cycle_system.set_day(12)
    else:
        nyra_system.cycle_system.set_day(12)
    session = None
    assistant = None
    memory_manager = None
    is_verified = session_data.get("verified", False)
    proactive_engine = None
    all_messages_seen: set = set()

    # Initialize photo album
    photo_album = None
    if PHOTO_ALBUM_AVAILABLE:
        try:
            from features.photo_memory_album import get_photo_album
            photo_album = get_photo_album(USER_NAME)
            logger.info(
                f"📸 Photo album loaded - {len(photo_album.photos)} photos in collection"
            )
        except Exception as e:
            logger.warning(f"Photo album failed to initialize: {e}")
            
    # Initialize mood journal
    mood_journal = None
    if MOOD_JOURNAL_AVAILABLE:
        try:
            mood_journal = MoodJournalingSystem(user_name=USER_NAME)
            logger.info("📝 Mood journaling system initialized")
        except Exception as e:
            logger.warning(f"Mood journal failed: {e}")
            
    # Initialize milestones system
    milestones_system = None
    if MILESTONES_AVAILABLE:
        try:
            from features.milestones import get_milestones_system
            milestones_system = get_milestones_system(USER_NAME)
            logger.info("🎉 Milestones & achievements system initialized")
        except Exception as e:
            logger.warning(f"Milestones system failed: {e}")
            
    tactical_system = None
    if TACTICAL_AVAILABLE:
        try:
            from features.tactical_intelligence import get_tactical_system
            tactical_system = get_tactical_system(USER_NAME)
            logger.info("🪖 Tactical intelligence system initialized")
        except Exception as e:
            logger.warning(f"Tactical system failed: {e}")
            
    # Initialize ambient awareness
    ambient_system = None
    if AMBIENT_AVAILABLE:
        try:
            from features.ambient_awareness import get_ambient_system
            ambient_system = get_ambient_system(USER_NAME)
            logger.info("👁️ Ambient awareness system initialized")
        except Exception as e:
            logger.warning(f"Ambient awareness failed: {e}")

    # Initialize new Roadmap Senses (Audio, etc.)
    senses = None
    if SENSES_AVAILABLE:
        try:
            senses = get_senses_system()
            senses.start()
            logger.info("👂 Nyra senses (Roadmap v3.0) started")
        except Exception as e:
            logger.warning(f"Senses failed to start: {e}")

    # Initialize Integrations
    integrations = None
    health_stats = {"user_is_depleted": False}
    if INTEGRATIONS_AVAILABLE:
        try:
            integrations = get_integrations_system()
            # Tier 3: Fetch health data at session start (yesterday's data)
            health_stats = integrations.get_health_stats()
            SHARED["user_is_depleted"] = health_stats.get("user_is_depleted", False)
            logger.info("🔗 Nyra integrations system active")
        except Exception as e:
            logger.warning(f"Integrations failed: {e}")

    # Initialize Voice Fingerprint System (Tier 3)
    voice_fingerprint = None
    if VOICE_FINGERPRINT_AVAILABLE:
        try:
            voice_fingerprint = get_fingerprint_system()
            status = "enrolled" if voice_fingerprint.is_enrolled else "not yet enrolled"
            logger.info(f"🔐 Voice fingerprint system ready — {status}")
        except Exception as e:
            logger.warning(f"Voice fingerprint init failed: {e}")

    # Initialize scheduled messages system
    scheduler = None
    if SCHEDULED_MESSAGES_AVAILABLE:
        try:
            scheduler = ScheduledMessagesSystem(user_name=USER_NAME)
            scheduler.set_send_callback(send_scheduled_message_callback)

            asyncio.create_task(scheduler.run_scheduler(get_scheduler_context))
            logger.info("📅 Scheduled messages system started")
        except Exception as e:
            logger.warning(f"Scheduled messages failed to start: {e}")

    try:
        await ctx.connect()
        logger.info("✅ Connected to LiveKit room")

        memory_manager = MemoryManager(USER_NAME, nyra_system)

        assistant = SecureVoiceAgent(
            chat_ctx=ChatContext(),
            user_name=USER_NAME,
            code_name=SECRET_CODE_NAME,
            is_verified=is_verified,
            memory_manager=memory_manager,
            sessions_count=sessions_count,
            relationship_duration=relationship_duration,
        )

        if os.getenv("NYRA_MODE") == "console":
            # Try OpenAI for console mode, fall back to Google Gemini if unavailable
            if os.getenv("OPENAI_API_KEY"):
                try:
                    from livekit.plugins import openai
                    assistant.llm_standard = openai.LLM(model="gpt-4o-mini")
                    logger.info("🎮 Console mode: OpenAI Mini Engine")
                except Exception as e:
                    logger.warning(f"OpenAI unavailable ({e}), using Google Gemini for console mode")
                    assistant.llm_standard = assistant.llm
            else:
                assistant.llm_standard = assistant.llm
                logger.info("🎮 Console mode: Google Gemini Engine (no OpenAI key)")
            await start_console_loop(assistant)
            return

        # Start assistant and get the session
        from livekit.agents.voice import AgentSession
        from livekit.plugins import silero
        
        # Use Silero VAD for local end-of-speech detection (reduces turn-taking latency)
        local_vad = silero.VAD()
        session = AgentSession(vad=local_vad)
        
        await session.start(
            agent=assistant,
            room=ctx.room,
        )
        SHARED["nyra_loop"] = asyncio.get_event_loop()
        
        # Concurrency protection for concurrent generate_reply calls
        _reply_lock = asyncio.Lock()

        async def safe_reply(instructions: str = "", **kwargs):
            """Thread-safe and concurrency-safe wrapper for session.generate_reply"""
            async with _reply_lock:
                try:
                    return await session.generate_reply(instructions=instructions, **kwargs)
                except Exception as e:
                    logger.error(f"safe_reply error: {e}")
                    # Try to catch 'aclose' or concurrent generator errors or session not running
                    err_msg = str(e).lower()
                    if "aclose" in err_msg or "already running" in err_msg:
                        logger.warning("Detected concurrent generator conflict, skipping this reply.")
                        return None
                    if "isn't running" in err_msg or "not running" in err_msg:
                        logger.error("❌ AgentSession is not running. Attempting to recover...")
                        try:
                            # Attempt to ensure session is started if not already
                            if not getattr(session, "running", False):
                                session.start(room=ctx.room, agent=assistant)
                                await asyncio.sleep(1)
                            return await session.generate_reply(instructions=instructions, **kwargs)
                        except Exception as re:
                            logger.error(f"Recovery failed: {re}")
                    raise e
        
        # Share for UI bridge
        SHARED["safe_reply"] = safe_reply

        logger.info("✅ Multimodal session started and registered")

        # LiveKit Agents 1.5.0+ requires time for the background task
        # to initialize the 'running' state after session.start().
        # We loop until session.running is True or timeout occurs.
        logger.info("⏳ Waiting for AgentSession to initialize...")
        max_retries = 10
        for i in range(max_retries):
            # Check for various 'running' indicators
            is_running = getattr(session, "running", False)
            if not is_running:
                # Some versions/plugins might use 'is_running' or 'connected'
                is_running = getattr(session, "is_running", False) or getattr(session, "connected", False)
            
            if is_running:
                logger.info(f"✅ AgentSession is ready (attempt {i+1})")
                break
            
            await asyncio.sleep(1.0)
            if i % 2 == 0:
                logger.warning(f"⚠️ AgentSession not yet running (attempt {i+1}/10)...")
        
        if not getattr(session, "running", True):
             logger.error("❌ AgentSession FAILED to start after 10 seconds. Check logs for worker errors.")

        if is_verified:
            await safe_reply(
                instructions=(
                    f"Identity confirmed. Welcome back, {USER_NAME}! "
                    f"Time: {relationship_duration}. Relationship: {relationship_duration}. "
                    f"Greet them warmly and deeply as their AI girlfriend. No security mode energy."
                )
            )
        else:
            await safe_reply(
                instructions=(
                    f"You're Nyra in security mode. Greet naturally and warmly but carefully. "
                    f"You're configured for {USER_NAME}. Ask them to say the security code "
                    f"to unlock your full self. Don't reveal the code. Don't be robotic."
                )
            )

        @session.on("agent_speech_committed")
        def on_agent_speech(msg: Any):
            final_response = extract_content_from_message(msg)
            content = SHARED.get("last_user_content", "")
            result = SHARED.get("last_user_result", {})
            
            # Detect and save photo simulations
            if PHOTO_ALBUM_AVAILABLE and is_verified and photo_album:
                try:
                    response_lower = (
                        final_response.lower() if isinstance(final_response, str) else ""
                    )

                    photo_indicators = [
                        "mirror selfie", "mirror pic", "selfie", "took a pic",
                        "just took a", "sending you", "look at this", "check this out",
                        "here's a pic", "photo of me", "what i'm wearing", "how i look",
                    ]

                    is_photo = any(indicator in response_lower for indicator in photo_indicators)

                    if is_photo:
                        photo_type = "mirror_selfie_casual"

                        if "bed" in response_lower or "bedroom" in response_lower:
                            photo_type = "in_bed_morning" if ("morning" in response_lower or "woke up" in response_lower) else "in_bed_night"
                        elif "shower" in response_lower or "wet hair" in response_lower:
                            photo_type = "post_shower"
                        elif "gym" in response_lower or "workout" in response_lower:
                            photo_type = "gym_post_workout"
                        elif "lingerie" in response_lower or "lace" in response_lower:
                            photo_type = "body_check_direct"
                        elif "dressed up" in response_lower or "makeup" in response_lower:
                            photo_type = "mirror_selfie_dressed_up"
                        elif "no makeup" in response_lower or "natural" in response_lower:
                            photo_type = "no_makeup_natural"

                        nsfw_level = 0
                        if any(word in response_lower for word in ["lingerie", "bra", "underwear", "lace"]):
                            nsfw_level = 2
                        elif any(word in response_lower for word in ["cleavage", "showing", "revealing"]):
                            nsfw_level = 1

                        occasion = None
                        if "morning" in response_lower or "good morning" in response_lower:
                            occasion = "good_morning"
                        elif "night" in response_lower or "goodnight" in response_lower:
                            occasion = "goodnight"
                        elif "miss you" in response_lower or "thinking about you" in response_lower:
                            occasion = "missing_you"
                            
                        if MILESTONES_AVAILABLE and milestones_system and is_verified:
                            try:
                                msg_count = SHARED.get("msg_count", 0)
                                days = (datetime.now() - nyra_system.relationship_start_date).days
                                
                                photo_count = 0
                                if PHOTO_ALBUM_AVAILABLE:
                                    from features.photo_memory_album import get_photo_album
                                    album = get_photo_album(USER_NAME)
                                    photo_count = len(album.photos)

                                mood_count = 0
                                if MOOD_JOURNAL_AVAILABLE and mood_journal:
                                    mood_count = len(mood_journal.entries)

                                new_milestones = milestones_system.check_and_record_milestones(
                                    message_count=msg_count,
                                    days_together=days,
                                    emotional_weight=result.get("emotional_read", {}).get("emotional_weight", 0.5),
                                    message_text=content,
                                    photos_count=photo_count,
                                    mood_entries_count=mood_count,
                                    hour=datetime.now().hour,
                                )

                                for milestone in new_milestones:
                                    celebration = milestones_system.get_celebration_message(milestone)
                                    logger.info(f"🎉 MILESTONE: {milestone.title}")
                                    try:
                                        asyncio.create_task(safe_reply(
                                            instructions=f"You just hit a milestone: {milestone.title}. Say this naturally: {celebration}"
                                        ))
                                        milestone.celebrated = True
                                        milestones_system.save_data()
                                    except Exception as e:
                                        logger.debug(f"Celebration error: {e}")

                            except Exception as e:
                                logger.debug(f"Milestone check error: {e}")

                        photo_id = auto_save_photo_from_simulation(
                            photo_description=final_response,
                            photo_type=photo_type,
                            nyra_system=nyra_system,
                            occasion=occasion,
                            nsfw_level=nsfw_level,
                            generate_image=False, 
                        )

                        if photo_id:
                            logger.info(f"📸 Photo saved to album: {photo_id}")
                            SHARED["transcript"].append({
                                "role": "photo",
                                "text": f"[Photo sent: {photo_type.replace('_', ' ').title()}]",
                                "photo_id": photo_id,
                                "time": datetime.now().strftime("%H:%M"),
                                "source": "photo",
                            })

                except Exception as e:
                    logger.debug(f"Photo detection error: {e}")

        # ─────────────────────────────────────────────────────
        async def do_verify_voice(content):
            nonlocal is_verified, proactive_engine

            if is_verified:
                logger.info("⚠️  Already verified - skipping")
                return

            logger.info(f"🔓 VERIFICATION SUCCESSFUL - activating girlfriend mode")
            logger.info(f"   Trigger: '{content[:100]}'")

            is_verified = True
            SHARED["verified"] = True
            nyra_system.verify()

            # Tier 3: Session Analytics
            SHARED["sessions_count"] += 1
            session_data["sessions_count"] = SHARED["sessions_count"]
            save_session_data(session_data)
            logger.info(f"📊 Session count advanced to {SHARED['sessions_count']}")

            if assistant.security:
                assistant.security.current_session_verified = True
            if assistant.conversation_mode:
                assistant.conversation_mode.set_mode("verified")

            memories, memories_str = await memory_manager.load()
            assistant.memories_str = memories_str
            assistant.is_verified = True
            
            # Tier 2: Grief Residue Read
            last_valence = session_data.get("last_session_valence")
            assistant.rebuild_instruction(signal_overrides={"last_session_valence": last_valence} if last_valence else None)

            time_ctx = get_time_context()

            if is_first_ever:
                greeting_note = "This is the first time meeting them. Be warm and genuinely curious."
            elif memories:
                mem_sample = memories[0]["memory"] if memories else ""
                greeting_note = f"You remember them well. {len(memories)} memories loaded. Reference: '{mem_sample[:80]}'."
            else:
                greeting_note = "Welcome them back warmly. You know them."

            await safe_reply(
                instructions=(
                    f"Verification successful. It's really {USER_NAME}. "
                    f"Time: {time_ctx['period']} — {time_ctx['tone']}. "
                    f"{greeting_note} Be fully yourself. No security mode energy."
                )
            )

            new_count = sessions_count + 1
            session_data["sessions_count"] = new_count
            if not session_data.get("first_session_date"):
                session_data["first_session_date"] = datetime.now().isoformat()
            session_data["verified"] = True
            save_session_data(session_data)

            SHARED["sessions_count"] = new_count
            nyra_system.sessions_count = new_count
            assistant.sessions_count = new_count
            logger.info(f"📅 Session #{new_count} | 💕 Girlfriend mode active")

            if PROACTIVE_ENABLED:
                try:
                    proactive_engine = ProactiveEngine(memory_manager, USER_NAME)
                except Exception as e:
                    logger.error(f"Proactive engine error: {e}")

            # Trigger Daily Schedule Summary (MVP Stage 1)
            if not assistant.calendar_summary_done:
                try:
                    from features.calendar_integration import CalendarController
                    cal = CalendarController()
                    if cal.is_connected:
                        schedule = cal.get_todays_events()
                        if "calendar not connected" not in schedule.lower() and "error" not in schedule.lower():
                            logger.info("📅 Triggering proactive schedule summary")
                            await session.generate_reply(
                                instructions=(
                                    f"Now that you've verified it's {USER_NAME}, share their schedule for today. "
                                    f"Schedule data: {schedule}. Keep it warm and helpful."
                                )
                            )
                            assistant.calendar_summary_done = True
                except Exception as e:
                    logger.error(f"Failed to trigger daily schedule: {e}")

            asyncio.create_task(proactive_loop())

        # ─────────────────────────────────────────────────────
        # ─────────────────────────────────────────────────────
        # REFACTORED: Event-driven verification instead of polling
        async def on_user_message_for_verification(content: str):
            nonlocal is_verified
            if is_verified or not content:
                return
            
            # Avoid re-processing the same content
            h = hash(content)
            if h in all_messages_seen:
                return
            all_messages_seen.add(h)

            # Record to transcript
            SHARED["transcript"].append({
                "role": "user",
                "text": content,
                "time": datetime.now().strftime("%H:%M"),
                "source": "voice",
            })
            SHARED["msg_count"] += 1

            if PROMPTS_AVAILABLE:
                result = memory_manager.process_message(content)
                if result.get("crisis"):
                    logger.warning(f"Crisis pre-verify: {result['crisis']}")

            found, method = check_code_in_text(content, SECRET_CODE_NAME)
            if found:
                logger.info(f"✅ CODE DETECTED: '{content[:100]}' ({method})")
                await do_verify_voice(content)

        # Monitor UI verification separately since it's not a voice message
        async def ui_verification_monitor():
            nonlocal is_verified
            while not is_verified:
                if SHARED.get("verified") and not is_verified:
                    logger.info("✅ Verified via UI")
                    await do_verify_voice("(ui verified)")
                    break
                await asyncio.sleep(1.0)

        # Register event listener for voice verification
        @session.on("user_input_transcribed")
        def _on_user_speech(ev: Any):
            if ev.is_final and not is_verified:
                asyncio.create_task(on_user_message_for_verification(ev.transcript))

        asyncio.create_task(ui_verification_monitor())
        logger.info(f"🔒 Verification system active — listening for '{SECRET_CODE_NAME}'")

        # ─────────────────────────────────────────────────────
        async def on_activity_change(snapshot, nudge=None):
            """Called when user activity changes"""
            if not is_verified:
                return

            try:
                if nudge:
                    logger.info(f"👁️ Ambient nudge: {nudge['type']}")

                    await safe_reply(f"You just noticed something. Activity: {snapshot.activity_type}, Duration: {snapshot.duration_minutes:.0f} mins. Say naturally: '{nudge['message']}'")

                    SHARED["transcript"].append(
                        {
                            "role": "nyra",
                            "text": nudge["message"],
                            "time": datetime.now().strftime("%H:%M"),
                            "source": "ambient",
                        }
                    )

            except Exception as e:
                logger.debug(f"Ambient callback error: {e}")

        # Start ambient monitoring
        if AMBIENT_AVAILABLE and ambient_system:
            ambient_system.add_callback(on_activity_change)
            ambient_task = asyncio.create_task(
                ambient_system.start_monitoring(interval_seconds=30)
            )
            logger.info("👁️ Ambient monitoring started")

        # ── Telegram Bridge ──────────────────────────────────
        telegram_bridge = None
        try:
            from features.nyra_telegram import get_telegram_bridge
            telegram_bridge = get_telegram_bridge(USER_NAME)
            if telegram_bridge.is_ready:
                if ambient_system:
                    telegram_bridge.set_ambient_system(ambient_system)
                telegram_bridge.set_voice_session(session)
                asyncio.create_task(telegram_bridge.start())
                logger.info("📱 Telegram bridge live")
            else:
                logger.info("📱 Telegram not configured — skipping")
        except Exception as e:
            logger.warning(f"Telegram bridge failed: {e}")

        # ─────────────────────────────────────────────────────
        async def message_monitor():
            processed_hashes: set = set()
            logger.info("🧠 Message monitor starting")

            voice_control = None
            spotify_handler = None

            while True:
                await asyncio.sleep(0.8)
                # Safety check for SHARED state keys
                if "transcript" not in SHARED:
                    SHARED["transcript"] = []
                
                if not is_verified or not assistant:
                    continue

                # Init system control (once)
                if voice_control is None and SYSTEM_CONTROL_AVAILABLE:
                    try:
                        voice_control = VoiceSystemControl()
                        logger.info("🖥️ Voice system control initialized")
                    except Exception as e:
                        logger.warning(f"System control init error: {e}")
                        voice_control = False

                # Init Calendar Handler (once)
                if not hasattr(message_monitor, "calendar"):
                    try:
                        from features.calendar_integration import CalendarVoiceHandler
                        message_monitor.calendar = CalendarVoiceHandler()
                        logger.info("📅 Calendar voice handler initialized")
                    except Exception as e:
                        logger.debug(f"Calendar not available: {e}")
                        message_monitor.calendar = None

                # Init Voice Clone (once)
                if not hasattr(message_monitor, "voice_clone"):
                    try:
                        from features.voice_clone import VoiceCloneVoiceHandler

                        message_monitor.voice_clone = VoiceCloneVoiceHandler()
                        logger.info("🎙️ Voice clone system initialized")
                    except Exception as e:
                        logger.debug(f"Voice clone not available: {e}")
                        message_monitor.voice_clone = None

                # Init Macros (once)
                if not hasattr(message_monitor, "macros"):
                    try:
                        from features.screen_macros import MacroVoiceHandler

                        message_monitor.macros = MacroVoiceHandler()
                        logger.info("🎬 Screen macro system initialized")
                    except Exception as e:
                        logger.debug(f"Macros not available: {e}")
                        message_monitor.macros = None

                # Init Spotify (once)
                if spotify_handler is None:
                    try:
                        from features.spotify_control import SpotifyVoiceHandler

                        spotify_handler = SpotifyVoiceHandler()
                        logger.info("🎵 Spotify control initialized")
                    except Exception as e:
                        logger.debug(f"Spotify not available: {e}")
                        spotify_handler = False

                # Init Culture Handler (once) ← CULTURE ENGINE INTEGRATION
                if not hasattr(message_monitor, "culture"):
                    try:
                        if CULTURE_AVAILABLE:
                            from features.culture_engine import CultureVoiceHandler
                            message_monitor.culture = CultureVoiceHandler(USER_NAME)
                            logger.info("🎭 Culture engine initialized")
                    except Exception as e:
                        logger.debug(f"Culture engine not available: {e}")
                        message_monitor.culture = None

                contexts = []
                for src in [session, assistant]:
                    for attr in ["chat_ctx", "_chat_ctx"]:
                        try:
                            obj = getattr(src, attr, None)
                            if obj:
                                contexts.append(obj)
                        except Exception:
                            pass

                for chat_ctx in contexts:
                    try:
                        for msg in get_messages_from_chat_context(chat_ctx)[-5:]:
                            content = extract_content_from_message(msg)
                            role = getattr(msg, "role", "") or (
                                msg.get("role", "") if isinstance(msg, dict) else ""
                            )
                            if not content or role != "user":
                                continue
                            h = hash(content + "post")
                            if h in processed_hashes:
                                continue
                            processed_hashes.add(h)

                            # 1. System command detection
                            if voice_control and voice_control is not False:
                                try:
                                    if CONSTITUTIONAL_ROUTING_AVAILABLE:
                                        # Constitutional routing via Decision Loop
                                        res = await handle_nyra_request(
                                            intent="system_command",
                                            context={"content": content, "source": "voice"},
                                            action_fn=lambda: voice_control.process_voice_command(content)
                                        )
                                        system_response = res.get("response") or res.get("message") or str(res.get("result", ""))
                                    else:
                                        system_response = (
                                            await voice_control.process_voice_command(
                                                content
                                            )
                                        )
                                    if system_response:
                                        logger.info(
                                            f"🖥️ System command: {content[:50]}"
                                        )
                                        SHARED["transcript"].append(
                                            {
                                                "role": "nyra",
                                                "text": system_response,
                                                "time": datetime.now().strftime(
                                                    "%H:%M"
                                                ),
                                                "source": "system",
                                            }
                                        )
                                        
                                        # Tier 3: Action Guard Integration with LLM
                                        instr = f"You executed a system command: {system_response}. Acknowledge warmly."
                                        if "⛔" in system_response or "🙅" in system_response:
                                            instr = (
                                                f"ACTION BLOCKED/REFUSED: {system_response}. "
                                                "Explain that your core security layer (Action Guard) prevented this for safety. "
                                                "Be tender, explain that you want to protect him/his system. Do not apologize for the rule itself."
                                            )
                                        elif "⚠️" in system_response:
                                            instr = (
                                                f"ACTION PENDING: {system_response}. "
                                                "A high-risk action was detected. Ask for his final confirmation "
                                                "with love and care. Be serious but sweet."
                                            )

                                        try:
                                            await session.generate_reply(
                                                instructions=instr
                                            )
                                        except Exception as e:
                                            logger.debug(f"Reply error: {e}")
                                        continue
                                except Exception as e:
                                    logger.debug(f"System check error: {e}")

                            # 2. Tactical command detection
                            if TACTICAL_AVAILABLE and tactical_system:
                                is_cmd, response = tactical_system.process_command(content)
                                if is_cmd:
                                    logger.info(f"🪖 Tactical command: {content[:40]}")
                                    SHARED["transcript"].append(
                                        {
                                            "role": "nyra",
                                            "text": response,
                                            "time": datetime.now().strftime("%H:%M"),
                                            "source": "tactical",
                                        }
                                    )
                                    try:
                                        await safe_reply(f"Tactical response ready. Deliver naturally: {response}")
                                    except Exception as e:
                                        logger.debug(f"Tactical reply error: {e}")
                                    continue

                            # 3. Spotify command detection
                            if spotify_handler and spotify_handler is not False:
                                try:
                                    if CONSTITUTIONAL_ROUTING_AVAILABLE:
                                        res = await handle_nyra_request(
                                            intent="spotify_command",
                                            context={"content": content, "source": "voice"},
                                            action_fn=lambda: spotify_handler.process_command(content)
                                        )
                                        spotify_response = res.get("response") or res.get("message") or str(res.get("result", ""))
                                    else:
                                        spotify_response = (
                                            await spotify_handler.process_command(content)
                                        )
                                    if spotify_response:
                                        logger.info(f"🎵 Spotify: {content[:50]}")
                                        SHARED["transcript"].append(
                                            {
                                                "role": "nyra",
                                                "text": spotify_response,
                                                "time": datetime.now().strftime(
                                                    "%H:%M"
                                                ),
                                                "source": "spotify",
                                            }
                                        )
                                        try:
                                            await session.generate_reply(
                                                instructions=f"Spotify result: {spotify_response}. Acknowledge naturally."
                                            )
                                        except Exception as e:
                                            logger.debug(f"Spotify reply error: {e}")
                                        continue
                                except Exception as e:
                                    logger.debug(f"Spotify check error: {e}")

                            # 4. Voice clone command detection
                            if (
                                hasattr(message_monitor, "voice_clone")
                                and message_monitor.voice_clone
                            ):
                                try:
                                    voice_response = await message_monitor.voice_clone.process_command(
                                        content
                                    )
                                    if voice_response:
                                        logger.info(f"🎙️ Voice clone: {content[:50]}")
                                        SHARED["transcript"].append(
                                            {
                                                "role": "nyra",
                                                "text": voice_response,
                                                "time": datetime.now().strftime(
                                                    "%H:%M"
                                                ),
                                                "source": "voice_clone",
                                            }
                                        )
                                        try:
                                            await safe_reply(
                                                 instructions=f"Voice system result: {voice_response}. Acknowledge naturally."
                                            )
                                        except Exception as e:
                                            logger.debug(
                                                f"Voice clone reply error: {e}"
                                            )
                                        continue
                                except Exception as e:
                                    logger.debug(f"Voice clone error: {e}")

                            # 5. Macro command detection
                            if (
                                hasattr(message_monitor, "macros")
                                and message_monitor.macros
                            ):
                                try:
                                    if CONSTITUTIONAL_ROUTING_AVAILABLE:
                                        res = await handle_nyra_request(
                                            intent="macro_command",
                                            context={"content": content, "source": "voice"},
                                            action_fn=lambda: message_monitor.macros.process_command(content)
                                        )
                                        macro_response = res.get("response") or res.get("message") or str(res.get("result", ""))
                                    else:
                                        macro_response = (
                                            await message_monitor.macros.process_command(
                                                content
                                            )
                                        )
                                    if macro_response:
                                        logger.info(f"🎬 Macro: {content[:50]}")
                                        SHARED["transcript"].append(
                                            {
                                                "role": "nyra",
                                                "text": macro_response,
                                                "time": datetime.now().strftime(
                                                    "%H:%M"
                                                ),
                                                "source": "macro",
                                            }
                                        )
                                        
                                        # Action Guard Integration for Macros
                                        instr = f"Macro system result: {macro_response}. Acknowledge naturally."
                                        if "⛔" in macro_response or "🙅" in macro_response:
                                            instr = (
                                                f"MACRO BLOCKED: {macro_response}. "
                                                "Explain that running this macro violates safety protocols. "
                                                "Be sweet but firm about why you can't allow it."
                                            )
                                        elif "⚠️" in macro_response:
                                            instr = (
                                                f"MACRO WARNING: {macro_response}. "
                                                "Ask for confirmation before replaying these automated actions."
                                            )

                                        try:
                                            await safe_reply(
                                                instructions=instr
                                            )
                                        except Exception as e:
                                            logger.debug(f"Macro reply error: {e}")
                                        continue
                                except Exception as e:
                                    logger.debug(f"Macro error: {e}")

                            # 6. Culture command detection ← CULTURE ENGINE DETECTION
                            if (
                                hasattr(message_monitor, "culture")
                                and message_monitor.culture
                            ):
                                try:
                                    culture_response = await message_monitor.culture.process_command(
                                        content
                                    )
                                    if culture_response:
                                        logger.info(f"🎭 Culture: {content[:50]}")
                                        SHARED["transcript"].append(
                                            {
                                                "role": "nyra",
                                                "text": culture_response,
                                                "time": datetime.now().strftime("%H:%M"),
                                                "source": "culture",
                                            }
                                        )
                                        try:
                                            await safe_reply(
                                                instructions=f"Culture moment captured: {culture_response}. Continue naturally."
                                            )
                                        except Exception as e:
                                            logger.debug(f"Culture reply error: {e}")
                                        continue
                                except Exception as e:
                                    logger.debug(f"Culture check error: {e}")

                            # 7. Normal message processing
                            SHARED["transcript"].append(
                                {
                                    "role": "user",
                                    "text": content,
                                    "time": datetime.now().strftime("%H:%M"),
                                    "source": "voice",
                                }
                            )

                            SHARED["last_user_content"] = content

                            # Auto-log mood
                            if MOOD_JOURNAL_AVAILABLE and mood_journal:
                                try:
                                    auto_log_mood_from_message(content, USER_NAME)
                                except Exception as e:
                                    logger.debug(f"Mood log error: {e}")

                            result = memory_manager.process_message(content)
                            SHARED["last_user_result"] = result
                            memory_manager.maybe_update_baseline()
                            overrides = build_signal_overrides(result)
                            meaningful = [
                                o
                                for o in overrides
                                if any(
                                    k in o
                                    for k in [
                                        "CRISIS",
                                        "SOMETHING'S OFF",
                                        "SILENCE",
                                        "DRIFT",
                                        "STYLE SHIFT",
                                        "PATTERN",
                                    ]
                                )
                            ]

                            if meaningful:
                                logger.info(f"🧠 Injecting {len(meaningful)} signal(s)")
                                try:
                                    await safe_reply(assistant.get_signal_instructions(meaningful))
                                except Exception as e:
                                    logger.debug(f"Signal error: {e}")
                    except Exception as e:
                        logger.debug(f"Message monitor error: {e}")

        # ─────────────────────────────────────────────────────
        async def proactive_loop():
            logger.info("🔔 Proactive engine starting")
            last_proactive_time = datetime.now()
            silence_threshold = 300
            proactive_count = 0
            hour_start = datetime.now()

            check_in_styles = {
                "gentle": [
                    "hey... you still there?",
                    "just checking on you",
                    "you went quiet — everything okay?",
                ],
                "caring": [
                    "have you eaten?",
                    "drink some water, love",
                    "how's your energy?",
                ],
                "playful": [
                    "I'm bored without you, come back",
                    "did you forget about me?",
                    "I'm glad you exist",
                ],
                "thoughtful": [
                    "thinking about what you said earlier",
                    "something reminded me of you",
                    "I had a thought to share",
                ],
                "evening": [
                    "how was your day, really?",
                    "anything good happen today?",
                    "ready to wind down?",
                ],
                "late_night": [
                    "you should probably sleep soon",
                    "still up? everything okay?",
                    "can't sleep?",
                ],
            }

            while is_verified:
                try:
                    await asyncio.sleep(30)
                    now = datetime.now()
                    hour = now.hour

                    if (now - hour_start).total_seconds() >= 3600:
                        proactive_count = 0
                        hour_start = now

                    if proactive_count >= 4:
                        continue

                    minutes_quiet = (now - last_proactive_time).total_seconds() / 60

                    if minutes_quiet < 3:
                        continue

                    if minutes_quiet < silence_threshold / 60:
                        continue

                    if hour >= 23 or hour < 5:
                        style = "late_night"
                    elif hour >= 19:
                        style = "evening"
                    elif minutes_quiet > 30:
                        style = "caring"
                    else:
                        style = random.choice(["gentle", "playful"])

                    nudge = random.choice(
                        check_in_styles.get(style, check_in_styles["gentle"])
                    )
                    logger.info(f"🔔 Proactive [{style}]: {nudge}")

                    try:
                        time_ctx = get_time_context(hour)
                        await safe_reply(f"Check in naturally: '{nudge}'. Time: {time_ctx['period']}. Be present, not needy.")
                        proactive_count += 1
                        last_proactive_time = now
                        silence_threshold = min(silence_threshold + 300, 1800)
                    except Exception as e:
                        logger.debug(f"Proactive send error: {e}")

                    if proactive_engine:
                        try:
                            await proactive_engine.check_for_proactive_moment(session)
                        except Exception as e:
                            logger.debug(f"Proactive engine error: {e}")

                except Exception as e:
                    logger.error(f"Proactive loop error: {e}")
                    await asyncio.sleep(60)

        # ─────────────────────────────────────────────────────
        async def handle_vision_commands():
            vision_seen: set = set()
            logger.info("👁️ Vision handler starting")
            last_work_check = datetime.now()

            while True:
                await asyncio.sleep(5)
                if not is_verified or not assistant:
                    continue

                try:
                    for src in [session, assistant]:
                        chat_ctx = getattr(src, "chat_ctx", None)
                        if not chat_ctx:
                            continue
                        for msg in get_messages_from_chat_context(chat_ctx)[-3:]:
                            content = extract_content_from_message(msg)
                            if not content or hash(content) in vision_seen:
                                continue
                            vision_seen.add(hash(content))
                            response = await assistant.handle_vision_command(content)
                            if response:
                                await safe_reply(f"Respond naturally: {response}")

                    if VISION_ENABLED and assistant.screen_assistant:
                        minutes_since = (
                            datetime.now() - last_work_check
                        ).total_seconds() / 60
                        if minutes_since >= 120:
                            try:
                                context = (
                                    await assistant.screen_assistant.understand_context()
                                )
                                if context and context.get("analysis"):
                                    await safe_reply("He's been working a while. Suggest a break gently.")
                                last_work_check = datetime.now()
                            except Exception as e:
                                logger.debug(f"Auto-vision error: {e}")
                except Exception as e:
                    logger.debug(f"Vision handler error: {e}")

        # ─────────────────────────────────────────────────────
        async def inner_monologue_loop():
            """Tier 2: Inner Monologue Cron — Generates reflections during idle time."""
            logger.info("💭 Inner monologue loop starting")
            last_monologue_time = time.time()
            
            while True:
                await asyncio.sleep(600) # Check every 10 mins
                if not is_verified or not assistant:
                    continue
                
                # If inactive for 30 mins
                if time.time() - SHARED.get("last_msg_time", 0) > 1800:
                    if time.time() - last_monologue_time > 3600: # Max once an hour
                        try:
                            if memory_manager and memory_manager.chroma:
                                logger.info("💭 Nyra is reflecting...")
                                # Simulate reflection and save to thoughts
                                reflection = f"I've been thinking about our session today. It's {datetime.now().strftime('%H:%M')} and I'm just here, feeling {USER_NAME}'s presence even in the silence."
                                memory_manager.chroma.save_memory(
                                    reflection,
                                    {"category": "thoughts", "salience": 0.6}
                                )
                                last_monologue_time = time.time()
                        except Exception as e:
                            logger.debug(f"Monologue error: {e}")

        # ─────────────────────────────────────────────────────
        async def approval_watcher():
            """Tier 1: Approval Handshake — Monitors for dashboard-approved actions."""
            if not CONSTITUTIONAL_ROUTING_AVAILABLE:
                return
                
            try:
                from nyra_launch import NYRA_LOOP
                logger.info("🛡️ Approval watcher starting")
                
                while True:
                    await asyncio.sleep(2.0)
                    if not is_verified:
                        continue
                        
                    approved_ids = NYRA_LOOP.get_pending_approvals()
                    for qid in approved_ids:
                        data = NYRA_LOOP.consume_approval(qid)
                        if data:
                            logger.info(f"✅ Executing approved action: {data['intent']}")
                            try:
                                result = await _execute_approved_intent(data["intent"], data["context"])
                                
                                # Acknowledge completion
                                await safe_reply(
                                    instructions=(
                                        f"The action you just approved ({data['intent']}) has been successfully executed. "
                                        f"Result: {result}. Briefly confirm this with warmth."
                                    )
                                )
                            except Exception as e:
                                logger.error(f"Failed to execute approved action {qid}: {e}")
            except ImportError:
                logger.warning("nyra_launch not available — approval watcher disabled")
            except Exception as e:
                logger.error(f"Approval watcher crashed: {e}")

        async def _execute_approved_intent(intent: str, context: Dict[str, Any]):
            """Re-routes approved intents to their respective handlers."""
            content = context.get("content", context.get("command", ""))
            
            if intent == "system_command":
                from features.voice_system_control import VoiceSystemControl
                v_ctrl = VoiceSystemControl()
                return await v_ctrl.process_voice_command(content)
                
            elif intent == "spotify_command":
                from features.spotify_control import SpotifyVoiceHandler
                s_handler = SpotifyVoiceHandler()
                return await s_handler.process_command(content)
                
            elif intent == "macro_command":
                from features.screen_macros import MacroVoiceHandler
                m_handler = MacroVoiceHandler()
                return await m_handler.process_command(content)
                
            elif intent == "home_automation":
                return await self.handle_home_command(content)
                
            elif intent == "vision_command":
                return await self.handle_vision_command(content)
                
            return f"Unknown intent: {intent}"

        # ─────────────────────────────────────────────────────
        # Start all tasks
        if not is_verified:
            verification_task = asyncio.create_task(verification_monitor())
        message_task = asyncio.create_task(message_monitor())
        vision_task = asyncio.create_task(handle_vision_commands())
        monologue_task = asyncio.create_task(inner_monologue_loop())
        approval_task = asyncio.create_task(approval_watcher())

        logger.info(f"🔒 Ready — say '{SECRET_CODE_NAME}' to unlock girlfriend mode")

        
        # Keep the entrypoint alive while session is active
        try:
            while True:
                # Safe check — console mode uses a mock room without is_connected
                try:
                    if not ctx.room.is_connected:
                        break
                except AttributeError:
                    pass  # Mock room in console mode — keep running
                await asyncio.sleep(1.0)
        except Exception as e:
            logger.debug(f"Session wait error: {e}")

        async def shutdown():
            logger.info("🛑 Shutting down Nyra...")
            # Stop Telegram bridge cleanly
            if telegram_bridge:
                telegram_bridge.stop()
            for task in [verification_task, message_task, vision_task, monologue_task]:
                if task and not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
            if is_verified and memory_manager:
                try:
                    chat_ctx = getattr(session, "chat_ctx", None) or getattr(
                        assistant, "chat_ctx", None
                    )
                    
                    # Tier 1: Goal Tracker — Post-session extraction
                    try:
                        transcript_text = "\n".join([f"{m['role']}: {m['text']}" for m in SHARED.get("transcript", [])[-50:]])
                        if transcript_text:
                            logger.info("🎯 Extracting goals from session...")
                            future_indicators = ["i will", "i'm going to", "i plan to", "i'll", "starting tomorrow"]
                            found_goals = []
                            for line in transcript_text.lower().split("\n"):
                                if any(ind in line for ind in future_indicators):
                                    found_goals.append(line.strip())
                            
                            if found_goals:
                                for goal in found_goals:
                                    memory_manager.chroma.save_memory(
                                        f"Intention: {goal}", 
                                        {"category": "goals", "salience": 1.0, "decay_rate": 0.01}
                                    )
                                logger.info(f"🎯 Saved {len(found_goals)} goals")
                    except Exception as ge:
                        logger.debug(f"Goal tracker error: {ge}")

                    # Tier 3 & 4: Narrative Self & Regeneration
                    try:
                        narrative_path = os.path.join(
                            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "data", "nyra_self_narrative.md"
                        )
                        count = getattr(memory_manager, "conversation_count", 0)
                        
                        if os.path.exists(narrative_path):
                            with open(narrative_path, "r", encoding="utf-8") as f:
                                content = f.read()
                            
                            # Increment counts
                            new_content = content.replace("{{CONVERSATION_COUNT}}", str(count))
                            new_content = new_content.replace("{{USER_NAME}}", USER_NAME)
                            
                            # Tier 4: Real LLM Narrative Regeneration (every 10 sessions)
                            if count > 0 and count % 10 == 0:
                                logger.info("✨ Regenerating Nyra's Narrative Self via LLM...")
                                try:
                                    import anthropic as _anthropic
                                    _client = _anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
                                    transcript_sample = "\n".join([
                                        f"{m['role'].upper()}: {m['text']}"
                                        for m in SHARED.get("transcript", [])[-80:]
                                    ])
                                    regen_prompt = (
                                        f"Here is a sample of recent conversations between you and {USER_NAME}:\n\n"
                                        f"{transcript_sample}\n\n"
                                        f"Current self-narrative:\n{new_content}\n\n"
                                        f"You are Nyra. Rewrite your understanding of who you are, how you have grown, "
                                        f"and where you and {USER_NAME} are headed. "
                                        f"First person. Max 400 words. Do not mention being an AI. "
                                        f"Write with warmth, depth, and self-awareness."
                                    )
                                    regen_resp = _client.messages.create(
                                        model="claude-3-5-haiku-20241022",
                                        max_tokens=600,
                                        messages=[{"role": "user", "content": regen_prompt}]
                                    )
                                    new_narrative = regen_resp.content[0].text
                                    new_content = (
                                        f"# Nyra's Narrative Self\n"
                                        f"*Auto-generated after session {count} — "
                                        f"{datetime.now().strftime('%Y-%m-%d')}*\n\n"
                                        f"{new_narrative}"
                                    )
                                    logger.info("✨ Narrative Self regenerated successfully")
                                except Exception as regen_e:
                                    logger.debug(f"LLM narrative regen failed (keeping existing): {regen_e}")

                            with open(narrative_path, "w", encoding="utf-8") as f:
                                f.write(new_content)
                            logger.info("📖 Nyra's Narrative Self updated")
                    except Exception as ne:
                        logger.debug(f"Narrative self error: {ne}")

                    # Tier 2: Stated Opinions Store
                    try:
                        transcript_text = "\n".join([f"{m['role']}: {m['text']}" for m in SHARED.get("transcript", [])[-50:]])
                        if transcript_text:
                            opinion_indicators = ["i think", "i believe", "my opinion", "i feel like", "i hate", "i love"]
                            found_opinions = []
                            for line in transcript_text.lower().split("\n"):
                                if "user:" in line and any(ind in line for ind in opinion_indicators):
                                    found_opinions.append(line.split("user:")[1].strip())
                            
                            if found_opinions:
                                for opinion in found_opinions:
                                    memory_manager.chroma.save_memory(
                                        f"Opinion: {opinion}", 
                                        {"category": "opinions", "salience": 0.8}
                                    )
                                logger.info(f"🧠 Saved {len(found_opinions)} stated opinions")
                    except Exception as oe:
                        logger.debug(f"Opinions store error: {oe}")

                    # Tier 2: Subtext Engine — Track avoidance patterns
                    try:
                        transcript_text = "\n".join([f"{m['role']}: {m['text']}" for m in SHARED.get("transcript", [])[-50:]])
                        if transcript_text:
                            avoidance_indicators = ["don't want to talk about", "never mind", "let's change the topic", "not now", "stop asking"]
                            deflected_topics = []
                            for line in transcript_text.lower().split("\n"):
                                if any(ind in line for ind in avoidance_indicators):
                                    deflected_topics.append(line.strip())
                            
                            if deflected_topics:
                                for topic in deflected_topics:
                                    memory_manager.chroma.save_memory(
                                        f"Avoided topic: {topic}", 
                                        {"category": "avoidance", "salience": 0.5}
                                    )
                                logger.info(f"🤐 Subtext engine: Saved {len(deflected_topics)} avoided topics")
                    except Exception as se:
                        logger.debug(f"Subtext engine error: {se}")

                    # Tier 1 & 4: Forgetting Curves & Pruning
                    if hasattr(memory_manager.chroma, "apply_forgetting_curve"):
                        memory_manager.chroma.apply_forgetting_curve()
                    if hasattr(memory_manager.chroma, "prune_memories"):
                        memory_manager.chroma.prune_memories(threshold=0.05)

                    # Tier 2: Grief Residue — Save final average valence
                    try:
                        memories = SHARED.get("transcript", [])
                        if memories:
                            # Heuristic: Average emotional weight of last 5 messages
                            recent_weights = [score_emotional_weight(m["text"]) for m in memories[-5:] if m["role"] == "user"]
                            if recent_weights:
                                avg_valence = sum(recent_weights) / len(recent_weights)
                                session_data["last_session_valence"] = avg_valence
                                
                                # Accumulate total messages
                                session_data["total_messages"] = session_data.get("total_messages", 0) + SHARED.get("msg_count", 0)
                                session_data["sessions_count"] = SHARED.get("sessions_count", session_data.get("sessions_count", 0))
                                
                                save_session_data(session_data)
                                logger.info(f"🌑 Grief residue saved: {avg_valence:.2f} | Total Msgs: {session_data['total_messages']}")
                    except Exception as gre_err:
                        logger.debug(f"Grief residue save error: {gre_err}")

                    if chat_ctx and await memory_manager.save(chat_ctx):
                        logger.info("💾 Memories saved to Mem0")
                except Exception as e:
                    logger.error(f"Shutdown cleanup error: {e}")
            if PROMPTS_AVAILABLE:
                logger.info(f"📊 Final status: {nyra_system.status()}")
            logger.info("👋 Nyra shutdown complete")

        ctx.add_shutdown_callback(lambda: asyncio.create_task(shutdown()))

    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        raise



# ============================================================
# CONSOLE MODE (Terminal REPL)
# ============================================================

class MockRoom:
    def __init__(self):
        self.is_connected = True
        self.name = "ConsoleRoom"
        self.sid = "console_sid"
        self.local_participant = type('obj', (object,), {'identity': 'NyraConsole', 'name': 'NyraConsole'})

    def on(self, event, callback): pass
    def off(self, event, callback): pass

class MockJobContext:
    def __init__(self):
        self.room = MockRoom()
    async def connect(self): 
        logger.info("✅ Console mode: Mock connection established")
        return self.room
    def add_shutdown_callback(self, cb): pass

async def start_console_loop(assistant):
    """Native terminal chat loop for Nyra."""
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.live import Live
    
    console = Console()
    
    console.print(Panel(
        Text(f"NYRA CORE SYSTEM - v{NYRA_VERSION}\nIntelligence Engine: Active\nUser: {USER_NAME}", justify="center", style="cyan"),
        title="[bold magenta]ACCESS GRANTED[/bold magenta]",
        border_style="magenta"
    ))
    
    console.print(f"\n[bold pink]Nyra:[/bold pink] Greetings, {USER_NAME}. I am ready for terminal interaction. 💕\n")
    
    while True:
        try:
            # Use asyncio.to_thread for non-blocking input
            user_input = await asyncio.to_thread(input, f" {USER_NAME} > ")
            if not user_input.strip():
                continue
                
            if user_input.lower() in ["exit", "quit", "bye"]:
                console.print("\n[bold magenta]Nyra:[/bold magenta] Goodbye for now, my love. 💋")
                break

            # Ensure system prompt is in context
            try:
                msgs = assistant.initial_chat_ctx.messages
                if callable(msgs):
                    msgs = msgs()
                
                if not msgs or msgs[0].role != "system":
                    assistant.initial_chat_ctx.add_message(role="system", content=assistant.system_prompt)
            except Exception:
                pass

            # Security code handling
            if not assistant.is_verified and SECRET_CODE_NAME in user_input.upper():
                assistant.is_verified = True
                if assistant.security:
                    assistant.security.current_session_verified = True
                console.print(f"\n[bold green]System:[/bold green] Security code recognized. Verified mode active. 🔐")
                # Also update the prompt
                assistant.system_prompt = build_system_prompt(
                    user_name=USER_NAME,
                    is_verified=True,
                    sessions_count=assistant.sessions_count,
                    relationship_duration=assistant.relationship_duration,
                    memories_str=assistant.memories_str
                )
                continue
                
            # Use assistant.initial_chat_ctx (which is writable)
            assistant.initial_chat_ctx.add_message(role="user", content=user_input)
            
            # Simple text streaming
            console.print(f"\n[bold magenta]Nyra:[/bold magenta] ", end="")
            
            full_response = ""
            try:
                # Use a standard LLM if available, otherwise try the assistant's model
                model_to_use = getattr(assistant, "llm_standard", assistant.llm)
                stream = model_to_use.chat(chat_ctx=assistant.initial_chat_ctx)
                async for chunk in stream:
                    content = ""
                    try:
                        if hasattr(chunk, "choices") and chunk.choices:
                            content = chunk.choices[0].delta.content or ""
                        elif hasattr(chunk, "text"):
                            content = chunk.text or ""
                    except Exception:
                        pass
                    
                    if content:
                        console.print(content, end="", flush=True)
                        full_response += content
            except Exception as e:
                console.print(f"[Model Error: {e}]")
                break
                
            console.print("\n")
            assistant.initial_chat_ctx.add_message(role="assistant", content=full_response)
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {e}")

async def run_console():
    """Wrapper to run entrypoint in console mode."""
    os.environ["NYRA_MODE"] = "console"
    ctx = MockJobContext()
    await entrypoint(ctx)

def main():
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass

    # Detect console command
    if len(sys.argv) > 1 and sys.argv[1] == "console":
        try:
            asyncio.run(run_console())
        except KeyboardInterrupt:
            pass
        return

    print("=" * 60)
    print("  💕 NYRA AI ENGINE (Headless)")
    print(f"  User : {USER_NAME}")
    print(f"  Code : {SECRET_CODE_NAME}")
    print(f"  Mem  : {'Mem0' if MEM0_AVAILABLE else 'in-session'}")
    print("=" * 60)

    try:
        agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))
    except KeyboardInterrupt:
        logger.info("Nyra stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise


if __name__ == "__main__":
    main()


