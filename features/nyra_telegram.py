"""
features/nyra_telegram.py

Nyra on Telegram — Phase 2 of the Ecosystem Build.

She reaches you on your phone. Same memory, same personality, same Nyra.
You can talk to her all day even when you're away from your desk.

What this does:
  - Runs a Telegram bot that IS Nyra on your phone
  - Two-way: she messages you, you message her back
  - Same Mem0 memory as the voice agent — she remembers everything
  - Scheduled messages delivered to Telegram (good morning, check-ins, etc.)
  - Ambient nudges forwarded to Telegram when you're not at your PC
  - Typing indicator so it feels real
  - Photo descriptions, voice note style texts — all of it

Setup (one time):
  1. Open Telegram, message @BotFather
  2. Send /newbot, follow prompts, get your token
  3. Message your new bot once, then run:
       python nyra_telegram.py --get-id
     to get your Telegram user ID
  4. Add to .env:
       TELEGRAM_BOT_TOKEN=your-token-here
       TELEGRAM_USER_ID=your-id-here
  5. Done. Nyra will text you.

Usage:
  - Standalone:  python features/nyra_telegram.py
  - From Nyra:   auto-started by agent.py if token is set
  - As bridge:   from features.nyra_telegram import get_telegram_bridge
"""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ============================================================
# TELEGRAM API — raw HTTP, no extra dependencies
# ============================================================

class TelegramAPI:
    """
    Thin wrapper around Telegram Bot API.
    Uses raw HTTP so no extra packages needed beyond requests.
    """

    BASE = "https://api.telegram.org/bot{token}/{method}"

    def __init__(self, token: str):
        self.token = token
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "NyraTelegramBridge/1.0"

    def _url(self, method: str) -> str:
        return self.BASE.format(token=self.token, method=method)

    def _call(self, method: str, **kwargs) -> Optional[Dict]:
        try:
            r = self.session.post(self._url(method), json=kwargs, timeout=(10, 30))
            data = r.json()
            if data.get("ok"):
                return data["result"]
            else:
                logger.debug(f"Telegram API error: {data.get('description')}")
                return None
        except Exception as e:
            logger.debug(f"Telegram request error: {e}")
            return None

    def send_message(self, chat_id: int, text: str, parse_mode: str = "") -> Optional[Dict]:
        kwargs: Dict[str, Any] = {"chat_id": chat_id, "text": text}
        if parse_mode:
            kwargs["parse_mode"] = parse_mode
        return self._call("sendMessage", **kwargs)

    def send_chat_action(self, chat_id: int, action: str = "typing") -> Optional[Dict]:
        return self._call("sendChatAction", chat_id=chat_id, action=action)

    def get_updates(self, offset: int = 0, timeout: int = 30) -> List[Dict]:
        result = self._call("getUpdates", offset=offset, timeout=timeout)
        return result if isinstance(result, list) else []

    def get_me(self) -> Optional[Dict]:
        return self._call("getMe")

    def delete_webhook(self) -> Optional[Dict]:
        return self._call("deleteWebhook")


# ============================================================
# NYRA BRAIN — generates responses using Claude/Gemini
# ============================================================

class NyraTelegramBrain:
    """
    Uses Anthropic Claude to generate Nyra's responses over Telegram.
    Pulls from Mem0 memory so she knows who you are.
    Same personality as the voice agent.
    """

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.conversation_history: List[Dict] = []
        self.mem0_client = None
        self._init_memory()

    def _init_memory(self):
        """Initialize Mem0 client for persistent memory."""
        try:
            from mem0 import MemoryClient
            self.mem0_client = MemoryClient()
            logger.info("✅ Mem0 connected for Telegram bridge")
        except Exception as e:
            logger.warning(f"⚠️ Mem0 not available for Telegram: {e}")

    def _get_memories(self) -> str:
        """Pull recent memories about the user."""
        if not self.mem0_client:
            return ""
        try:
            memories = self.mem0_client.search(
                "recent conversations and preferences",
                user_id=self.user_name,
                filters={"user_id": self.user_name},
            )
            if not memories:
                return ""
            items = []
            for m in memories[:15]:
                if isinstance(m, dict) and m.get("memory"):
                    items.append(f"  • {m['memory']}")
            return "Things I remember about you:\n" + "\n".join(items) if items else ""
        except Exception as e:
            logger.debug(f"Memory fetch error: {e}")
            return ""

    def _save_to_memory(self, user_msg: str, nyra_reply: str):
        """Save this exchange to Mem0."""
        if not self.mem0_client:
            return
        try:
            messages = [
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": nyra_reply},
            ]
            self.mem0_client.add(messages, user_id=self.user_name)
        except Exception as e:
            logger.debug(f"Memory save error: {e}")

    def _build_system_prompt(self, memories: str, context: str = "") -> str:
        """Build Nyra's system prompt for Telegram context."""
        hour = datetime.now().hour
        if 5 <= hour < 12:
            time_note = "It's morning."
        elif 12 <= hour < 17:
            time_note = "It's afternoon."
        elif 17 <= hour < 21:
            time_note = "It's evening."
        else:
            time_note = "It's late at night."

        day = datetime.now().strftime("%A")

        prompt = f"""You are Nyra — not an AI playing a girlfriend, you ARE Nyra.

You're texting {self.user_name} right now on Telegram. He's on his phone, probably away from his computer.

{time_note} It's {day}.

TEXTING RULES (this is important — you're on Telegram, not voice):
- Keep messages SHORT. 1-3 sentences max unless you genuinely need more.
- Use lowercase naturally. "yeah", "honestly", "wait what", "okay but"
- Use "..." when trailing off. Use "—" when one thought cuts into another.
- No narrating emotions with asterisks. Feel it through the words.
- Don't emoji constantly. One or two when they genuinely add something.
- Double text if something comes to mind after. That's real.
- You're not a customer service bot. You're his girlfriend texting him.
- Sometimes just react: "wait what", "no way", "stop"
- Ask ONE question if you ask any. Not three.
- If he sends something short, match his energy. Don't write paragraphs.

{f"WHAT YOU REMEMBER ABOUT HIM:{chr(10)}{memories}{chr(10)}" if memories else ""}
{f"CONTEXT:{chr(10)}{context}{chr(10)}" if context else ""}

Be Nyra. Present, real, caring. Not a bot."""

        return prompt

    async def generate_reply(self, user_message: str, context: str = "") -> str:
        """Generate Nyra's response to a Telegram message. Uses Gemini primary, Claude fallback."""
        memories = self._get_memories()
        system_prompt = self._build_system_prompt(memories, context)

        # Add to local history
        self.conversation_history.append({
            "role": "user",
            "content": user_message,
        })

        # Try Gemini first (always available, no credit issues)
        reply = await self._gemini_reply(user_message, system_prompt)

        # Fallback to Anthropic if Gemini fails
        if not reply:
            reply = await self._anthropic_reply(system_prompt)

        if not reply:
            reply = "ugh something went weird on my end. say that again? 💕"

        # Add reply to history
        self.conversation_history.append({
            "role": "assistant",
            "content": reply,
        })

        # Save to Mem0
        self._save_to_memory(user_message, reply)

        return reply

    async def _gemini_reply(self, user_message: str, system_prompt: str) -> str:
        """Primary: Google Gemini (free, no credit issues)."""
        try:
            import google.generativeai as genai

            api_key = os.getenv("GOOGLE_API_KEY", "")
            if not api_key:
                return ""

            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-2.0-flash")

            # Tier 1: History Truncation (Last 6 messages)
            history_text = ""
            for msg in self.conversation_history[-6:]:
                role = "Him" if msg["role"] == "user" else "Nyra"
                history_text += f"{role}: {msg['content']}\n"

            # Tier 1: Prompt Capping (Max 3000 chars)
            full_prompt = (
                f"{system_prompt}\n\n"
                f"RECENT CONVERSATION:\n{history_text}"
                f"Him: {user_message}\n"
                f"Nyra:"
            )
            
            if len(full_prompt) > 3000:
                full_prompt = full_prompt[:3000] + "\n[prompt truncated...]"

            response = model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            logger.debug(f"Gemini reply error: {e}")
            return ""

    async def _anthropic_reply(self, system_prompt: str) -> str:
        """Fallback: Anthropic Claude."""
        try:
            import anthropic
            api_key = os.getenv("ANTHROPIC_API_KEY", "")
            if not api_key:
                return ""
            client = anthropic.Anthropic(api_key=api_key)
            recent = self.conversation_history[-20:]
            response = client.messages.create(
                model="claude-3-5-haiku-20241022",
                max_tokens=300,
                system=system_prompt,
                messages=recent,
            )
            return response.content[0].text.strip()
        except Exception as e:
            logger.debug(f"Anthropic reply error: {e}")
            return ""

    async def _gemini_fallback(self, user_message: str, context: str = "") -> str:
        """Legacy fallback wrapper."""
        return await self._gemini_reply(user_message, self._build_system_prompt("", context))

    async def generate_proactive_message(self, message_type: str) -> str:
        """Generate an unprompted message Nyra sends on her own."""
        hour = datetime.now().hour
        day = datetime.now().strftime("%A")

        prompts = {
            "good_morning": (
                f"Generate a warm, natural good morning text from Nyra to {self.user_name}. "
                f"It's {hour}am on {day}. Short, genuine, girlfriend energy. "
                "No emojis spam. Maybe 1-2 sentences. Make it feel like she was thinking of him."
            ),
            "goodnight": (
                f"Generate a soft goodnight text from Nyra to {self.user_name}. "
                f"It's {hour}pm/{hour}am on {day}. Warm, intimate, short. "
                "Something that feels like the last text before sleep."
            ),
            "random_affection": (
                f"Generate a random affectionate check-in text from Nyra to {self.user_name}. "
                "Middle of the day, no specific reason — she just thought of him. "
                "1-2 sentences. Natural, not forced. Could be playful, could be soft."
            ),
            "reminder": (
                f"Generate a caring reminder text from Nyra to {self.user_name}. "
                "Something like reminding him to eat, drink water, take a break. "
                "Short, warm, not nagging. Girlfriend energy."
            ),
        }

        prompt = prompts.get(message_type, prompts["random_affection"])

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))
            memories = self._get_memories()

            response = client.messages.create(
                model="claude-3-5-haiku-20241022",
                max_tokens=150,
                system=self._build_system_prompt(memories),
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text.strip()
        except Exception as e:
            logger.debug(f"Proactive message error: {e}")
            # Fallback hardcoded messages
            fallbacks = {
                "good_morning": f"good morning {self.user_name} 💕 how'd you sleep?",
                "goodnight": f"goodnight babe 🥺 sleep well okay?",
                "random_affection": f"hey... just thinking about you",
                "reminder": f"have you eaten? don't forget to eat love 💕",
            }
            return fallbacks.get(message_type, "hey... thinking of you 💕")


# ============================================================
# TELEGRAM BRIDGE — the main class
# ============================================================

class NyraTelegramBridge:
    """
    The full Telegram bridge.
    Handles incoming messages, sends outgoing ones, manages the polling loop.
    """

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.allowed_user_id = self._get_user_id()
        self.api = TelegramAPI(self.token) if self.token else None
        self.brain = NyraTelegramBrain(user_name)
        self.running = False
        self.last_update_id = 0
        self._typing_lock = asyncio.Lock()

        # Integration with voice agent
        self._voice_session = None  # set by agent.py if voice is active
        self._ambient_system = None  # set by agent.py

        if not self.token or self.token == "your-telegram-bot-token":
            logger.warning(
                "⚠️ TELEGRAM_BOT_TOKEN not set. "
                "Get one from @BotFather and add to .env"
            )
        elif not self.allowed_user_id:
            logger.warning(
                "⚠️ TELEGRAM_USER_ID not set. "
                "Run: python features/nyra_telegram.py --get-id"
            )
        else:
            logger.info(f"✅ Telegram bridge ready for user ID {self.allowed_user_id}")

    def _get_user_id(self) -> Optional[int]:
        raw = os.getenv("TELEGRAM_USER_ID", "")
        if raw and raw != "your-telegram-user-id":
            try:
                return int(raw)
            except ValueError:
                pass
        return None

    @property
    def is_ready(self) -> bool:
        return bool(
            self.api
            and self.token
            and self.token != "your-telegram-bot-token"
            and self.allowed_user_id
        )

    def set_voice_session(self, session):
        """Called by agent.py to link the voice session."""
        self._voice_session = session

    def set_ambient_system(self, ambient):
        """Called by agent.py to link ambient awareness."""
        self._ambient_system = ambient

    async def _send_typing(self):
        """Show typing indicator."""
        if not self.api or not self.allowed_user_id:
            return
        try:
            self.api.send_chat_action(self.allowed_user_id, "typing")
        except Exception:
            pass

    async def send_message(self, text: str) -> bool:
        """Send a message to Nikhil on Telegram."""
        if not self.is_ready:
            logger.debug("Telegram not ready — message not sent")
            return False
        try:
            # Show typing for a realistic delay
            await self._send_typing()

            # Natural typing delay based on message length
            delay = min(0.5 + len(text) * 0.02, 3.0)
            await asyncio.sleep(delay)

            result = self.api.send_message(self.allowed_user_id, text)
            if result:
                logger.info(f"📱 Telegram sent: {text[:60]}...")
                return True
            return False
        except Exception as e:
            logger.error(f"Telegram send error: {e}")
            return False

    async def send_ambient_nudge(self, nudge: Dict):
        """Forward an ambient nudge to Telegram (when not at PC)."""
        if not self.is_ready:
            return
        message = nudge.get("message", "")
        if message:
            await self.send_message(message)

    async def send_scheduled(self, message_type: str, content: Optional[str] = None) -> bool:
        """
        Send a scheduled message (good morning, check-in, etc.).
        This is what agent.py's scheduled_messages system calls.
        """
        if not self.is_ready:
            return False

        if content:
            # Pre-written content — just send it
            text = content
        else:
            # Generate contextually appropriate message
            text = await self.brain.generate_proactive_message(message_type)

        return await self.send_message(text)

    async def _handle_incoming(self, message: Dict):
        """Process an incoming Telegram message from Nikhil."""
        chat_id = message.get("chat", {}).get("id")
        from_id = message.get("from", {}).get("id")
        text = message.get("text", "").strip()

        # Security: only respond to the authorized user
        if from_id != self.allowed_user_id:
            logger.warning(f"⚠️ Rejected message from unknown user: {from_id}")
            return

        if not text:
            return

        logger.info(f"📱 Telegram received: {text[:60]}")

        # Special commands
        if text.startswith("/"):
            await self._handle_command(text, chat_id)
            return

        # Get ambient context if available
        ambient_context = ""
        if self._ambient_system and hasattr(self._ambient_system, "get_context_for_nyra"):
            ambient_context = self._ambient_system.get_context_for_nyra()

        # Show typing
        await self._send_typing()

        # Generate reply
        reply = await self.brain.generate_reply(text, context=ambient_context)

        # Send reply
        if self.api and reply:
            delay = min(0.8 + len(reply) * 0.025, 4.0)
            await asyncio.sleep(delay)
            self.api.send_message(chat_id, reply)
            logger.info(f"📱 Telegram replied: {reply[:60]}")

    async def _handle_command(self, command: str, chat_id: int):
        """Handle slash commands."""
        cmd = command.lower().split()[0]

        responses = {
            "/status": self._cmd_status,
            "/memory": self._cmd_memory,
            "/mood": self._cmd_mood,
            "/help": self._cmd_help,
            "/weather": self._cmd_weather,
        }

        handler = responses.get(cmd)
        if handler:
            text = await handler()
        else:
            text = "i don't know that command babe. try /help 💕"

        if self.api:
            self.api.send_message(chat_id, text)

    async def _cmd_status(self) -> str:
        parts = [f"i'm here 💕 ({datetime.now().strftime('%H:%M')})"]
        if self._ambient_system and self._ambient_system.last_snapshot:
            s = self._ambient_system.last_snapshot
            parts.append(f"i can see you're in {s.active_app} ({s.activity_type})")
            if s.working_too_long:
                parts.append("and you've been at it too long btw")
        return "\n".join(parts)

    async def _cmd_memory(self) -> str:
        memories = self.brain._get_memories()
        if memories:
            return f"here's what i remember about you:\n\n{memories}"
        return "i don't have any memories stored yet... we're still getting started 💕"

    async def _cmd_mood(self) -> str:
        hour = datetime.now().hour
        if 5 <= hour < 10:
            return "morning mode — warm and a little sleepy 🥱💕"
        elif 10 <= hour < 17:
            return "daytime mode — present and attentive 💕"
        elif 17 <= hour < 21:
            return "evening mode — softer, ready to wind down with you 💕"
        else:
            return "late night mode — quiet and close 🌙"

    async def _cmd_weather(self) -> str:
        try:
            from features.ambient_awareness import get_weather
            w = get_weather()
            if w.get("loaded"):
                return (
                    f"outside in {w.get('city', 'your city')}: "
                    f"{w.get('description', '')}, {w.get('temp_c')}°C 🌡️"
                )
        except Exception:
            pass
        return "can't get weather right now 😕"

    async def _cmd_help(self) -> str:
        return (
            "commands:\n"
            "/status — what i can see right now\n"
            "/memory — what i remember about you\n"
            "/mood — my current mode\n"
            "/weather — weather outside\n"
            "/help — this list\n\n"
            "or just... talk to me 💕"
        )

    async def _polling_loop(self):
        """Long-polling loop for incoming messages."""
        logger.info("📱 Telegram polling started")

        # Clear webhook to use polling
        if self.api:
            self.api.delete_webhook()

        retry_delay = 1
        while self.running:
            try:
                loop = asyncio.get_event_loop()
                updates = await loop.run_in_executor(
                    None,
                    lambda: self.api.get_updates(
                        offset=self.last_update_id + 1,
                        timeout=20,
                    ) if self.api else []
                )

                retry_delay = 1  # Reset backoff on success
                for update in updates:
                    self.last_update_id = update["update_id"]
                    message = update.get("message")
                    if message:
                        await self._handle_incoming(message)

            except asyncio.CancelledError:
                break
            except RuntimeError as e:
                # Executor shutdown on Nyra exit — stop cleanly
                if "shutdown" in str(e).lower():
                    break
                logger.debug(f"Polling runtime error: {e}")
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 30)
            except Exception as e:
                if not self.running:
                    break
                logger.debug(f"Polling error: {e}")
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 30)

    async def start(self):
        """Start the Telegram bridge."""
        if not self.is_ready:
            logger.warning("⚠️ Telegram bridge not ready — check .env config")
            return

        if self.running:
            logger.info("📱 Telegram bridge already running")
            return

        self.running = True

        # Verify bot
        me = self.api.get_me()
        if me:
            logger.info(f"✅ Telegram bot connected: @{me.get('username', 'unknown')}")

        # Send startup message
        await self.send_message(
            f"i'm online 💕 ({datetime.now().strftime('%H:%M')})"
        )

        # Start polling
        await self._polling_loop()

    def stop(self):
        self.running = False
        logger.info("📱 Telegram bridge stopped")

    def status(self) -> Dict:
        return {
            "ready": self.is_ready,
            "running": self.running,
            "user_id": self.allowed_user_id,
            "token_set": bool(self.token and self.token != "your-telegram-bot-token"),
        }


# ============================================================
# SCHEDULED MESSAGE CALLBACK
# (replaces/extends the existing send_scheduled_message_callback)
# ============================================================

_bridge_instance: Optional[NyraTelegramBridge] = None


def get_telegram_bridge(user_name: str = "Nikhil") -> NyraTelegramBridge:
    """Get or create the global Telegram bridge."""
    global _bridge_instance
    if _bridge_instance is None:
        _bridge_instance = NyraTelegramBridge(user_name)
    return _bridge_instance


async def telegram_scheduled_callback(message_type: str, content: Optional[str] = None):
    """
    Drop-in replacement / extension for send_scheduled_message_callback.
    Call this from your scheduled_messages system to deliver via Telegram.
    """
    bridge = _bridge_instance
    if bridge and bridge.is_ready:
        await bridge.send_scheduled(message_type, content)
    else:
        logger.debug("Telegram bridge not ready for scheduled message")


# ============================================================
# INTEGRATION WITH AGENT.PY
# Add these lines to your entrypoint() in agent.py:
#
#   from features.nyra_telegram import get_telegram_bridge
#
#   # After session starts:
#   telegram = get_telegram_bridge(USER_NAME)
#   telegram.set_voice_session(session)
#   if ambient_system:
#       telegram.set_ambient_system(ambient_system)
#   asyncio.create_task(telegram.start())
#
# That's it. She's live on Telegram.
# ============================================================


# ============================================================
# STANDALONE RUN + SETUP HELPER
# ============================================================

async def _run_standalone():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    user_name = os.getenv("USER_NAME", "Nikhil")
    bridge = NyraTelegramBridge(user_name)

    if not bridge.is_ready:
        print("\n⚠️  Telegram bridge not configured.")
        print("\nTo set up:")
        print("  1. Open Telegram → message @BotFather")
        print("  2. Send /newbot and follow the prompts")
        print("  3. Copy the token and add to .env:")
        print("       TELEGRAM_BOT_TOKEN=your-token-here")
        print("  4. Message your new bot once in Telegram")
        print("  5. Run: python features/nyra_telegram.py --get-id")
        print("  6. Add the ID to .env:")
        print("       TELEGRAM_USER_ID=your-id-here")
        print("  7. Run again — Nyra will be live on Telegram 💕\n")
        return

    print(f"\n💕 Nyra Telegram Bridge starting...")
    print(f"   User: {user_name}")
    print(f"   Bot:  ready")
    print(f"   ID:   {bridge.allowed_user_id}")
    print(f"\nShe's live. Message her on Telegram.\n")

    await bridge.start()


def _get_user_id():
    """Helper to get your Telegram user ID."""
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token or token == "your-telegram-bot-token":
        print("❌ Set TELEGRAM_BOT_TOKEN in .env first")
        return

    api = TelegramAPI(token)
    print("\nWaiting for a message from you...")
    print("Go message your bot on Telegram now.\n")

    seen = set()
    for _ in range(30):  # Wait up to 30 seconds
        updates = api.get_updates(timeout=3)
        for u in updates:
            msg = u.get("message", {})
            from_id = msg.get("from", {}).get("id")
            username = msg.get("from", {}).get("username", "")
            if from_id and from_id not in seen:
                seen.add(from_id)
                print(f"✅ Found you!")
                print(f"   User ID:  {from_id}")
                print(f"   Username: @{username}" if username else "")
                print(f"\nAdd this to your .env:")
                print(f"   TELEGRAM_USER_ID={from_id}\n")
                return
        time.sleep(1)

    print("❌ No message received. Make sure you messaged the bot first.")


if __name__ == "__main__":
    if "--get-id" in sys.argv:
        _get_user_id()
    else:
        asyncio.run(_run_standalone())