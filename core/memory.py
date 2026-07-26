import os
import json
import datetime

class EpisodicMemory:
    """
    Guardian AI Long-Term Episodic Memory.
    Saves daily interaction logs, timeline actions, and highlights locally
    to build persistent context for weekly summaries and semantic queries.
    """
    def __init__(self, file_path: str = "memory_database.json"):
        self.file_path = file_path
        self.memory = {} # date_string -> list of event dicts
        self.load()

    def load(self):
        from core.security import SecurityEngine
        self.memory = SecurityEngine().read_secure_json(self.file_path) or self.memory

    def save(self):
        from core.security import SecurityEngine
        SecurityEngine().write_secure_json(self.file_path, self.memory)

    def add_event(self, category: str, event_text: str):
        """Appends a new chronological event to today's list."""
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        if today_str not in self.memory:
            self.memory[today_str] = []
            
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.memory[today_str].append({
            "time": timestamp,
            "category": category,
            "text": event_text
        })
        self.save()

    def get_events_for_day(self, target_date_str: str) -> list:
        """Retrieves events for a specific date (Format: YYYY-MM-DD)."""
        return self.memory.get(target_date_str, [])

    def search_memory(self, keyword: str) -> list:
        """Searches past events for a keyword. Returns list of matches with date/time."""
        keyword = keyword.lower()
        results = []
        for date_str, events in self.memory.items():
            for ev in events:
                if keyword in ev["text"].lower() or keyword in ev["category"].lower():
                    results.append({
                        "date": date_str,
                        "time": ev["time"],
                        "category": ev["category"],
                        "text": ev["text"]
                    })
        return results

    def generate_weekly_report(self) -> str:
        """Compiles actions and milestones of the last 7 days."""
        today = datetime.date.today()
        report = "GUARDIAN AI WEEKLY MEMORY SUMMARY:\n"
        total_events = 0
        categories = {}

        for i in range(7):
            d = today - datetime.timedelta(days=i)
            d_str = d.strftime("%Y-%m-%d")
            events = self.memory.get(d_str, [])
            if events:
                report += f"\n--- {d.strftime('%A, %b %d')} ({len(events)} events) ---\n"
                for ev in events[:4]: # Limit to top 4 events per day to stay concise
                    report += f"  [{ev['time']}] {ev['text']}\n"
                    categories[ev["category"]] = categories.get(ev["category"], 0) + 1
                    total_events += 1
                if len(events) > 4:
                    report += f"  ... and {len(events) - 4} other logs.\n"

        if total_events == 0:
            return "No memory events recorded in the last 7 days."
            
        report += "\nWeekly Action Distribution:\n"
        for cat, cnt in categories.items():
            report += f"- {cat.capitalize()}: {cnt} items logged\n"

        return report
