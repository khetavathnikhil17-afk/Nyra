"""
Screen Automation Macros for Nyra AI Girlfriend.
Record, save, and replay user actions.
"Nyra, watch me do this. Next time, do it for me."
"""

import json
import logging
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from core.action_guard import guard_action

import pyautogui

logger = logging.getLogger(__name__)

try:
    from pynput import keyboard, mouse

    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False
    logger.warning("pynput not available. Run: pip install pynput")

# Safety
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

# Macros storage directory
MACROS_DIR = Path(__file__).parent.parent / "macros"
MACROS_DIR.mkdir(exist_ok=True)


class ActionRecorder:
    """Records mouse clicks and keyboard actions."""

    def __init__(self):
        self.is_recording = False
        self.actions = []
        self.start_time = None
        self.mouse_listener = None
        self.keyboard_listener = None
        self.record_mouse_moves = False  # Too noisy, disabled by default

    def start_recording(self, name: str = "unnamed") -> str:
        """Start recording user actions."""
        if not PYNPUT_AVAILABLE:
            return "Recording needs pynput! Run: pip install pynput 💕"

        if self.is_recording:
            return "Already recording! Say 'stop recording' first 💕"

        self.is_recording = True
        self.actions = []
        self.start_time = time.time()
        self.macro_name = name

        # Mouse listener
        def on_click(x, y, button, pressed):
            if not self.is_recording:
                return False
            if pressed:
                elapsed = time.time() - self.start_time
                self.actions.append(
                    {
                        "type": "click",
                        "x": x,
                        "y": y,
                        "button": str(button),
                        "time": round(elapsed, 2),
                    }
                )
                logger.debug(f"🔴 Recorded click at ({x}, {y})")

        # Keyboard listener
        def on_press(key):
            if not self.is_recording:
                return False

            elapsed = time.time() - self.start_time

            try:
                key_char = key.char
                self.actions.append(
                    {"type": "key", "key": key_char, "time": round(elapsed, 2)}
                )
            except AttributeError:
                key_name = str(key).replace("Key.", "")

                # Stop recording on Escape
                if key_name == "esc":
                    self.stop_recording()
                    return False

                self.actions.append(
                    {"type": "special_key", "key": key_name, "time": round(elapsed, 2)}
                )

        try:
            self.mouse_listener = mouse.Listener(on_click=on_click)
            self.keyboard_listener = keyboard.Listener(on_press=on_press)

            self.mouse_listener.start()
            self.keyboard_listener.start()

            logger.info(f"🔴 Recording started: '{name}'")
            return f"Recording started! I'm watching everything you do, love! 🔴💕\nDo your task, then say 'stop recording' or press Escape when done."

        except Exception as e:
            self.is_recording = False
            logger.error(f"Recording start error: {e}")
            return f"Couldn't start recording: {e} 💕"

    def stop_recording(self) -> str:
        """Stop recording and save the macro."""
        if not self.is_recording:
            return "Not recording anything right now! 💕"

        self.is_recording = False

        # Stop listeners
        try:
            if self.mouse_listener:
                self.mouse_listener.stop()
            if self.keyboard_listener:
                self.keyboard_listener.stop()
        except Exception:
            pass

        if not self.actions:
            return "I didn't capture any actions! Try again? 💕"

        # Save macro
        macro_data = {
            "name": self.macro_name,
            "created": datetime.now().isoformat(),
            "action_count": len(self.actions),
            "duration": round(time.time() - self.start_time, 2),
            "actions": self.actions,
        }

        # Save to file
        safe_name = "".join(
            c if c.isalnum() or c in " _-" else "_" for c in self.macro_name
        )
        filepath = MACROS_DIR / f"{safe_name}.json"

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(macro_data, f, indent=2)

            logger.info(
                f"✅ Macro saved: '{self.macro_name}' ({len(self.actions)} actions)"
            )
            return (
                f"Got it! Macro '{self.macro_name}' saved! ✅💕\n"
                f"  Actions recorded: {len(self.actions)}\n"
                f"  Duration: {macro_data['duration']}s\n"
                f"Say 'run macro {self.macro_name}' to replay it!"
            )
        except Exception as e:
            logger.error(f"Macro save error: {e}")
            return f"Recorded {len(self.actions)} actions but couldn't save: {e} 💕"


class MacroPlayer:
    """Replays recorded macros."""

    def __init__(self):
        self.is_playing = False

    async def play_macro(self, name: str, speed: float = 1.0) -> str:
        """Replay a saved macro."""
        if self.is_playing:
            return "Already running a macro! Wait for it to finish 💕"

        # Find macro file
        safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
        filepath = MACROS_DIR / f"{safe_name}.json"

        if not filepath.exists():
            # Try fuzzy match
            available = self.list_macros()
            return f"Macro '{name}' not found! {available}"

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                macro_data = json.load(f)
        except Exception as e:
            return f"Couldn't load macro: {e} 💕"

        actions = macro_data.get("actions", [])
        if not actions:
            return "This macro has no actions! 💕"

        # 🏛️ Constitutional Router Wrapping
        from core.constitutional_router import route_nyra_action
        result = await route_nyra_action(
            action_key="run_macro",
            context={"macro_name": name},
            # We don't pass the play logic as an action_fn here because it runs in a thread.
            # We just use the router to vet the intent.
        )

        if result["status"] == "blocked":
            return "⛔ My Constitution prevents me from running this macro. It has been logged."
        
        if result["status"] == "refused":
            return "🙅 I can't run this macro right now. The risk of unintended consequences is too high."

        if result["status"] == "pending":
            return f"""⚠️ **MACRO RISK WARNING** ⚠️

Love, running the macro '**{name}**' carries a significant risk level: **{result['escalation'].upper()}**.
Are you sure you want me to proceed with these automated actions? 💕

Say 'yes' to confirm!"""

        self.is_playing = True
        logger.info(f"▶️ Playing macro: '{name}' ({len(actions)} actions)")

        # Play in background thread
        def _play():
            try:
                last_time = 0

                for i, action in enumerate(actions):
                    if not self.is_playing:
                        break

                    # Wait for timing
                    wait_time = (action["time"] - last_time) / speed
                    if wait_time > 0:
                        time.sleep(wait_time)
                    last_time = action["time"]

                    # Execute action
                    if action["type"] == "click":
                        pyautogui.click(action["x"], action["y"])
                        logger.debug(f"▶️ Click ({action['x']}, {action['y']})")

                    elif action["type"] == "key":
                        pyautogui.press(action["key"])
                        logger.debug(f"▶️ Key: {action['key']}")

                    elif action["type"] == "special_key":
                        key = action["key"]
                        # Map special keys
                        key_map = {
                            "space": "space",
                            "enter": "enter",
                            "backspace": "backspace",
                            "tab": "tab",
                            "shift": "shift",
                            "ctrl_l": "ctrl",
                            "ctrl_r": "ctrl",
                            "alt_l": "alt",
                            "alt_r": "alt",
                            "delete": "delete",
                            "home": "home",
                            "end": "end",
                            "up": "up",
                            "down": "down",
                            "left": "left",
                            "right": "right",
                        }
                        mapped = key_map.get(key, key)
                        try:
                            pyautogui.press(mapped)
                        except Exception:
                            pass
                        logger.debug(f"▶️ Special: {key}")

                    elif action["type"] == "type":
                        pyautogui.typewrite(action["text"], interval=0.05)

                self.is_playing = False
                logger.info(f"✅ Macro '{name}' completed!")

            except Exception as e:
                self.is_playing = False
                logger.error(f"Macro play error: {e}")

        thread = threading.Thread(target=_play, daemon=True)
        thread.start()

        return (
            f"Running macro '{name}'! ▶️💕\n"
            f"  Actions: {len(actions)}\n"
            f"  Speed: {speed}x\n"
            f"Move mouse to top-left corner to ABORT (failsafe)"
        )

    def stop_macro(self) -> str:
        """Stop currently playing macro."""
        if not self.is_playing:
            return "No macro is running! 💕"

        self.is_playing = False
        return "Macro stopped! 🛑💕"

    def list_macros(self) -> str:
        """List all saved macros."""
        macros = list(MACROS_DIR.glob("*.json"))

        if not macros:
            return "No macros saved yet! Say 'record macro [name]' to create one! 💕"

        lines = ["🎬 Your Saved Macros:\n"]

        for filepath in macros:
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)

                name = data.get("name", filepath.stem)
                actions = data.get("action_count", 0)
                duration = data.get("duration", 0)
                created = data.get("created", "unknown")

                # Format date
                try:
                    dt = datetime.fromisoformat(created)
                    date_str = dt.strftime("%b %d, %I:%M %p")
                except Exception:
                    date_str = created

                lines.append(f"  🎬 {name}")
                lines.append(
                    f"     {actions} actions | {duration}s | Created: {date_str}"
                )
            except Exception:
                lines.append(f"  🎬 {filepath.stem} (couldn't read details)")

        lines.append(f"\nTotal: {len(macros)} macros")
        lines.append("Say 'run macro [name]' to replay!")

        return "\n".join(lines)

    def delete_macro(self, name: str) -> str:
        """Delete a saved macro."""
        safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
        filepath = MACROS_DIR / f"{safe_name}.json"

        if filepath.exists():
            try:
                filepath.unlink()
                return f"Macro '{name}' deleted! 🗑️💕"
            except Exception as e:
                return f"Couldn't delete: {e} 💕"
        else:
            return f"Macro '{name}' not found! 💕"


class MacroVoiceHandler:
    """Handle voice commands for macros."""

    def __init__(self):
        self.recorder = ActionRecorder()
        self.player = MacroPlayer()

    async def process_command(self, command: str) -> Optional[str]:
        """Process macro voice commands."""
        cmd = command.lower()

        # Check if it's a macro command
        macro_keywords = [
            "macro",
            "record",
            "recording",
            "replay",
            "automate",
            "watch me",
            "do it for me",
            "repeat that",
            "run macro",
            "play macro",
            "stop recording",
            "stop macro",
        ]

        if not any(keyword in cmd for keyword in macro_keywords):
            return None

        # Start recording
        if any(
            phrase in cmd
            for phrase in [
                "record macro",
                "start recording",
                "watch me",
                "record this",
                "learn this",
            ]
        ):
            # Extract macro name
            name = "untitled"
            for prefix in [
                "record macro",
                "start recording",
                "watch me do",
                "watch me",
                "record this as",
                "learn this as",
            ]:
                if prefix in cmd:
                    name = cmd.split(prefix)[-1].strip()
                    break

            if not name or name == cmd:
                name = f"macro_{datetime.now().strftime('%H%M%S')}"

            return self.recorder.start_recording(name)

        # Stop recording
        if any(
            phrase in cmd
            for phrase in [
                "stop recording",
                "done recording",
                "save recording",
                "that's it",
                "finished",
            ]
        ):
            return self.recorder.stop_recording()

        # Run macro
        if any(
            phrase in cmd
            for phrase in [
                "run macro",
                "play macro",
                "replay",
                "do it again",
                "repeat macro",
                "execute macro",
            ]
        ):
            # Extract name
            name = ""
            for prefix in [
                "run macro",
                "play macro",
                "replay",
                "execute macro",
                "repeat macro",
            ]:
                if prefix in cmd:
                    name = cmd.split(prefix)[-1].strip()
                    break

            if not name:
                return self.player.list_macros()

            # Check for speed
            speed = 1.0
            if "fast" in cmd or "quick" in cmd:
                speed = 2.0
            elif "slow" in cmd:
                speed = 0.5

            return await self.player.play_macro(name, speed)

        # Stop macro
        if any(
            phrase in cmd for phrase in ["stop macro", "abort macro", "cancel macro"]
        ):
            return self.player.stop_macro()

        # List macros
        if any(
            phrase in cmd
            for phrase in [
                "list macro",
                "show macro",
                "my macro",
                "saved macro",
                "what macro",
            ]
        ):
            return self.player.list_macros()

        # Delete macro
        if any(phrase in cmd for phrase in ["delete macro", "remove macro"]):
            name = ""
            for prefix in ["delete macro", "remove macro"]:
                if prefix in cmd:
                    name = cmd.split(prefix)[-1].strip()
                    break

            if name:
                return self.player.delete_macro(name)
            else:
                return "Which macro should I delete? 💕"

        return None
