import speech_recognition as sr
import threading
import logging
import time

logger = logging.getLogger(__name__)

class WakeWordDetector:
    """Listens for the 'Hey Nyra' wake word to trigger activation."""
    
    def __init__(self, wake_word="hey nyra"):
        self.wake_word = wake_word.lower()
        self.recognizer = sr.Recognizer()
        self.mic = sr.Microphone()
        self._running = False
        self._thread = None
        self.on_detected = None # Callback function

    def start(self, callback):
        """Start listening for the wake word."""
        if self._running:
            return
            
        self.on_detected = callback
        self._running = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        logger.info(f"Wake Word Detector started (watching for: '{self.wake_word}')")

    def stop(self):
        """Stop listening."""
        self._running = False
        logger.info("Wake Word Detector stopped")

    def _listen_loop(self):
        # Adjust for ambient noise once at start
        with self.mic as source:
            logger.info("Adjusting for ambient noise... please be quiet.")
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
            
        while self._running:
            try:
                with self.mic as source:
                    # Listen for a short phrase
                    audio = self.recognizer.listen(source, timeout=2, phrase_time_limit=3)
                    
                # Rapid local recognition
                text = self.recognizer.recognize_google(audio).lower()
                logger.debug(f"WW Heard: {text}")
                
                if self.wake_word in text:
                    logger.info("🎉 Wake word detected!")
                    if self.on_detected:
                        self.on_detected()
                        # Cool down period to prevent double triggers
                        time.sleep(5) 
            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue # DIdn't understand, move on
            except Exception as e:
                logger.error(f"Wake-word error: {e}")
                time.sleep(1)

# Global helper
def start_wake_word(callback):
    detector = WakeWordDetector()
    detector.start(callback)
    return detector
