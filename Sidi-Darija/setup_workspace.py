import os
import csv

# 1. Create Sidi-Darija workspace directory structure
workspace_dir = os.path.abspath("Sidi-Darija")
wavs_dir = os.path.join(workspace_dir, "wavs")
os.makedirs(wavs_dir, exist_ok=True)

# 2. Define common Darija sentences in Arabic script for metadata.csv
# (Arabic script is required by espeak phonemizer for Arabic-language TTS training)
sentences = [
    ("001", "لا باس عليك، كي داير اليوم؟"),
    ("002", "شنو بغيتي ندير دابا؟"),
    ("003", "صافي، هاني كملت الخدمة ديالي."),
    ("004", "الصوت تزاد مزيان."),
    ("005", "الصوت تنقص شوية."),
    ("006", "فين غادي نمشيو اليوم؟"),
    ("007", "هاد الخدمة زوينة بزاف."),
    ("008", "كلشي واجد وخدام مزيان."),
    ("009", "صباح الخير الشاف، كي داير؟"),
    ("010", "شكرا بزاف على المعاونة ديالك."),
    ("011", "سد هاد الوينداو عافاك."),
    ("012", "حل الكاميرا باش نصور."),
    ("013", "البيسي خدام طوب وكلشي مزيان."),
    ("014", "أنا هنا ديما باش نعاونك الشاف."),
    ("015", "تصبح على خير، نتلاقاو غدا."),
    ("016", "واش بغيتي نحلو جوجل كروم؟"),
    ("017", "الخدمة ديالي ساهلة وزوينة."),
    ("018", "زيد ف الصوت شوية عافاك."),
    ("019", "نقص من الصوت راه مجهد."),
    ("020", "تحل الدوسي ديال الدوكيمو."),
    ("021", "دير مود الراحة باش نرتاحو شوية."),
    ("022", "خدمة مركزة خدامة دابا."),
    ("023", "أنا واجد ومستعد لأي حاجة."),
    ("024", "البيسي غادي يطفا على عشرة ثواني."),
    ("025", "كوارديان إي آي ديما معاك.")
]

metadata_path = os.path.join(workspace_dir, "metadata.csv")
with open(metadata_path, "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f, delimiter="|")
    for filename, text in sentences:
        writer.writerow([filename, text, "sidi"])

# 3. Create train_config.json config file
import json
config_data = {
    "phoneme_type": "espeak",
    "language": "ar",
    "speaker_id": "sidi",
    "batch_size": 8,
    "num_epochs": 800,
    "learning_rate": 0.0005,
    "checkpoint": "en-us-lessac-medium"
}

config_path = os.path.join(workspace_dir, "train_config.json")
with open(config_path, "w", encoding="utf-8") as f:
    json.dump(config_data, f, indent=2)

print("Sidi-Darija workspace setup completed successfully!")
print(f"Created workspace folder: {workspace_dir}")
print(f"Generated train_config.json at: {config_path}")
print(f"Generated metadata.csv at: {metadata_path}")
print(f"Empty wavs/ folder created at: {wavs_dir}")
