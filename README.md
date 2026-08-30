# Facebook Automation Tool

A professional, modular Python script utilizing Selenium to automate Facebook operations such as searching & joining groups, posting text/media updates to groups, and posting text/media updates to your personal profile page.

Designed with robust anti-bot measures, human emulation, HTML execution reports, and automated SMTP email notification alerts.

---

## Key Features

*   **Robust Explicit Waits:** Implements dynamic expected conditions (`any_element_to_be_visible`/`clickable`) to poll the UI, eliminating static sleep timeouts and raising reliability.
*   **Human Emulation:** Performs random human-like keystroke delays (0.05s to 0.15s) and scroll behaviors to avoid security bans.
*   **Anti-Bot Footprint Bypass:** Configures Chrome user profiles, overrides `navigator.webdriver` footprint, and randomizes User-Agent headers.
*   **Execution Logs & Email Reports:** Generates structured logs in `core/report.json` and automatically sends detailed HTML emails detailing posting success/failure statistics.
*   **Automated Group Synchronization:** Automatically crawls and synchronizes all joined groups from your Facebook account, updating `groups_config.json` before starting posting.
*   **24-Hour Duplicate Post Prevention:** Scans historical execution logs to automatically filter out and skip groups successfully posted to within the last 24 hours.
*   **Facebook Limit Protection:** Terminates posting execution immediately if Facebook rate limits or spam blocks are detected, or if 3 consecutive posting failures occur, protecting your account from bans and delivering the execution report.
*   **100% Mock Unit Tested:** Includes 24 standalone unit tests validating expected conditions, profile logging, group joining, posting, session check scenarios, group synchronization, and 24-hour duplication filtering.

---

## Reorganized Project Structure

The project has been refactored into a highly clean, root-level package architecture:

```text
project-facebook-post-automation/
├── core/                           # Shared system base, configs, and utilities
│   ├── base_poster.py              # Webdriver engine setup & wait helpers
│   ├── facebook_poster.py          # Mixin composition interface
│   ├── config.py                   # Environment & JSON configuration loader
│   ├── utils.py                    # Delay, file validation, and logging utilities
│   ├── reporter.py                 # HTML Email formatting and logging reports
│   ├── info.json                   # General post media & timing adjustments (ignored)
│   ├── info.json.example           # Template for post media & timing adjustments
│   ├── selectors.json              # Mapped Facebook UI element XPaths
│   └── report.json                 # Execution history database (ignored)
│
├── login/                          # Login actions
│   └── login_manager.py            # Login, verification check, and 2FA handlers
│
├── groups/                         # Group operations
│   ├── main.py                     # Main runner entry point for posting
│   ├── join_groups.py              # Main runner entry point for auto-joining
│   ├── group_poster.py             # Group posting module
│   ├── group_joiner.py             # Group auto-join module
│   ├── group_joiner_run.py         # Sub-runner for auto-joining
│   ├── run_posting.py              # Sub-runner for posting
│   ├── sync_groups.py              # Panel sync scraper for joined groups
│   ├── keywords.json               # Auto-join search keywords list
│   ├── groups_config.json          # Target Facebook group list (ignored)
│   └── groups_config.json.example  # Template for target Facebook group list
│
├── profile/                        # Timeline/Profile operations
│   └── profile_poster.py           # Timeline status & media updater
│
├── tests/                          # 24 mock-based unit tests
├── media/                          # Upload media assets (images, videos)
├── .env.example                    # Template file for environment credentials
├── .gitignore                      # Git ignore patterns for local files/virtual environments
└── requirements.txt                # System requirements installer
```

---

## Getting Started

### 1. Prerequisites
Ensure you have the following installed on your system:
*   [Google Chrome Browser](https://www.google.com/chrome/)
*   [Python 3.8+](https://www.python.org/downloads/) *(Ensure **"Add Python to PATH"** is checked)*

### 2. Installation
Clone the repository and install the dependencies:
```bash
git clone https://github.com/WhiteboxHub/facebook-post-automation.git
cd facebook-post-automation
pip install -r requirements.txt
```

### 3. Setup Configurations

#### A. Credentials (`.env`)
Copy `.env.example` to create a `.env` file in the project root and fill in your details:

```bash
# On Linux/macOS or Windows (PowerShell)
cp .env.example .env
```

The `.env` file contains the following configuration options:
```env
FACEBOOK_EMAIL=your_email@example.com
FACEBOOK_PASSWORD=your_password123

# OPTIONAL: Setup email notifications (e.g., using Gmail App Passwords)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_SENDER_EMAIL=sender_email@gmail.com
SMTP_SENDER_PASSWORD=app_password_here
SMTP_RECIPIENT_EMAIL=recipient_email@gmail.com
```

#### B. Posting Details (`core/info.json`)
Copy the example file to `core/info.json` and configure your post captions and media paths:

```bash
cp core/info.json.example core/info.json
```

The file contains the following options:
```json
[
  {"POST_TO_PROFILE": "True"},
  {"MAX_GROUPS_TO_POST": "25"},
  {"MAX_GROUPS_TO_JOIN": "3"},
  {"PROFILE_MEDIA_PATH": "media/profile_post.jpg"},
  {"PROFILE_POST_TEXT": "Artificial intelligence Machine Learning - Profile Update"},
  {"GROUP_MEDIA_PATH": "media/group_post.jpg"},
  {"GROUP_POST_TEXT": "Artificial intelligence Machine Learning - Group Flyer"}
]
```

#### C. Search Keywords (`groups/keywords.json`)
List terms to search and auto-join groups:
```json
[
  "AI ML",
  "React JS Jobs",
  "Python Developers"
]
```

#### D. Target Groups List (`groups/groups_config.json`)
Copy the example file to `groups/groups_config.json` (or run group synchronization to automatically sync your joined groups):

```bash
cp groups/groups_config.json.example groups/groups_config.json
```

The file contains your target group details:
```json
[
  {
    "name": "React Developers India",
    "url": "https://www.facebook.com/groups/reactdevindia"
  }
]
```

---

## Usage

### 🚀 Run Posting Automation
To log in, post to your profile timeline, and post across all listed target groups:
```bash
python groups/main.py
```

### 🔍 Run Group Auto-Joiner
To search Facebook groups using your keywords and auto-submit join requests:
```bash
python groups/join_groups.py
```

### 🔄 Run Group Synchronization
To scan your Facebook account for joined groups and automatically add missing ones to `groups/groups_config.json`:
```bash
python groups/sync_groups.py
```

> [!NOTE]
> **First-Time Security Checks:** During the initial run, Facebook may prompt for security CAPTCHAs or 2FA codes. The terminal will pause and prompt you. Simply complete the verification manually *once* in the open Chrome window and press **Enter** in the terminal to save your login session profile folder.

---

## Running Unit Tests

The test suite runs using mocks and does not open a real Chrome instance:
```bash
python -m unittest discover -s tests
```

---

## Contributors
*   whitebox-learning!