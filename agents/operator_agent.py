import os
import re
import json
import requests
import time
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class OperatorAgent(BaseAgent):
    """
    Autonomous AI Computer Operator Agent.
    Executes complex multi-step workflows based on high-level goals.
    Uses Reason-Action-Observation loops to achieve targets.
    """
    def __init__(self):
        super().__init__(
            name="OperatorAgent",
            description="Autonomous Computer Operator that plans and executes multi-step workstation workflows to achieve high-level user goals."
        )
        self.orchestrator = None

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "prepare me for a meeting", "prepare for a meeting", "prepare meeting",
            "prepare mon environnement", "prepare workspace", "configure coding session",
            "operator", "autonomous run", "solve goal", "achieve goal"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        logs.append(f"AI Operator triggered with goal: '{command}'")
        
        # Available agent capabilities reference
        available_agents = {
            "SystemAgent": "open/close apps, change volume/brightness, diagnostic stats, empty recycle bin, clean temp, media controls, take screenshot, record screen",
            "FileAgent": "create/rename/move/delete files or folders, search by content, organize desktop, zip/unzip",
            "AutomationAgent": "web page summarize, RSS news headlines, download URL file, local todo lists, calendar events, reminders, translate, PDF summarize",
            "ProjectAgent": "scaffold Python/React/Laravel project, git branch/status/commit/push, explain/fix compile errors, start local web server"
        }
        
        prompt = (
            f"You are the AI Computer Operator. Your goal is: '{command}'.\n"
            f"Decompose this goal into a sequence of atomic, plain-text commands that can be routed to our multi-agent system.\n"
            f"Available capabilities:\n{json.dumps(available_agents, indent=2)}\n\n"
            f"Format your output strictly as a JSON list of commands. Do not write explanation text or markdown blocks. Example:\n"
            f"[\n"
            f"  \"open calendar\",\n"
            f"  \"open slides\",\n"
            f"  \"read actualites\",\n"
            f"  \"set volume to 20%\"\n"
            f"]"
        )
        
        logs.append("Decomposing goal into plan using LLM...")
        plan_str = self._query_llm(prompt)
        
        try:
            # Clean markdown code blocks
            plan_str = re.sub(r"^```json\s*", "", plan_str)
            plan_str = re.sub(r"\s*```$", "", plan_str)
            plan = json.loads(plan_str)
        except Exception as e:
            logs.append(f"Failed to parse LLM plan: {e}. Output was: {plan_str}")
            # Fallback hardcoded plan for meeting
            if "meet" in command or "reunion" in command or "réunion" in command:
                plan = ["open calendar", "open slides", "set volume to 30%"]
            else:
                plan = ["project status", "git status"]
        
        logs.append(f"Generated Operator Plan: {plan}")
        
        if not plan:
            return {"success": False, "response": "Could not form a valid execution plan for this goal.", "logs": logs}
            
        executed_steps = []
        for i, step in enumerate(plan):
            logs.append(f"Executing step {i+1}/{len(plan)}: '{step}'...")
            
            # Send step command through event bus
            global_event_bus.publish("operator.step_start", {"step": step, "index": i+1, "total": len(plan)})
            
            if self.orchestrator:
                result = self.orchestrator.route_and_execute(step, context)
                success_step = result.get("success", True)
                resp_step = result.get("response", "")
                
                status_str = "Completed" if success_step else "Failed"
                logs.append(f"Step {i+1} {status_str}: {resp_step}")
                executed_steps.append(f"- Step {i+1} ({step}): {status_str}. ({resp_step})")
                
                if not success_step:
                    logs.append(f"Step {i+1} failed. Aborting Operator execution loop.")
                    success = False
                    break
            else:
                logs.append("Error: Orchestrator reference missing in OperatorAgent.")
                success = False
                break
                
            time.sleep(1.0)
            
        if success:
            response = f"AI Operator successfully achieved the goal: '{command}'. Executed steps:\n" + "\n".join(executed_steps)
        else:
            response = f"AI Operator failed to achieve the goal: '{command}'. Completed steps:\n" + "\n".join(executed_steps)
            
        return {
            "success": success,
            "response": response,
            "logs": logs
        }

    def _query_llm(self, prompt: str) -> str:
        groq_key = os.getenv("GROQ_API_KEY") or ""
        if groq_key:
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {groq_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                    "messages": [
                        {"role": "system", "content": "You are a master workstation orchestrator."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 1400
                }
                response = requests.post(url, headers=headers, json=payload, timeout=6)
                if response.status_code == 200:
                    return response.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            except Exception:
                pass
        # Fallback
        return "[]"
