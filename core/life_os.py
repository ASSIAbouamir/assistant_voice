import os
import json

class LifeOS:
    """
    Guardian AI Life OS Goals & Habits Manager.
    Aggregates quarterly objectives, weekly priorities, and daily checklists
    locally to provide user alignment trackers in the dashboard.
    """
    def __init__(self, file_path: str = "life_os_context.json"):
        self.file_path = file_path
        self.data = {
            "quarterly_objectives": [
                "Finish Guardian AI Phase 8",
                "Learn advanced Rust systems coding"
            ],
            "weekly_priorities": [
                "Complete testing suite audits",
                "Maintain clear focus modes"
            ],
            "daily_habits": {
                "drink_water": True,
                "coding_practice": True,
                "exercise_walk": False
            }
        }
        self.load()

    def load(self):
        from core.security import SecurityEngine
        self.data = SecurityEngine().read_secure_json(self.file_path) or self.data

    def save(self):
        from core.security import SecurityEngine
        SecurityEngine().write_secure_json(self.file_path, self.data)

    def add_objective(self, goal: str):
        self.data["quarterly_objectives"].append(goal)
        self.save()

    def add_priority(self, priority: str):
        self.data["weekly_priorities"].append(priority)
        self.save()

    def toggle_habit(self, habit_name: str):
        habit_name = habit_name.lower().replace(" ", "_")
        current = self.data["daily_habits"].get(habit_name, False)
        self.data["daily_habits"][habit_name] = not current
        self.save()

    def get_status_report(self) -> str:
        objs = "\n".join([f"- {g}" for g in self.data["quarterly_objectives"]])
        prios = "\n".join([f"- {p}" for p in self.data["weekly_priorities"]])
        
        habits_lines = []
        for name, done in self.data["daily_habits"].items():
            done_char = "✓" if done else "✗"
            habits_lines.append(f"  [{done_char}] {name.replace('_', ' ').capitalize()}")
        habits = "\n".join(habits_lines)

        return (
            f"Life OS Tracking Overview:\n"
            f"--- Quarterly Objectives ---\n{objs}\n\n"
            f"--- Weekly Priorities ---\n{prios}\n\n"
            f"--- Daily Habits Check ---\n{habits}"
        )
