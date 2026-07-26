import subprocess
import webbrowser
import datetime

class ToolConnector:
    """
    Guardian AI Workstation External Tools Connector.
    Provides safe wrappers for Git commands, Google Chrome browser launches,
    and local mockup calendar reminders.
    """
    @staticmethod
    def run_git_status() -> str:
        """Executes git status in the current workspace directory."""
        try:
            res = subprocess.run("git status", shell=True, capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                return res.stdout.strip()
            # If not in git repository
            return "This directory is not indexed as a Git repository."
        except Exception as e:
            return f"Git operation failed: {str(e)}"

    @staticmethod
    def run_git_branch() -> str:
        """Executes git branch in the current workspace directory."""
        try:
            res = subprocess.run("git branch", shell=True, capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                return res.stdout.strip()
            return "No Git branches found."
        except Exception as e:
            return f"Git branch failed: {str(e)}"

    @staticmethod
    def open_web_research(query: str) -> str:
        """Launches Google Chrome or default browser to search the topic query."""
        if not query:
            return "No search query provided."
            
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        try:
            webbrowser.open(url)
            return f"Web browser research tab opened for topic: '{query}'."
        except Exception as e:
            return f"Failed to launch browser: {str(e)}"

    @staticmethod
    def get_calendar_events() -> str:
        """Mock calendar sync returning simple workstation tasks."""
        today = datetime.date.today().strftime("%A")
        events = [
            f"10:00 AM - Guardian AI Code Review and Optimization session ({today})",
            f"02:00 PM - Multi-agent testing suite check ({today})",
            f"04:30 PM - Sprint planning sync ({today})"
        ]
        return "Work Calendar Schedule:\n" + "\n".join(events)
