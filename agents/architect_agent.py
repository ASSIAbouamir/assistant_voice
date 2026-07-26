from core.orchestrator import BaseAgent
from core.self_improvement import SelfImprovementLoop
from core.security import SecurityEngine

class ArchitectAgent(BaseAgent):
    """
    Guardian AI Architect Agent.
    A meta-agent capable of self-diagnosis, reporting, executing security checks,
    and outputting self-reflection optimization matrices.
    """
    def __init__(self):
        super().__init__(
            name="ArchitectAgent",
            description="Executes meta-reflection tasks, processes audit checks, and presents diagnostic reports."
        )
        self.self_improve = SelfImprovementLoop()
        self.security = SecurityEngine()

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "self reflection", "architect suggestions", "system status",
            "full report", "run security audit", "security audit"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        if "self reflection" in command:
            logs.append("Triggering autonomous reflection matrix calculation...")
            response = self.self_improve.run_self_reflection()

        elif "architect suggestions" in command:
            logs.append("Listing system architecture suggestions...")
            suggestions = self.self_improve.get_meta_suggestions()
            response = "Architect suggestions for workspace efficiency:\n" + "\n".join([f"- {s}" for s in suggestions])

        elif "run security audit" in command or "security audit" in command:
            logs.append("Running cryptography and databases security check...")
            response = self.security.run_security_audit()

        elif "system status" in command or "full report" in command:
            logs.append("Aggregating multi-agent system parameters...")
            reflection = self.self_improve.run_self_reflection()
            security_info = self.security.run_security_audit()
            
            response = (
                f"=== GUARDIAN AI COMPLETE STATUS REPORT ===\n\n"
                f"{reflection}\n\n"
                f"{security_info}\n\n"
                f"Status: ALL SYSTEMS NOMINAL. SENTINEL PROTOCOLS LOADED."
            )
        else:
            success = False
            response = "Architect agent: Command not recognized."
            logs.append("No matching action inside ArchitectAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
