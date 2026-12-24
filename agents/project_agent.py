import os
import re
import shutil
import subprocess
import time
from core.orchestrator import BaseAgent
from core.project_context import ProjectContextManager
from core.event_bus import global_event_bus
from tools.integration import ToolConnector

# Helper to run LLM queries self-contained (using Groq API or Ollama)
def query_ai_model(prompt: str, system_prompt: str = "You are a coding assistant.") -> str:
    import requests
    groq_key = os.getenv("GROQ_API_KEY") or ""
    
    # Try Groq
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
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.2,
                "max_tokens": 2000
            }
            response = requests.post(url, headers=headers, json=payload, timeout=6)
            if response.status_code == 200:
                content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                if content:
                    return content
        except Exception:
            pass

    return "Error: Could not reach LLM (Groq is offline)."

class ProjectAgent(BaseAgent):
    """
    Developer workspace intelligence agent.
    Manages project scaffolding (Python, React, Laravel), Git commands,
    AI-assisted code correction and generation, and local background servers.
    """
    def __init__(self):
        super().__init__(
            name="ProjectAgent",
            description="Scaffolds Python/React/Laravel projects, executes Git controls, fixes code compiler errors, and spins up local web servers."
        )
        self.proj_mgr = ProjectContextManager()
        self.active_servers = {} # Mapping of port -> subprocess.Popen

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "focus on project", "focus on directory", "project status",
            "what should i do next on", "what should i do next",
            "add project task", "complete project task",
            "git status", "git branch", "git add", "git commit", "git push",
            "open browser research", "research", "calendar", "my calendar",
            "create python project", "create react project", "create laravel project",
            "scaffold project", "github repository", "open github",
            "fix error", "correct code", "explain error", "generate code",
            "start local server", "run local server", "stop server"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # Helper to resolve workspace
        workspace_path = self.proj_mgr.get_status().get("active_project_path", os.getcwd())

        # 1. Project creation/scaffolding
        if "create python project" in command or "scaffold python" in command:
            match = re.search(r"(?:project|python)\s+(\w+)$", command, re.IGNORECASE)
            proj_name = match.group(1) if match else "python_app"
            target_dir = os.path.join(workspace_path, proj_name)
            logs.append(f"Scaffolding Python project at {target_dir}...")
            
            try:
                os.makedirs(target_dir, exist_ok=True)
                # create main.py
                with open(os.path.join(target_dir, "main.py"), "w") as f:
                    f.write("def main():\n    print(\"Hello from Guardian AI Scaffolding!\")\n\nif __name__ == '__main__':\n    main()\n")
                # create requirements.txt
                with open(os.path.join(target_dir, "requirements.txt"), "w") as f:
                    f.write("requests\npsutil\n")
                # create .gitignore
                with open(os.path.join(target_dir, ".gitignore"), "w") as f:
                    f.write("__pycache__/\n*.pyc\nvenv/\n.env\n")
                response = f"Python project '{proj_name}' scaffolded successfully at {target_dir}."
            except Exception as e:
                success = False
                response = f"Failed to scaffold Python project: {e}"
                logs.append(str(e))

        elif "create react project" in command or "scaffold react" in command:
            match = re.search(r"(?:project|react)\s+(\w+)$", command, re.IGNORECASE)
            proj_name = match.group(1) if match else "react-app"
            logs.append(f"Scaffolding React project via Vite: '{proj_name}'...")
            
            try:
                # Run Vite React scaffolding non-interactively
                cmd = f"npx -y create-vite@latest {proj_name} --template react"
                proc = subprocess.Popen(cmd, shell=True, cwd=workspace_path)
                response = f"React Vite project '{proj_name}' scaffolding started in the background. Check your folder shortly."
                logs.append("Vite process spawned.")
            except Exception as e:
                success = False
                response = f"Failed to spawn React scaffolding: {e}"
                logs.append(str(e))

        elif "create laravel project" in command or "scaffold laravel" in command:
            match = re.search(r"(?:project|laravel)\s+(\w+)$", command, re.IGNORECASE)
            proj_name = match.group(1) if match else "laravel-app"
            logs.append(f"Scaffolding Laravel project: '{proj_name}'...")
            
            try:
                # Try running composer
                cmd = f"composer create-project laravel/laravel {proj_name} --prefer-dist --no-interaction"
                proc = subprocess.Popen(cmd, shell=True, cwd=workspace_path)
                response = f"Laravel project '{proj_name}' scaffolding started via Composer in the background."
            except Exception as e:
                # Fallback to local mockup
                logs.append(f"Composer failed: {e}. Falling back to mockup scaffolding...")
                target_dir = os.path.join(workspace_path, proj_name)
                os.makedirs(os.path.join(target_dir, "app"), exist_ok=True)
                os.makedirs(os.path.join(target_dir, "routes"), exist_ok=True)
                os.makedirs(os.path.join(target_dir, "public"), exist_ok=True)
                with open(os.path.join(target_dir, "routes/web.php"), "w") as f:
                    f.write("<?php\nRoute::get('/', function () {\n    return view('welcome');\n});\n")
                response = f"Scaffolded Laravel structure (composer not installed) at {target_dir}."

        # 2. Git operations (git status, git branch, git add, git commit, git push)
        elif "git status" in command:
            logs.append("Executing Git Status check...")
            response = ToolConnector.run_git_status()
            
        elif "git branch" in command:
            logs.append("Executing Git Branch check...")
            response = ToolConnector.run_git_branch()

        elif "git add" in command:
            logs.append("Running git add...")
            try:
                res = subprocess.run("git add .", shell=True, capture_output=True, text=True, cwd=workspace_path, timeout=5)
                response = "Staged all workspace changes with 'git add .'."
            except Exception as e:
                success = False
                response = f"Git add failed: {e}"

        elif "git commit" in command:
            match = re.search(r"commit\s+(?:-m\s+)?['\"]?(.+?)['\"]?$", command, re.IGNORECASE)
            msg = match.group(1) if match else "Automatic update from Guardian AI"
            logs.append(f"Running git commit with message: '{msg}'...")
            try:
                res = subprocess.run(f'git commit -m "{msg}"', shell=True, capture_output=True, text=True, cwd=workspace_path, timeout=5)
                if res.returncode == 0:
                    response = f"Committed staged changes. Output: {res.stdout.strip()}"
                else:
                    response = f"Git commit output: {res.stdout.strip()} {res.stderr.strip()}"
            except Exception as e:
                success = False
                response = f"Git commit failed: {e}"

        elif "git push" in command:
            logs.append("Running git push...")
            try:
                # Run git push async as it might require authentication or take time
                proc = subprocess.Popen("git push", shell=True, cwd=workspace_path)
                response = "Git push command dispatched in the background."
            except Exception as e:
                success = False
                response = f"Git push dispatcher failed: {e}"

        # 3. Open GitHub Repository
        elif "github" in command or "repository" in command:
            logs.append("Parsing GitHub repository details...")
            match = re.search(r"github(?:\.com)?/([\w\-]+)/([\w\-]+)", command)
            if match:
                user = match.group(1)
                repo = match.group(2)
                url = f"https://github.com/{user}/{repo}"
            else:
                url = "https://github.com"
            import webbrowser
            webbrowser.open(url)
            response = f"Opened GitHub repository URL: {url}"

        # 4. AI-assisted Code Generation, Explanation & Repair
        elif "fix error" in command or "explain error" in command or "correct code" in command:
            logs.append("Analyzing code compilation error...")
            # Look for a filename in command
            match_file = re.search(r"(\w+\.(?:py|js|php|html|cpp|cs))", command)
            filename = match_file.group(1) if match_file else None
            
            error_msg = command.replace("fix error", "").replace("explain error", "").replace("correct code", "").strip()
            if filename:
                error_msg = error_msg.replace(filename, "").strip()
            
            file_content = ""
            if filename:
                full_path = os.path.join(workspace_path, filename)
                if os.path.exists(full_path):
                    try:
                        with open(full_path, "r", encoding="utf-8") as f:
                            file_content = f.read()
                    except Exception:
                        pass

            if file_content:
                prompt = (
                    f"Explain the following compilation or runtime error and write the corrected version of the code.\n"
                    f"File Name: {filename}\n"
                    f"Error Trace: {error_msg}\n\n"
                    f"Current File Content:\n```\n{file_content}\n```\n\n"
                    f"Output strictly the replacement code inside a ```code codeblock, followed by a brief 2-sentence explanation of what was fixed."
                )
                logs.append("Querying LLM for code fix analysis...")
                explanation = query_ai_model(prompt, "You are a master software debugger.")
                
                # Check if replacement code is returned
                code_match = re.search(r"```(?:code|python|javascript|php|html)?\n(.*?)```", explanation, re.DOTALL | re.IGNORECASE)
                if code_match:
                    new_code = code_match.group(1)
                    try:
                        # Backup first
                        shutil.copy(full_path, full_path + ".bak")
                        with open(full_path, "w", encoding="utf-8") as f:
                            f.write(new_code)
                        response = f"I've analyzed the error, applied the fix directly to '{filename}' (backup created as .bak), and updated the code. Explanation: {explanation.replace(code_match.group(0), '').strip()}"
                    except Exception as e:
                        response = f"Suggested fix: {explanation}. But failed to overwrite the target file: {e}"
                else:
                    response = f"AI Explanation of error: {explanation}"
            else:
                prompt = f"Explain the following coding or system error trace in a clear developer-friendly format:\n\n{error_msg}"
                logs.append("Querying LLM for explanation only...")
                explanation = query_ai_model(prompt, "You are a technical consultant.")
                response = f"AI Error Analysis:\n{explanation}"

        elif "generate code" in command:
            match_file = re.search(r"in\s+(\w+\.(?:py|js|php|html|cpp|cs))", command)
            filename = match_file.group(1) if match_file else "generated_file.py"
            prompt = command.replace("generate code", "").replace(f"in {filename}", "").strip()
            
            logs.append(f"Generating code payload for {filename}...")
            llm_prompt = f"Write a clean program or module based on this request: '{prompt}'. Output strictly the raw code within a ```code code block. Do not write explanation text."
            code_out = query_ai_model(llm_prompt, "You are an expert coder.")
            
            code_match = re.search(r"```(?:code|python|javascript|php|html)?\n(.*?)```", code_out, re.DOTALL | re.IGNORECASE)
            code_content = code_match.group(1) if code_match else code_out
            
            try:
                full_path = os.path.join(workspace_path, filename)
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(code_content)
                response = f"Generated code and wrote to '{filename}' at {full_path}."
            except Exception as e:
                success = False
                response = f"Failed to save generated code: {e}"

        # 5. Local Server Manager
        elif "start local server" in command or "run local server" in command:
            match = re.search(r"port\s+(\d+)", command)
            port = int(match.group(1)) if match else 8000
            
            if port in self.active_servers:
                response = f"A local server is already running on port {port}."
            else:
                logs.append(f"Spinning up local HTTP server on port {port}...")
                try:
                    cmd = f"python -m http.server {port}"
                    proc = subprocess.Popen(cmd, shell=True, cwd=workspace_path)
                    self.active_servers[port] = proc
                    response = f"Local HTTP Web Server started on port {port} (rooting folder: {os.path.basename(workspace_path)})."
                except Exception as e:
                    success = False
                    response = f"Failed to start local server: {e}"
                    logs.append(str(e))

        elif "stop server" in command:
            match = re.search(r"port\s+(\d+)", command)
            port = int(match.group(1)) if match else 8000
            
            if port in self.active_servers:
                logs.append(f"Terminating local server on port {port}...")
                proc = self.active_servers.pop(port)
                proc.terminate()
                response = f"Server on port {port} has been stopped."
            else:
                response = f"No active server registered on port {port}."

        # Project context navigation (from current implementation)
        elif "focus on project" in command or "focus on directory" in command or command.startswith("focus on "):
            target_path = command.replace("focus on project", "").replace("focus on directory", "").replace("focus on", "").strip().replace('"', '').replace("'", "")
            if not target_path or target_path == "this":
                target_path = os.getcwd()
            try:
                self.proj_mgr.focus_project(target_path)
                status = self.proj_mgr.get_status()
                response = f"Focused on project '{status['active_project_name']}'. Scanned files and indexed technologies: {', '.join(status['tech_stack'])}."
                global_event_bus.publish("project.focus_changed", {
                    "project_name": status["active_project_name"],
                    "tech_stack": status["tech_stack"],
                    "path": status["active_project_path"]
                })
            except Exception as e:
                success = False
                response = f"Could not focus project folder: {str(e)}"

        elif "project status" in command:
            status = self.proj_mgr.get_status()
            if status["active_project_name"] == "None":
                response = "There is no active project folder set in Guardian AI. Use 'focus on [folder_path]' to load a workspace."
            else:
                tech_stack = ", ".join(status["tech_stack"]) if status["tech_stack"] else "Unknown"
                tasks = status["pending_tasks"]
                task_lines = ""
                for i, t in enumerate(tasks):
                    status_char = "x" if t["done"] else " "
                    task_lines += f"  [{status_char}] {i+1}. {t['task']}\n"
                response = (
                    f"Active Workspace: {status['active_project_name']}\n"
                    f"- Path: {status['active_project_path']}\n"
                    f"- Tech Stack: {tech_stack}\n"
                    f"- Recent files: {', '.join(status['recent_files'][:3])}\n"
                    f"- Project Taskboard:\n{task_lines}"
                )

        else:
            success = False
            response = "Command not recognized by Project Agent."
            logs.append("No matching action inside ProjectAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
