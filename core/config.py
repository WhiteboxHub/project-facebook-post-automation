import json
import os
from dotenv import load_dotenv

# Try loading from .env/cred.env in root directory
root_cred = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cred.env"))
if os.path.exists(root_cred):
    load_dotenv(root_cred)
else:
    load_dotenv(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")))

FACEBOOK_EMAIL = os.getenv("FACEBOOK_EMAIL")
FACEBOOK_PASSWORD = os.getenv("FACEBOOK_PASSWORD")

# Parse info.json if it exists (in core/ directory)
info_config = {}
info_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "info.json"))
if os.path.exists(info_path):
    try:
        with open(info_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            # Try parsing as standard single JSON object or array of objects
            try:
                parsed_data = json.loads(content)
                if isinstance(parsed_data, list):
                    info_config = {}
                    for item in parsed_data:
                        if isinstance(item, dict):
                            info_config.update(item)
                elif isinstance(parsed_data, dict):
                    info_config = parsed_data
                else:
                    info_config = {}
            except json.JSONDecodeError:
                # Try parsing as JSON lines (one valid JSON object per line)
                info_config = {}
                for line in content.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if isinstance(data, dict):
                            info_config.update(data)
                    except Exception:
                        pass
    except Exception as e:
        print(f"Error reading or parsing info.json: {e}")

# Helper to get config from info_config, environment variables, or default values
def get_config_val(key, default_val):
    if key in info_config:
        return info_config[key]
    val = os.getenv(key)
    if val is not None:
        return val
    return default_val

# Resolve configurations
keywords_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "groups", "keywords.json"))
KEYWORDS_TO_JOIN = []
if os.path.exists(keywords_path):
    try:
        with open(keywords_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                KEYWORDS_TO_JOIN = [str(k).strip() for k in data if str(k).strip()]
            elif isinstance(data, dict):
                raw_k = data.get("keywords") or data.get("KEYWORDS_TO_JOIN")
                if isinstance(raw_k, list):
                    KEYWORDS_TO_JOIN = [str(k).strip() for k in raw_k if str(k).strip()]
                elif raw_k:
                    KEYWORDS_TO_JOIN = [k.strip() for k in str(raw_k).split(",") if k.strip()]
    except Exception as e:
        print(f"Error reading keywords.json: {e}")

if not KEYWORDS_TO_JOIN:
    raw_keywords = get_config_val("KEYWORDS_TO_JOIN", "")
    if isinstance(raw_keywords, list):
        KEYWORDS_TO_JOIN = raw_keywords
    else:
        KEYWORDS_TO_JOIN = [k.strip() for k in str(raw_keywords).split(",") if k.strip()]

raw_post_profile = get_config_val("POST_TO_PROFILE", "True")
if isinstance(raw_post_profile, bool):
    POST_TO_PROFILE = raw_post_profile
else:
    POST_TO_PROFILE = str(raw_post_profile).lower() == "true"

MEDIA_PATH = str(get_config_val("MEDIA_PATH", "")).strip().strip('\'"')
DEFAULT_POST_TEXT = str(get_config_val("DEFAULT_POST_TEXT", "Automated post for training and placement updates.")).strip()

PROFILE_MEDIA_PATH = str(get_config_val("PROFILE_MEDIA_PATH", MEDIA_PATH)).strip().strip('\'"')
PROFILE_POST_TEXT = str(get_config_val("PROFILE_POST_TEXT", DEFAULT_POST_TEXT)).strip()

GROUP_MEDIA_PATH = str(get_config_val("GROUP_MEDIA_PATH", MEDIA_PATH)).strip().strip('\'"')
GROUP_POST_TEXT = str(get_config_val("GROUP_POST_TEXT", DEFAULT_POST_TEXT)).strip()

import random
try:
    MAX_GROUPS_TO_JOIN = int(get_config_val("MAX_GROUPS_TO_JOIN", str(random.randint(8, 10))))
except (ValueError, TypeError):
    MAX_GROUPS_TO_JOIN = random.randint(8, 10)

try:
    MAX_GROUPS_TO_POST = int(get_config_val("MAX_GROUPS_TO_POST", str(random.randint(25, 30))))
except (ValueError, TypeError):
    MAX_GROUPS_TO_POST = random.randint(25, 30)

try:
    POST_DELAY_MIN = int(get_config_val("POST_DELAY_MIN", "45"))
except (ValueError, TypeError):
    POST_DELAY_MIN = 45

try:
    POST_DELAY_MAX = int(get_config_val("POST_DELAY_MAX", "90"))
except (ValueError, TypeError):
    POST_DELAY_MAX = 90

config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "groups", "groups_config.json"))
GROUPS = []
if os.path.exists(config_path):
    with open(config_path, "r", encoding="utf-8") as f:
        GROUPS = json.load(f)

# SMTP Config for email notifications
SMTP_SERVER = get_config_val("SMTP_SERVER", "smtp.gmail.com")
try:
    SMTP_PORT = int(get_config_val("SMTP_PORT", "587"))
except Exception:
    SMTP_PORT = 587
SMTP_SENDER_EMAIL = get_config_val("SMTP_SENDER_EMAIL", "")
SMTP_SENDER_PASSWORD = get_config_val("SMTP_SENDER_PASSWORD", "")
SMTP_RECIPIENT_EMAIL = get_config_val("SMTP_RECIPIENT_EMAIL", "")
