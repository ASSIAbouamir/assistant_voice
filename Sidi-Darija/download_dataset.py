import os
import csv
import subprocess
import sys

# Ensure Sidi-Darija directory is the active workspace for file paths
workspace_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(workspace_dir)

# Ensure dependencies are installed
try:
    from datasets import load_dataset
except ImportError:
    print("Installing Hugging Face datasets library and sound utilities...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "datasets", "soundfile", "librosa"])
    from datasets import load_dataset

try:
    import soundfile as sf
    import librosa
except ImportError:
    print("Installing soundfile and librosa...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "soundfile", "librosa"])
    import soundfile as sf
    import librosa

print("Loading 'BrunoHays/DVOICEv2.0-Darija' from Hugging Face...")
try:
    dataset = load_dataset("BrunoHays/DVOICEv2.0-Darija", split="train")
except Exception as e:
    print(f"Error loading dataset: {e}")
    sys.exit(1)

total_items = len(dataset)
print(f"Dataset loaded. Total items: {total_items}")

wavs_dir = os.path.abspath("wavs")
os.makedirs(wavs_dir, exist_ok=True)

metadata_path = os.path.abspath("metadata.csv")

# Open metadata file in append mode to keep existing lines if any
with open(metadata_path, "a", encoding="utf-8", newline="") as f:
    writer = csv.writer(f, delimiter="|")
    
    # We target 1500 items for robust fine-tuning
    limit = min(1500, total_items)
    print(f"Extracting and resampling {limit} audio files to 22050Hz Mono (WAV)...")
    
    for idx in range(limit):
        item = dataset[idx]
        text = item.get("sentence", "").strip()
        audio_data = item.get("audio")
        
        if not text or not audio_data:
            continue
            
        filename = f"dvoice_{idx:04d}"
        target_wav_path = os.path.join(wavs_dir, f"{filename}.wav")
        
        try:
            # Extract raw audio array and original sampling rate
            y = audio_data["array"]
            sr = audio_data["sampling_rate"]
            
            # Resample to exactly 22050 Hz using librosa
            if sr != 22050:
                y = librosa.resample(y, orig_sr=sr, target_sr=22050)
                
            # Save as 16-bit Mono PCM WAV
            sf.write(target_wav_path, y, 22050, subtype='PCM_16')
            
            # Append transcription mapping to metadata.csv
            writer.writerow([filename, text, "sidi"])
            
            if (idx + 1) % 50 == 0:
                print(f"Processed {idx + 1}/{limit} files...")
        except Exception as e:
            print(f"[Item {idx}] Skip due to error: {e}")
            continue

print("\n=== Dataset preparation completed! ===")
print(f"1. Transcriptions added to: {metadata_path}")
print(f"2. Resampled 22050Hz WAV audio files saved under: {wavs_dir}")
print("Your dataset is now fully populated and ready for training!")
