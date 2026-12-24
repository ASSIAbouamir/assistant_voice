import os
import re
import json
import requests
from core.event_bus import global_event_bus

class BaseAgent:
    """
    Base class for all Guardian AI agents.
    Each agent has a name, a description of its capabilities,
    and an execute method to perform tasks.
    """
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def can_handle(self, command: str) -> bool:
        return False

    def execute(self, command: str, context: dict = None) -> dict:
        raise NotImplementedError("Each agent must implement the execute method.")


class Orchestrator:
    """
    Guardian AI Orchestrator Core V2.
    Routes user intent, handles task decomposition, queries local Ollama models
    for advanced reasoning, and logs Chain-of-Thought execution states to the Event Bus.
    """
    def __init__(self):
        self.agents = {}
        self.security_agent = None
        self.ollama_url = "http://localhost:11434"
        self.ollama_model = None
        self._init_ollama()

    def _init_ollama(self):
        """Checks for local Ollama and auto-detects installed models."""
        self.ollama_model = None
        print("[Orchestrator] Ollama support disabled by user request. Using Groq only.")

    def register_agent(self, agent: BaseAgent):
        self.agents[agent.name] = agent
        agent.orchestrator = self
        global_event_bus.publish("orchestrator.agent_registered", {"agent_name": agent.name})

    def register_security_agent(self, security_agent):
        self.security_agent = security_agent
        global_event_bus.publish("orchestrator.security_registered", {"agent_name": security_agent.name})

    def route_and_execute(self, command: str, context: dict = None) -> dict:
        """
        Main entrypoint. Resolves user command, performs task decomposition,
        vets security parameters, and triggers sequential execution.
        """
        logs = []
        logs.append(f"Routing command: '{command}'")
        global_event_bus.publish("orchestrator.routing_start", {"command": command})
        
        if not command:
            return {"success": False, "response": "I didn't receive any command.", "logs": logs}

        # Step 1: Decompose or determine target agent steps using LLM or rule-fallback
        steps = self._resolve_command_steps(command, logs)
        if not steps:
            err_msg = "I'm not sure how to process this command. Could you rephrase?"
            global_event_bus.publish("orchestrator.routing_failed", {"reason": "parsing_failed", "command": command})
            return {"success": False, "response": err_msg, "logs": logs}

        # Step 2: Sequentially execute steps with security checks
        aggregated_responses = []
        execution_success = True

        for i, step in enumerate(steps):
            agent_name = step.get("agent")
            step_cmd = step.get("command", command)
            reasoning = step.get("reasoning", "Routing command step.")

            logs.append(f"Step {i+1}: {reasoning}")
            
            if agent_name not in self.agents:
                logs.append(f"Step {i+1} Failed: Agent '{agent_name}' not found.")
                continue

            target_agent = self.agents[agent_name]
            global_event_bus.publish("orchestrator.agent_selected", {
                "agent_name": agent_name,
                "command": step_cmd,
                "reasoning": reasoning
            })

            # Security Vetting
            if self.security_agent:
                logs.append(f"Vetting step {i+1} through AI Permission Manager...")
                sec_check = self.security_agent.check_action(agent_name, step_cmd, context)
                
                if not sec_check.get("approved", False):
                    reason = sec_check.get("reason", "Vetoed by policy.")
                    logs.append(f"Security Alert: Step {i+1} Blocked! Reason: {reason}")
                    global_event_bus.publish("security.blocked", {
                        "agent_name": agent_name,
                        "command": step_cmd,
                        "reason": reason
                    })
                    aggregated_responses.append(f"[Step {i+1} Blocked: {reason}]")
                    execution_success = False
                    break # Abort workflow on security block
                
                logs.append(f"Security cleared: {sec_check.get('reason')}")
                global_event_bus.publish("security.cleared", {
                    "agent_name": agent_name,
                    "command": step_cmd,
                    "details": sec_check.get("reason")
                })

            # Execute Step
            try:
                global_event_bus.publish("agent.execution_start", {"agent_name": agent_name, "command": step_cmd})
                result = target_agent.execute(step_cmd, context)
                
                if result.get("logs"):
                    logs.extend([f"  [{agent_name}] {l}" for l in result["logs"]])
                
                success = result.get("success", True)
                resp = result.get("response", "")
                
                global_event_bus.publish("agent.execution_completed", {
                    "agent_name": agent_name,
                    "command": step_cmd,
                    "success": success,
                    "response": resp
                })

                if resp:
                    aggregated_responses.append(resp)
                if not success:
                    execution_success = False
            except Exception as e:
                err_log = f"Exception executing step {i+1} on {agent_name}: {str(e)}"
                logs.append(err_log)
                global_event_bus.publish("agent.execution_failed", {
                    "agent_name": agent_name,
                    "command": step_cmd,
                    "error": str(e)
                })
                execution_success = False
                break

        final_response = " ".join(aggregated_responses) if aggregated_responses else "Task completed with no output."
        return {
            "success": execution_success,
            "response": final_response,
            "logs": logs
        }

    def _resolve_command_steps(self, command: str, logs: list) -> list:
        """
        Decomposes a user command into execution steps for specialized agents.
        Tries Groq API first, falls back to local Ollama, and finally to local rules.
        """
        agent_schemas = {name: agent.description for name, agent in self.agents.items()}
        prompt = (
            f"You are the Core Orchestrator of Guardian AI, a multi-agent system.\n"
            f"Given the user command, decompose it into a sequence of execution steps. Each step must match one of the available agents.\n\n"
            f"Available Agents:\n"
            f"{json.dumps(agent_schemas, indent=2)}\n\n"
            f"CRITICAL RULE: The 'command' field MUST contain the actual action payload that the agent executes (e.g., 'create file operator_test.txt with content Hello World', 'set volume to 25%'). "
            f"Do not write descriptions or summaries in the 'command' field. Put descriptions strictly in the 'reasoning' field.\n\n"
            f"Format your response strictly as a JSON list of steps. Do not include markdown code block syntax. Example:\n"
            f"[\n"
            f"  {{\"agent\": \"FileAgent\", \"command\": \"create file notes.txt with content meeting notes\", \"reasoning\": \"Create the notes file first.\"}},\n"
            f"  {{\"agent\": \"SystemAgent\", \"command\": \"set volume to 30%\", \"reasoning\": \"Lower the volume to prevent noise.\"}}\n"
            f"]\n\n"
            f"User Command: \"{command}\"\n"
            f"JSON steps:"
        )

        # 1. Groq API
        groq_key = os.getenv("GROQ_API_KEY") or ""
        if groq_key:
            try:
                payload = {
                    "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.0
                }
                headers = {
                    "Authorization": f"Bearer {groq_key}",
                    "Content-Type": "application/json"
                }
                response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=4)
                if response.status_code == 200:
                    output_text = response.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                    output_text = re.sub(r"^```json\s*", "", output_text)
                    output_text = re.sub(r"\s*```$", "", output_text)
                    steps = json.loads(output_text)
                    if isinstance(steps, dict):
                        for k, v in steps.items():
                            if isinstance(v, list):
                                steps = v
                                break
                    if isinstance(steps, list) and len(steps) > 0:
                        logs.append(f"Groq API resolved {len(steps)} steps successfully.")
                        return steps
            except Exception as e:
                logs.append(f"Groq routing attempt failed: {e}")



        # Multi-agent collaborative cooperative routing hooks
        cmd_lower = command.lower()
        if "prepare deep work session" in cmd_lower or "prepare workspace" in cmd_lower or "prepare coding session" in cmd_lower:
            logs.append("Multi-agent collaborative cooperative routing sequence activated.")
            return [
                {"agent": "ProjectAgent", "command": "focus on project", "reasoning": "Cooperative: Indexing active workspace context first."},
                {"agent": "RecoveryAgent", "command": "diagnose system", "reasoning": "Cooperative: Self-healing check to ensure system health."},
                {"agent": "PersonalAgent", "command": "suggest action", "reasoning": "Cooperative: Invoking personal twin workspace routine suggestions."}
            ]

        # Fallback to local rule-based single step routing
        for name, agent in self.agents.items():
            if agent.can_handle(command):
                logs.append(f"Rule-based router selected: {name}")
                return [{"agent": name, "command": command, "reasoning": f"Query matched keywords for {name}."}]

        # Catch-all: Route everything else to PersonalAgent for a conversational LLM response
        logs.append("No system agent matched. Routing to PersonalAgent as chitchat fallback.")
        return [{"agent": "PersonalAgent", "command": f"chitchat {command}", "reasoning": "Conversational fallback route."}]
