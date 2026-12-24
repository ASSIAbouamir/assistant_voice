import os
import re
import json
import base64
import time
import datetime
import cv2
import requests
import pyautogui
from core.orchestrator import BaseAgent
from core.vision_tools import VisionTools
from core.event_bus import global_event_bus

GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")

class VisionAgent(BaseAgent):
    """
    Guardian AI Vision & Camera Agent.
    Allows capturing desktop screenshots, performing local OCR/descriptions,
    mapping coordinate clicks, and capturing webcam footage analyzed by Vision LLMs.
    """
    def __init__(self):
        super().__init__(
            name="VisionAgent",
            description="Captures screen, performs OCR, maps relative coordinates for click events, and captures/analyzes webcam footage."
        )
        self.vision_model = None
        self._detect_vision_model()

    def _detect_vision_model(self):
        """Checks for vision-capable models in Ollama."""
        self.vision_model = None
        print("[VisionAgent] Ollama vision disabled. Using Groq Vision only.")

    def can_handle(self, command: str) -> bool:
        command = command.lower()
        keywords = [
            "summarize screen", "what is on the screen", "describe screen",
            "look at screen", "click on coordinates", "click on the button",
            "click on", "webcam", "camera", "capture picture", "see in the camera"
        ]
        return any(kw in command for kw in keywords)

    def execute(self, command: str, context: dict = None) -> dict:
        command = command.lower().strip()
        logs = []
        response = ""
        success = True

        # 1. Webcam Frame Capturing & Description
        if any(kw in command for kw in ["webcam", "camera", "capture picture", "see in the camera"]):
            logs.append("Initializing webcam capture via OpenCV...")
            try:
                # Capture frame from default camera
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    raise Exception("Could not open webcam device index 0. Make sure it is connected.")
                
                # Allow camera to warm up (adjust lighting)
                time.sleep(0.5)
                ret, frame = cap.read()
                cap.release()
                
                if not ret:
                    raise Exception("Failed to read image frame from webcam device.")
                
                # Save to temporary folder
                os.makedirs("webcam_captures", exist_ok=True)
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                img_path = f"webcam_captures/webcam_{timestamp}.jpg"
                cv2.imwrite(img_path, frame)
                logs.append(f"Webcam snapshot saved: {img_path}")
                
                # Encode to base64 for LLM API ingestion
                with open(img_path, "rb") as image_file:
                    img_bytes = image_file.read()
                img_base64 = base64.b64encode(img_bytes).decode('utf-8')
                
                # Use local Ollama Vision or fall back to Groq Vision API
                if self.vision_model:
                    logs.append(f"Querying local vision model '{self.vision_model}' for webcam description...")
                    prompt = "Describe what you see in this webcam capture in French. Keep it concise."
                    res = VisionTools.query_local_vision(prompt, img_base64, self.vision_model)
                    if res.get("success"):
                        response = f"J'ai pris une photo webcam. Analyse : {res.get('output')}"
                    else:
                        response = f"Photo webcam enregistrée à {img_path}, mais l'analyse locale a échoué: {res.get('error')}"
                else:
                    # Fallback to online Groq Vision
                    groq_key = os.getenv("GROQ_API_KEY") or ""
                    if groq_key:
                        logs.append(f"Sending webcam capture to Groq Vision API ({GROQ_VISION_MODEL})...")
                        url = "https://api.groq.com/openai/v1/chat/completions"
                        headers = {
                            "Authorization": f"Bearer {groq_key}",
                            "Content-Type": "application/json"
                        }
                        payload = {
                            "model": GROQ_VISION_MODEL,
                            "messages": [
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": "Describe what is visible in this webcam capture in French. Be concise and friendly (2-3 sentences)."},
                                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}}
                                    ]
                                }
                            ],
                            "temperature": 0.5,
                            "max_tokens": 1150
                        }
                        response_api = requests.post(url, headers=headers, json=payload, timeout=8)
                        if response_api.status_code == 200:
                            content = response_api.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                            response = f"J'ai pris une photo avec votre webcam. Voici ce que je vois : {content}"
                        else:
                            raise Exception(f"Groq API returned HTTP {response_api.status_code}")
                    else:
                        response = f"Photo webcam enregistrée avec succès à '{img_path}'. (Aucun modèle de vision disponible pour l'analyse)."
            except Exception as e:
                success = False
                response = f"Could not execute webcam capture: {str(e)}"
                logs.append(f"Webcam capture crash: {str(e)}")
            
            return {"success": success, "response": response, "logs": logs}

        # 2. Capture Desktop Screenshot
        logs.append("Taking desktop screenshot...")
        try:
            img_bytes = VisionTools.capture_screen()
            img_base64 = VisionTools.encode_image_base64(img_bytes)
            logs.append("Screenshot captured.")
            global_event_bus.publish("vision.screen_captured", {"size_bytes": len(img_bytes)})
        except Exception as e:
            success = False
            response = "I couldn't capture the screen. Please check system permissions."
            logs.append(f"Screenshot capture failed: {str(e)}")
            return {"success": success, "response": response, "logs": logs}

        # 3. Coordinate Click Simulation
        if "click" in command:
            target_element = command.replace("click on coordinates", "").replace("click on the button", "").replace("click on", "").strip()
            if not target_element:
                target_element = "center"

            # Check if vision model is offline (which is always true for Ollama now)
            if not self.vision_model:
                groq_key = os.getenv("GROQ_API_KEY") or ""
                if groq_key:
                    logs.append(f"Querying Groq Vision API for coordinates of: '{target_element}'...")
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {groq_key}",
                        "Content-Type": "application/json"
                    }
                    prompt = (
                        f"Identify the location of the element or text '{target_element}' on this screen.\n"
                        f"Provide its center coordinates as relative floats between 0.0 and 1.0 (where x=0.0 is left, x=1.0 is right, y=0.0 is top, y=1.0 is bottom).\n"
                        f"You MUST format your output strictly as a JSON object: {{\"x\": float, \"y\": float}}"
                    )
                    payload = {
                        "model": GROQ_VISION_MODEL,
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}}
                                ]
                            }
                        ],
                        "temperature": 0.1,
                        "max_tokens": 1150
                    }
                    try:
                        response_api = requests.post(url, headers=headers, json=payload, timeout=8)
                        if response_api.status_code == 200:
                            output_text = response_api.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                            output_text = re.sub(r"^```json\s*", "", output_text)
                            output_text = re.sub(r"\s*```$", "", output_text)
                            coords = json.loads(output_text)
                            x_rel = float(coords.get("x", 0.5))
                            y_rel = float(coords.get("y", 0.5))
                            w, h = pyautogui.size()
                            click_x = int(x_rel * w)
                            click_y = int(y_rel * h)
                            logs.append(f"Click location: ({click_x}, {click_y})")
                            pyautogui.moveTo(click_x, click_y, duration=0.8)
                            pyautogui.click()
                            response = f"I've clicked on '{target_element}' at coordinates ({click_x}, {click_y})."
                            return {"success": success, "response": response, "logs": logs}
                        else:
                            raise Exception(f"Groq API returned HTTP {response_api.status_code}")
                    except Exception as e_click:
                        logs.append(f"Groq Vision click failure: {e_click}")
                
                # Center click fallback
                w, h = pyautogui.size()
                pyautogui.moveTo(w // 2, h // 2, duration=0.8)
                pyautogui.click()
                response = "Vision model offline. Simulated click on screen center."
                return {"success": success, "response": response, "logs": logs}

            # Normal path (if vision model was somehow set)
            logs.append(f"Querying vision model '{self.vision_model}' for coordinates of: '{target_element}'...")
            prompt = (
                f"Identify the location of the element or text '{target_element}' on this screen.\n"
                f"Provide its center coordinates as relative floats between 0.0 and 1.0 (where x=0.0 is left, x=1.0 is right, y=0.0 is top, y=1.0 is bottom).\n"
                f"You MUST format your output strictly as a JSON object: {{\"x\": float, \"y\": float}}"
            )
            res = VisionTools.query_local_vision(prompt, img_base64, self.vision_model)
            
            if res.get("success"):
                try:
                    output_text = res["output"]
                    output_text = re.sub(r"^```json\s*", "", output_text)
                    output_text = re.sub(r"\s*```$", "", output_text)
                    coords = json.loads(output_text)
                    
                    x_rel = float(coords.get("x", 0.5))
                    y_rel = float(coords.get("y", 0.5))
                    
                    w, h = pyautogui.size()
                    click_x = int(x_rel * w)
                    click_y = int(y_rel * h)
                    
                    logs.append(f"Click location: ({click_x}, {click_y})")
                    pyautogui.moveTo(click_x, click_y, duration=0.8)
                    pyautogui.click()
                    
                    response = f"I've clicked on '{target_element}' at coordinates ({click_x}, {click_y})."
                    global_event_bus.publish("vision.element_clicked", {"target": target_element, "x": click_x, "y": click_y})
                except Exception as ex:
                    success = False
                    response = "I encountered an error parsing the coordinate output from the vision model."
                    logs.append(f"Coordinate parsing exception: {str(ex)}")
            else:
                success = False
                response = f"Vision model failed: {res.get('error')}"
                logs.append(f"Vision API error: {res.get('error')}")

        # 4. Describe Screen / OCR fallback
        else:
            if not self.vision_model:
                # Fallback to Groq Vision API
                groq_key = os.getenv("GROQ_API_KEY") or ""
                if groq_key:
                    logs.append(f"Sending screen capture to Groq Vision API ({GROQ_VISION_MODEL})...")
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {groq_key}",
                        "Content-Type": "application/json"
                    }
                    payload = {
                        "model": GROQ_VISION_MODEL,
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "Describe what is displayed on this desktop screen. List active applications, visible text, and visual layout details in a concise structure. Keep it in French (2-3 sentences)."},
                                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}}
                                ]
                            }
                        ],
                        "temperature": 0.5,
                        "max_tokens": 1150
                    }
                    try:
                        response_api = requests.post(url, headers=headers, json=payload, timeout=8)
                        if response_api.status_code == 200:
                            content_res = response_api.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                            response = f"Visual Screen Audit:\n{content_res}"
                            return {"success": success, "response": response, "logs": logs}
                        else:
                            raise Exception(f"Groq API returned HTTP {response_api.status_code}")
                    except Exception as e_desc:
                        logs.append(f"Groq Vision screen audit failure: {e_desc}")
                
                response = "I cannot analyze the screen because no Vision service is available."
                return {"success": False, "response": response, "logs": logs}

            # Normal path (if vision model was somehow set)
            logs.append(f"Sending screen audit request to '{self.vision_model}'...")
            prompt = (
                "Describe what is displayed on this desktop screen. List active applications, visible text, "
                "and visual layout details in a concise JSON structure: {\"description\": \"...\"}"
            )
            res = VisionTools.query_local_vision(prompt, img_base64, self.vision_model)
            if res.get("success"):
                try:
                    output_text = res["output"]
                    output_text = re.sub(r"^```json\s*", "", output_text)
                    output_text = re.sub(r"\s*```$", "", output_text)
                    data = json.loads(output_text)
                    desc = data.get("description", "No description generated.")
                    response = f"Visual Screen Audit:\n{desc}"
                except Exception:
                    response = f"Visual Screen Audit:\n{res.get('output')}"
            else:
                success = False
                response = f"Vision model failed: {res.get('error')}"

        return {
            "success": success,
            "response": response,
            "logs": logs
        }
