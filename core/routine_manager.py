import datetime
from core.event_bus import global_event_bus

class RoutineManager:
    """
    Guardian AI Routine & Chronobiotic Manager.
    Manages automated task routines based on temporal patterns (time of day, days of week).
    Supports modes like 'Deep Work', 'Morning Routine', and 'Evening Shutdown'.
    """
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator
        self.active_mode = "Normal"
        self.history = []
        
        # Hardcoded chronobiotic schedules (Format: {name: {hour, triggered_today, command_list}})
        self.schedules = {
            "Morning Dev": {
                "hour": 9,
                "triggered_today": False,
                "commands": [
                    "open command prompt",
                    "open documents",
                    "open website github.com"
                ],
                "description": "Prepares development workspace in the morning."
            },
            "Evening Shutdown": {
                "hour": 18,
                "triggered_today": False,
                "commands": [
                    "system condition",
                    "optimize memory"
                ],
                "description": "Checks system performance and cleans cache at the end of the day."
            }
        }

    def set_active_mode(self, mode_name: str) -> str:
        """Manually switches active workstation mode."""
        self.active_mode = mode_name.capitalize()
        global_event_bus.publish("routine.mode_changed", {"mode": self.active_mode})

        # Proactive side-effects depending on mode
        if self.active_mode == "Deep Work":
            # Turn down volume and focus on IDE
            self.orchestrator.route_and_execute("volume down")
            self.orchestrator.route_and_execute("minimize")
            return "Deep Work mode activated. System volume decreased and distractions minimized. Focus active."
        elif self.active_mode == "Relax":
            # Play some music
            self.orchestrator.route_and_execute("play lofi beats")
            return "Relax mode active. Triggering YouTube lofi music."
        
        return f"Workstation mode updated to {self.active_mode}."

    def check_schedules(self):
        """
        Periodically polled by the GUI background timer.
        Automatically triggers routines when the current hour matches the schedule.
        """
        now = datetime.datetime.now()
        current_hour = now.hour
        
        # Reset triggers at midnight
        if current_hour == 0:
            for name in self.schedules:
                self.schedules[name]["triggered_today"] = False

        for name, routine in self.schedules.items():
            if routine["hour"] == current_hour and not routine["triggered_today"]:
                routine["triggered_today"] = True
                self.trigger_routine(name)

    def trigger_routine(self, name: str):
        """Executes the routine's command list sequentially."""
        if name not in self.schedules:
            return
            
        routine = self.schedules[name]
        global_event_bus.publish("routine.trigger_start", {"routine_name": name})
        
        # Execute each command sequentially through the orchestrator
        for cmd in routine["commands"]:
            self.orchestrator.route_and_execute(cmd)
            
        self.history.append({
            "routine": name,
            "timestamp": str(datetime.datetime.now())
        })
        
        global_event_bus.publish("routine.trigger_completed", {
            "routine_name": name,
            "timestamp": str(datetime.datetime.now())
        })
