import requests
import json
import os

def test_google_translate():
    print("--- Testing Google Translate API ---")
    url = "https://translate.googleapis.com/translate_a/single"
    params = {
        "client": "gtx",
        "sl": "fr",
        "tl": "en",
        "dt": "t",
        "q": "Bonjour tout le monde"
    }
    try:
        response = requests.get(url, params=params, timeout=5)
        if response.status_code == 200:
            result = response.json()
            translated = result[0][0][0]
            print(f"Success! Translated 'Bonjour tout le monde' -> '{translated}'")
            return True
        else:
            print(f"Failed with status code: {response.status_code}")
            return False
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_groq_api():
    print("\n--- Testing Groq API Key ---")
    # Retrieve the key from environment or use the hardcoded one from run.py
    groq_key = os.getenv("GROQ_API_KEY") or ""
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {groq_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        "messages": [{"role": "user", "content": "Hello, answer in French with one short phrase."}],
        "max_tokens": 50
    }
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=5)
        if response.status_code == 200:
            res_data = response.json()
            reply = res_data["choices"][0]["message"]["content"]
            print(f"Success! Groq replied: '{reply}'")
            return True
        else:
            print(f"Failed with status code: {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    print("Starting API diagnostic checks...")
    translate_ok = test_google_translate()
    groq_ok = test_groq_api()
    print("\n--- Summary ---")
    print(f"Google Translate: {'OK' if translate_ok else 'FAILED'}")
    print(f"Groq API: {'OK' if groq_ok else 'FAILED'}")
