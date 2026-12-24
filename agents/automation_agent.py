import os
import re
import datetime
import requests
import json
import time
import smtplib
import webbrowser
import pypdf
from bs4 import BeautifulSoup
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import warnings
from bs4 import XMLParsedAsHTMLWarning
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
try:
    import pywhatkit
except Exception as e:
    pywhatkit = None
    print(f"[Warning] pywhatkit could not be imported (possibly offline): {e}")
import wikipedia
import pyjokes
from core.orchestrator import BaseAgent
from core.event_bus import global_event_bus

# Helper to run LLM queries self-contained (using Groq API or Ollama)
def query_ai_model(prompt: str, system_prompt: str = "You are a helpful assistant.") -> str:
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
                "temperature": 0.3,
                "max_tokens": 1300
            }
            response = requests.post(url, headers=headers, json=payload, timeout=6)
            if response.status_code == 200:
                content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                if content:
                    return content
        except Exception:
            pass

    return "Error: Could not reach LLM (Groq is offline)."

class AutomationAgent(BaseAgent):
    """
    Handles web operations (browsing, news, downloading, LLM summaries),
    productivity databases (Todo list, Calendar, Reminders), emailing,
    translation, and PDF summary analysis.
    """
    def __init__(self):
        super().__init__(
            name="AutomationAgent",
            description="Automates web searches, reads news, downloads files, translates, summarizes web pages & PDFs, and manages local calendars, reminders, and todo lists."
        )
        self.todo_file = "todo_list.json"
        self.calendar_file = "calendar_events.json"
        self.reminders_file = "reminders.json"

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "play", "music", "song", "youtube", "wikipedia", "tell me about",
            "joke", "note", "write down", "email", "mail", "open", "website",
            "calendar", "meet", "todo", "task list", "reminder", "remind me",
            "news", "actualite", "actualités", "download", "telecharger",
            "summarize url", "summarize page", "summarize website", "translate", "traduire",
            "pdf", "summarize pdf", "read pdf",
            "weather", "meteo", "température", "where i am", "where we are", "location", "gps", "gps coordinate", "coordonnées gps", "où suis-je", "ou suis je",
            "recipe", "recette", "speedtest", "internet speed", "vitesse internet", "vitesse connexion"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # Helper to resolve search folders
        downloads_dir = os.path.expanduser('~/Downloads')

        # 1. Notes Dictation
        if "note" in command or "write down" in command:
            logs.append("Preparing to record a note...")
            note_content = command.replace("note", "").replace("write down", "").strip()
            if not note_content:
                note_content = "Dictated note."
            try:
                date_str = str(datetime.datetime.now()).replace(":", "-").replace(" ", "_")
                file_name = f"{date_str}-note.txt"
                with open(file_name, "w", encoding="utf-8") as f:
                    f.write(note_content)
                import subprocess
                subprocess.Popen(["notepad.exe", file_name])
                response = f"I've written down the note: '{note_content}'."
            except Exception as e:
                success = False
                response = "I encountered an error trying to save your note."
                logs.append(f"Note failure: {str(e)}")

        # 2. Email Sending
        elif "email" in command or "mail" in command:
            logs.append("Preparing to send an email...")
            to_email = "assialsm0@gmail.com"
            subject = "Guardian AI Notification"
            body = "This is an automated message sent from Guardian AI."
            
            if "to " in command:
                parts = command.split("to ")
                if len(parts) > 1:
                    to_email = parts[1].split()[0]
            
            try:
                sender_email = 'assialsm0@gmail.com'
                sender_password = os.getenv("SMTP_PASSWORD", "")
                
                message = MIMEMultipart()
                message['From'] = sender_email
                message['To'] = to_email
                message['Subject'] = subject
                message.attach(MIMEText(body, 'plain'))
                
                with smtplib.SMTP('smtp.gmail.com', 587) as server:
                    server.starttls()
                    server.login(sender_email, sender_password)
                    server.sendmail(sender_email, to_email, message.as_string())
                
                response = f"Email sent successfully to {to_email}."
                logs.append(f"SMTP mail sent to {to_email}.")
            except Exception as e:
                success = False
                response = "I couldn't send the email. Please check credentials or network."
                logs.append(f"Email send failure: {str(e)}")

        # 3. Play Music / YouTube
        elif "play" in command or "youtube" in command:
            logs.append("Routing to YouTube...")
            song = command.replace("play", "").replace("youtube", "").strip()
            if not song:
                song = "lofi music"
            
            import webbrowser
            # Rule-based offline/online play fallback for generic music
            if song in ["lofi", "lofi music", "music", "musique", "lofi beats"]:
                webbrowser.open("https://www.youtube.com/watch?v=jfKfPfyJRdk")
                response = "Playing lofi hip hop radio stream in your browser."
                return {"success": True, "response": response, "logs": logs}
            
            try:
                if pywhatkit is None:
                    raise Exception("pywhatkit is not available (possibly offline).")
                pywhatkit.playonyt(song)
                response = f"Now playing {song} on YouTube."
            except Exception as e:
                import urllib.parse
                query_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(song)}"
                webbrowser.open(query_url)
                response = f"Searching and playing '{song}' on YouTube via browser."
                logs.append(f"YouTube play fallback via browser: {str(e)}")

        # 4. Wikipedia / Search Info
        elif "wikipedia" in command or "tell me about" in command:
            logs.append("Searching Wikipedia...")
            topic = command.replace("wikipedia", "").replace("tell me about", "").strip()
            if not topic:
                topic = "Artificial Intelligence"
            try:
                wikipedia.set_lang("en")
                info = wikipedia.summary(topic, sentences=2)
                response = f"Wikipedia: {info}"
            except Exception as e:
                success = False
                response = f"I couldn't find any information about {topic}."
                logs.append(f"Wikipedia error: {str(e)}")

        # 5. Jokes
        elif "joke" in command:
            try:
                response = pyjokes.get_joke(language="en", category="neutral")
            except Exception:
                response = "Why did the computer crash? I don't know, but my joke engine did!"

        # 6. Web Page Summarizer (LLM)
        elif "summarize url" in command or "summarize page" in command or "summarize website" in command:
            logs.append("Extracting URL to summarize...")
            match = re.search(r"https?://[^\s]+", command)
            if match:
                url = match.group(0)
                logs.append(f"Downloading web page content from {url}...")
                try:
                    headers = {"User-Agent": "Mozilla/5.0"}
                    res = requests.get(url, headers=headers, timeout=6)
                    if res.status_code == 200:
                        soup = BeautifulSoup(res.text, "html.parser")
                        # remove scripts & styles
                        for s in soup(["script", "style"]):
                            s.decompose()
                        page_text = soup.get_text(separator=' ')
                        page_text = re.sub(r'\s+', ' ', page_text).strip()
                        
                        # Truncate to save context window
                        sample = page_text[:3500]
                        logs.append("Sending page text to AI model for summarization...")
                        summary = query_ai_model(
                            prompt=f"Summarize the following website content in French. Keep it concise (1-2 paragraphs):\n\n{sample}",
                            system_prompt="You are an expert summaries generator. Write only the summary in French."
                        )
                        response = f"Summary of {url}:\n{summary}"
                    else:
                        success = False
                        response = f"Failed to access the website (HTTP {res.status_code})."
                except Exception as e:
                    success = False
                    response = f"Could not summarize website: {str(e)}"
                    logs.append(f"Web summary error: {str(e)}")
            else:
                success = False
                response = "Please specify a URL starting with http or https, e.g. 'summarize website http://example.com'."

        # 7. Read News (RSS Google News)
        elif "news" in command or "actualite" in command or "actualités" in command:
            logs.append("Fetching headlines from Google News RSS feed...")
            try:
                # Target French news RSS
                url = "https://news.google.com/rss?hl=fr&gl=FR&ceid=FR:fr"
                res = requests.get(url, timeout=5)
                if res.status_code == 200:
                    soup = BeautifulSoup(res.text, "html.parser")
                    items = soup.find_all("item")
                    headlines = []
                    for item in items[:5]:
                        title = item.title.text
                        headlines.append(title)
                    
                    response = "Voici les dernières actualités :\n" + "\n".join([f"{i+1}. {title}" for i, title in enumerate(headlines)])
                else:
                    success = False
                    response = "Impossible de récupérer les actualités pour le moment."
            except Exception as e:
                success = False
                response = "Une erreur s'est produite lors de la récupération des actualités."
                logs.append(f"News RSS failure: {str(e)}")

        # 8. Download File from URL
        elif "download" in command or "telecharger" in command:
            logs.append("Parsing download URL...")
            match = re.search(r"https?://[^\s]+", command)
            if match:
                url = match.group(0)
                # Determine filename
                filename = url.split("/")[-1].split("?")[0]
                if not filename or "." not in filename:
                    filename = "downloaded_file.bin"
                
                dest_path = os.path.join(downloads_dir, filename)
                logs.append(f"Downloading {url} -> {dest_path}...")
                try:
                    with requests.get(url, stream=True, timeout=15) as r:
                        r.raise_for_status()
                        with open(dest_path, "wb") as f:
                            for chunk in r.iter_content(chunk_size=8192):
                                f.write(chunk)
                    response = f"File successfully downloaded and saved as '{filename}' in your Downloads folder."
                except Exception as e:
                    success = False
                    response = f"Download failed: {str(e)}"
                    logs.append(f"Download error: {str(e)}")
            else:
                success = False
                response = "Please specify a valid URL to download, e.g. download http://example.com/file.zip."

        # 9. Local Todo List
        elif "todo" in command or "task list" in command:
            # Load Todo DB
            todo_data = []
            if os.path.exists(self.todo_file):
                try:
                    with open(self.todo_file, "r") as f:
                        todo_data = json.load(f)
                except Exception:
                    pass
            
            if "add todo" in command or "add task" in command:
                task = command.replace("add todo", "").replace("add task", "").strip()
                if task:
                    todo_data.append({"task": task, "date": datetime.datetime.now().strftime("%Y-%m-%d"), "done": False})
                    response = f"Added task to Todo list: '{task}'."
                else:
                    success = False
                    response = "Please specify a task to add."
            elif "remove todo" in command or "delete todo" in command or "remove task" in command:
                match = re.search(r"\b\d+\b", command)
                if match:
                    idx = int(match.group(0)) - 1
                    if 0 <= idx < len(todo_data):
                        removed = todo_data.pop(idx)
                        response = f"Removed task: '{removed['task']}'."
                    else:
                        success = False
                        response = "Invalid task number."
                else:
                    success = False
                    response = "Please specify the task number to remove."
            else:
                # List tasks
                if todo_data:
                    lines = []
                    for i, item in enumerate(todo_data):
                        status = "✓" if item["done"] else "✗"
                        lines.append(f"{i+1}. [{status}] {item['task']}")
                    response = "Your Todo List:\n" + "\n".join(lines)
                else:
                    response = "Your Todo list is currently empty."
            
            # Save DB
            try:
                with open(self.todo_file, "w") as f:
                    json.dump(todo_data, f, indent=2)
            except Exception:
                pass

        # 10. Local Calendar Manager
        elif "calendar" in command or "meet" in command:
            # Load Calendar DB
            cal_data = []
            if os.path.exists(self.calendar_file):
                try:
                    with open(self.calendar_file, "r") as f:
                        cal_data = json.load(f)
                except Exception:
                    pass
                    
            if "add event" in command or "schedule" in command:
                match = re.search(r"(?:add event|schedule)\s+(.+?)\s+(?:at|on)\s+(.+)$", command, re.IGNORECASE)
                if match:
                    title = match.group(1).strip()
                    date_str = match.group(2).strip()
                    cal_data.append({"title": title, "date": date_str})
                    response = f"Scheduled event '{title}' on {date_str}."
                else:
                    success = False
                    response = "Please use syntax: 'add event [Meeting Title] at [Date/Time]'."
            elif "remove event" in command:
                match = re.search(r"\b\d+\b", command)
                if match:
                    idx = int(match.group(0)) - 1
                    if 0 <= idx < len(cal_data):
                        removed = cal_data.pop(idx)
                        response = f"Removed calendar event: '{removed['title']}'."
                    else:
                        success = False
                        response = "Invalid event number."
                else:
                    success = False
                    response = "Please specify the event number to remove."
            else:
                # List events
                if cal_data:
                    lines = []
                    for i, ev in enumerate(cal_data):
                        lines.append(f"{i+1}. {ev['title']} ({ev['date']})")
                    response = "Scheduled Calendar Events:\n" + "\n".join(lines)
                else:
                    # Return mock data as fallback (already in integration.py)
                    from tools.integration import ToolConnector
                    response = ToolConnector.get_calendar_events()
            
            # Save DB
            try:
                with open(self.calendar_file, "w") as f:
                    json.dump(cal_data, f, indent=2)
            except Exception:
                pass

        # 11. Reminders scheduling
        elif "reminder" in command or "remind me" in command:
            reminders = []
            if os.path.exists(self.reminders_file):
                try:
                    with open(self.reminders_file, "r") as f:
                        reminders = json.load(f)
                except Exception:
                    pass
            
            if "remind me to" in command:
                match = re.search(r"remind me to\s+(.+?)\s+in\s+(\d+)\s*(sec|second|min|minute|hour|hr)", command, re.IGNORECASE)
                if match:
                    task = match.group(1).strip()
                    amount = int(match.group(2))
                    unit = match.group(3).lower()
                    
                    # Convert to seconds
                    sec_offset = amount
                    if "min" in unit:
                        sec_offset = amount * 60
                    elif "hour" in unit or "hr" in unit:
                        sec_offset = amount * 3600
                        
                    trigger_time = time.time() + sec_offset
                    trigger_str = (datetime.datetime.now() + datetime.timedelta(seconds=sec_offset)).strftime("%H:%M:%S")
                    
                    reminders.append({
                        "task": task,
                        "trigger_time": trigger_time,
                        "time_str": trigger_str,
                        "notified": False
                    })
                    
                    response = f"I will remind you to '{task}' at {trigger_str} (in {amount} {unit}s)."
                else:
                    success = False
                    response = "Please specify a reminder, e.g. 'remind me to drink water in 5 minutes'."
            else:
                # List reminders
                if reminders:
                    lines = []
                    for i, r in enumerate(reminders):
                        lines.append(f"{i+1}. To '{r['task']}' at {r['time_str']}")
                    response = "Pending Reminders:\n" + "\n".join(lines)
                else:
                    response = "You have no pending reminders."
            
            # Save DB
            try:
                with open(self.reminders_file, "w") as f:
                    json.dump(reminders, f, indent=2)
            except Exception:
                pass

        # 12. Translation
        elif "translate" in command or "traduire" in command:
            logs.append("Executing translation via LLM...")
            match = re.search(r"(?:translate|traduire)\s+(.+?)\s+(?:to|in|en)\s+(\w+)$", command, re.IGNORECASE)
            if match:
                text_to_trans = match.group(1).strip().replace('"', '').replace("'", "")
                target_lang = match.group(2).strip()
                
                prompt = f"Translate the following text to '{target_lang}'. Output ONLY the translated text, nothing else:\n\n{text_to_trans}"
                translated = query_ai_model(prompt, "You are a professional translator.")
                response = f"Translation to {target_lang}:\n{translated}"
            else:
                success = False
                response = "Please use syntax: 'translate [text] to [language]'."

        # 13. PDF Summarizer (pypdf)
        elif "pdf" in command:
            logs.append("Locating PDF file to read...")
            # Extract PDF name if supplied
            match = re.search(r"(\w+\.pdf)", command, re.IGNORECASE)
            pdf_file = match.group(1) if match else None
            
            if not pdf_file:
                # Look for any recent PDF files in Downloads
                downloads_files = os.listdir(downloads_dir)
                pdf_files = [f for f in downloads_files if f.lower().endswith(".pdf")]
                if pdf_files:
                    # Use the most recent
                    pdf_files = [os.path.join(downloads_dir, f) for f in pdf_files]
                    pdf_files.sort(key=os.path.getmtime)
                    pdf_file = pdf_files[-1]
                else:
                    success = False
                    response = "I couldn't find any PDF documents in your Downloads folder. Please specify the PDF name."
            else:
                # Find in standard locations
                found_path = None
                for d in (os.getcwd(), downloads_dir, os.path.expanduser("~/Documents")):
                    test_path = os.path.join(d, pdf_file)
                    if os.path.exists(test_path):
                        found_path = test_path
                        break
                pdf_file = found_path if found_path else os.path.abspath(pdf_file)
            
            if pdf_file and os.path.exists(pdf_file):
                logs.append(f"Extracting text from PDF: {pdf_file}...")
                try:
                    reader = pypdf.PdfReader(pdf_file)
                    text = ""
                    # Read first 4 pages to avoid context limits
                    for i, page in enumerate(reader.pages[:4]):
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                    
                    if text.strip():
                        sample = text[:3500]
                        logs.append("Sending PDF text content to AI model for summary...")
                        summary = query_ai_model(
                            prompt=f"Summarize the following PDF text content in French. Highlight the key points:\n\n{sample}",
                            system_prompt="You are an expert document summaries writer. Write only the summary in French."
                        )
                        response = f"Summary of PDF '{os.path.basename(pdf_file)}':\n{summary}"
                    else:
                        success = False
                        response = "The PDF file appears to contain no readable text (it might be scanned images)."
                except Exception as e:
                    success = False
                    response = f"Failed to extract PDF text: {str(e)}"
                    logs.append(f"PDF extraction error: {str(e)}")
            else:
                success = False
                response = f"PDF file '{pdf_file}' not found."

        # 14. Specific website navigation (fallback)
        elif any(site in command for site in ["canva", "slides", "photos", "meet", "amazon", "flipkart", "open"]):
            # Fallback browser launcher
            url = "https://www.google.com"
            site_name = "Google"
            if "slides" in command:
                url = "https://docs.google.com/presentation/"
                site_name = "Google Slides"
            elif "canva" in command:
                url = "https://www.canva.com/"
                site_name = "Canva"
            elif "photos" in command:
                url = "https://photos.google.com/"
                site_name = "Google Photos"
            elif "meet" in command:
                url = "https://apps.google.com/meet/"
                site_name = "Google Meet"
            elif "amazon" in command:
                url = "https://www.amazon.com"
                site_name = "Amazon"
            elif "open " in command:
                site_query = command.split("open ")[1].strip()
                if not site_query.startswith("http"):
                    url = f"https://www.google.com/search?q={site_query}"
                    site_name = f"Google search for {site_query}"
                else:
                    url = site_query
                    site_name = url
            try:
                webbrowser.open(url)
                response = f"Opening {site_name} in your browser."
            except Exception as e:
                success = False
                response = f"Failed to open browser: {e}"

        # 15. Weather Lookup
        elif "weather" in command or "meteo" in command or "température" in command:
            logs.append("Fetching weather data...")
            url = "http://api.weatherapi.com/v1/current.json"
            api_key = os.getenv("WEATHERAPI_KEY", "")
            city_name = "Safi"
            match = re.search(r"(?:weather|meteo|température|temperature)(?:\s+(?:in|at|à|a))?\s+(\w+)", command, re.IGNORECASE)
            if match:
                city_name = match.group(1).strip()
            
            params = {"key": api_key, "q": city_name}
            try:
                res = requests.get(url, params=params, timeout=5)
                if res.status_code == 200:
                    data = res.json()
                    temp = data["current"]["temp_c"]
                    condition_text = data["current"]["condition"]["text"]
                    response = f"La température actuelle à {city_name} est de {temp:.1f}°C avec un ciel : {condition_text}."
                    logs.append(f"Weather fetched: {temp}°C.")
                else:
                    success = False
                    response = f"Impossible de récupérer la météo pour {city_name}."
            except Exception as e:
                success = False
                response = f"Erreur météo : {e}"

        # 16. Geolocation Lookup (where am I / gps coordinates)
        elif any(kw in command for kw in ["where i am", "where we are", "location", "gps", "gps coordinate", "coordonnées gps", "où suis-je", "ou suis je"]):
            if "gps" in command or "coordinate" in command or "coordonnées" in command:
                logs.append("Querying GPS coordinates via OpenCage API...")
                api_key = os.getenv("OPENCAGE_API_KEY", "")
                location_query = command
                for kw in ["gps coordinate for", "gps coordinates for", "coordonnées gps de", "coordonnées gps pour", "gps coordinate", "gps coordinates", "coordonnées gps", "gps", "search for", "find"]:
                    location_query = location_query.replace(kw, "")
                location_query = location_query.strip()
                if not location_query:
                    location_query = 'Safi, Maroc'
                
                url = f"https://nominatim.openstreetmap.org/search?q={location_query}&format=json&limit=1"
                headers = {"User-Agent": "GuardianAI/1.0"}
                try:
                    res = requests.get(url, headers=headers, timeout=5)
                    if res.status_code == 200 and len(res.json()) > 0:
                        data = res.json()[0]
                        lat = data['lat']
                        lng = data['lon']
                        location_name = data['display_name']
                        response = f"Les coordonnées GPS de {location_name} sont : Latitude {lat}, Longitude {lng}."
                    else:
                        # Fallback to OpenCage
                        api_key = os.getenv("OPENCAGE_API_KEY", "")
                        oc_url = f'https://api.opencagedata.com/geocode/v1/json?q={location_query}&key={api_key}'
                        oc_res = requests.get(oc_url, timeout=5)
                        if oc_res.status_code == 200 and len(oc_res.json().get('results', [])) > 0:
                            oc_data = oc_res.json()
                            lat = oc_data['results'][0]['geometry']['lat']
                            lng = oc_data['results'][0]['geometry']['lng']
                            location_name = oc_data['results'][0]['formatted']
                            response = f"Les coordonnées GPS de {location_name} sont : Latitude {lat}, Longitude {lng}."
                        else:
                            success = False
                            response = f"Impossible d'obtenir les coordonnées GPS pour {location_query}."
                except Exception as e:
                    success = False
                    response = f"Erreur GPS : {e}"
            else:
                logs.append("Fetching IP Geolocation from geojs...")
                try:
                    ip_address = requests.get('https://api.ipify.org', timeout=5).text.strip()
                    url = f'https://get.geojs.io/v1/ip/geo/{ip_address}.json'
                    geo_res = requests.get(url, timeout=5).json()
                    city = geo_res.get('city', 'Inconnue')
                    region = geo_res.get('region', 'Inconnue')
                    country = geo_res.get('country', 'Inconnu')
                    tz = geo_res.get('timezone', 'Inconnu')
                    lat = geo_res.get('latitude', '0')
                    lon = geo_res.get('longitude', '0')
                    org = geo_res.get('organization_name', 'FAI')
                    response = (
                        f"D'après votre adresse IP ({ip_address}), vous êtes à {city} ({region}), {country}.\n"
                        f"Fuseau horaire : {tz}.\n"
                        f"Coordonnées IP : Latitude {lat}, Longitude {lon}.\n"
                        f"Fournisseur d'accès : {org}."
                    )
                except Exception as e:
                    success = False
                    response = "Désolé boss, je ne parviens pas à déterminer votre position actuellement."
                    logs.append(f"Geolocation error: {e}")

        # 17. Spoonacular Recipe search
        elif "recipe" in command or "recette" in command:
            logs.append("Querying recipes from Spoonacular API...")
            api_key = os.getenv("SPOONACULAR_API_KEY", "")
            recipe_query = "pizza"
            match = re.search(r"(?:recipe|recette)(?:\s+(?:for|de|du))?\s+(.+)$", command, re.IGNORECASE)
            if match:
                recipe_query = match.group(1).strip()
            
            try:
                recipe_url = f"https://api.spoonacular.com/recipes/complexSearch?query={recipe_query}&apiKey={api_key}"
                res = requests.get(recipe_url, timeout=5)
                results = res.json().get('results', [])
                if results:
                    recipe_id = results[0]['id']
                    title = results[0]['title']
                    
                    steps_url = f"https://api.spoonacular.com/recipes/{recipe_id}/analyzedInstructions?apiKey={api_key}"
                    steps_res = requests.get(steps_url, timeout=5).json()
                    steps = []
                    if steps_res and len(steps_res) > 0:
                        steps = [step["step"] for step in steps_res[0]["steps"]]
                    
                    step_str = "\n".join([f"{i+1}. {s}" for i, s in enumerate(steps[:5])]) if steps else "Pas d'étapes détaillées."
                    response = f"Voici la recette de '{title}':\n{step_str}"
                else:
                    success = False
                    response = f"Désolé boss, je n'ai trouvé aucune recette pour '{recipe_query}'."
            except Exception as e:
                success = False
                response = f"Erreur de recette : {e}"

        # 18. Speedtest / Internet Speed
        elif any(kw in command for kw in ["speedtest", "internet speed", "vitesse internet", "vitesse connexion"]):
            logs.append("Testing download speed via Cloudflare CDN...")
            try:
                start = time.time()
                res = requests.get("https://speed.cloudflare.com/__down?bytes=1048576", timeout=6)
                duration = time.time() - start
                if res.status_code == 200:
                    speed_mbps = (8.0 / duration)
                    response = f"Mesure de vitesse réussie : téléchargement à {speed_mbps:.2f} Mbps."
                else:
                    success = False
                    response = "Échec du test de débit réseau (statut incorrect)."
            except Exception as e:
                success = False
                response = f"Erreur lors du test de vitesse : {e}"

        else:
            success = False
            response = "Command not recognized by Automation Agent."
            logs.append("No matching action inside AutomationAgent.")

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
