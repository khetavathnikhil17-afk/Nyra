import cv2
import threading
import logging
import time
import os

logger = logging.getLogger(__name__)

class VisionCamera:
    """Provides local camera access for Nyra's 'Camera Senses'."""
    
    def __init__(self):
        self.cap = None
        self._running = False
        self._thread = None
        self._preview_enabled = False
        self.last_frame = None

    def start(self, preview=False):
        """Start the camera capture loop."""
        if self._running:
            return
            
        self._preview_enabled = preview
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        logger.info(f"Vision Camera started (preview: {self._preview_enabled})")

    def stop(self):
        """Stop the camera."""
        self._running = False
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        logger.info("Vision Camera stopped")

    def take_snapshot(self, folder="data/snapshots") -> str:
        """Capture a frame and save it, returns file path."""
        if self.last_frame is None:
             return None
             
        os.makedirs(folder, exist_ok=True)
        filename = os.path.join(folder, f"snapshot_{int(time.time())}.jpg")
        cv2.imwrite(filename, self.last_frame)
        logger.info(f"Snapshot saved: {filename}")
        return filename

    def _capture_loop(self):
        self.cap = cv2.VideoCapture(0)
        
        if not self.cap.isOpened():
            logger.error("Could not open camera")
            self._running = False
            return

        while self._running:
            ret, frame = self.cap.read()
            if not ret:
                logger.error("Failed to read from camera")
                break
                
            self.last_frame = frame
            
            if self._preview_enabled:
                cv2.imshow("Nyra Senses", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self._preview_enabled = False
                    cv2.destroyAllWindows()
                    
            time.sleep(0.01) # Small throttle

        self.cap.release()
        cv2.destroyAllWindows()

# Global instance
camera = VisionCamera()
