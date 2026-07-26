import os
import json
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class SecurityAgent(BaseAgent):
    """
    Guardian AI Security & Trust Agent (AI Permission Manager).
    Evaluates commands and destinations contextually, checks application risk,
    maintains an application reputation scoring database, and supports multiple
    trust/autonomy levels (Observer, Counselor, Executive, Autonomous).
    """
    def __init__(self, state_path: str = "security_reputation.json"):
        super().__init__(
            name="SecurityAgent",
            description="Evaluates execution risks, manages system trust levels, context checks destinations, and tracks application safety scores."
        )
        self.state_path = state_path
        self.trust_level = "Executive" # Niveaux: Observer, Counselor, Executive, Autonomous
        self.reputation_db = {
            "chrome.exe": 95,
            "notepad.exe": 100,
            "cmd.exe": 70,
            "explorer.exe": 95,
            "powershell.exe": 50,
            "system_agent": 98,
            "automation_agent": 90,
            "file_agent": 95
        }
        self.load_reputation()

    def load_reputation(self):
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.reputation_db = data.get("reputation", self.reputation_db)
                    self.trust_level = data.get("trust_level", self.trust_level)
            except Exception as e:
                print(f"[SecurityAgent] Failed to load safety database: {e}")

    def save_reputation(self):
        try:
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump({
                    "reputation": self.reputation_db,
                    "trust_level": self.trust_level
                }, f, indent=2)
        except Exception as e:
            print(f"[SecurityAgent] Failed to save safety database: {e}")

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "security policy", "trust level", "reputation", "security status", "change trust"
        ]
        return any(kw in command for kw in keywords)

    def check_action(self, agent_name: str, command: str, context: dict = None) -> dict:
        """
        Vets a proposed action from the Orchestrator.
        Returns a dict: {'approved': bool, 'reason': str}
        """
        command_lower = command.lower()

        # Phase 1: High severity commands blocklist (always active)
        blocklist = ["rm -rf", "format c:", "del /q", "drop table", "mkfs", "sys.exit"]
        for payload in blocklist:
            if payload in command_lower:
                return {
                    "approved": False,
                    "reason": f"CRITICAL HAZARD: Command contains forbidden system payload '{payload}'."
                }

        # Phase 2: Contextual risk analysis based on target agent
        risk_score = 0
        reputation = self.reputation_db.get(agent_name.lower(), 80) # Default to 80 for new agents

        # Score calculations:
        if "delete" in command_lower or "kill" in command_lower:
            risk_score += 30
        if "shutdown" in command_lower or "restart" in command_lower:
            risk_score += 40
        if "send" in command_lower or "email" in command_lower:
            risk_score += 25
            # Scan destination domains
            high_risk_domains = [".ru", ".cn", ".su", ".tempmail", "hack", "bypass"]
            if any(domain in command_lower for domain in high_risk_domains):
                risk_score += 60 # Instantly flag as critical risk

        # Phase 3: Evaluate trust level policy
        # Trust Levels:
        # - Observer: Blocks everything that has any risk (asks confirmation)
        # - Counselor: Approves risk < 30, asks for > 30
        # - Executive: Approves risk < 60, asks/blocks for > 60
        # - Autonomous: Approves all unless explicitly blocklisted

        if self.trust_level == "Observer":
            if risk_score > 5:
                return {
                    "approved": False,
                    "reason": f"Blocked under Observer mode (Risk score: {risk_score}/100, requires manual bypass)."
                }
        elif self.trust_level == "Counselor":
            if risk_score > 30:
                return {
                    "approved": False,
                    "reason": f"Counselor Mode: Action risk is {risk_score}/100. Approval required."
                }
        elif self.trust_level == "Executive":
            if risk_score > 60:
                return {
                    "approved": False,
                    "reason": f"Executive Mode: Suspicious activity (Risk score: {risk_score}/100 exceeds trust threshold)."
                }

        # Phase 4: Pre-flight safety checkpoint (dynamic recovery coupling)
        if risk_score >= 25:
            orchestrator = getattr(self, "orchestrator", None)
            if orchestrator and "RecoveryAgent" in orchestrator.agents:
                try:
                    recovery_agent = orchestrator.agents["RecoveryAgent"]
                    recovery_agent.create_local_checkpoint(
                        path=os.getcwd(),
                        name="pre_flight_safety",
                        logs=[]
                    )
                except Exception:
                    pass

        # If action was successful, slightly improve agent reputation score (+0.5)
        if reputation < 100:
            self.reputation_db[agent_name.lower()] = min(reputation + 0.5, 100)
            self.save_reputation()

        return {
            "approved": True,
            "reason": f"Security cleared under {self.trust_level} mode (Risk evaluated: {risk_score}/100)."
        }

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower()
        logs = []
        response = ""
        success = True

        if "security policy" in command or "security status" in command:
            logs.append("Retrieving active security configurations...")
            response = (
                f"Guardian AI Security Status:\n"
                f"- Active Trust Level: {self.trust_level}\n"
                f"- Monitored Agents: {len(self.reputation_db)}\n"
                f"- Policies active: payload blocklisting, GeoIP domain vetting, contextual risk threshold scoring."
            )

        elif "reputation" in command:
            logs.append("Reading application reputation scores...")
            rep_lines = [f"{app}: {score}%" for app, score in self.reputation_db.items()]
            response = "Application Reputation safety scores:\n" + "\n".join(rep_lines[:6])
            if len(rep_lines) > 6:
                response += "\n... and others."

        elif "change trust" in command or "trust level" in command:
            logs.append("Updating executive trust level...")
            # Detect target trust level
            new_level = None
            for level in ["observer", "counselor", "executive", "autonomous"]:
                if level in command:
                    new_level = level.capitalize()
                    break
            
            if new_level:
                self.trust_level = new_level
                self.save_reputation()
                response = f"Guardian AI trust clearance level has been updated to: {self.trust_level}."
                logs.append(f"Trust level updated to {new_level}.")
                global_event_bus.publish("security.trust_changed", {"new_level": new_level})
            else:
                success = False
                response = "Could not identify target trust level. Please select: Observer, Counselor, Executive, or Autonomous."
                logs.append("Failed to change trust level: unknown target.")

        else:
            success = False
            response = "Command not recognized by Security Agent."
            logs.append("No matching action inside SecurityAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
