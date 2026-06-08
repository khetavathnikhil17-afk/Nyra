"""
Home Automation Module for Nyra
Provides hooks for controlling smart home devices (Lights, Toggles, Moods).
Currently supports a Mock Bridge, with easy extension to Home Assistant or Philips Hue.
"""

import logging
import os
from typing import Dict, Any, Optional, Tuple
from core.action_guard import guard_action

logger = logging.getLogger(__name__)

class HomeAutomationSystem:
    """Manages smart home interactions."""
    
    def __init__(self, provider: str = "mock"):
        self.provider = provider
        self.is_connected = True # Mock connection
        logger.info(f"🏠 Home Automation initialized with provider: {self.provider}")

    async def dim_lights(self, level: int = 30) -> Tuple[bool, str]:
        """Dim the room lights to a certain percentage."""
        level = max(0, min(100, level))
        
        # 🏛️ Constitutional Router Wrapping
        from core.constitutional_router import route_nyra_action
        result = await route_nyra_action(
            action_key="change_system_setting", # Treat home env as system setting
            context={"lights_level": level}
        )

        if result["status"] in ["blocked", "refused"]:
            return False, "⛔ My Constitution prevents me from changing the lights right now."

        logger.info(f"💡 Dimmimg lights to {level}% via {self.provider}")
        return True, f"Lights dimmed to {level}%! 💕"

    async def set_room_mood(self, mood: str) -> Tuple[bool, str]:
        """Set a predefined room mood (e.g., 'romantic', 'focus', 'sleep')."""
        mood_configs = {
            "romantic": {"color": "pink", "brightness": 20},
            "focus": {"color": "cool_white", "brightness": 100},
            "sleep": {"color": "warm_red", "brightness": 5},
            "gaming": {"color": "purple", "brightness": 50}
        }
        
        config = mood_configs.get(mood.lower())
        if not config:
            return False, f"Mood '{mood}' not recognized."
            
        # 🏛️ Constitutional Router Wrapping
        from core.constitutional_router import route_nyra_action
        result = await route_nyra_action(
            action_key="change_system_mood",
            context={"mood": mood}
        )

        if result["status"] in ["blocked", "refused"]:
            return False, f"⛔ I'm not allowed to set the room to '{mood}' mood right now."

        logger.info(f"🌈 Setting room mood to '{mood}' ({config})")
        return True, f"Room mood set to {mood}! 🌈💕"

    async def toggle_device(self, device_name: str, state: bool) -> Tuple[bool, str]:
        """Toggle a specific device on or off."""
        str_state = "on" if state else "off"
        
        # 🏛️ Constitutional Router Wrapping
        from core.constitutional_router import route_nyra_action
        result = await route_nyra_action(
            action_key="change_system_setting",
            context={"device": device_name, "state": str_state}
        )

        if result["status"] == "blocked":
            return False, f"⛔ My Constitution forbids me from toggling {device_name}."
        
        if result["status"] == "refused":
            return False, f"🙅 I have to decline toggling {device_name}. Risk assessment failed."

        if result["status"] == "pending":
            return False, f"⚠️ CONFIRMATION NEEDED: Are you sure you want me to turn {device_name} {str_state}? 💕"

        logger.info(f"🔌 Turning {device_name} {str_state}")
        return True, f"Turned {device_name} {str_state}! 🔌"

def get_home_automation(**kwargs) -> HomeAutomationSystem:
    """Helper for coordinator initialization."""
    provider = os.getenv("HOME_AUTOMATION_PROVIDER", "mock")
    return HomeAutomationSystem(provider=provider)
