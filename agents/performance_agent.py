import os
import psutil
import datetime
import shutil
import tempfile
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class PerformanceAgent(BaseAgent):
    """
    Guardian AI Performance & Resource Agent.
    Monitors hardware utilization (CPU, memory, disk, temps) in real time.
    Flags performance bottlenecks, identifies heavy resources, and executes
    preventative/corrective optimization routines.
    """
    def __init__(self):
        super().__init__(
            name="PerformanceAgent",
            description="Monitors hardware stats (CPU, RAM, disk, active tasks), detects bottlenecks, and optimizes workstation memory."
        )

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "system condition", "performance status", "resource usage",
            "heavy processes", "ram hog", "cpu hog", "clean cache",
            "optimize memory", "hardware health", "pc check"
        ]
        return any(kw in command for kw in keywords)

    def check_metrics(self) -> dict:
        """
        Polls current hardware statistics.
        Returns a dict of metrics and publishes anomalies if thresholds are breached.
        """
        cpu_pct = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\' if os.name == 'nt' else '/')
        
        metrics = {
            "cpu_pct": cpu_pct,
            "ram_pct": ram.percent,
            "ram_used_gb": round(ram.used / (1024**3), 2),
            "ram_total_gb": round(ram.total / (1024**3), 2),
            "disk_pct": disk.percent,
            "disk_free_gb": round(disk.free / (1024**3), 2)
        }

        # Check for threshold breaches (anomalies) and publish to Event Bus
        if cpu_pct > 85.0:
            global_event_bus.publish("performance.warning", {
                "metric": "CPU",
                "value": cpu_pct,
                "reason": "CPU utilization exceeded 85%."
            })
        if ram.percent > 90.0:
            global_event_bus.publish("performance.warning", {
                "metric": "RAM",
                "value": ram.percent,
                "reason": "System virtual memory utilization exceeded 90%."
            })
        if disk.percent > 95.0:
            global_event_bus.publish("performance.warning", {
                "metric": "Disk",
                "value": disk.percent,
                "reason": "System disk C drive partition space is extremely low."
            })

        return metrics

    def get_heavy_processes(self, limit: int = 5) -> list:
        """Finds running processes consuming the most memory (RAM)."""
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'memory_percent', 'cpu_percent']):
            try:
                # Cache process info safely
                pinfo = proc.info
                if pinfo['name'] and pinfo['memory_percent'] > 0.1:
                    processes.append(pinfo)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
        
        # Sort by memory usage
        processes.sort(key=lambda x: x['memory_percent'], reverse=True)
        return processes[:limit]

    def optimize_system(self, logs: list) -> str:
        """Cleans temporary files and logs actions to reclaim disk space."""
        logs.append("Running cache optimization routine...")
        reclaimed_bytes = 0
        
        # Paths to clean (system temp folder)
        temp_dir = tempfile.gettempdir()
        logs.append(f"Scanning temp path: {temp_dir}")
        
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                try:
                    fp = os.path.join(root, file)
                    reclaimed_bytes += os.path.getsize(fp)
                    os.remove(fp)
                except Exception:
                    # Ignore locked temp files
                    pass
        
        reclaimed_mb = round(reclaimed_bytes / (1024 * 1024), 2)
        logs.append(f"Cache optimization finished. Reclaimed {reclaimed_mb} MB.")
        global_event_bus.publish("performance.optimization_applied", {
            "type": "disk_cache",
            "amount_mb": reclaimed_mb
        })
        return f"System cache optimized successfully. Reclaimed {reclaimed_mb} megabytes of temporary disk space."

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower()
        logs = []
        response = ""
        success = True

        # 1. Resource Status Check
        if "performance status" in command or "system condition" in command or "resource usage" in command or "pc check" in command:
            logs.append("Querying current hardware metrics...")
            metrics = self.check_metrics()
            
            response = (
                f"Workstation health check:\n"
                f"- CPU Utilization: {metrics['cpu_pct']}%\n"
                f"- Virtual Memory (RAM): {metrics['ram_pct']}% ({metrics['ram_used_gb']}/{metrics['ram_total_gb']} GB used)\n"
                f"- Disk C Drive Space: {metrics['disk_pct']}% used ({metrics['disk_free_gb']} GB remaining)."
            )

        # 2. Identify Heavy Processes
        elif "heavy" in command or "hog" in command:
            logs.append("Analyzing active process table...")
            heavy_procs = self.get_heavy_processes(5)
            
            if heavy_procs:
                response = "Top 5 memory-heavy applications:\n"
                for i, p in enumerate(heavy_procs):
                    response += f"{i+1}. {p['name']} (PID: {p['pid']}) - RAM: {round(p['memory_percent'], 2)}% | CPU: {p['cpu_percent']}%\n"
                logs.append(f"Heavy processes identified: {[p['name'] for p in heavy_procs]}")
            else:
                response = "No resource-heavy processes were identified."
                logs.append("Process listing was empty.")

        # 3. Memory & Disk Optimization
        elif "optimize" in command or "clean" in command:
            response = self.optimize_system(logs)

        else:
            success = False
            response = "Command not recognized by Performance Agent."
            logs.append("No matching action inside PerformanceAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
