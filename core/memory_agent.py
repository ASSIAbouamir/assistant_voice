import os
import json
import datetime
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class MemoryAgent(BaseAgent):
    """
    Guardian AI Memory Agent & Digital Twin V2.
    Maintains a local JSON-based knowledge graph representing workstation assets,
    files, projects, and user habits. Evaluates the strength (frequency) of relationships
    and suggests context-aware workspace patterns proactively.
    """
    def __init__(self, db_path: str = "digital_twin_memory.json"):
        super().__init__(
            name="MemoryAgent",
            description="Maintains long-term context, logs interactive behaviors, maps projects/files, and profiles chronobiotic habits."
        )
        self.db_path = db_path
        self.graph = {
            "nodes": {},     # ID -> {type, name, properties}
            "relations": []  # list of {source, target, type, frequency, timestamp}
        }
        self.load_graph()
        
        # Subscribe to Event Bus events to dynamically learn behaviors
        global_event_bus.subscribe("agent.execution_completed", self._on_agent_execution)
        global_event_bus.subscribe("security.blocked", self._on_security_block)

    def load_graph(self):
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, "r", encoding="utf-8") as f:
                    self.graph = json.load(f)
                print(f"[MemoryAgent] Loaded Digital Twin graph with {len(self.graph['nodes'])} nodes.")
            except Exception as e:
                print(f"[MemoryAgent] Failed to load memory: {e}. Starting clean.")

    def save_graph(self):
        try:
            with open(self.db_path, "w", encoding="utf-8") as f:
                json.dump(self.graph, f, indent=2)
        except Exception as e:
            print(f"[MemoryAgent] Graph save error: {e}")

    def add_node(self, node_id: str, node_type: str, name: str, properties: dict = None):
        """Creates or updates a graph node."""
        if properties is None:
            properties = {}
        properties["updated_at"] = str(datetime.datetime.now())
        
        if node_id in self.graph["nodes"]:
            # Preserve existing properties but merge updates
            old_properties = self.graph["nodes"][node_id].get("properties", {})
            old_properties.update(properties)
            properties = old_properties

        self.graph["nodes"][node_id] = {
            "type": node_type,
            "name": name,
            "properties": properties
        }
        self.save_graph()

    def add_relation(self, source: str, target: str, rel_type: str):
        """
        Creates a relationship. If it already exists, increments its strength (frequency).
        This models the 'force des liens' (link strength/weight) of the graph.
        """
        if source not in self.graph["nodes"] or target not in self.graph["nodes"]:
            return
            
        # Find existing relationship
        existing = None
        for r in self.graph["relations"]:
            if r["source"] == source and r["target"] == target and r["type"] == rel_type:
                existing = r
                break
                
        if existing:
            existing["frequency"] = existing.get("frequency", 1) + 1
            existing["timestamp"] = str(datetime.datetime.now())
        else:
            self.graph["relations"].append({
                "source": source,
                "target": target,
                "type": rel_type,
                "frequency": 1,
                "timestamp": str(datetime.datetime.now())
            })
        self.save_graph()

    def suggest_workspace(self, logs: list) -> str:
        """
        Analyzes app usage statistics and frequency of transitions
        to recommend optimization workspace layouts (e.g. Photoshop + After Effects).
        """
        logs.append("Analyzing application access transitions from digital twin...")
        apps_accessed = {}
        
        # Count frequency of accessed applications from relationships
        for r in self.graph["relations"]:
            if r["type"] == "accessed" or r["type"] == "frequently_used_with":
                target_node = self.graph["nodes"].get(r["target"])
                if target_node and target_node["type"] == "application":
                    name = target_node["name"].lower()
                    apps_accessed[name] = apps_accessed.get(name, 0) + r.get("frequency", 1)

        # Proactive heuristic analysis
        suggestions = []
        if "photoshop" in apps_accessed or "after effects" in apps_accessed or "canva" in apps_accessed:
            suggestions.append("Creative Space (Canva/Google Slides + Chrome for asset curation)")
        if "cmd" in apps_accessed or "documents" in apps_accessed:
            suggestions.append("Terminal Dev Workspace (CMD Terminal + User Documents workspace)")

        if suggestions:
            global_event_bus.publish("memory.workspace_suggested", {"suggestions": suggestions})
            return f"Based on your usage patterns, I suggest loading this workspace layout: " + " or ".join(suggestions)
        
        return "I need more usage logs in your digital twin to suggest customized workspaces. Try opening apps like Canva or CMD."

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "memory", "digital twin", "twin", "show my graph", "what do you know about me",
            "link project", "assign project", "link file", "what projects", "workspace suggestion",
            "suggest workspace"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower()
        logs = []
        response = ""
        success = True

        if "suggest workspace" in command or "workspace suggestion" in command:
            response = self.suggest_workspace(logs)

        elif "show my graph" in command or "show memory" in command or "digital twin" in command:
            node_count = len(self.graph["nodes"])
            rel_count = len(self.graph["relations"])
            logs.append("Querying Digital Twin graph metadata...")
            
            response = f"I am maintaining a local digital twin graph of your workstation containing {node_count} elements and {rel_count} relationships. "
            if node_count > 0:
                response += "The index nodes include: " + ", ".join([node["name"] for node in list(self.graph["nodes"].values())[:5]])
                if node_count > 5:
                    response += " and more."
            else:
                response += "No activities or workspace relations have been recorded yet."

        elif "link" in command or "assign" in command:
            # Example: "link file report.docx to project marketing"
            logs.append("Adding manual relationship to the sémantic graph...")
            parts = command.replace("link", "").replace("assign", "").split("to")
            if len(parts) == 2:
                source_item = parts[0].strip()
                target_item = parts[1].strip()
                
                source_id = f"item_{source_item.replace(' ', '_')}"
                target_id = f"project_{target_item.replace(' ', '_')}"
                
                self.add_node(source_id, "file", source_item)
                self.add_node(target_id, "project", target_item)
                self.add_relation(source_id, target_id, "belongs_to")
                
                response = f"I've linked '{source_item}' to the project '{target_item}' inside your Digital Twin graph."
                logs.append(f"Linked node {source_id} to {target_id} with relation 'belongs_to'.")
            else:
                success = False
                response = "I couldn't parse the link instruction. Please use format: 'link [item] to [project]'."
                logs.append("Failed to parse manual relationship query.")

        elif "what projects" in command:
            logs.append("Listing projects in memory...")
            projects = [node["name"] for node in self.graph["nodes"].values() if node["type"] == "project"]
            if projects:
                response = f"Here are the active projects in my digital twin: " + ", ".join(projects)
            else:
                response = "I haven't recorded any projects in my memory yet. You can teach me by saying: 'link file X to project Y'."

        else:
            success = False
            response = "Command not recognized by Memory Agent."
            logs.append("No matching action inside MemoryAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }

    # Asynchronous Event Bus Listeners
    def _on_agent_execution(self, event_type: str, data: dict):
        agent_name = data.get("agent_name")
        command = data.get("command")
        success = data.get("success")
        
        # Log command execution node
        cmd_id = f"cmd_{int(datetime.datetime.now().timestamp())}"
        self.add_node(cmd_id, "command_log", command, {
            "agent": agent_name,
            "success": success,
            "timestamp": str(datetime.datetime.now())
        })
        
        # Log agent node
        agent_id = f"agent_{agent_name}"
        self.add_node(agent_id, "agent", agent_name)
        
        # Establish relationship with frequency weight
        self.add_relation(cmd_id, agent_id, "executed_by")
        
        # Identify applications opened
        command_lower = command.lower()
        if "open" in command_lower:
            target = command_lower.split("open")[-1].strip()
            target_id = f"app_or_folder_{target.replace(' ', '_')}"
            self.add_node(target_id, "application", target)
            self.add_relation(cmd_id, target_id, "accessed")

    def _on_security_block(self, event_type: str, data: dict):
        agent_name = data.get("agent_name")
        command = data.get("command")
        reason = data.get("reason")
        
        # Record security anomaly
        block_id = f"sec_block_{int(datetime.datetime.now().timestamp())}"
        self.add_node(block_id, "security_anomaly", command, {
            "agent": agent_name,
            "reason": reason,
            "timestamp": str(datetime.datetime.now())
        })
        
        global_event_bus.publish("memory.anomaly_recorded", {"block_id": block_id, "reason": reason})
