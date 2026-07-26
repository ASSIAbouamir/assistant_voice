import os
import re
import psutil
import pyautogui
import time
import subprocess
import threading
import datetime
import requests
import json
from PIL import ImageGrab
import cv2
import numpy as np
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus
from ctypes import cast, POINTER

# Pycaw integration helpers
def set_windows_volume(level_percent: int) -> bool:
    try:
        import comtypes
        try:
            comtypes.CoInitialize()
        except Exception:
            pass
        from pycaw.pycaw import AudioUtilities
        
        devices = AudioUtilities.GetSpeakers()
        volume = devices.EndpointVolume
        volume.SetMasterVolumeLevelScalar(level_percent / 100.0, None)
        return True
    except Exception as e:
        print(f"Error setting volume: {e}")
        return False

# Screen recording worker thread
class ScreenRecorder(threading.Thread):
    def __init__(self, output_path, duration=10, fps=10):
        super().__init__()
        self.output_path = output_path
        self.duration = duration
        self.fps = fps
        self.running = True

    def run(self):
        try:
            screen_size = ImageGrab.grab().size
            fourcc = cv2.VideoWriter_fourcc(*"XVID")
            out = cv2.VideoWriter(self.output_path, fourcc, self.fps, screen_size)
            start_time = time.time()
            delay = 1.0 / self.fps
            
            while self.running and (time.time() - start_time < self.duration):
                loop_start = time.time()
                img = ImageGrab.grab()
                frame = np.array(img)
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                out.write(frame)
                
                elapsed = time.time() - loop_start
                if elapsed < delay:
                    time.sleep(delay - elapsed)
            out.release()
        except Exception as e:
            print(f"Screen recording thread error: {e}")

class SystemAgent(BaseAgent):
    """
    Handles system monitoring, resources (CPU, RAM, Disk, Battery, Temp),
    OS-level actions (power, volume, brightness, recycle bin, clean temp),
    keyboard/mouse controls, PPT/media shortcuts, and screen capture/recording.
    """
    def __init__(self):
        super().__init__(
            name="SystemAgent",
            description="Controls OS settings, installs software (vscode, chrome, git, node, python) via winget, volume, brightness, processes, files, diagnostics (CPU, RAM, Temp), recycle bin, temp cleaning, keyboard/mouse actions, media control, and screen recording."
        )
        self.active_recorder = None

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
                    "model": "llama-3.1-8b-instant",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 500
                }
                res = requests.post(url, headers=headers, json=payload, timeout=6)
                if res.status_code == 200:
                    return res.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            except Exception:
                pass
        try:
            url = "http://localhost:11434/api/generate"
            payload = {
                "model": "llama3",
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1}
            }
            res = requests.post(url, json=payload, timeout=8)
            return res.json().get("response", "").strip()
        except Exception:
            return ""

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "cpu", "battery", "system performance", "power", "sensors", "diagnostic", "status",
            "volume", "brightness", "luminosite", "recycle bin", "corbeille", "temp files", "fichiers temporaires",
            "screenshot", "capture d'ecran", "record screen", "enregistrer l'ecran", "powerpoint", "diapositive",
            "netflix", "media", "play", "pause", "mute", "scroll", "command prompt", "cmd", "camera", "image",
            "photo", "documents", "downloads", "pictures", "desktop", "disk c", "shut down the system",
            "restart the system", "lock the system", "sleep", "veille", "open", "close", "keyboard", "write",
            "click", "mouse", "type", "press", "install", "installer", "installe", "minstqlle", "refresh", "rafraichir", "rafraîchir",
            "automate", "automatise", "control", "contrôler", "ecris", "écris", "tape", "taper", "clique", "cliquer"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower()
        logs = []
        response = ""
        success = True

        # 1. System Diagnostics (CPU, RAM, Disk, Battery, Temp)
        if any(k in command for k in ["cpu", "battery", "sensors", "diagnostic", "status", "system performance", "ram"]):
            try:
                cpu_usage = psutil.cpu_percent(interval=0.2)
                ram = psutil.virtual_memory()
                disk = psutil.disk_usage('C:\\' if os.name == 'nt' else '/')
                battery = psutil.sensors_battery()
                
                diag_str = f"CPU usage is at {cpu_usage}%, RAM is at {ram.percent}% (available: {ram.available // (1024**2)} MB), C: Disk usage is at {disk.percent}%."
                
                if battery:
                    plugged = "charging" if battery.power_plugged else "not charging"
                    diag_str += f" Battery is at {battery.percent}% ({plugged})."
                else:
                    diag_str += " Battery info is unavailable."
                
                # Retrieve CPU temp via powershell if possible
                try:
                    ps_cmd = "Get-CimInstance -Namespace root/wmi -ClassName MsAcpi_ThermalZoneTemperature | Select-Object -ExpandProperty CurrentTemperature"
                    res = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, text=True, timeout=2)
                    if res.returncode == 0 and res.stdout.strip():
                        # Temp is in tenths of Kelvin in ACPI
                        temp_k = float(res.stdout.strip()) / 10.0
                        temp_c = temp_k - 273.15
                        diag_str += f" CPU Temperature is approximately {temp_c:.1f}°C."
                    else:
                        diag_str += " Temperature sensor is not readable by WMI."
                except Exception:
                    pass

                response = diag_str
                logs.append(f"Diagnostics: {response}")
            except Exception as e:
                success = False
                response = "I encountered an error trying to check the system status."
                logs.append(f"Diagnostics failed: {str(e)}")

        # 2. Volume Controls (Precise and relative)
        elif "volume" in command:
            # Set volume to a specific percentage
            match = re.search(r"(\d+)%", command) or re.search(r"volume\s+(\d+)", command) or re.search(r"volume\s+to\s+(\d+)", command)
            if match:
                level = int(match.group(1))
                logs.append(f"Setting volume to {level}%...")
                if set_windows_volume(level):
                    response = f"Volume set to {level} percent."
                else:
                    success = False
                    response = "I couldn't set the volume. Make sure pycaw is functional."
            elif "volume up" in command or "increase volume" in command:
                logs.append("Increasing volume...")
                for _ in range(8):
                    pyautogui.press("volumeup")
                response = "Volume increased."
            elif "volume down" in command or "decrease volume" in command:
                logs.append("Decreasing volume...")
                for _ in range(8):
                    pyautogui.press("volumedown")
                response = "Volume decreased."
            elif "mute" in command:
                logs.append("Toggling volume mute...")
                pyautogui.press("volumemute")
                response = "Volume muted or unmuted."

        # 3. Brightness Controls
        elif "brightness" in command or "luminosite" in command or "luminosité" in command:
            match = re.search(r"(\d+)%", command) or re.search(r"(?:brightness|luminosite|luminosité)\s+(?:to\s+)?(\d+)", command)
            if match:
                level = int(match.group(1))
                level = max(0, min(100, level))
                logs.append(f"Setting screen brightness to {level}%...")
                try:
                    cmd = f"Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{ Timeout = 0; Brightness = {level} }}"
                    subprocess.run(["powershell", "-Command", cmd], capture_output=True)
                    response = f"Brightness set to {level} percent."
                except Exception as e:
                    success = False
                    response = f"Failed to adjust brightness: {str(e)}"
                    logs.append(f"Brightness change failed: {str(e)}")
            else:
                response = "Please specify a brightness percentage, for example: set brightness to 60%."

        # 4. Empty Recycle Bin
        elif "empty recycle bin" in command or "vider la corbeille" in command:
            logs.append("Emptying recycle bin...")
            try:
                subprocess.run(["powershell", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"], capture_output=True)
                response = "The Recycle Bin has been emptied."
            except Exception as e:
                success = False
                response = "Failed to empty the Recycle Bin."
                logs.append(f"Recycle bin empty failed: {str(e)}")

        # 5. Clean Temporary Files
        elif "clean temp" in command or "nettoyer fichiers temporaires" in command or "clean temporary files" in command:
            logs.append("Cleaning temporary files...")
            try:
                import tempfile
                import shutil
                temp_dir = tempfile.gettempdir()
                deleted_count = 0
                size_reclaimed = 0
                if os.path.exists(temp_dir):
                    for item in os.listdir(temp_dir):
                        item_path = os.path.join(temp_dir, item)
                        try:
                            if os.path.isfile(item_path) or os.path.islink(item_path):
                                fsize = os.path.getsize(item_path)
                                os.remove(item_path)
                                deleted_count += 1
                                size_reclaimed += fsize
                            elif os.path.isdir(item_path):
                                rmtree_size = sum(os.path.getsize(os.path.join(dirpath, filename)) for dirpath, _, filenames in os.walk(item_path) for filename in filenames)
                                shutil.rmtree(item_path)
                                deleted_count += 1
                                size_reclaimed += rmtree_size
                        except Exception:
                            pass # Skip in-use system files
                mb_reclaimed = size_reclaimed / (1024 * 1024)
                response = f"Cleaned {deleted_count} files/directories, reclaiming {mb_reclaimed:.1f} MB of space."
                global_event_bus.publish("performance.optimization_applied", {"amount_mb": int(mb_reclaimed)})
            except Exception as e:
                success = False
                response = f"Failed to clean temporary directory: {str(e)}"
                logs.append(f"Temp clean failure: {str(e)}")

        # 6. Window Management
        elif "close window" in command:
            logs.append("Closing active window...")
            pyautogui.hotkey('alt', 'f4')
            response = "Window closed."
        elif "maximize" in command:
            logs.append("Maximizing active window...")
            pyautogui.hotkey('alt', 'space')
            time.sleep(0.2)
            pyautogui.press('x')
            response = "Window maximized."
        elif "minimize" in command or "minimise" in command:
            logs.append("Minimizing active window...")
            pyautogui.hotkey('alt', 'space')
            time.sleep(0.2)
            pyautogui.press('n')
            response = "Window minimized."

        # 7. Generic App Opening & Closing
        elif command.startswith("open ") or command.startswith("launch "):
            app_name = command.replace("open ", "").replace("launch ", "").strip()
            logs.append(f"Launching application: {app_name}...")
            
            app_name_lower = app_name.lower().strip()
            import webbrowser
            
            # Rule-based custom app interceptors
            if app_name_lower == "youtube":
                webbrowser.open("https://www.youtube.com")
                response = "Opening YouTube in your browser."
                return {"success": True, "response": response, "logs": logs}
            
            elif app_name_lower == "whatsapp":
                try:
                    os.startfile("whatsapp://")
                    response = "Opening WhatsApp Desktop."
                except Exception:
                    webbrowser.open("https://web.whatsapp.com")
                    response = "Opening WhatsApp Web in your browser."
                return {"success": True, "response": response, "logs": logs}
                
            elif app_name_lower in ["antigravite", "antigravity"]:
                project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                try:
                    os.startfile(project_dir)
                    response = "Opening Antigravity project folder."
                except Exception:
                    subprocess.Popen(f"explorer {project_dir}", shell=True)
                    response = "Opening Antigravity project folder."
                return {"success": True, "response": response, "logs": logs}
            
            # Application mappings
            app_mappings = {
                "chrome": ["chrome.exe", "google-chrome"],
                "notepad": ["notepad.exe"],
                "calculator": ["calc.exe"],
                "cmd": ["cmd.exe"],
                "terminal": ["cmd.exe"],
                "explorer": ["explorer.exe"],
                "word": ["winword.exe"],
                "excel": ["excel.exe"],
                "powerpoint": ["powerpnt.exe"],
                "paint": ["mspaint.exe"],
                "vs code": ["code"],
                "vscode": ["code"]
            }
            
            exec_names = app_mappings.get(app_name.lower(), [app_name])
            launched = False
            for ex in exec_names:
                try:
                    if os.name == 'nt':
                        subprocess.Popen(f"start {ex}", shell=True)
                    else:
                        subprocess.Popen([ex])
                    launched = True
                    break
                except Exception:
                    continue
            
            if launched:
                response = f"Application '{app_name}' launched."
            else:
                try:
                    os.startfile(app_name)
                    response = f"Opened '{app_name}' via OS shell handler."
                except Exception as e:
                    success = False
                    response = f"Could not launch application '{app_name}'."
                    logs.append(f"App launch failure: {str(e)}")

        elif command.startswith("close ") or command.startswith("terminate "):
            app_name = command.replace("close ", "").replace("terminate ", "").strip()
            logs.append(f"Terminating application: {app_name}...")
            
            # Simple process lookup and termination
            terminated = False
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    if app_name.lower() in proc.info['name'].lower():
                        psutil.Process(proc.info['pid']).terminate()
                        terminated = True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                    
            if terminated:
                response = f"Processes matching '{app_name}' have been terminated."
            else:
                # Try taskkill command fallback
                try:
                    res = subprocess.run(f"taskkill /f /im {app_name}.exe", shell=True, capture_output=True)
                    if res.returncode == 0:
                        response = f"Closed application '{app_name}'."
                    else:
                        success = False
                        response = f"Could not find any running processes for '{app_name}'."
                except Exception as e:
                    success = False
                    response = f"Failed to close application '{app_name}'."
                    logs.append(f"App close error: {str(e)}")

        # 8. Keyboard / Mouse simulation
        elif "click" in command:
            logs.append("Performing mouse click...")
            pyautogui.click()
            response = "Clicked."
        elif "mouse move" in command or "move mouse" in command:
            match = re.search(r"(\d+)\s+(\d+)", command)
            if match:
                x = int(match.group(1))
                y = int(match.group(2))
                logs.append(f"Moving mouse to ({x}, {y})...")
                pyautogui.moveTo(x, y, duration=0.8)
                response = f"Mouse moved to {x}, {y}."
            else:
                response = "Please specify coordinates for mouse move, e.g. move mouse to 500 400."
        elif command.startswith("type ") or command.startswith("write "):
            text = command.replace("type ", "").replace("write ", "").strip()
            logs.append(f"Typing text: {text}...")
            pyautogui.write(text, interval=0.02)
            response = "Text typed."

        # 9. Screenshot & Screen Recording
        elif "screenshot" in command or "capture" in command:
            logs.append("Taking desktop screenshot...")
            try:
                os.makedirs("screenshots", exist_ok=True)
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                filename = f"screenshots/screenshot_{timestamp}.png"
                pyautogui.screenshot(filename)
                os.startfile(filename)
                response = f"Screenshot captured and saved to {filename}."
            except Exception as e:
                success = False
                response = "Failed to take screen capture."
                logs.append(f"Screenshot error: {str(e)}")

        elif "record screen" in command or "start recording" in command:
            match = re.search(r"(\d+)\s*(?:sec|second)", command)
            dur = int(match.group(1)) if match else 10
            logs.append(f"Starting screen recording for {dur} seconds...")
            
            try:
                os.makedirs("recordings", exist_ok=True)
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                output_path = f"recordings/recording_{timestamp}.avi"
                
                self.active_recorder = ScreenRecorder(output_path, duration=dur, fps=10)
                self.active_recorder.start()
                response = f"Screen recording started for {dur} seconds in background. File will be saved to {output_path}."
            except Exception as e:
                success = False
                response = "Failed to start screen recording."
                logs.append(f"Screen recorder error: {str(e)}")

        elif "stop recording" in command:
            if self.active_recorder and self.active_recorder.is_alive():
                self.active_recorder.running = False
                self.active_recorder.join()
                response = f"Screen recording stopped. Video saved to {self.active_recorder.output_path}."
                self.active_recorder = None
            else:
                response = "No screen recording session is currently active."

        # 10. PowerPoint slide deck control
        elif "next slide" in command or "diapositive suivante" in command:
            logs.append("Advancing slide...")
            pyautogui.press("right")
            response = "Next slide triggered."
        elif "prev slide" in command or "previous slide" in command or "diapositive precedente" in command:
            logs.append("Going back one slide...")
            pyautogui.press("left")
            response = "Previous slide triggered."

        # 11. Multimedia and Shortcuts
        elif "netflix" in command:
            logs.append("Launching Netflix...")
            import webbrowser
            webbrowser.open("https://www.netflix.com")
            response = "Opening Netflix in web browser."
        elif "play" in command or "pause" in command or "media" in command:
            logs.append("Triggering play/pause media key...")
            pyautogui.press("playpause")
            response = "Media playback toggled."
        elif "next track" in command or "next song" in command:
            pyautogui.press("nexttrack")
            response = "Skipped to next track."
        elif "prev track" in command or "previous track" in command or "previous song" in command:
            pyautogui.press("prevtrack")
            response = "Skipped to previous track."

        # 12. Standard Folder shortcuts (already implemented)
        elif "documents" in command:
            path = os.path.expanduser('~/Documents')
            os.startfile(path)
            response = "Documents folder opened."
        elif "downloads" in command:
            path = os.path.expanduser('~/Downloads')
            os.startfile(path)
            response = "Downloads folder opened."
        elif "pictures" in command:
            path = os.path.expanduser('~/Pictures')
            os.startfile(path)
            response = "Pictures folder opened."
        elif "desktop" in command and "refresh" not in command:
            path = os.path.expanduser('~/Desktop')
            os.startfile(path)
            response = "Desktop folder opened."
        elif "disk c" in command:
            os.startfile("C:\\")
            response = "Local Disk C opened."

        # 13. System Power Actions
        elif "shut down the system" in command:
            logs.append("Triggering shutdown...")
            os.system("shutdown /s /t 10")
            response = "System is shutting down in 10 seconds."
        elif "restart the system" in command:
            logs.append("Triggering restart...")
            os.system("shutdown /r /t 10")
            response = "System is restarting in 10 seconds."
        elif "lock the system" in command or "sleep" in command or "veille" in command:
            logs.append("Putting PC to sleep...")
            # Suspend command
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
            response = "Lock/Sleep command executed."

        # 14. winget Automated Package Installer
        elif any(k in command for k in ["install", "installer", "installe", "minstqlle"]):
            package_id = None
            software_name = ""
            if "vscode" in command or "vs code" in command or "visual studio code" in command:
                package_id = "Microsoft.VisualStudioCode"
                software_name = "Visual Studio Code"
            elif "chrome" in command or "google chrome" in command:
                package_id = "Google.Chrome"
                software_name = "Google Chrome"
            elif "git" in command:
                package_id = "Git.Git"
                software_name = "Git"
            elif "python" in command:
                package_id = "Python.Python.3.12"
                software_name = "Python"
            elif "nodejs" in command or "node" in command:
                package_id = "OpenJS.NodeJS"
                software_name = "NodeJS"
                
            if package_id:
                logs.append(f"Attempting to install {software_name} via winget...")
                response = f"J'installe {software_name} pour vous, boss. Veuillez patienter pendant l'installation silencieuse..."
                import subprocess
                try:
                    cmd = f"winget install --id {package_id} --silent --accept-source-agreements --accept-package-agreements"
                    subprocess.Popen(cmd, shell=True)
                    logs.append(f"Started winget installation process for {package_id}")
                except Exception as e:
                    success = False
                    response = f"Erreur lors de l'installation de {software_name} : {e}"
                    logs.append(f"Installation error: {e}")
            else:
                success = False
                response = "Je ne connais pas ce logiciel. Vous pouvez me demander d'installer VS Code, Chrome, Git, Node, ou Python."

        # 15. Desktop Refresh Macro
        elif "refresh" in command or "rafraichir" in command or "rafraîchir" in command:
            logs.append("Simulating desktop refresh macro...")
            try:
                pyautogui.moveTo(1551, 551, duration=0.8)
                pyautogui.click(button='right')
                time.sleep(0.4)
                pyautogui.moveTo(1620, 667, duration=0.8)
                pyautogui.click(button='left')
                response = "Desktop refresh macro executed successfully."
            except Exception as e:
                success = False
                response = f"Failed to simulate desktop refresh: {e}"

        # 16. Robotic Process Automation (RPA) Desktop Macro Controller
        elif any(k in command for k in ["automate", "automatise", "control", "contrôler", "ecris", "écris", "tape", "taper", "clique", "cliquer"]):
            logs.append("Synthesizing PyAutoGUI RPA macro code...")
            prompt = (
                f"You are a desktop application automation engine using pyautogui. Output a python script using `pyautogui` to fulfill this task: '{command}'.\n"
                f"Rules:\n"
                f"- Import time, pyautogui, subprocess.\n"
                f"- Use delays between actions to make it reliable.\n"
                f"- Prefer keyboard shortcuts (e.g. win+r to open Run dialog, alt+f4 to close, ctrl+s to save) rather than absolute coordinates.\n"
                f"- Output ONLY the executable Python script. No markdown formatting (no ```python blocks), no explanations. Just clean Python code."
            )
            code = self._query_llm(prompt)
            code = re.sub(r"^```python\s*", "", code, flags=re.IGNORECASE)
            code = re.sub(r"^```\s*", "", code)
            code = re.sub(r"\s*```$", "", code)
            
            logs.append(f"Generated RPA Script:\n{code}")
            try:
                pyautogui.FAILSAFE = False
                local_vars = {}
                exec(code, globals(), local_vars)
                response = f"Desktop automation macro executed successfully for task: '{command}'."
            except Exception as e:
                success = False
                response = f"Failed to execute automation macro: {e}"
                logs.append(f"Exec error: {e}")

        else:
            success = False
            response = "Command not recognized by System Agent."
            logs.append("No matching action inside SystemAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
