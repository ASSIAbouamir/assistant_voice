import random

class PersonalityEngine:
    """
    Guardian AI Personality & Tone Adaptation Engine.
    Dynamically modulates assistant dialogue, verbosity, and greetings based on
    active workstation Modes (Deep Work, Relax, Normal) and feedback histories.
    """
    def __init__(self):
        self.traits = {
            "wittiness": 0.7,
            "warmth": 0.8,
            "scifi_vibe": 0.9
        }
        
        self.scifi_remarks = [
            "Initializing warp drive... just kidding.",
            "All systems nominal. Standing by, Commander.",
            "Defragmentation complete. Ready to serve.",
            "I'm locked and loaded for this workspace session.",
            "PC status: Healthy. Conscience level: Awakened."
        ]

    def get_greeting(self, mode: str) -> str:
        if mode == "Deep Work":
            return "Deep Work active. Focus."
        elif mode == "Relax":
            return "Relax mode enabled. Time to chill, boss!"
        return "Guardian AI standing by. How can I help you today?"

    def adapt_response(self, text: str, mode: str, emotion: str = "Normal") -> str:
        """Adapts response output tone contextually based on chronobiotic Mode and active user Emotion."""
        if not text:
            return ""

        # 1. Emotional adaptations
        if emotion == "Stressed":
            text = "Take a breath, boss. I'm on it. " + text
        elif emotion == "Tired":
            text = "You've been working hard today. Let's take it easy. " + text
        elif emotion == "Focused":
            if len(text) > 60:
                parts = text.split('.')
                if parts:
                    return parts[0].strip() + "."
            return text

        # 2. Deep Work: Extremely concise, direct, low verbosity
        if mode == "Deep Work":
            # Shorten response if possible or return simple confirmations
            if len(text) > 80:
                # Return first sentence or keep it simple
                parts = text.split('.')
                if parts:
                    return parts[0].strip() + "."
            return text

        # 3. Relax: Friendly, casual, slightly witty
        elif mode == "Relax":
            remark = random.choice(self.scifi_remarks)
            # Add a casual phrasing prefix/suffix
            if text.startswith("Successfully") or text.startswith("I have"):
                return f"{text[:-1]}, boss! {remark}"
            return f"{text} {remark}"

        # 4. Normal / Default mode: Warm and helpful
        return text
