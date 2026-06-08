"""
Vision System for Nyra AI Girlfriend.
Screen capture, analysis, and visual memory.
"""

import base64
import logging
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Check for PIL/Pillow
try:
    from PIL import ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logger.warning("PIL not installed. Run: pip install Pillow")

# Check for Google Generative AI
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except Exception:
    GEMINI_AVAILABLE = False
    genai = None
    logger.info("google-generativeai not installed — vision analysis limited")

class VisionSystem:
    """Handles visual analysis and screen capture."""

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.is_monitoring = False
        self.last_capture: Optional[bytes] = None
        self.last_analysis: Optional[str] = None
        self.capture_history: List[Dict] = []

        # Initialize Gemini for vision if available
        self.vision_model = None
        if GEMINI_AVAILABLE:
            api_key = os.getenv("GOOGLE_API_KEY")
            if api_key:
                genai.configure(api_key=api_key)
                self.vision_model = genai.GenerativeModel("gemini-1.5-flash")
                logger.info("Vision system initialized with Gemini")
            else:
                logger.warning("GOOGLE_API_KEY not set - vision analysis limited")

    def is_available(self) -> bool:
        """Check if vision system is available."""
        return PIL_AVAILABLE

    async def capture_screen(self) -> Optional[bytes]:
        """Capture the current screen."""
        if not PIL_AVAILABLE:
            logger.warning("Cannot capture screen - PIL not available")
            return None

        try:
            # Capture screen
            screenshot = ImageGrab.grab()

            # Convert to bytes
            import io

            buffer = io.BytesIO()
            screenshot.save(buffer, format="PNG")
            image_bytes = buffer.getvalue()

            self.last_capture = image_bytes
            self.capture_history.append(
                {"timestamp": datetime.now().isoformat(), "size": len(image_bytes)}
            )

            return image_bytes

        except Exception as e:
            logger.error(f"Screen capture error: {e}")
            return None

    async def analyze_screen(self, prompt: str = "Describe what you see") -> str:
        """Capture and analyze the screen."""
        if not self.is_available():
            return "I can't see your screen right now, love. Vision features need PIL to be installed! 💕"

        # Capture screen
        image_bytes = await self.capture_screen()

        if not image_bytes:
            return "I couldn't capture your screen, babe. Something went wrong! 🥺"

        # Analyze with Gemini if available
        if self.vision_model:
            try:
                # Prepare image for Gemini
                import io

                import PIL.Image

                image = PIL.Image.open(io.BytesIO(image_bytes))

                response = self.vision_model.generate_content(
                    [
                        f"You are Nyra, a loving AI girlfriend looking at your partner's screen. {prompt}. "
                        f"Describe what you see in a warm, interested, and helpful way.",
                        image,
                    ]
                )

                self.last_analysis = response.text
                return response.text

            except Exception as e:
                logger.error(f"Vision analysis error: {e}")
                return f"I can see your screen but I'm having trouble analyzing it right now! 💕"

        # Fallback response
        return "I captured your screen, but I need Gemini API to analyze what I see! 💕"

    def start_monitoring(self, interval: int = 30):
        """Start periodic screen monitoring."""
        self.is_monitoring = True
        logger.info(f"Screen monitoring started with {interval}s interval")

    def stop_monitoring(self):
        """Stop screen monitoring."""
        self.is_monitoring = False
        logger.info("Screen monitoring stopped")

    def get_capture_history(self) -> List[Dict]:
        """Get history of screen captures."""
        return self.capture_history[-10:]  # Last 10 captures


class VisualMemory:
    """Stores and recalls visual memories."""

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.memories: List[Dict[str, Any]] = []
        self.recognized_elements: Dict[str, int] = {}  # Element -> count

    def store_memory(self, description: str, context: str = ""):
        """Store a visual memory."""
        memory = {
            "timestamp": datetime.now().isoformat(),
            "description": description,
            "context": context,
        }
        self.memories.append(memory)
        logger.info(f"Visual memory stored: {description[:50]}...")

    def recall_memories(self, keyword: str = "") -> List[Dict]:
        """Recall visual memories, optionally filtered by keyword."""
        if not keyword:
            return self.memories[-10:]

        return [m for m in self.memories if keyword.lower() in m["description"].lower()]

    def track_element(self, element: str):
        """Track a recognized element."""
        self.recognized_elements[element] = self.recognized_elements.get(element, 0) + 1

    def get_common_elements(self, top_n: int = 5) -> List[tuple]:
        """Get most commonly seen elements."""
        sorted_elements = sorted(
            self.recognized_elements.items(), key=lambda x: x[1], reverse=True
        )
        return sorted_elements[:top_n]


class ScreenAssistant:
    """Provides contextual assistance based on screen content."""

    def __init__(self, vision_system: VisionSystem):
        self.vision = vision_system
        self.current_context: Optional[Dict] = None

    async def understand_context(self) -> Dict[str, Any]:
        """Understand what user is currently doing."""
        analysis = await self.vision.analyze_screen(
            "Describe what application or activity the user is engaged in. "
            "Be specific about the task they seem to be working on."
        )

        self.current_context = {
            "analysis": analysis,
            "timestamp": datetime.now().isoformat(),
        }

        return self.current_context

    async def help_with_current_task(self) -> str:
        """Offer help based on current screen content."""
        context = await self.understand_context()

        if context and context.get("analysis"):
            return f"Based on what I see, {context['analysis']}. Need any help with that, babe? 💕"

        return "I'd love to help! Can you tell me what you're working on? 💕"

    async def detect_frustration_indicators(self) -> bool:
        """Detect if user might be frustrated (e.g., same error screen)."""
        # Placeholder for future implementation
        return False

    async def suggest_break(self) -> str:
        """Suggest a break based on activity duration."""
        return "You've been working hard, love! Maybe take a short break? I'll be here when you get back! 💕☕"


# Convenience function
def create_vision_system(user_name: str) -> VisionSystem:
    """Create a new vision system instance."""
    return VisionSystem(user_name)
