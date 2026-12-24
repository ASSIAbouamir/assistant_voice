import os
import requests
import json

groq_key = os.getenv("GROQ_API_KEY") or ""

print("Testing Groq Chat API with Llama-3...")
url = "https://api.groq.com/openai/v1/chat/completions"
headers = {
    "Authorization": f"Bearer {groq_key}",
    "Content-Type": "application/json"
}
payload = {
    "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    "messages": [
        {"role": "system", "content": "You are a helpful assistant. Speak French."},
        {"role": "user", "content": "Raconte moi une blague très courte."}
    ],
    "temperature": 0.7,
    "max_tokens": 100
}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=10)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print("Success! Response content:")
        print(data.get("choices", [{}])[0].get("message", {}).get("content", ""))
    else:
        print(f"Failed! Error: {response.text}")
except Exception as e:
    print(f"Exception raised: {e}")
