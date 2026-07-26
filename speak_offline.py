import os
import time
import ctypes
from gtts import gTTS
import sys

def main():
    if len(sys.argv) < 2:
        return
        
    text = sys.argv[1]
    if not text.strip():
        return

    # Use absolute path for the temporary MP3 file to prevent MCI path parsing errors
    audio_path = os.path.abspath("temp_hybrid.mp3")
    
    # Try to delete if left over
    if os.path.exists(audio_path):
        try:
            os.remove(audio_path)
        except:
            pass

    try:
        # 1. Try to generate a natural human voice using Google TTS (requires internet)
        tts = gTTS(text=text, lang='fr', slow=False)
        tts.save(audio_path)
        
        # 2. Play the MP3 using native Windows MCI (ctypes)
        winmm = ctypes.windll.winmm
        
        # Open command
        open_cmd = f'open "{audio_path}" type mpegvideo alias temp_audio'
        r_open = winmm.mciSendStringW(open_cmd, None, 0, 0)
        
        if r_open == 0:
            winmm.mciSendStringW('play temp_audio wait', None, 0, 0)
            winmm.mciSendStringW('close temp_audio', None, 0, 0)
            
            # Clean up
            if os.path.exists(audio_path):
                os.remove(audio_path)
            print("[Speech System] Success using humanoid gTTS voice.")
            return
        else:
            raise Exception("MCI open failed")
            
    except Exception as e:
        # Fallback to local offline PowerShell SAPI5 voice (works 100% offline, but robotic)
        print(f"[Speech System] gTTS/MCI failed ({e}). Falling back to local robotic voice...", file=sys.stderr)
        if os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except:
                pass
                
        import subprocess
        import base64
        try:
            encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
            ps_command = f"""
            Add-Type -AssemblyName System.Speech;
            $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer;
            $voice = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like 'fr-*' }} | Select-Object -First 1;
            if ($voice) {{
                $synth.SelectVoice($voice.VoiceInfo.Name);
            }}
            $bytes = [System.Convert]::FromBase64String('{encoded}');
            $decodedText = [System.Text.Encoding]::UTF8.GetString($bytes);
            $synth.Speak($decodedText);
            """
            subprocess.run(["powershell", "-Command", ps_command], capture_output=True)
            print("[Speech System] Local offline speaker fallback completed.")
        except Exception as pe:
            print(f"[Speech System] Fallback speaker failed: {pe}", file=sys.stderr)

if __name__ == "__main__":
    main()
