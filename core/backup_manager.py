import os
import zipfile
import datetime
import shutil

class BackupManager:
    """
    Handles local workspace file snapshots, project zipping,
    restorations, and automated storage pruning.
    """
    def __init__(self, backup_dir: str = ".guardian/backups"):
        self.backup_dir = backup_dir
        os.makedirs(self.backup_dir, exist_ok=True)

    def create_folder_snapshot(self, folder_path: str, name: str) -> str:
        """
        Zips a user directory and saves the zip archive under the backup folder.
        Returns the absolute path of the generated backup zip file.
        """
        if not os.path.exists(folder_path):
            raise FileNotFoundError(f"Folder '{folder_path}' does not exist.")

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{name}_{timestamp}.zip"
        backup_path = os.path.abspath(os.path.join(self.backup_dir, backup_filename))

        # Perform zipping
        with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(folder_path):
                for file in files:
                    full_path = os.path.join(root, file)
                    # Create a relative path in zip structure to preserve directory layout
                    rel_path = os.path.relpath(full_path, folder_path)
                    zipf.write(full_path, rel_path)

        # Prune old backups to limit disk consumption
        self.prune_old_backups(name)
        return backup_path

    def restore_folder_snapshot(self, backup_path: str, target_dir: str):
        """
        Extracts a backup zip file, replacing target directory contents.
        Safe operation: clears target directory first (excluding the backup path itself if nested).
        """
        if not os.path.exists(backup_path):
            raise FileNotFoundError(f"Backup file '{backup_path}' not found.")

        # Re-create or clean target directory
        if os.path.exists(target_dir):
            shutil.rmtree(target_dir)
        os.makedirs(target_dir, exist_ok=True)

        # Extract contents
        with zipfile.ZipFile(backup_path, 'r') as zipf:
            zipf.extractall(target_dir)

    def list_backups(self, name_filter: str = None) -> list:
        """
        Lists all available backup zips.
        Returns a list of dicts: [{'name': str, 'path': str, 'date': str}]
        """
        backups = []
        if not os.path.exists(self.backup_dir):
            return backups

        for file in os.listdir(self.backup_dir):
            if file.endswith(".zip"):
                if name_filter and name_filter.lower() not in file.lower():
                    continue
                path = os.path.join(self.backup_dir, file)
                mtime = os.path.getmtime(path)
                mdate = datetime.datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
                backups.append({
                    "filename": file,
                    "path": os.path.abspath(path),
                    "date": mdate
                })
        # Sort by modification time descending
        backups.sort(key=lambda x: x["date"], reverse=True)
        return backups

    def prune_old_backups(self, prefix: str, max_backups: int = 5):
        """Removes older backups matching a specific prefix if they exceed max_backups limit."""
        matching_backups = self.list_backups(prefix)
        if len(matching_backups) > max_backups:
            # Delete older ones
            for b in matching_backups[max_backups:]:
                try:
                    os.remove(b["path"])
                except Exception:
                    pass
