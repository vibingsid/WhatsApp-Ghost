import json
import os

CONFIG_FILE = "config.json"
HISTORY_FILE = "sent_history.log"
TEMPLATES_FILE = "templates.json"
SEGMENTS_FILE = "segments.json"

DEFAULT_CONFIG = {
    "speed": 5,
    "wait_min": 45,
    "wait_max": 90,
    "intensity": "Safe",
    "image_delay": 5,
    "browser": "system",
    "theme": "Dark",
    "shield_active": True,
    "warming_mode": True
}

DEFAULT_TEMPLATES = {
    "Festival Offer": "Namaste {Name}, is hafte hamare paas special festive offer hai. Aaj order karne par selected items par bonus value milegi. Reply karein: Hi",
    "New Arrival": "Hello {Name}, naye arrivals aa gaye hain. Agar aap updated catalog dekhna chahte hain to reply karein: Catalog",
    "Follow Up": "Hello {Name}, kal jo aapne interest dikhaya tha uske liye friendly follow-up bhej rahe hain. Agar aapko details chahiye to ek chhota sa reply bhej dein.",
    "Payment Reminder": "Namaste {Name}, aapke pending payment / confirmation ke liye gentle reminder. Agar payment ho gaya hai to kindly ignore, warna reply karke status share kar dein.",
    "Referral Push": "Hello {Name}, agar aapko hamari service pasand aaye to apne 1 dost ya family member ko refer kariye. Referral par special benefit available hai.",
    "Restock Alert": "Hi {Name}, jo item aapne poocha tha wo ab stock me hai. Agar reserve karwana ho to jaldi se reply karein."
}

def load_config():
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG
    with open(CONFIG_FILE, "r") as f:
        return {**DEFAULT_CONFIG, **json.load(f)}

def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

def is_duplicate(phone):
    if not os.path.exists(HISTORY_FILE):
        return False

    normalized = str(phone).strip()
    with open(HISTORY_FILE, "r") as f:
        return any(line.strip() == normalized for line in f)

def log_sent(phone):
    with open(HISTORY_FILE, "a") as f:
        f.write(f"{phone}\n")

def load_templates():
    if not os.path.exists(TEMPLATES_FILE):
        return {**DEFAULT_TEMPLATES, "Default": "Hello {Name}!"}
    with open(TEMPLATES_FILE, "r") as f:
        return {**DEFAULT_TEMPLATES, **json.load(f)}

def save_templates(templates):
    with open(TEMPLATES_FILE, "w") as f:
        json.dump(templates, f, indent=4)


def load_segments():
    if not os.path.exists(SEGMENTS_FILE):
        return {}
    with open(SEGMENTS_FILE, "r") as f:
        return json.load(f)


def save_segments(segments):
    with open(SEGMENTS_FILE, "w") as f:
        json.dump(segments, f, indent=4)
