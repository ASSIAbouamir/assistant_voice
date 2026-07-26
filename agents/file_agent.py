import os
import shutil
import fnmatch
import datetime
import zipfile
import re
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

class FileAgent(BaseAgent):
    """
    Guardian AI File & Workstation Organization Agent.
    Handles file/folder creation, modification, renaming, moving, deletion,
    archiving (ZIP/UNZIP), content searching, desktop organization, and opening recent work.
    """
    def __init__(self):
        super().__init__(
            name="FileAgent",
            description="Manages workspace files, folders, searches content, zips/unzips, organizes desktop, and opens recent documents."
        )

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "create file", "create folder", "create directory", "rename file", "rename folder",
            "move file", "move folder", "delete file", "delete folder", "remove file", "search content",
            "find file", "search file", "look for document", "find document", "recent documents",
            "recent file", "last modified", "zip", "compress", "unzip", "extract", "organize desktop",
            "clean desktop", "containing"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # Default paths
        search_dirs = [
            os.path.expanduser('~/Documents'),
            os.path.expanduser('~/Downloads'),
            os.path.expanduser('~/Desktop')
        ]
        search_dirs = [d for d in search_dirs if os.path.exists(d)]
        logs.append(f"Scanning target folders: {search_dirs}")

        # Helper to locate files in search_dirs if only basename is provided
        def resolve_path(filename: str) -> str:
            # Strip common LLM prefixes
            filename = re.sub(r"^(?:file|folder|directory)\s+", "", filename, flags=re.IGNORECASE).strip()
            
            if os.path.isabs(filename):
                return filename
            # Check current working directory first
            cwd_path = os.path.abspath(filename)
            if os.path.exists(cwd_path) or not filename.strip():
                return cwd_path
            # Check other standard dirs
            for d in search_dirs:
                test_path = os.path.join(d, filename)
                if os.path.exists(test_path):
                    return test_path
            # Default to Desktop if it doesn't exist anywhere
            return os.path.join(os.path.expanduser('~/Desktop'), filename)

        # 1. Create File
        if "create file" in command:
            logs.append("Executing Create File...")
            filename = ""
            content = ""
            # Regex to find filename and content (e.g. create file test.txt with content hello)
            match = re.search(r"create file\s+(.+?)(?:\s+with\s+content\s+(.+))?$", command, re.IGNORECASE)
            if match:
                filename = match.group(1).strip().replace('"', '').replace("'", "")
                content = match.group(2).strip() if match.group(2) else ""
            
            if filename:
                full_path = resolve_path(filename)
                try:
                    os.makedirs(os.path.dirname(full_path), exist_ok=True)
                    with open(full_path, "w", encoding="utf-8") as f:
                        f.write(content)
                    response = f"File '{os.path.basename(full_path)}' created successfully at {full_path}."
                    logs.append(f"Created file: {full_path}")
                except Exception as e:
                    success = False
                    response = f"Failed to create file: {str(e)}"
                    logs.append(f"Create file error: {str(e)}")
            else:
                success = False
                response = "Please specify a filename, e.g. 'create file note.txt with content Hello'."

        # 2. Create Folder/Directory
        elif "create folder" in command or "create directory" in command:
            logs.append("Executing Create Folder...")
            match = re.search(r"create (?:folder|directory)\s+(.+)$", command, re.IGNORECASE)
            if match:
                foldername = match.group(1).strip().replace('"', '').replace("'", "")
                full_path = resolve_path(foldername)
                try:
                    os.makedirs(full_path, exist_ok=True)
                    response = f"Folder '{os.path.basename(full_path)}' created successfully at {full_path}."
                    logs.append(f"Created directory: {full_path}")
                except Exception as e:
                    success = False
                    response = f"Failed to create folder: {str(e)}"
                    logs.append(f"Create folder error: {str(e)}")
            else:
                success = False
                response = "Please specify a folder name, e.g. 'create folder Workspace'."

        # 3. Rename File/Folder
        elif "rename file" in command or "rename folder" in command or "rename " in command:
            logs.append("Executing Rename...")
            match = re.search(r"rename\s+(?:file|folder\s+)?(.+?)\s+to\s+(.+)$", command, re.IGNORECASE)
            if match:
                src = match.group(1).strip().replace('"', '').replace("'", "")
                dst = match.group(2).strip().replace('"', '').replace("'", "")
                src_path = resolve_path(src)
                dst_path = os.path.join(os.path.dirname(src_path), dst)
                
                try:
                    if os.path.exists(src_path):
                        os.rename(src_path, dst_path)
                        response = f"Renamed '{os.path.basename(src_path)}' to '{os.path.basename(dst_path)}'."
                        logs.append(f"Renamed: {src_path} -> {dst_path}")
                    else:
                        success = False
                        response = f"Source path '{src}' does not exist."
                except Exception as e:
                    success = False
                    response = f"Failed to rename: {str(e)}"
                    logs.append(f"Rename error: {str(e)}")
            else:
                success = False
                response = "Please use syntax: 'rename old_name to new_name'."

        # 4. Move File/Folder
        elif "move file" in command or "move folder" in command or "move " in command:
            logs.append("Executing Move...")
            match = re.search(r"move\s+(?:file|folder\s+)?(.+?)\s+to\s+(.+)$", command, re.IGNORECASE)
            if match:
                src = match.group(1).strip().replace('"', '').replace("'", "")
                dst = match.group(2).strip().replace('"', '').replace("'", "")
                src_path = resolve_path(src)
                dst_path = resolve_path(dst)
                
                try:
                    if os.path.exists(src_path):
                        if os.path.isdir(dst_path):
                            dst_path = os.path.join(dst_path, os.path.basename(src_path))
                        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                        shutil.move(src_path, dst_path)
                        response = f"Moved '{os.path.basename(src_path)}' to '{dst_path}'."
                        logs.append(f"Moved: {src_path} -> {dst_path}")
                    else:
                        success = False
                        response = f"Source file/folder '{src}' does not exist."
                except Exception as e:
                    success = False
                    response = f"Failed to move: {str(e)}"
                    logs.append(f"Move error: {str(e)}")
            else:
                success = False
                response = "Please use syntax: 'move file_name to target_directory'."

        # 5. Delete File/Folder
        elif "delete file" in command or "delete folder" in command or "remove file" in command or "remove folder" in command or "delete " in command:
            logs.append("Executing Delete...")
            target = command.replace("delete file", "").replace("delete folder", "").replace("remove file", "").replace("remove folder", "").replace("delete", "").strip().replace('"', '').replace("'", "")
            if target:
                full_path = resolve_path(target)
                try:
                    if os.path.exists(full_path):
                        if os.path.isdir(full_path):
                            shutil.rmtree(full_path)
                            response = f"Folder '{os.path.basename(full_path)}' and all its contents deleted."
                        else:
                            os.remove(full_path)
                            response = f"File '{os.path.basename(full_path)}' deleted."
                        logs.append(f"Deleted: {full_path}")
                    else:
                        success = False
                        response = f"File or folder '{target}' not found."
                except Exception as e:
                    success = False
                    response = f"Failed to delete: {str(e)}"
                    logs.append(f"Delete error: {str(e)}")
            else:
                success = False
                response = "Please specify what to delete, e.g. delete note.txt."

        # 6. Search by Content
        elif "search content" in command or "search files containing" in command or "containing" in command:
            logs.append("Searching file contents...")
            # Extract search phrase
            query = ""
            for indicator in ["containing", "content", "phrase"]:
                if indicator in command:
                    parts = command.split(indicator)
                    if len(parts) > 1:
                        query = parts[1].strip()
            
            query = query.replace('"', '').replace("'", "")
            if not query:
                success = False
                response = "Please specify a search query, e.g. 'search files containing Server Logs'."
            else:
                matched_files = []
                # Scan txt, md, py, js, html, css, json files
                text_extensions = {".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".xml", ".ini", ".log"}
                
                for directory in search_dirs:
                    try:
                        for root, dirs, files in os.walk(directory):
                            if root.count(os.sep) - directory.count(os.sep) > 2:
                                del dirs[:] # limit depth
                                continue
                            for file in files:
                                ext = os.path.splitext(file)[1].lower()
                                if ext in text_extensions:
                                    full_path = os.path.join(root, file)
                                    try:
                                        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                                            content = f.read()
                                            if query.lower() in content.lower():
                                                matched_files.append((file, full_path))
                                    except Exception:
                                        pass
                    except Exception as e:
                        logs.append(f"Scan error for {directory}: {e}")
                
                if matched_files:
                    response = f"I found {len(matched_files)} files containing the phrase '{query}':\n"
                    for file, path in matched_files[:5]:
                        response += f"- {file} (Path: {path})\n"
                    if len(matched_files) > 5:
                        response += f"... and {len(matched_files) - 5} more files."
                else:
                    response = f"I could not find any files containing the phrase '{query}' in your Documents, Downloads, or Desktop."

        # 7. Open Last Modified / Recent Document
        elif "recent file" in command or "last modified" in command or "open recent" in command or "open last modified" in command:
            logs.append("Finding last modified document...")
            most_recent_file = None
            most_recent_time = 0
            
            for directory in search_dirs:
                try:
                    for root, dirs, files in os.walk(directory):
                        if root.count(os.sep) - directory.count(os.sep) > 2:
                            del dirs[:]
                            continue
                        for file in files:
                            # Skip binary or system files
                            if file.startswith("~") or file.endswith(".tmp") or file.lower() == "desktop.ini":
                                continue
                            full_path = os.path.join(root, file)
                            try:
                                mtime = os.path.getmtime(full_path)
                                if mtime > most_recent_time:
                                    most_recent_time = mtime
                                    most_recent_file = full_path
                            except Exception:
                                pass
                except Exception as e:
                    logs.append(f"Error scanning {directory}: {e}")
            
            if most_recent_file:
                try:
                    os.startfile(most_recent_file)
                    response = f"Opened the last modified file: '{os.path.basename(most_recent_file)}' (Path: {most_recent_file})."
                    logs.append(f"Opened recent: {most_recent_file}")
                except Exception as e:
                    success = False
                    response = f"Found recent file '{os.path.basename(most_recent_file)}' but failed to open it."
                    logs.append(f"Open recent error: {str(e)}")
            else:
                response = "I couldn't find any recent documents in your folders."

        # 8. ZIP Archive / Compress
        elif "zip" in command or "compress" in command:
            logs.append("Creating ZIP archive...")
            match = re.search(r"(?:zip|compress)\s+(.+?)(?:\s+to\s+(.+))?$", command, re.IGNORECASE)
            if match:
                src = match.group(1).strip().replace('"', '').replace("'", "")
                dst = match.group(2).strip().replace('"', '').replace("'", "") if match.group(2) else ""
                
                src_path = resolve_path(src)
                if not dst:
                    dst_path = src_path + ".zip"
                else:
                    dst_path = resolve_path(dst)
                    if not dst_path.endswith(".zip"):
                        dst_path += ".zip"
                        
                try:
                    if os.path.exists(src_path):
                        with zipfile.ZipFile(dst_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                            if os.path.isdir(src_path):
                                for root, _, files in os.walk(src_path):
                                    for file in files:
                                        file_path = os.path.join(root, file)
                                        arcname = os.path.relpath(file_path, os.path.dirname(src_path))
                                        zipf.write(file_path, arcname)
                            else:
                                zipf.write(src_path, os.path.basename(src_path))
                        response = f"Compressed '{os.path.basename(src_path)}' into archive '{dst_path}'."
                        logs.append(f"Zipped: {src_path} -> {dst_path}")
                    else:
                        success = False
                        response = f"Target file/folder '{src}' does not exist."
                except Exception as e:
                    success = False
                    response = f"Failed to compress: {str(e)}"
                    logs.append(f"Zip error: {str(e)}")
            else:
                success = False
                response = "Please use syntax: 'zip file_or_folder to archive_name'."

        # 9. UNZIP Archive / Extract
        elif "unzip" in command or "extract" in command:
            logs.append("Extracting ZIP archive...")
            match = re.search(r"(?:unzip|extract)\s+(.+?)(?:\s+to\s+(.+))?$", command, re.IGNORECASE)
            if match:
                src = match.group(1).strip().replace('"', '').replace("'", "")
                dst = match.group(2).strip().replace('"', '').replace("'", "") if match.group(2) else ""
                
                src_path = resolve_path(src)
                if not src_path.endswith(".zip") and os.path.exists(src_path + ".zip"):
                    src_path += ".zip"
                
                if not dst:
                    dst_path = os.path.splitext(src_path)[0]
                else:
                    dst_path = resolve_path(dst)
                    
                try:
                    if os.path.exists(src_path) and zipfile.is_zipfile(src_path):
                        os.makedirs(dst_path, exist_ok=True)
                        with zipfile.ZipFile(src_path, 'r') as zipf:
                            zipf.extractall(dst_path)
                        response = f"Extracted archive '{os.path.basename(src_path)}' to '{dst_path}'."
                        logs.append(f"Unzipped: {src_path} -> {dst_path}")
                    else:
                        success = False
                        response = f"File '{src}' is not a valid ZIP file or does not exist."
                except Exception as e:
                    success = False
                    response = f"Failed to decompress: {str(e)}"
                    logs.append(f"Unzip error: {str(e)}")
            else:
                success = False
                response = "Please use syntax: 'unzip archive.zip to destination_folder'."

        # 10. Automatically Organize Desktop
        elif "organize desktop" in command or "clean desktop" in command:
            logs.append("Organizing Desktop files...")
            desktop_dir = os.path.expanduser('~/Desktop')
            
            categories = {
                "Images": [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg"],
                "Documents": [".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md", ".csv", ".pages", ".key", ".numbers"],
                "Archives": [".zip", ".rar", ".tar", ".gz", ".7z"],
                "Installers": [".exe", ".msi", ".dmg", ".pkg"]
            }
            
            moved_counts = {}
            total_moved = 0
            
            if os.path.exists(desktop_dir):
                for item in os.listdir(desktop_dir):
                    item_path = os.path.join(desktop_dir, item)
                    # Skip folders, only process files
                    if os.path.isdir(item_path) or item.startswith("~") or item.lower() == "desktop.ini":
                        continue
                        
                    ext = os.path.splitext(item)[1].lower()
                    target_folder_name = "Others"
                    for cat, extensions in categories.items():
                        if ext in extensions:
                            target_folder_name = cat
                            break
                    
                    # Target dir in User profile (e.g. ~/Pictures for Images, ~/Documents for Documents, etc.)
                    if target_folder_name == "Images":
                        dest_dir = os.path.expanduser('~/Pictures')
                    elif target_folder_name == "Documents":
                        dest_dir = os.path.expanduser('~/Documents')
                    elif target_folder_name == "Archives" or target_folder_name == "Installers":
                        dest_dir = os.path.expanduser('~/Downloads')
                    else:
                        dest_dir = os.path.join(desktop_dir, "Organized_Others")
                        
                    try:
                        os.makedirs(dest_dir, exist_ok=True)
                        dest_path = os.path.join(dest_dir, item)
                        # Handle duplicate filenames
                        if os.path.exists(dest_path):
                            base, extension = os.path.splitext(item)
                            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                            dest_path = os.path.join(dest_dir, f"{base}_{timestamp}{extension}")
                            
                        shutil.move(item_path, dest_path)
                        moved_counts[target_folder_name] = moved_counts.get(target_folder_name, 0) + 1
                        total_moved += 1
                    except Exception as e:
                        logs.append(f"Could not move '{item}': {e}")
            
            if total_moved > 0:
                summary = ", ".join([f"{count} {cat}" for cat, count in moved_counts.items()])
                response = f"Desktop organized. Moved {total_moved} files ({summary})."
                logs.append(f"Desktop organized: {moved_counts}")
            else:
                response = "No loose files to organize on the Desktop."

        # 11. Find file by name (already implemented in fallback)
        elif "find file" in command or "search file" in command or "look for document" in command or "find document" in command:
            # Re-use existing search term logic
            search_query = ""
            for indicator in ["matching", "named", "file", "document", "for"]:
                if indicator in command:
                    parts = command.split(indicator)
                    if len(parts) > 1:
                        search_query = parts[1].strip()
            
            search_query = search_query.replace("?", "").replace('"', '').replace("'", "")
            if not search_query:
                search_query = "*"
            
            logs.append(f"Searching for file matching name: '{search_query}'")
            matched_files = []
            
            for directory in search_dirs:
                try:
                    for root, dirs, files in os.walk(directory):
                        if root.count(os.sep) - directory.count(os.sep) > 2:
                            del dirs[:]
                            continue
                        for file in files:
                            if fnmatch.fnmatch(file.lower(), f"*{search_query.lower()}*"):
                                full_path = os.path.join(root, file)
                                mtime = os.path.getmtime(full_path)
                                mdate = datetime.datetime.fromtimestamp(mtime).strftime('%Y-%m-%d')
                                matched_files.append((file, full_path, mdate))
                except Exception as e:
                    logs.append(f"Error scanning {directory}: {str(e)}")

            matched_files.sort(key=lambda x: x[2], reverse=True)

            if matched_files:
                response = f"I found {len(matched_files)} files matching '{search_query}':\n"
                for i, (name, path, date) in enumerate(matched_files[:5]):
                    response += f"- {name} (Path: {path})\n"
                if len(matched_files) > 5:
                    response += f"... and {len(matched_files) - 5} more files."
            else:
                response = f"I couldn't find any documents matching '{search_query}'."

        else:
            success = False
            response = "Command not recognized by File Agent."
            logs.append("No matching action inside FileAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
