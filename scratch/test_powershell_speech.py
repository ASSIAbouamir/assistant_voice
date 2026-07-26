import subprocess

def speak_via_powershell(text: str):
    print(f"Speaking: '{text}'")
    # Command to find French voice and speak
    ps_command = f"""
    Add-Type -AssemblyName System.Speech;
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer;
    $voice = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like 'fr-*' }} | Select-Object -First 1;
    if ($voice) {{
        $synth.SelectVoice($voice.VoiceInfo.Name);
    }}
    $synth.Speak('{text}');
    """
    result = subprocess.run(["powershell", "-Command", ps_command], capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
    else:
        print("Speech completed successfully.")

speak_via_powershell("Bonjour boss. Ceci est un test de synthèse vocale locale hors ligne.")
