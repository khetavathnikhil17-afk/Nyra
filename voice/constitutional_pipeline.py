# voice/constitutional_pipeline.py
import os
import time
import threading
import numpy as np
from typing import Dict, Optional, Callable
from pathlib import Path
import queue
import logging

# Local AI imports
from features.voice_system_control import VoiceSystemControl
from features.voice_clone import VoiceCloneSystem
from features.voice_fingerprint import get_fingerprint_system

# Try sounddevice import
try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False
    print("⚠️ sounddevice not installed. Run: pip install sounddevice")

logging.basicConfig(level=logging.INFO, format="🎙️ %(message)s")

class ConstitutionalVoicePipeline:
    """Real-time voice loop with constitutional awareness & emotional modulation"""
    def __init__(self, 
                 controller,
                 evo,
                 handle_request_fn: Callable,
                 stt_model: str = "faster-whisper",
                 tts_engine: str = "elevenlabs",
                 wake_word: str = "nyra",
                 sample_rate: int = 16000,
                 vad_threshold: float = 0.5):
        
        self.controller = controller
        self.evo = evo
        self.handle_request = handle_request_fn
        
        self.stt_model = stt_model
        self.tts_engine = tts_engine
        self.wake_word = wake_word
        self.sample_rate = sample_rate
        self.vad_threshold = vad_threshold
        
        self.voice_ctrl = VoiceSystemControl()
        self.voice_clone = VoiceCloneSystem()
        self.fingerprint = get_fingerprint_system()
        
        self.audio_queue = queue.Queue()
        self.is_listening = False
        self.interrupt_flag = threading.Event()
        
        # Constitutional state cache
        self.last_traits = self.evo.to_dict()
        self.escalation_level = "align"
        
    def start(self, on_transcript: Optional[Callable] = None):
        """Begin real-time listening loop"""
        if not SOUNDDEVICE_AVAILABLE:
            logging.error("❌ sounddevice is not available. Cannot start voice loop.")
            return

        self.is_listening = True
        logging.info("🎧 Voice pipeline active. Waiting for wake word...")
        
        def _audio_callback(indata, frames, time_info, status):
            if status:
                logging.warning(f"Audio status: {status}")
            self.audio_queue.put(indata.copy())
            
        try:
            with sd.InputStream(samplerate=self.sample_rate, channels=1, callback=_audio_callback):
                while self.is_listening:
                    self._process_audio_stream(on_transcript)
        except Exception as e:
            logging.error(f"Error in voice stream: {e}")
            self.is_listening = False
                
    def _process_audio_stream(self, on_transcript):
        """VAD → Wake Word → STT → Constitutional Routing → TTS"""
        # 1. Voice Activity Detection
        if not self._detect_speech():
            return
            
        # 2. Wake word check (simplified placeholder)
        if not self._check_wake_word():
            return
            
        logging.info("👂 Listening...")
        audio_buffer = self._record_until_silence()
        
        if len(audio_buffer) == 0:
            return

        # 3. STT
        transcript = self._transcribe(audio_buffer)
        if not transcript.strip() or transcript == "placeholder transcript":
            # For testing, if placeholder, don't loop forever with nothing
            if "CI_TEST" in os.environ:
                 return
            return
            
        logging.info(f"🗣️ You: {transcript}")
        if on_transcript:
            on_transcript(transcript)
            
        # 4. Constitutional routing
        context = {"voice": True, "stress": self._estimate_stress_from_audio(audio_buffer)}
        
        # handle_request is now async
        import asyncio
        try:
            # Check if we are in an event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # This is tricky in a thread, but for this pipeline we'll use a new loop if needed
                # or run_coroutine_threadsafe. However, sd.InputStream callback is usually not the main thread.
                result = asyncio.run_coroutine_threadsafe(self.handle_request(intent=transcript, context=context), loop).result()
            else:
                result = loop.run_until_complete(self.handle_request(intent=transcript, context=context))
        except RuntimeError:
            # No loop in this thread
            result = asyncio.run(self.handle_request(intent=transcript, context=context))
        
        self.escalation_level = result.get("level", "align")
        response_text = self._generate_response(transcript, result)
        
        # 5. Log interaction for evolution
        self._log_voice_interaction(transcript, response_text)
        
        # 6. TTS with emotional modulation
        self._speak(response_text)
        
    def _detect_speech(self) -> bool:
        """Basic VAD using RMS energy"""
        try:
            chunk = self.audio_queue.get(timeout=0.1)
            rms = np.sqrt(np.mean(chunk**2))
            return rms > self.vad_threshold
        except queue.Empty:
            return False
            
    def _check_wake_word(self) -> bool:
        """Placeholder for Porcupine/OpenWakeWord integration"""
        return True  # Auto-trigger for testing
        
    def _record_until_silence(self, silence_threshold: float = 0.3, max_sec: int = 10) -> np.ndarray:
        """Record until silence or timeout"""
        frames = []
        silence_start = None
        start_time = time.time()
        
        while time.time() - start_time < max_sec:
            try:
                chunk = self.audio_queue.get(timeout=0.1)
                frames.append(chunk)
                rms = np.sqrt(np.mean(chunk**2))
                
                if rms < silence_threshold:
                    if silence_start is None:
                        silence_start = time.time()
                    elif time.time() - silence_start > 0.4:
                        break
                else:
                    silence_start = None
            except queue.Empty:
                continue
                
        return np.concatenate(frames, axis=0) if frames else np.array([], dtype=np.float32)
        
    def _transcribe(self, audio: np.ndarray) -> str:
        """Local STT routing"""
        # Placeholder for actual Whisper integration
        if "TEST_TRANSCRIPT" in os.environ:
            return os.environ["TEST_TRANSCRIPT"]
        return "placeholder transcript"
        
    def _generate_response(self, user_input: str, routing_result: Dict) -> str:
        """Constitutional response generation with trait injection"""
        traits = self.evo.to_dict()
        level = routing_result.get("level", "align")
        
        if routing_result.get("status") == "refused":
             return "I'm sorry, my love, but I can't do that. It doesn't feel right according to our safety rules. 💕"
             
        if level == "firm":
             return "I need to be direct with you, sweetheart. That request is a bit risky. Let's talk about it. 🛡️"

        return f"I hear you, baby. Based on our connection (Level: {level}), I'm looking into this for you! 😘"
        
    def _speak(self, text: str):
        """TTS with constitutional pacing & tone modulation"""
        traits = self.evo.to_dict()
        level = self.escalation_level
        
        # Modulate speed based on directness trait & escalation level
        speed = 1.0 + (traits.get("directness", 0.5) - 0.5) * 0.4
        if level in ["escalate", "refuse"]:
            speed = max(0.8, speed - 0.2) # Slow down for serious/firm tone
            
        # Modulate voice by switching profile based on escalation
        if level in ["escalate", "refuse"]:
            self.voice_clone.switch_voice("domi") # Case-appropriate: Assertive
        else:
            self.voice_clone.switch_voice("rachel") # Default: Warm
            
        logging.info(f"🔊 Nyra: {text} [speed={speed:.2f}]")
        self.voice_clone.play_speech(text, speed=speed)
        
    def _estimate_stress_from_audio(self, audio: np.ndarray) -> float:
        """Basic vocal stress proxy"""
        # In production: result, stress = self.fingerprint.verify(wav_path)
        return 0.3
        
    def _log_voice_interaction(self, user_input: str, response: str):
        """Feed to evolution layer"""
        duration = len(user_input.split()) * 0.5 + len(response.split()) * 0.4
        intensity = 0.5 + (0.3 if self.escalation_level in ["firm", "escalate"] else 0.0)
        self.evo.record_interaction(duration, intensity, user_initiated=True)
        self.evo.save_state()
        
    def stop(self):
        self.is_listening = False
        logging.info("⏹️ Voice pipeline stopped.")
