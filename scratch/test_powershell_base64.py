import base64
import subprocess

def speak_via_powershell_base64(text: str):
    print(f"Testing Base64 speech for: '{text}'")
    # Base64 encode the string in python
    encoded_text = base64.b64encode(text.encode("utf-8")).decode("ascii")
    
    # PowerShell command to decode base64 and speak
    ps_command = f"""
    Add-Type -AssemblyName System.Speech;
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer;
    $voice = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like 'fr-*' }} | Select-Object -First 1;
    if ($voice) {{
        $synth.SelectVoice($voice.VoiceInfo.Name);
    }}
    $bytes = [System.Convert]::FromBase64String('{encoded_text}');
    $decodedText = [System.Text.Encoding]::UTF8.GetString($bytes);
    $synth.Speak($decodedText);
    """
    
    result = subprocess.run(["powershell", "-Command", ps_command], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"PowerShell Error code {result.returncode}: {result.stderr}")
    else:
        print("Success!")

speak_via_powershell_base64("Bonjour boss, ce test de voix hors ligne par base 64 fonctionne parfaitement.")
