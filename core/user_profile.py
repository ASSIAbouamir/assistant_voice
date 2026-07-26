import os
import json

class UserProfile:
    """
    Guardian AI Local User Profile Data Model.
    Records workstation usage logs, hourly activity counters,
    application counts, and user preference profiles locally.
    """
    def __init__(self, file_path: str = "user_profile.json"):
        self.file_path = file_path
        self.data = {
            "app_runs": {},          # app_name -> launch_count
            "command_counts": {},    # command_text -> use_count
            "hourly_activity": [0]*24, # activity counts by hour (0-23)
            "project_weights": {},   # project_name -> weight
            "preferences": {
                "editor": "VS Code",
                "music_theme": "lofi",
                "last_mode": "Normal"
            },
            "feedback": {
                "accepted": 0,
                "rejected": 0
            },
            "rejected_suggestions": {}
        }
        self.load()

    def load(self):
        from core.security import SecurityEngine
        self.data = SecurityEngine().read_secure_json(self.file_path) or self.data

    def save(self):
        from core.security import SecurityEngine
        SecurityEngine().write_secure_json(self.file_path, self.data)

    def increment_app(self, app_name: str):
        app_name = app_name.lower()
        self.data["app_runs"][app_name] = self.data["app_runs"].get(app_name, 0) + 1
        self.save()

    def increment_command(self, command: str):
        command = command.lower()
        self.data["command_counts"][command] = self.data["command_counts"].get(command, 0) + 1
        self.save()

    def log_hour_activity(self, hour: int):
        if 0 <= hour < 24:
            self.data["hourly_activity"][hour] += 1
            self.save()

    def increment_project(self, project_name: str):
        project_name = project_name.lower()
        self.data["project_weights"][project_name] = self.data["project_weights"].get(project_name, 0) + 1
        self.save()

    def set_preference(self, key: str, value):
        self.data["preferences"][key] = value
        self.save()

    def add_feedback(self, accepted: bool):
        key = "accepted" if accepted else "rejected"
        self.data["feedback"][key] += 1
        self.save()

    def register_suggestion_feedback(self, suggestion_type: str, accepted: bool):
        if "rejected_suggestions" not in self.data:
            self.data["rejected_suggestions"] = {}
        
        if accepted:
            self.data["rejected_suggestions"][suggestion_type] = 0
        else:
            self.data["rejected_suggestions"][suggestion_type] = self.data["rejected_suggestions"].get(suggestion_type, 0) + 1
        
        self.add_feedback(accepted)
