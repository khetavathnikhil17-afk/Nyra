"""
Continuous Vision System for Nyra
Takes periodic screenshots in the background and updates a global context state.
"""

import threading
import time
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

try:
    import pyautogui
    from PIL import Image
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False

logger = logging.getLogger(__name__)

class ContinuousVisionSystem:
    """Threaded system for sampling the user's screen periodically."""
    
    def __init__(self, interval_seconds: int = 60, model: str = "moondream"):
        self.interval = interval_seconds
        self.model = model
        self.running = False
        self.thread = None
        self.last_analysis = "No screen context yet."
        self.last_screenshot_path = None
        self.base_dir = Path(__file__).parent.parent
        self.screenshot_dir = self.base_dir / "data" / "vision_cache"
        os.makedirs(self.screenshot_dir, exist_ok=True)

    def start(self):
        """Start the background vision thread."""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        logger.info(f"👁️ Continuous Vision started (model: {self.model}, interval: {self.interval}s)")

    def stop(self):
        """Stop the background vision thread."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=1)
        logger.info("👁️ Continuous Vision stopped")

    def _run_loop(self):
        """Background loop for screenshot sampling."""
        while self.running:
            try:
                self._capture_and_update()
            except Exception as e:
                logger.error(f"Vision loop error: {e}")
            
            # Wait for the next interval
            for _ in range(self.interval):
                if not self.running:
                    break
                time.sleep(1)

    def _capture_and_update(self):
        """Capture a screenshot, compress it, and update context."""
        if not PILLOW_AVAILABLE:
            return

        try:
            path = self.screenshot_dir / f"latest_sample.jpg"
            
            # Capture
            screenshot = pyautogui.screenshot()
            # Resize for VLM efficiency (many VLMs prefer ~384-768px)
            screenshot.thumbnail((768, 768)) 
            screenshot.save(path, quality=70, optimize=True)
            
            self.last_screenshot_path = str(path)
            
            # Analyze using local Ollama model
            if OLLAMA_AVAILABLE:
                try:
                    logger.debug(f"🔍 Analyzing screen with {self.model}...")
                    response = ollama.generate(
                        model=self.model,
                        prompt="Describe what is visible on this computer screen in 1-2 concise sentences. Focus on active applications or content.",
                        images=[str(path)],
                        stream=False
                    )
                    analysis = response.get('response', 'Unable to describe screen.')
                    self.last_analysis = f"At {datetime.now().strftime('%H:%M')}, I saw: {analysis.strip()}"
                    logger.info(f"👁️ Vision Analysis: {self.last_analysis}")
                except Exception as ve:
                    self.last_analysis = f"Screen updated at {datetime.now().strftime('%H:%M')}, but vision analysis failed: {ve}"
                    logger.warning(f"Vision Analysis Failed: {ve}")
            else:
                self.last_analysis = f"Screen updated at {datetime.now().strftime('%H:%M')}. (Ollama SDK not available for analysis)"
            
        except Exception as e:
            logger.error(f"Failed to capture screen sample: {e}")

    def get_screen_context(self) -> str:
        """Get the last analyzed screen context."""
        return self.last_analysis

def get_vision_system(**kwargs) -> ContinuousVisionSystem:
    """Helper for coordinator initialization."""
    # Preference: moondream (fast), fallback: llava
    model = os.getenv("VISION_MODEL", "moondream")
    interval = int(os.getenv("VISION_INTERVAL", "60"))
    return ContinuousVisionSystem(interval_seconds=interval, model=model)
