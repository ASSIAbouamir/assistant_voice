import time
import numpy as np
import sounddevice as sd
import speech_recognition as sr
import pyttsx3
from core.event_bus import global_event_bus

class AdvancedVoiceSystem:
    """
    Guardian AI Advanced Voice System.
    Manages continuous ambient listening, wake-word (hotword) checking, and
    expressive Text-to-Speech audio tuning depending on the active user emotion.
    """
    def __init__(self):
        self.recognizer = sr.Recognizer()
        # Wake words - strictly Guardian / Gaurdian
        self.hotwords = [
            "guardian", "hey guardian",
            "gaurdian", "hey gaurdian",
        ]

    def adapt_tts_parameters(self, tts_engine, emotion: str):
        """Modulates voice synthesis speed and pitch parameters based on user emotion."""
        if not tts_engine:
            return
        try:
            if emotion == "Stressed":
                # Slow down speed and keep it quiet and soft
                tts_engine.setProperty("rate", 155)
                tts_engine.setProperty("volume", 0.7)
            elif emotion == "Tired":
                # Slightly slower warm tone
                tts_engine.setProperty("rate", 165)
                tts_engine.setProperty("volume", 0.85)
            elif emotion == "Focused":
                # Extremely fast, precise and direct speech
                tts_engine.setProperty("rate", 195)
                tts_engine.setProperty("volume", 0.9)
            else:
                # Normal configuration
                tts_engine.setProperty("rate", 180)
                tts_engine.setProperty("volume", 1.0)
        except Exception as e:
            print(f"[AdvancedVoice] Failed to adjust voice properties: {e}")

    def check_for_hotword(self, phrase: str) -> bool:
        """Determines if the recognized phrase contains a valid hotword trigger."""
        phrase_lower = phrase.lower().strip()
        for hw in self.hotwords:
            if hw in phrase_lower:
                return True
        return False

    def extract_command(self, phrase: str) -> str:
        """Extracts the command payload following the hotword trigger."""
        phrase_lower = phrase.lower()
        for hw in self.hotwords:
            if hw in phrase_lower:
                idx = phrase_lower.find(hw)
                return phrase[idx + len(hw):].strip()
        return phrase

    def ask_voice_confirmation(self, prompt: str) -> bool:
        """Voice verification barrier for destructive or high-impact processes."""
        engine = pyttsx3.init()
        engine.say(f"{prompt}. Dites oui ou non pour confirmer.")
        engine.runAndWait()

        # Record via sounddevice (no PyAudio required)
        sample_rate = 16000
        chunk_size  = int(sample_rate * 0.05)
        max_chunks  = int(4.0 / 0.05)   # 4 second max
        silence_th  = 0.012
        silence_lim = 15
        frames = []
        try:
            with sd.InputStream(samplerate=sample_rate, channels=1,
                                dtype='int16', blocksize=chunk_size) as stream:
                silence_c = 0
                speech_found = False
                # Wait up to 4s for speech
                for _ in range(max_chunks):
                    chunk, _ = stream.read(chunk_size)
                    rms = float(np.sqrt(np.mean(
                        chunk.astype(np.float32) ** 2))) / 32768.0
                    if rms > silence_th:
                        speech_found = True
                    if speech_found:
                        frames.append(chunk.copy())
                        if rms < silence_th:
                            silence_c += 1
                            if silence_c >= silence_lim:
                                break
                        else:
                            silence_c = 0
        except Exception:
            return False

        if not frames:
            return False

        raw = np.concatenate(frames, axis=0).tobytes()
        audio_data = sr.AudioData(raw, sample_rate, 2)
        try:
            for lang in ["fr-FR", "en-US"]:
                try:
                    response = self.recognizer.recognize_google(
                        audio_data, language=lang).lower()
                    if any(w in response for w in
                           ["yes", "oui", "confirm", "confirme", "agree"]):
                        return True
                    return False
                except sr.UnknownValueError:
                    continue
        except Exception:
            pass
        return False
