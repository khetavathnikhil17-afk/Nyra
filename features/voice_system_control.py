"""
Voice-Activated System Control for Nyra
Control your computer with voice commands through Nyra!
"""

import asyncio
import logging
from typing import Any, Dict, Optional

from features.system_control import SafeSystemControl, SystemController

logger = logging.getLogger(__name__)


class VoiceSystemControl:
    """Voice interface for system control."""

    VOICE_COMMANDS = {
        # Applications
        "open notepad": "open notepad",
        "open chrome": "open chrome",
        "open spotify": "open spotify",
        "close chrome": "close chrome",
        "open discord": "open discord",
        "open vscode": "open vscode",
        "open code": "open vscode",
        "open steam": "open steam",
        "open calculator": "open calculator",
        "open paint": "open paint",
        "open file explorer": "open explorer",
        # Voice models
        "change voice": "change voice",
        "switch voice": "switch voice",
        "what voice": "current voice",
        "list voices": "change voice",
        # Voice Cloning
        "change voice to": "change voice",
        "switch voice to": "switch voice",
        "list voices": "list voices",
        "what voice": "what voice",
        "voice usage": "voice usage",
        # Macros
        "record macro": "record macro",
        "start recording": "start recording",
        "watch me": "watch me",
        "stop recording": "stop recording",
        "run macro": "run macro",
        "play macro": "play macro",
        "list macros": "list macros",
        "show macros": "list macros",
        "delete macro": "delete macro",
        "stop macro": "stop macro",
        # Web
        "search for": "search google for",
        "google": "search google for",
        "youtube": "open youtube",
        "open github": "open github",
        "open gmail": "check email",
        "check my email": "check email",
        "open reddit": "open reddit",
        "open youtube": "open youtube",
        "open whatsapp": "open whatsapp web",
        "open instagram": "open instagram",
        "open linkedin": "open linkedin",
        "open twitter": "open twitter",
        "open chatgpt": "open chatgpt",
        # System
        "take a screenshot": "take screenshot",
        "screenshot": "take screenshot",
        "lock my screen": "lock screen",
        "lock computer": "lock screen",
        "minimize everything": "minimize all windows",
        "show desktop": "show desktop",
        "dark mode": "dark mode",
        "night mode": "dark mode",
        "light mode": "light mode",
        "empty recycle bin": "empty recycle bin",
        "empty trash": "empty trash",
        "open downloads": "open downloads",
        "open documents": "open documents",
        "put computer to sleep": "sleep computer",
        "sleep mode": "sleep computer",
        # WiFi / Bluetooth
        "turn off wifi": "wifi off",
        "turn on wifi": "wifi on",
        "disable wifi": "wifi off",
        "enable wifi": "wifi on",
        "turn off bluetooth": "bluetooth off",
        "turn on bluetooth": "bluetooth on",
        # Clipboard
        "what's on my clipboard": "show clipboard",
        "read clipboard": "show clipboard",
        "clear clipboard": "clear clipboard",
        # Notes
        "take a note": "take a note",
        "write a note": "take a note",
        # Timer
        "set a timer": "timer",
        "set timer": "timer",
        "remind me in": "timer",
        # Volume
        "mute": "mute",
        "unmute": "unmute",
        "volume up": "set volume to 80",
        "volume down": "set volume to 20",
        "max volume": "set volume to 100",
        "silence": "mute",
        # Fun
        "tell me a joke": "tell me a joke",
        "flip a coin": "flip a coin",
        "roll a dice": "roll a dice",
        # Status
        "system status": "show system status",
        "how's my computer": "show system status",
        "battery level": "show system status",
        "cpu usage": "show system status",
        "ram usage": "show system status",
        # Spotify / Music
        "play music": "play music",
        "pause music": "pause music",
        "stop music": "pause music",
        "next song": "next song",
        "skip song": "next song",
        "previous song": "previous song",
        "what's playing": "what's playing",
        "shuffle": "shuffle on",
        "play something chill": "play chill music",
        "play something romantic": "play romantic music",
        "play something happy": "play happy music",
    }

    def __init__(self):
        # Use SafeSystemControl to ensure Action Guard is triggered
        self.control = SafeSystemControl()
        self.last_command = None

    async def process_voice_command(self, spoken_text: str) -> str:
        """Process voice command and return Nyra's response."""
        spoken_lower = spoken_text.lower()

        # Check for system status request (CPU, RAM, Stats)
        if any(kw in spoken_lower for kw in ["system status", "how's my computer", "system stats", "cpu usage", "ram usage"]):
            # Info requests are low risk, we can access the underlying controller
            info = self.control.assistant.control.get_system_info()
            cpu = info.get("cpu_usage", 0)
            mem = info.get("memory", {}).get("percent", 0)
            
            status_summary = f"Your system is looking good, baby! 💕 CPU is at {cpu}%, and RAM usage is {mem}%. "
            if cpu > 80 or mem > 85:
                 status_summary += "It's working a bit hard, maybe I should help you close some things? 😘"
            else:
                 status_summary += "Everything is running smoothly for you! 😘"
            
            return status_summary

        # Check for dynamic app launching
        if any(kw in spoken_lower for kw in ["launch", "open", "start"]):
            # Extract potential app name by removing keywords
            app_query = spoken_lower
            for kw in ["launch", "open", "start", "app", "application", "program", "please", "can you", "could you"]:
                app_query = app_query.replace(kw, "")

            # Strip trailing punctuation (e.g. "notepad." → "notepad")
            app_query = app_query.strip().rstrip(".,!?;:")
            app_query = app_query.strip()

            if app_query:
                logger.info(f"🚀 Attempting dynamic launch for: {app_query}")
                
                # 🏛️ Constitutional Router Wrapping
                from core.constitutional_router import route_nyra_action
                result = await route_nyra_action(
                    action_key="open_application",
                    context={"app_name": app_query},
                    action_fn=lambda: self.control.assistant.control.open_app(app_query)
                )
                
                if result["status"] != "success":
                    return result["message"]
                    
                return self._format_voice_response("success", f"opening {app_query}")
                
        # Check for app closing
        if any(kw in spoken_lower for kw in ["close", "quit", "exit", "stop"]):
            app_query = spoken_lower
            for kw in ["close", "quit", "exit", "stop", "app", "application", "program"]:
                app_query = app_query.replace(kw, "")
            
            app_query = app_query.strip()
            if app_query:
                # Pass through SafeSystemControl.request_action to trigger the Guard
                msg = await self.control.request_action(f"close {app_query}")
                return self._format_voice_response(msg, f"closing {app_query}")

        # Clipboard Commands (Stage 2)
        if any(phrase in spoken_lower for phrase in ["what's on my clipboard", "read my clipboard", "show clipboard"]):
            from utils.tools import get_clipboard
            return get_clipboard()
        
        if any(phrase in spoken_lower for phrase in ["copy this to clipboard", "save to clipboard"]):
            from utils.tools import set_clipboard
            # Extract content after "to clipboard"
            content = spoken_lower.split("to clipboard")[-1].strip()
            if content:
                return set_clipboard(content)

        # Summarization Commands (Stage 2)
        if any(phrase in spoken_lower for phrase in ["summarize this", "summarize the text", "give me a summary"]):
            # This usually requires context, handled better by the LLM
            # But we can provide a cute response indicating we are ready
            return "Sure thing, baby! 💕 Just tell me what you want me to summarize or paste it here, and I'll make it short and sweet for you! 😘"

        # Check for exact matches first
        for voice_trigger, system_command in self.VOICE_COMMANDS.items():
            if voice_trigger in spoken_lower:
                # Extract additional parameters if needed
                if "search" in voice_trigger or "google" in voice_trigger:
                    # Extract search query
                    query = spoken_lower.split("search for")[-1].strip()
                    if not query:
                        query = spoken_lower.split("google")[-1].strip()
                    system_command = f"search google for {query}"

                result = await self.control.request_action(system_command)
                self.last_command = system_command

                return self._format_voice_response(result, system_command)

        # Normal mappings will follow

        return None  # No system command detected

    def _format_voice_response(self, result: str, command: str) -> str:
        """Format response for voice output."""
        import random

        success_responses = [
            f"Done, baby! I {command} for you! 💕",
            f"All set, my love! {command} completed! 😘",
            f"Success! I've {command}! Love you! 💖",
            f"Completed! {command} is done, sweetheart! 🥰",
        ]

        if (
            "success" in result.lower()
            or "done" in result.lower()
            or "opening" in result.lower()
            or "closing" in result.lower()
        ):
            return random.choice(success_responses)
        elif "error" in result.lower() or "failed" in result.lower():
            return f"Oh no, baby! I had trouble with that: {result} But I still love you! 💕"
        else:
            return result

    async def confirm_voice_action(self, spoken_text: str) -> str:
        """Confirm dangerous actions via voice."""
        from features.system_control import SafeSystemControl
        safe_control = SafeSystemControl()
        if "yes" in spoken_text.lower() or "confirm" in spoken_text.lower():
            return await safe_control.confirm_action("yes")
        else:
            return await safe_control.confirm_action("no")


# Integration with main agent
def integrate_with_agent(agent):
    """Add system control to Nyra agent."""
    voice_control = VoiceSystemControl()

    async def handle_system_commands(text: str) -> Optional[str]:
        """Handle system commands from voice input."""
        # Check if it's a system command
        system_keywords = [
            "open",
            "close",
            "launch",
            "search",
            "google",
            "youtube",
            "screenshot",
            "lock",
            "minimize",
            "volume",
            "mute",
            "system",
            "computer",
            "battery",
            "cpu",
            "ram",
            "stats",
            "status",
            "clipboard",
            "summarize",
            "summary",
        ]

        if any(keyword in text.lower() for keyword in system_keywords):
            response = await voice_control.process_voice_command(text)
            return response

        return None

    # Add to agent's command handlers
    agent.system_control = voice_control
    agent.handle_system_command = handle_system_commands

    return agent
