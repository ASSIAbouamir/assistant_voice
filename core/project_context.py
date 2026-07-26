import os
import json

class ProjectContextManager:
    """
    Guardian AI Project Context Manager.
    Scans active directories to automatically index technical stacks,
    manages user goals/tasks, tracks active workspaces, and persists project context.
    """
    def __init__(self, config_path: str = "project_context.json"):
        self.config_path = config_path
        self.context = {
            "active_project_name": "None",
            "active_project_path": "None",
            "tech_stack": [],
            "pending_tasks": [],
            "recent_files": []
        }
        self.load()

    def load(self):
        from core.security import SecurityEngine
        self.context = SecurityEngine().read_secure_json(self.config_path) or self.context

    def save(self):
        from core.security import SecurityEngine
        SecurityEngine().write_secure_json(self.config_path, self.context)

    def focus_project(self, path: str):
        """Sets active project and automatically indexes tech stack based on extensions."""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Directory '{path}' does not exist.")

        self.context["active_project_path"] = os.path.abspath(path)
        self.context["active_project_name"] = os.path.basename(os.path.abspath(path))
        
        # Auto-scan directory for tech stack
        tech_set = set()
        recent_files = []
        
        for root, dirs, files in os.walk(path):
            # Prune hidden folders (like .git, .venv, etc.) to keep scan lightweight
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext == ".py":
                    tech_set.add("Python")
                elif ext in [".js", ".jsx", ".ts", ".tsx"]:
                    tech_set.add("JavaScript/TypeScript")
                elif ext == ".rs":
                    tech_set.add("Rust")
                elif ext in [".cpp", ".cc", ".h", ".hpp"]:
                    tech_set.add("C++")
                elif ext in [".html", ".css"]:
                    tech_set.add("HTML/CSS")
                elif ext == ".go":
                    tech_set.add("Go")
                elif ext == ".java":
                    tech_set.add("Java")
                elif ext == ".ui":
                    tech_set.add("Qt Layouts")

                # Accumulate some files for recent listing
                if len(recent_files) < 4 and not file.startswith('.'):
                    recent_files.append(file)

        self.context["tech_stack"] = list(tech_set)
        self.context["recent_files"] = recent_files
        
        # Reset tasks for the new project
        self.context["pending_tasks"] = [
            {"task": "Index code structures", "done": True},
            {"task": "Run tests suite", "done": False},
            {"task": "Review README instructions", "done": False}
        ]
        self.save()

    def add_project_task(self, task_desc: str):
        self.context["pending_tasks"].append({"task": task_desc, "done": False})
        self.save()

    def complete_project_task(self, index: int):
        if 0 <= index < len(self.context["pending_tasks"]):
            self.context["pending_tasks"][index]["done"] = True
            self.save()

    def get_status(self) -> dict:
        return self.context
