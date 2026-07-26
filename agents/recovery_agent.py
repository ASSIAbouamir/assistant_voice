import os
import tempfile
import shutil
import subprocess
import psutil
from core.orchestrator import BaseAgent
from core.backup_manager import BackupManager
from core.event_bus import global_event_bus

class RecoveryAgent(BaseAgent):
    """
    Guardian AI Recovery, Self-Healing & System Resilience Agent.
    Manages automated checkpoints, system restore points, project snapshots,
    system-wide error/warning interceptions, and active diagnostics/self-healing.
    """
    def __init__(self):
        super().__init__(
            name="RecoveryAgent",
            description="Manages system checkpoints, folder snapshots (ZIP), rollbacks, auto-diagnostics, and self-healing operations."
        )
        self.backup_mgr = BackupManager()
        self.checkpoint_history = [] # Stack of last checkpoint paths

        # Subscribe to Event Bus to catch hardware anomalies proactively
        global_event_bus.subscribe("performance.warning", self._on_performance_warning)

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "checkpoint", "backup", "restore", "rollback", "undo last action",
            "diagnose system", "system check", "run diagnostics", "system diagnostics",
            "self heal", "self-healing"
        ]
        return any(kw in command for kw in keywords)

    def trigger_windows_restore_point(self, logs: list) -> bool:
        """
        Attempts to create a Windows System Restore Point.
        Requires Administrator privileges.
        """
        logs.append("Attempting to trigger Windows System Restore Point...")
        try:
            cmd = "powershell -Command \"Checkpoint-Computer -Description 'GuardianAICheckpoint' -RestorePointType APPLICATION_INSTALL\""
            res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
            if res.returncode == 0:
                logs.append("Windows System Restore Point created successfully.")
                return True
            else:
                logs.append(f"Windows Restore Point creation failed: {res.stderr.strip()}")
                return False
        except Exception as e:
            logs.append(f"Windows Restore Point exception: {str(e)}")
            return False

    def create_local_checkpoint(self, path: str, name: str, logs: list) -> str:
        """Creates a local ZIP snapshot of a folder and pushes it to history stack."""
        logs.append(f"Creating local snapshot of '{path}'...")
        backup_path = self.backup_mgr.create_folder_snapshot(path, name)
        self.checkpoint_history.append((path, backup_path))
        logs.append(f"Checkpoint saved: {backup_path}")
        
        # Publish event
        global_event_bus.publish("recovery.checkpoint_created", {
            "target": path,
            "backup_path": backup_path,
            "name": name
        })
        return backup_path

    def clean_temp_cache(self, logs: list) -> int:
        """Helper to sweep system temporary directory to reclaim storage space."""
        logs.append("Self-Healing: Cleaning system temporary directories...")
        reclaimed = 0
        temp_dir = tempfile.gettempdir()
        
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                try:
                    fp = os.path.join(root, file)
                    reclaimed += os.path.getsize(fp)
                    os.remove(fp)
                except Exception:
                    pass
        
        reclaimed_mb = round(reclaimed / (1024 * 1024), 2)
        logs.append(f"Self-Healing: Clean completed. Reclaimed {reclaimed_mb} MB.")
        global_event_bus.publish("performance.optimization_applied", {"amount_mb": reclaimed_mb})
        return reclaimed_mb

    def self_diagnose(self, logs: list) -> str:
        """Performs full system hardware checks and triggers healing if thresholds are breached."""
        logs.append("Initiating proactive system hardware diagnostics...")
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\' if os.name == 'nt' else '/')
        
        report = (
            f"Guardian AI Diagnostics Report:\n"
            f"- CPU Usage: {cpu}%\n"
            f"- RAM Usage: {ram.percent}%\n"
            f"- Disk Space: {disk.percent}% occupied\n"
        )

        # Self-healing hooks
        healed = False
        if disk.percent > 80.0:
            logs.append("Disk utilization > 80%. Triggering automated storage sweep...")
            reclaimed_mb = self.clean_temp_cache(logs)
            report += f"\n[HEAL]: Automatically swept temp folder. Reclaimed {reclaimed_mb} MB."
            healed = True
            
        if ram.percent > 90.0:
            logs.append("RAM utilization > 90%. Scanning for memory-intensive applications...")
            # List heavy apps
            heavy_apps = []
            for proc in psutil.process_iter(['name', 'memory_percent']):
                try:
                    if proc.info['memory_percent'] > 5.0:
                        heavy_apps.append(proc.info['name'])
                except Exception:
                    pass
            if heavy_apps:
                report += f"\n[ALERT]: Extreme RAM load! Suggest closing heavy apps: {', '.join(heavy_apps[:2])}"
            else:
                report += f"\n[ALERT]: RAM load is critical ({ram.percent}%). Recommending system reboot."
            healed = True

        if not healed:
            report += "\nDiagnostics Status: ALL SYSTEMS NOMINAL. No issues detected."
            
        return report

    def _on_performance_warning(self, event_type: str, data: dict):
        """Event Bus callback when hardware warnings are registered."""
        metric = data.get("metric", "")
        value = data.get("value", 0.0)
        reason = data.get("reason", "")
        
        # Proactive self-healing actions
        logs = []
        if metric == "Disk" or (metric == "RAM" and value > 90.0):
            self.clean_temp_cache(logs)
            # Log results back to Event Bus trace
            global_event_bus.publish("recovery.self_healing_triggered", {
                "metric": metric,
                "value": value,
                "action": "Cleared temp caches automatically"
            })

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower()
        logs = []
        response = ""
        success = True

        # 1. System Diagnostics / Self-Healing Checks
        if "diagnose" in command or "check" in command or "self heal" in command:
            response = self.self_diagnose(logs)

        # 2. Create Checkpoint
        elif "checkpoint" in command or "backup" in command:
            target_path = None
            for kw in ["folder", "directory", "project"]:
                if kw in command:
                    parts = command.split(kw)
                    if len(parts) > 1:
                        target_path = parts[1].strip()
                        break
            
            if not target_path:
                target_path = os.getcwd()
            
            target_path = target_path.replace('"', '').replace("'", "")
            name = os.path.basename(target_path) if target_path else "workspace"

            # Attempt Windows restore point first
            self.trigger_windows_restore_point(logs)

            # Always create a local project snapshot as a safe fallback
            try:
                backup_path = self.create_local_checkpoint(target_path, name, logs)
                response = f"Recovery checkpoint created for folder '{target_path}'. Local snapshot saved."
            except Exception as e:
                success = False
                response = f"Failed to create local checkpoint: {str(e)}"
                logs.append(f"Local checkpoint failed: {str(e)}")

        # 3. Restore Project / Folder
        elif "restore" in command:
            target_name = None
            for kw in ["project", "folder"]:
                if kw in command:
                    parts = command.split(kw)
                    if len(parts) > 1:
                        target_name = parts[1].strip()
                        break
            
            if not target_name:
                target_name = "workspace"

            target_name = target_name.replace('"', '').replace("'", "")
            
            logs.append(f"Searching for backups matching: '{target_name}'...")
            backups = self.backup_mgr.list_backups(target_name)
            
            if backups:
                latest_backup = backups[0]
                logs.append(f"Found latest backup: {latest_backup['filename']}")
                
                target_dir = os.getcwd()
                for hist_path, hist_zip in self.checkpoint_history:
                    if os.path.basename(hist_path).lower() == target_name.lower():
                        target_dir = hist_path
                        break
                
                try:
                    logs.append(f"Extracting to: {target_dir}...")
                    self.backup_mgr.restore_folder_snapshot(latest_backup["path"], target_dir)
                    response = f"Successfully restored project '{target_name}' from checkpoint dated {latest_backup['date']}."
                    global_event_bus.publish("recovery.restoration_completed", {
                        "target": target_dir,
                        "backup_path": latest_backup["path"]
                    })
                except Exception as e:
                    success = False
                    response = f"Failed to restore snapshot: {str(e)}"
                    logs.append(f"Restoration exception: {str(e)}")
            else:
                success = False
                response = f"I couldn't find any backups matching '{target_name}'."
                logs.append("No matching backups found.")

        # 4. Rollback Last Action
        elif "rollback" in command or "undo" in command:
            if self.checkpoint_history:
                target_dir, backup_path = self.checkpoint_history.pop()
                logs.append(f"Rolling back last snapshot. Target: {target_dir} | Backup: {backup_path}")
                try:
                    self.backup_mgr.restore_folder_snapshot(backup_path, target_dir)
                    response = f"Rollback successful. Folder '{target_dir}' restored to its previous checkpoint."
                    global_event_bus.publish("recovery.restoration_completed", {
                        "target": target_dir,
                        "backup_path": backup_path
                    })
                except Exception as e:
                    success = False
                    response = f"Rollback failed: {str(e)}"
                    logs.append(f"Rollback exception: {str(e)}")
            else:
                success = False
                response = "No local checkpoints found in history to roll back."
                logs.append("Checkpoint history is empty.")

        # 5. List Checkpoints
        elif "list" in command:
            logs.append("Querying backup manager for files list...")
            backups = self.backup_mgr.list_backups()
            if backups:
                response = "Available Guardian AI checkpoints:\n"
                for i, b in enumerate(backups[:5]):
                    response += f"{i+1}. {b['filename']} ({b['date']})\n"
                if len(backups) > 5:
                    response += f"... and {len(backups) - 5} older snapshots."
            else:
                response = "No checkpoints have been recorded on this PC."

        else:
            success = False
            response = "Command not recognized by Recovery Agent."
            logs.append("No matching action inside RecoveryAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
