import time
import datetime
import psutil
from PyQt5.QtCore import QThread, pyqtSignal
from core.event_bus import global_event_bus

class AutonomyEngine(QThread):
    """
    Guardian AI Autonomy Engine.
    Executes proactive background tasks autonomously without explicit user queries.
    Checks memory consumption, user stress index, and work session durations to trigger auto-optimizations.
    """
    sig_action_suggested = pyqtSignal(str, str) # title, recommendation

    def __init__(self, orchestrator):
        super().__init__()
        self.orchestrator = orchestrator
        self.running = True
        self.session_start_time = time.time()
        self.last_check_time = 0

    def run(self):
        while self.running:
            try:
                now = time.time()
                # Run checks every 15 seconds
                if now - self.last_check_time >= 15:
                    self.last_check_time = now
                    self.perform_autonomous_evaluations()
            except Exception as e:
                print(f"[AutonomyEngine] Loop execution error: {e}")
            time.sleep(2)

    def stop(self):
        self.running = False

    def perform_autonomous_evaluations(self):
        """Monitors workspace parameters and decides on autonomous optimizations."""
        # 1. Work Session duration evaluation (suggest break every 50 mins)
        duration_mins = (time.time() - self.session_start_time) / 60.0
        if duration_mins > 50:
            # Reset session time to avoid spamming
            self.session_start_time = time.time()
            global_event_bus.publish("autonomy.break_recommended", {
                "reason": "Active work session exceeded 50 minutes.",
                "duration_mins": duration_mins
            })
            self.sig_action_suggested.emit(
                "Health Recommendation", 
                "You have been working continuously. Let's take a 5-minute break to recharge."
            )

        # 2. Automated Diagnostic Check Trigger (High RAM/CPU)
        ram = psutil.virtual_memory()
        if ram.percent > 85:
            global_event_bus.publish("autonomy.optimization_triggered", {
                "metric": "RAM",
                "value": ram.percent
            })
            recovery_agent = self.orchestrator.agents.get("RecoveryAgent")
            if recovery_agent:
                # Trigger self-healing cache clean
                result = recovery_agent.execute("run self-healing")
                global_event_bus.publish("performance.optimization_applied", {
                    "amount_mb": 150,
                    "reason": "Autonomous RAM cleanup threshold met."
                })

        # 3. User stress monitoring
        emotional_agent = self.orchestrator.agents.get("EmotionalAgent")
        if emotional_agent and emotional_agent.current_mood == "Stressed":
            global_event_bus.publish("autonomy.stress_mitigation_active", {
                "mood": "Stressed",
                "recommendation": "Activating soft calming layout and notifications gating."
            })
