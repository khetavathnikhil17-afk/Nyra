import threading
import time
import os
import logging
from infi.systray import SysTrayIcon

logger = logging.getLogger(__name__)

class TrayManager:
    """Manages Nyra's system tray presence and mood icons."""
    
    def __init__(self):
        self.icon_dir = os.path.join(os.getcwd(), "icons")
        self.current_mood = "neutral"
        self.systray = None
        self._running = False
        self._thread = None
        
    def _get_icon_path(self, mood):
         path = os.path.join(self.icon_dir, f"{mood}.ico")
         if not os.path.exists(path):
             # Fallback to neutral if specific mood icon is missing
             return os.path.join(self.icon_dir, "neutral.ico")
         return path

    def set_mood(self, mood):
        """Update the tray icon based on mood."""
        if mood not in ["happy", "neutral", "sad"]:
            return
        
        self.current_mood = mood
        if self.systray:
            try:
                self.systray.update(icon=self._get_icon_path(mood))
                logger.info(f"Tray mood updated to: {mood}")
            except Exception as e:
                logger.error(f"Failed to update tray icon: {e}")

    def start(self):
        """Start the system tray in a background thread."""
        if self._running:
            return
            
        def _run():
            try:
                menu_options = (("Open Dashboard", None, lambda x: self._on_open_dashboard()),)
                self.systray = SysTrayIcon(
                    self._get_icon_path(self.current_mood), 
                    "Nyra AI", 
                    menu_options,
                    on_quit=self._on_quit
                )
                self.systray.start()
            except Exception as e:
                logger.error(f"System tray failed to start: {e}")
                self._running = False

        self._running = True
        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()
        logger.info("System Tray Manager started")

    def stop(self):
        """Stop the system tray."""
        if self.systray:
            self.systray.shutdown()
        self._running = False

    def _on_open_dashboard(self):
        import webbrowser
        webbrowser.open("http://localhost:3000")

    def _on_quit(self, systray):
        logger.info("Nyra system tray exiting...")
        self._running = False

# Global instance
tray = TrayManager()
