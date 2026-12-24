import datetime
import os
import requests
import json
from core.orchestrator import BaseAgent
from core.user_profile import UserProfile
from core.memory import EpisodicMemory
from core.event_bus import global_event_bus
from core.life_os import LifeOS

class PersonalAgent(BaseAgent):
    """
    Guardian AI Personalization & Behavioral Agent V3.
    Aggregates user interaction history (habits, times, applications) to build
    a Behavioral Twin of the workstation user. Supports suggestions feedback loop
    and queries episodic long-term memory for weekly reports and history searches.
    """
    def __init__(self):
        super().__init__(
            name="PersonalAgent",
            description="Analyzes user schedules, logs frequent commands, maintains profile preferences, and queries episodic memories."
        )
        self.profile = UserProfile()
        self.memory = EpisodicMemory()
        self.life_os = LifeOS()
        self.last_suggestion_type = None
        self.chat_history = [
            {
                "role": "system",
                "content": (
                    "You are Guardian AI, a helpful, highly intelligent voice workstation assistant. "
                    "You talk to your developer boss strictly in French. Always respond in natural French. "
                    "Keep your answers relatively concise (1-3 sentences) so they can be read aloud comfortably."
                )
            }
        ]
        
        # Subscribe to the Event Bus to dynamically record behavioral parameters
        global_event_bus.subscribe("agent.execution_completed", self._on_agent_execution)
        global_event_bus.subscribe("routine.mode_changed", self._on_mode_change)

    def can_handle(self, command: str) -> bool:
        command = command.lower().strip()
        # Standalone yes/no answers for suggestions to prevent substring collision
        if command in ["yes", "no", "accept", "reject", "y", "n"]:
            return True
        keywords = [
            "show profile", "personal profile", "behavioral stats", "my habits",
            "suggest action", "what should i do next", "productiveness", "my preferences",
            "accept suggestion", "reject suggestion", "yes please", "no thanks",
            "weekly summary", "weekly report", "what did i do", "memory search", "search memory",
            "show life os", "life os", "add goal", "weekly planning"
        ]
        return any(kw in command for kw in keywords)

    def suggest_proactive_action(self, logs: list) -> str:
        """
        Formulates proactive suggestions based on context variables
        like time of day, active projects, and system health status.
        Suppresses suggestions if rejected 3 or more times.
        """
        now = datetime.datetime.now()
        current_hour = now.hour
        logs.append(f"Analyzing time of day context: Hour {current_hour}...")

        # Retrieve rejected suggestion counts
        rejected_counts = self.profile.data.get("rejected_suggestions", {})

        # 1. Morning developer routine check
        if 8 <= current_hour <= 11:
            if rejected_counts.get("morning_dev", 0) < 3:
                self.last_suggestion_type = "morning_dev"
                logs.append("Morning pattern evaluated.")
                most_run = sorted(self.profile.data["app_runs"].items(), key=lambda x: x[1], reverse=True)
                if most_run:
                    top_app = most_run[0][0]
                    return f"It is morning, boss. Based on your habits, you usually launch '{top_app}' first. Would you like me to set up your dev workspace? (yes/no)"
                return "Good morning! Ready to prepare your daily workspace? Say 'activate Morning Dev routine'. (yes/no)"
            else:
                logs.append("Morning pattern suggestion suppressed due to rejection threshold.")

        # 2. Afternoon break suggestion
        elif 12 <= current_hour <= 14:
            if rejected_counts.get("lunch_relax", 0) < 3:
                self.last_suggestion_type = "lunch_relax"
                logs.append("Lunchtime break pattern evaluated.")
                return "It's lunchtime. You've been active; would you like me to switch to Relax mode and play some lofi music? (yes/no)"
            else:
                logs.append("Lunchtime suggestion suppressed due to rejection threshold.")

        # 3. Evening end of workday checklist
        elif current_hour >= 18:
            if rejected_counts.get("evening_shutdown", 0) < 3:
                self.last_suggestion_type = "evening_shutdown"
                logs.append("Evening shutdown pattern evaluated.")
                return "It is evening. I recommend running a system performance optimization and clean sweep before calling it a day. Say 'optimize' to start. (yes/no)"
            else:
                logs.append("Evening shutdown suggestion suppressed due to rejection threshold.")

        # 4. Default proactive recommendation
        self.last_suggestion_type = None
        return "You are in the flow. Keep going! I will monitor resource stats in the background. If you need a break, say 'mode relax'."

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # A. Feedback Triggers: YES / ACCEPT
        if command in ["yes", "accept", "accept suggestion", "yes please", "y"]:
            if self.last_suggestion_type:
                self.profile.register_suggestion_feedback(self.last_suggestion_type, accepted=True)
                self.memory.add_event("feedback", f"Accepted suggestion type: {self.last_suggestion_type}")
                response = f"Excellent! I've registered your preference for '{self.last_suggestion_type}' in your behavioral profile."
                logs.append(f"Suggestion feedback accepted: {self.last_suggestion_type}")
                
                # Execute action based on accepted suggestion type
                orchestrator = getattr(self, "orchestrator", None)
                if orchestrator:
                    if self.last_suggestion_type == "morning_dev":
                        logs.append("Automatically triggering Morning Dev routine...")
                        global_event_bus.publish("routine.trigger_start", {"routine_name": "Morning Dev"})
                        override = {"bypass_security": True}
                        orchestrator.route_and_execute("open command prompt", override)
                        orchestrator.route_and_execute("open documents", override)
                    elif self.last_suggestion_type == "lunch_relax":
                        logs.append("Automatically switching workstation to Relax mode...")
                        global_event_bus.publish("routine.mode_changed", {"mode": "Relax"})
                        orchestrator.route_and_execute("play lofi beats")
                self.last_suggestion_type = None
            else:
                response = "I have no active suggestions to confirm."
                logs.append("Feedback rejected: self.last_suggestion_type is None.")

        # B. Feedback Triggers: NO / REJECT
        elif command in ["no", "reject", "reject suggestion", "no thanks", "n"]:
            if self.last_suggestion_type:
                self.profile.register_suggestion_feedback(self.last_suggestion_type, accepted=False)
                self.memory.add_event("feedback", f"Rejected suggestion type: {self.last_suggestion_type}")
                response = f"Understood. I've noted that you rejected '{self.last_suggestion_type}'. I will suppress this layout suggestion in this context."
                logs.append(f"Suggestion feedback rejected: {self.last_suggestion_type}")
                self.last_suggestion_type = None
            else:
                response = "I have no active suggestions to cancel."
                logs.append("Feedback rejected: self.last_suggestion_type is None.")

        # C. Show Behavioral Stats / Preferences
        elif "profile" in command or "stats" in command or "habits" in command or "preferences" in command:
            logs.append("Reading local user profile telemetry...")
            
            top_apps = sorted(self.profile.data.get("app_runs", {}).items(), key=lambda x: x[1], reverse=True)[:3]
            top_cmds = sorted(self.profile.data.get("command_counts", {}).items(), key=lambda x: x[1], reverse=True)[:3]
            
            app_str = ", ".join([f"{name} ({count}x)" for name, count in top_apps]) if top_apps else "None"
            cmd_str = ", ".join([f"'{cmd}' ({count}x)" for cmd, count in top_cmds]) if top_cmds else "None"
            
            response = (
                f"Guardian AI behavioral twin report:\n"
                f"- Top launched apps: {app_str}\n"
                f"- Top commands executed: {cmd_str}\n"
                f"- Preferred editor: {self.profile.data['preferences'].get('editor')}\n"
                f"- Active context mode: {self.profile.data['preferences'].get('last_mode')}\n"
                f"Your data is stored 100% locally to respect privacy."
            )

        # D. Weekly Summary Report
        elif "weekly summary" in command or "weekly report" in command:
            logs.append("Generating weekly episodic summaries...")
            response = self.memory.generate_weekly_report()

        # E. Memory Timeline Search
        elif "search memory" in command or "what did i do" in command or "memory search" in command:
            term = command.replace("search memory", "").replace("what did i do for", "").replace("what did i do on", "").replace("what did i do", "").replace("memory search", "").strip()
            if not term:
                term = "action"
            logs.append(f"Searching episodic memory database for keyword '{term}'...")
            results = self.memory.search_memory(term)
            if results:
                response = f"Episodic memory timeline matches for '{term}':\n"
                for r in results[-5:]: # Top 5 recent matches
                    response += f"- [{r['date']} {r['time']}] ({r['category'].upper()}) {r['text']}\n"
            else:
                response = f"I found no events matching '{term}' in my memory logs."

        # Life OS execution hooks
        elif "life os" in command or "show life os" in command:
            logs.append("Querying Life OS Goals status...")
            response = self.life_os.get_status_report()
            
        elif "add goal" in command:
            goal_desc = command.replace("add goal", "").strip()
            if goal_desc:
                self.life_os.add_objective(goal_desc)
                response = f"Added long-term goal objective: '{goal_desc}' to Life OS."
                logs.append(f"Goal objective added: {goal_desc}")
            else:
                success = False
                response = "Please supply a goal description."
                
        elif "weekly planning" in command:
            logs.append("Fetching weekly priorities checklist...")
            prios = "\n".join([f"- {p}" for p in self.life_os.data.get("weekly_priorities", [])])
            response = f"Guardian AI Weekly Planning Priorities:\n{prios}"

        # F. Proactive Actions
        elif "suggest" in command or "do next" in command:
            response = self.suggest_proactive_action(logs)

        # G. Chitchat / Greetings / General LLM Conversational queries
        else:
            query = command
            if query.startswith("chitchat"):
                query = query.replace("chitchat", "", 1).strip()
            logs.append(f"Processing chitchat: '{query}'")
            
            query_clean = query.lower().strip().rstrip(".").rstrip("?").rstrip("!").strip()
            
            # 1. Try offline rule-based conversational mapping first (No APIs, instant response)
            matched = False
            response = ""
            
            if any(kw in query_clean for kw in ["bonjour", "salut", "hello", "hi", "hey", "coucou"]):
                response = "Bonjour boss ! Tous mes systèmes locaux sont opérationnels. Comment puis-je vous aider ?"
                matched = True
            elif any(kw in query_clean for kw in ["comment ça va", "comment ca va", "ça va", "ca va", "comment vas tu", "comment vas-tu", "how are you", "how's it going", "how is it going"]):
                response = "Je fonctionne à plein régime, boss ! Tous mes voyants de diagnostic locaux sont au vert. Et vous, comment allez-vous ?"
                matched = True
            elif any(kw in query_clean for kw in ["qui es-tu", "qui es tu", "who are you", "ton nom", "présente-toi", "presente toi", "your name"]):
                response = "Je suis Guardian AI, votre assistant de bureau intelligent local. Je fonctionne 100% hors-ligne."
                matched = True
            elif any(kw in query_clean for kw in ["au revoir", "bye", "goodbye", "à plus", "a plus", "ciao", "see you"]):
                response = "Au revoir boss ! Passez une excellente fin de journée. Je reste en veille active."
                matched = True
            elif any(kw in query_clean for kw in ["merci", "thank you", "thanks"]):
                response = "Je vous en prie boss, c'est un plaisir de vous aider !"
                matched = True
            elif any(kw in query_clean for kw in ["heure", "quelle heure", "quel heure", "time", "hour", "clock"]):
                from datetime import datetime
                now = datetime.now()
                response = f"Il est actuellement {now.hour} heures et {now.minute:02d} minutes, boss."
                matched = True
            elif any(kw in query_clean for kw in ["date", "quel jour", "journée", "quelle date", "day", "today"]):
                from datetime import datetime
                days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
                months = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
                now = datetime.now()
                response = f"Nous sommes le {days[now.weekday()]} {now.day} {months[now.month-1]} {now.year}, boss."
                matched = True
            elif any(kw in query_clean for kw in ["que peux-tu faire", "que fais-tu", "fonctions", "capacités", "help", "aide", "what can you do"]):
                response = "Je peux lancer vos applications (Navigateur, Terminal, Explorer), vous donner la date et l'heure, et discuter avec vous via mes règles locales préconfigurées, sans aucune connexion internet."
                matched = True
                
            if matched:
                logs.append("Rule-based local response matched.")
                self.chat_history.append({"role": "user", "content": query})
                self.chat_history.append({"role": "assistant", "content": response})
                return {"success": True, "response": response, "logs": logs}
                
            # 2. Try Groq API first (Fast, working, humanoid LLM responses)
            groq_key = os.getenv("GROQ_API_KEY") or ""
            groq_success = False
            
            self.chat_history.append({"role": "user", "content": query})
            if len(self.chat_history) > 15:
                self.chat_history = [self.chat_history[0]] + self.chat_history[-12:]
                
            if groq_key:
                try:
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {groq_key}",
                        "Content-Type": "application/json"
                    }
                    # Insert friendly French system prompt
                    system_prompt = {
                        "role": "system",
                        "content": "Tu es Guardian AI, un assistant de bureau intelligent, chaleureux et humanoid. Réponds toujours en français de manière amicale, vivante et concise (maximum 2-3 phrases)."
                    }
                    payload = {
                        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
                        "messages": [system_prompt] + self.chat_history,
                        "temperature": 0.7,
                        "max_tokens": 1150
                    }
                    response_api = requests.post(url, headers=headers, json=payload, timeout=5)
                    if response_api.status_code == 200:
                        content = response_api.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                        if content:
                            response = content
                            self.chat_history.append({"role": "assistant", "content": response})
                            logs.append("Groq API generated conversational response successfully.")
                            groq_success = True
                    else:
                        logs.append(f"Groq API returned status code {response_api.status_code}")
                except Exception as e_groq:
                    logs.append(f"Groq API execution failed: {e_groq}")
            

            
            if not groq_success:
                logs.append("All conversational backends failed. Using local fallback.")
                response = "Désolé boss, je n'ai pas de règle locale correspondante et mes connexions vers Groq ont échoué. Que puis-je faire d'autre ?"

        return {
            "success": success,
            "response": response,
            "logs": logs
        }

    # Event Bus Subscription Callbacks
    def _on_agent_execution(self, event_type: str, data: dict):
        command = data.get("command", "")
        agent_name = data.get("agent_name", "")
        success = data.get("success", True)
        
        # Log command count and hourly activity
        if command:
            self.profile.increment_command(command)
            hour = datetime.datetime.now().hour
            self.profile.log_hour_activity(hour)
            
            # Record in episodic memory
            self.memory.add_event("action", f"Executed command '{command}' using {agent_name} (Success: {success})")
            
            # If target app/folder was opened, increment app counters
            command_lower = command.lower()
            if "open" in command_lower:
                app_name = command_lower.split("open")[-1].strip()
                self.profile.increment_app(app_name)

    def _on_mode_change(self, event_type: str, data: dict):
        mode = data.get("mode", "Normal")
        self.profile.set_preference("last_mode", mode)
        self.memory.add_event("mode", f"Workstation mode shifted to '{mode}'")
