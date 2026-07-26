import io
import base64
import requests
from PIL import ImageGrab

class VisionTools:
    """
    Utility helper class for screen capture and encoding screenshots
    for local Ollama Vision models.
    """
    @staticmethod
    def capture_screen() -> bytes:
        """Captures the active screen and returns bytes of PNG image."""
        screenshot = ImageGrab.grab()
        img_byte_arr = io.BytesIO()
        screenshot.save(img_byte_arr, format='PNG')
        return img_byte_arr.getvalue()

    @staticmethod
    def encode_image_base64(image_bytes: bytes) -> str:
        """Converts raw image bytes to base64 string."""
        return base64.b64encode(image_bytes).decode('utf-8')

    @staticmethod
    def query_local_vision(prompt: str, image_base64: str, model_name: str) -> dict:
        """
        Sends base64 image and prompt to the local Ollama Vision endpoint.
        Returns the JSON response.
        """
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": model_name,
            "prompt": prompt,
            "images": [image_base64],
            "format": "json",
            "stream": False,
            "options": {
                "temperature": 0.1
            }
        }
        
        try:
            response = requests.post(url, json=payload, timeout=8.0)
            if response.status_code == 200:
                result_text = response.json().get("response", "").strip()
                return {"success": True, "output": result_text}
            return {"success": False, "error": f"HTTP Error {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
