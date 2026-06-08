# Nyra AI Configuration Settings

# ── Voice & Identity ──────────────────────────────────────────────────────────
VOICE_SIMILARITY_THRESHOLD = 0.75

# Available voices for runtime switching
AVAILABLE_VOICES = {
    "nyra_onyx": {"model": "onyx", "style": "smooth, professional"},
    "nyra_nova": {"model": "nova", "style": "energetic, bright"},
    "nyra_fable": {"model": "fable", "style": "storyteller, warm"},
    "nyra_shimmer": {"model": "shimmer", "style": "soft, intimate"},
}

# ── Security & Sessions ──────────────────────────────────────────────────────
MAX_UNVERIFIED_SESSIONS = 3
SENSITIVE_DATA_COOLDOWN_MINUTES = 60

# ── Feature Flags ────────────────────────────────────────────────────────────
ENABLE_VOICE_FINGERPRINT = True
ENABLE_EMOTIONAL_MEMORY = True
ENABLE_TACTICAL_MODE = True

# Helper for system_control.py
VOICE_MODEL = "nyra_shimmer"
TEMPERATURE = 0.7

def get_voice_info(v_name=None):
    v = v_name or VOICE_MODEL
    return AVAILABLE_VOICES.get(v, {"style": "soft, intimate", "best_for": "general companionship"})
