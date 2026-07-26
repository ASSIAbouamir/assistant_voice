from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class EmotionalAgent(BaseAgent):
    """
    Guardian AI Emotional Intelligence & Sentiment Agent.
    Evaluates workspace stress profiles, adapts UI tone modifiers, and logs
    emotional states to provide supportive and focused companion interactions.
    """
    def __init__(self):
        super().__init__(
            name="EmotionalAgent",
            description="Analyzes user sentiment from text commands, maintains active mood indicators, and triggers calming/focus protocols."
        )
        self.current_mood = "Normal" # Normal, Stressed, Tired, Focused

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "how am i feeling", "stressed", "overwhelmed", "tired", "exhausted",
            "in the zone", "motivated", "active mood", "change mood", "feel fine"
        ]
        return any(kw in command for kw in keywords)

    def set_mood(self, mood: str, logs: list):
        old_mood = self.current_mood
        self.current_mood = mood
        logs.append(f"Sentiment analysis triggered: Mood shifted from {old_mood} to {mood}.")
        global_event_bus.publish("emotional.mood_changed", {
            "old_mood": old_mood,
            "new_mood": mood
        })

    def detect_mood_from_text(self, text: str):
        text = text.lower()
        if "stress" in text or "overwhelmed" in text or "anxious" in text:
            self.current_mood = "Stressed"
            global_event_bus.publish("emotional.mood_changed", {"new_mood": "Stressed"})
        elif "tired" in text or "exhaust" in text or "sleepy" in text:
            self.current_mood = "Tired"
            global_event_bus.publish("emotional.mood_changed", {"new_mood": "Tired"})
        elif "zone" in text or "flow" in text or "motivated" in text or "focus" in text:
            self.current_mood = "Focused"
            global_event_bus.publish("emotional.mood_changed", {"new_mood": "Focused"})

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # Process manual mood changes
        if "stressed" in command or "overwhelmed" in command:
            self.set_mood("Stressed", logs)
            response = "I've detected elevated stress markers. Don't worry, boss. I recommend switching to Relax mode, taking a deep breath, and letting me manage performance alerts for a while."
        
        elif "tired" in command or "exhausted" in command:
            self.set_mood("Tired", logs)
            response = "I see you're feeling exhausted. You've worked hard today. How about a 10-minute break? I can play some lofi music to help you unwind."
        
        elif "zone" in command or "motivated" in command:
            self.set_mood("Focused", logs)
            response = "Superb! Focused mode set. I will automatically mute non-critical performance alerts and guard your coding session."
            
        elif "feel fine" in command or "reset mood" in command:
            self.set_mood("Normal", logs)
            response = "Mood markers reset to Normal. All systems standing by."

        elif "how am i feeling" in command or "mood" in command:
            logs.append("Reading current active emotional state...")
            tips = {
                "Normal": "You are doing great. Maintain your active pace.",
                "Stressed": "Take a 5-minute deep breathing break. I have minimized notification sounds.",
                "Tired": "Stand up and stretch. A quick walk helps recharge your flow.",
                "Focused": "You are in the zone. Notifications muted to protect your code focus."
            }
            response = f"Your current emotional index is '{self.current_mood}'. Recommendation: {tips[self.current_mood]}"

        else:
            success = False
            response = "Command not recognized by Emotional Agent."
            logs.append("No matching action inside EmotionalAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
