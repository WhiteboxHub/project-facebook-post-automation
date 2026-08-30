from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
import os
import json
import random
import time
import undetected_chromedriver as uc

# Resolve selectors path relative to core folder
selectors_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "selectors.json"))
SELECTORS = {}
if os.path.exists(selectors_path):
    try:
        with open(selectors_path, "r", encoding="utf-8") as f:
            SELECTORS = json.load(f)
    except Exception as e:
        print(f"Error loading selectors.json: {e}")

def get_selector(key):
    return SELECTORS.get(key)

class any_element_to_be_visible:
    def __init__(self, xpaths):
        self.xpaths = xpaths if isinstance(xpaths, list) else [xpaths]

    def __call__(self, driver):
        for xpath in self.xpaths:
            try:
                elements = driver.find_elements(By.XPATH, xpath)
                for element in elements:
                    if element.is_displayed():
                        return element
            except Exception:
                pass
        return False

class any_element_to_be_clickable:
    def __init__(self, xpaths):
        self.xpaths = xpaths if isinstance(xpaths, list) else [xpaths]

    def __call__(self, driver):
        for xpath in self.xpaths:
            try:
                elements = driver.find_elements(By.XPATH, xpath)
                for element in elements:
                    if element.is_displayed() and element.is_enabled():
                        return element
            except Exception:
                pass
        return False

def get_chrome_major_version():
    try:
        import winreg
        for hkey in [winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE]:
            for subkey in [r"Software\Google\Chrome\BLBeacon", r"SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Google Chrome"]:
                try:
                    key = winreg.OpenKey(hkey, subkey)
                    for val_name in ["version", "DisplayVersion"]:
                        try:
                            version, _ = winreg.QueryValueEx(key, val_name)
                            if version:
                                return int(version.split(".")[0])
                        except Exception:
                            pass
                except Exception:
                    pass
    except Exception:
        pass
    return None

def clear_chrome_profile_locks(profile_dir):
    if not os.path.exists(profile_dir):
        return
    import glob
    lock_patterns = [
        os.path.join(profile_dir, "SingletonLock"),
        os.path.join(profile_dir, "*lock*"),
        os.path.join(profile_dir, "Default", "*lock*")
    ]
    for pattern in lock_patterns:
        for lock_file in glob.glob(pattern):
            try:
                if os.path.exists(lock_file):
                    os.remove(lock_file)
            except Exception:
                pass

class BasePoster:
    def wait_for_element(self, selectors, timeout=15, condition="visible"):
        """
        Wait explicitly for any of the given selectors to meet the condition.
        Returns the first matching WebElement, or raises TimeoutException if none are found.
        """
        if not selectors:
            raise ValueError("Selectors list/string cannot be empty")
        wait = WebDriverWait(self.driver, timeout)
        if condition == "clickable":
            return wait.until(any_element_to_be_clickable(selectors))
        elif condition == "presence":
            class any_element_to_be_present:
                def __init__(self, xpaths):
                    self.xpaths = xpaths if isinstance(xpaths, list) else [xpaths]
                def __call__(self, driver):
                    for xpath in self.xpaths:
                        try:
                            elements = driver.find_elements(By.XPATH, xpath)
                            if elements:
                                return elements[0]
                        except Exception:
                            pass
                    return False
            return wait.until(any_element_to_be_present(selectors))
        else:
            return wait.until(any_element_to_be_visible(selectors))

    def __init__(self, email, password, headless=False):
        self.email = email
        self.password = password

        # Check if Facebook email changed from the last run to reset Chrome session cookies
        # Resolve session file relative to core folder
        session_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "session_info.json"))
        email_changed = False
        if os.path.exists(session_file):
            try:
                with open(session_file, "r", encoding="utf-8") as f:
                    session_data = json.load(f)
                    if session_data.get("last_email") != email:
                        email_changed = True
            except Exception:
                pass
        else:
            if email:
                email_changed = True

        # Store profile_dir in Local AppData
        local_app_data = os.environ.get('LOCALAPPDATA')
        if local_app_data:
            profile_dir = os.path.abspath(os.path.join(local_app_data, "FacebookPostAutomation", "chrome_profile"))
        else:
            profile_dir = os.path.abspath(os.path.join(os.path.expanduser("~"), ".facebook_post_automation_profile"))

        # Import log here to avoid circular imports
        from core.utils import log
        if email_changed and os.path.exists(profile_dir):
            log("Configured Facebook email changed. Clearing persistent Chrome profile to switch accounts...")
            import shutil
            shutil.rmtree(profile_dir, ignore_errors=True)
            
        if email:
            try:
                with open(session_file, "w", encoding="utf-8") as f:
                    json.dump({"last_email": email}, f)
            except Exception:
                pass

        options = uc.ChromeOptions()
        if headless:
            options.add_argument("--headless")
        
        # Enhanced anti-detection measures
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-infobars")
 
        # Use Chrome's native user-agent to ensure cookie persistence and avoid detection fingerprint mismatches
        pass
        
        clear_chrome_profile_locks(profile_dir)
        version_main = get_chrome_major_version()
        if version_main:
            self.driver = uc.Chrome(options=options, user_data_dir=profile_dir, version_main=version_main)
        else:
            self.driver = uc.Chrome(options=options, user_data_dir=profile_dir)
        self.wait = WebDriverWait(self.driver, 30)

    def type_like_human(self, element, text):
        """Type text with random delays between keystrokes"""
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.15))

    def simulate_human_behavior(self):
        """Simulate human-like behavior with random mouse movements and scrolling"""
        # Import log here to avoid circular imports
        from core.utils import log
        from core.utils import human_delay
        try:
            scroll_amount = random.randint(100, 300)
            self.driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
            human_delay(0.5, 1)
        except Exception as e:
            log(f"Error in human behavior simulation: {str(e)}")

    def check_for_spam_block(self):
        """Checks if a spam limit warning is currently visible on the screen."""
        spam_phrases = [
            "limit how often",
            "protect the community",
            "community standards",
            "try again later"
        ]
        for phrase in spam_phrases:
            try:
                xpath = f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{phrase.lower()}')]"
                elements = self.driver.find_elements(By.XPATH, xpath)
                for el in elements:
                    if el.is_displayed():
                        return True, el.text.strip()
            except Exception:
                pass
        return False, None

    def find_and_type_post_message(self, message):
        """Finds the post textbox element and types message, handles stale element references with retries."""
        from core.utils import log, human_delay
        post_input_selectors = get_selector("post_input_box")
        post_input = None
        for attempt in range(3):
            try:
                try:
                    post_input = self.wait_for_element(post_input_selectors, timeout=8, condition="clickable")
                except Exception:
                    post_input = self.wait_for_element(get_selector("group_dialog_post_textbox_fallback"), timeout=5, condition="clickable")
                
                # Check if visible and interactable, then focus/click and type
                self.driver.execute_script("arguments[0].focus();", post_input)
                try:
                    post_input.click()
                except Exception:
                    pass
                
                # Perform the human typing
                self.type_like_human(post_input, message)
                log("Typed post message successfully.")
                return post_input
            except Exception as e:
                # Catch stale or common element exceptions and retry
                if ("stale" in str(e).lower() or "not interactable" in str(e).lower()) and attempt < 2:
                    log(f"Textbox element stale or not interactable: {str(e)}. Retrying selection...")
                    human_delay(1, 2)
                    post_input = None
                    continue
                else:
                    raise Exception(f"Failed to find or type in textbox: {str(e)}")

    def is_session_active(self):
        """Checks if the webdriver browser session is still open and active."""
        try:
            _ = self.driver.window_handles
            return True
        except Exception:
            return False

    def close(self):
        from core.utils import log
        try:
            self.driver.quit()
            log("Browser closed successfully.")
        except Exception as e:
            log(f"Error while closing browser: {str(e)}")
