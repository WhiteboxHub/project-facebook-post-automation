from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
import os
import json
from webdriver_manager.chrome import ChromeDriverManager
from utils import human_delay, log
import random
import time

# Fallback defaults in case selectors.json is missing or corrupt

# Load selectors dynamically from selectors.json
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

class FacebookPoster:
    def __init__(self, email, password, headless=False):
        self.email = email
        self.password = password

        # Check if Facebook email changed from the last run to reset Chrome session cookies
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

        # Store profile_dir in Local AppData (outside of OneDrive/Desktop sync) to avoid file-locking conflicts
        local_app_data = os.environ.get('LOCALAPPDATA')
        if local_app_data:
            profile_dir = os.path.abspath(os.path.join(local_app_data, "FacebookPostAutomation", "chrome_profile"))
        else:
            profile_dir = os.path.abspath(os.path.join(os.path.expanduser("~"), ".facebook_post_automation_profile"))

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

        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless")
        
        # Enhanced anti-detection measures
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-infobars")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        # Use a persistent Chrome user data directory to save Facebook login session cookies
        options.add_argument(f"--user-data-dir={profile_dir}")
 
        # Add random user agent
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/93.0.4577.63 Safari/537.36"
        ]
        options.add_argument(f'user-agent={random.choice(user_agents)}')
        
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        self.wait = WebDriverWait(self.driver, 30)  # Increased timeout
        
        # Add random mouse movements and scrolling
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    def is_logged_in(self):
        """Check if user is already logged in by examining current URL and UI elements."""
        try:
            # If email input field is present and visible, user is NOT logged in
            email_fields = self.driver.find_elements(By.XPATH, get_selector("email_input"))
            for field in email_fields:
                if field.is_displayed():
                    return False
            
            # Check for common logged-in UI elements
            current_url = self.driver.current_url.lower()
            if "facebook.com" in current_url and "login" not in current_url and "checkpoint" not in current_url:
                logged_in_elements = self.driver.find_elements(
                    By.XPATH, 
                    get_selector("logged_in_elements")
                )
                if logged_in_elements:
                    return True
        except Exception:
            pass
        return False

    def wait_for_captcha(self):
        log("Checking login status...")
        try:
            time.sleep(4)
            if self.is_logged_in():
                log("Login appears successful.")
                return True
 
            log("Login verification/2FA may be required.")
            print("\n=======================================================")
            print("ACTION REQUIRED: Complete Facebook verification in the browser window.")
            print("Once logged in, press Enter here in the terminal to continue...")
            print("=======================================================\n")
            input()
            return True
        except Exception as e:
            log(f"Login verification error: {str(e)}")
            return False

    def login(self):
        try:
            log("Navigating to Facebook...")
            self.driver.get("https://www.facebook.com/")
            human_delay(3, 5)
            
            if self.is_logged_in():
                log("Already logged in to Facebook using saved profile session.")
                return
 
            # Check for cookie consent modal if present
            try:
                cookie_btns = self.driver.find_elements(By.XPATH, get_selector("cookie_buttons"))
                if cookie_btns:
                    cookie_btns[0].click()
                    human_delay(1, 2)
            except Exception:
                pass
 
            # Simulate human behavior
            self.simulate_human_behavior()
            
            # Wait up to 10 seconds for standard login fields or profile-based login screen to load
            has_clicked_continue = False
            has_clicked_use_another = False
            
            for _ in range(10):
                if self.is_logged_in():
                    log("Successfully logged in.")
                    return
                
                # If standard login fields are visible, break loop to fill them
                email_fields = self.driver.find_elements(By.XPATH, get_selector("email_input"))
                if email_fields and email_fields[0].is_displayed():
                    break
                
                # Check for the 'Continue' button on saved profile chooser
                if not has_clicked_continue:
                    continue_selectors = get_selector("continue_buttons")
                    continue_clicked = False
                    for sel in continue_selectors:
                        elements = self.driver.find_elements(By.XPATH, sel)
                        for el in elements:
                            if el.is_displayed():
                                log("Found saved profile 'Continue' button. Clicking it...")
                                try:
                                    el.click()
                                except Exception:
                                    self.driver.execute_script("arguments[0].click();", el)
                                continue_clicked = True
                                has_clicked_continue = True
                                human_delay(3, 4)
                                break
                        if continue_clicked:
                            break
                    
                    if continue_clicked:
                        continue
                
                # Check for other profile-based or device-based logins and try to click 'Use another account'
                if not has_clicked_use_another:
                    use_another_selectors = get_selector("use_another_profile_buttons")
                    clicked = False
                    for sel in use_another_selectors:
                        elements = self.driver.find_elements(By.XPATH, sel)
                        for el in elements:
                            if el.is_displayed():
                                log("Found device-based or saved profile login element. Clicking it...")
                                try:
                                    el.click()
                                except Exception:
                                    self.driver.execute_script("arguments[0].click();", el)
                                clicked = True
                                has_clicked_use_another = True
                                human_delay(3, 4)
                                break
                        if clicked:
                            break
                    
                    if clicked:
                        continue
                
                # If we see password field directly and it is visible, break and proceed to fill password
                pass_fields = self.driver.find_elements(By.XPATH, get_selector("password_input"))
                if pass_fields and pass_fields[0].is_displayed():
                    break
                time.sleep(1)
 
            # Fill email if present
            email_fields = self.driver.find_elements(By.XPATH, get_selector("email_input"))
            if email_fields and self.email and self.email != "your_email@example.com":
                log(f"Filling email: {self.email}")
                email_field = email_fields[0]
                email_field.clear()
                self.type_like_human(email_field, self.email)
                human_delay(1, 2)
            else:
                log("Email field not found or not required.")
                
            # Fill password if present
            password_fields = self.driver.find_elements(By.XPATH, get_selector("password_input"))
            if password_fields and self.password:
                log("Filling password...")
                password_field = password_fields[0]
                password_field.clear()
                self.type_like_human(password_field, self.password)
                human_delay(1, 2)
            else:
                log("Password field not found.")

            # Click login button if present
            login_buttons = self.driver.find_elements(By.XPATH, (
                "//button[@name='login' or @type='submit' or @id='loginbutton'] | "
                "//div[@role='button' and @name='login'] | "
                "//button[text()='Log in' or text()='Log In'] | "
                "//div[@role='button']//*[text()='Log in' or text()='Log In'] | "
                "//*[text()='Log in' or text()='Log In']"
            ))
            if login_buttons:
                log("Clicking login button...")
                try:
                    login_buttons[0].click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", login_buttons[0])
                human_delay(4, 6)

            # If not logged in after attempt (or if credentials were blank/default), prompt user
            if not self.is_logged_in():
                print("\n=======================================================")
                print("PLEASE LOG IN TO FACEBOOK IN THE OPEN CHROME WINDOW.")
                print("Once you are logged in, press ENTER here in the terminal to start posting...")
                print("=======================================================\n")
                input()
            
            log("Successfully logged in to Facebook.")
            human_delay(2, 4)
            
        except Exception as e:
            log(f"Login notice: {str(e)}")
            print("\n=======================================================")
            print("PLEASE LOG IN TO FACEBOOK IN THE CHROME WINDOW.")
            print("Press Enter here in the terminal AFTER you are logged in to start posting...")
            print("=======================================================\n")
            input()

    def type_like_human(self, element, text):
        """Type text with random delays between keystrokes"""
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.15))

    def simulate_human_behavior(self):
        """Simulate human-like behavior with random mouse movements and scrolling"""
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
        post_input_selectors = get_selector("post_input_box")
        post_input = None
        for attempt in range(3):
            try:
                for selector in post_input_selectors:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for el in elements:
                        if el.is_displayed():
                            post_input = el
                            break
                    if post_input:
                        break
                
                if not post_input:
                    # Fallback wait
                    post_input = self.wait.until(EC.presence_of_element_located((
                        By.XPATH, get_selector("group_dialog_post_textbox_fallback")
                    )))
                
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

    def follow_group(self, group_url):
        try:
            follow_buttons = self.driver.find_elements(By.XPATH, get_selector("follow_group_buttons"))
            if follow_buttons:
                follow_button = follow_buttons[0]
                if "Follow" in follow_button.get_attribute("aria-label"):
                    log("Following the group...")
                    follow_button.click()
                    human_delay(2, 4)
                    return True
            return False
        except Exception as e:
            return False

    def post_to_group(self, group_url, message, image_path=None):
        try:
            log(f"Navigating to group: {group_url}")
            self.driver.get(group_url)
            human_delay(4, 7)

            # Simulate human behavior
            self.simulate_human_behavior()

            # Ensure page body loaded
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            human_delay(2, 4)

            # Find and click write box
            write_box = None
            write_box_selectors = get_selector("group_write_box")

            for selector in write_box_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            write_box = element
                            break
                    if write_box:
                        break
                except Exception:
                    continue

            # Check if we are a member of the group. If there is a visible "Join" or "Join Group" button, we are not a member.
            join_buttons = self.driver.find_elements(By.XPATH, get_selector("group_join_check_buttons"))
            for btn in join_buttons:
                if btn.is_displayed():
                    raise Exception("Not a member of this group. Skipping post attempt.")

            if not write_box:
                raise Exception("Could not find group post write box. Verify you are a member of this group.")

            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", write_box)
            human_delay(1, 2)

            try:
                write_box.click()
            except Exception:
                try:
                    self.driver.execute_script("arguments[0].click();", write_box)
                except Exception:
                    ActionChains(self.driver).move_to_element(write_box).click().perform()

            human_delay(2, 3)

            # Type the post message (specifically locating the dialog textbox to avoid background comments)
            post_input = self.find_and_type_post_message(message)
            human_delay(2, 3)

            # Upload image if available
            if image_path and os.path.exists(image_path):
                try:
                    log(f"Attaching file: {image_path}")
                    
                    # Search for the file input directly first (this avoids opening the OS file explorer dialog)
                    file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                    if not file_inputs:
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    # If file input is not found, only then try clicking the Photo/Video button as fallback
                    if not file_inputs:
                        try:
                            photo_video_selectors = get_selector("photo_video_button")
                            photo_video_btn = None
                            for sel in photo_video_selectors:
                                elements = self.driver.find_elements(By.XPATH, sel)
                                for el in elements:
                                    if el.is_displayed():
                                        photo_video_btn = el
                                        break
                                if photo_video_btn:
                                    break
                            if photo_video_btn:
                                log("Clicking Photo/Video button inside dialog to load file input...")
                                try:
                                    photo_video_btn.click()
                                except Exception:
                                    self.driver.execute_script("arguments[0].click();", photo_video_btn)
                                human_delay(2, 3)
                        except Exception as e:
                            log(f"Could not click photo/video button: {str(e)}")

                        # Re-search for the file input after clicking the button
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                        if not file_inputs:
                            file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    if file_inputs:
                        abs_path = os.path.abspath(image_path)
                        self.driver.execute_script("arguments[0].style.display = 'block';", file_inputs[0])
                        file_inputs[0].send_keys(abs_path)
                        log("Attached image file to post.")
                        human_delay(4, 6)
                    else:
                        log("Could not find any file input fields for image upload.")
                except Exception as e:
                    log(f"Image upload attempt note: {str(e)}")

            # Click post submit button
            post_button = None
            post_button_selectors = get_selector("post_submit_buttons")

            for selector in post_button_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            post_button = element
                            break
                    if post_button:
                        break
                except Exception:
                    continue

            if post_button:
                try:
                    post_button.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", post_button)
                
                # Wait 4-5 seconds to check if submission triggers rate limit blocks
                human_delay(4, 5)
                is_blocked, warning_msg = self.check_for_spam_block()
                if is_blocked:
                    raise Exception(f"Post blocked by Facebook rate limit: {warning_msg}")
                    
                log(f"Successfully posted to {group_url}")
                human_delay(3, 5)
            else:
                raise Exception("Could not find Post button in modal")

        except Exception as e:
            log(f"Failed to post to group {group_url}: {str(e)}")
            raise

    def post_to_profile(self, message, media_path=None):
        try:
            log("Navigating to personal profile page...")
            self.driver.get("https://www.facebook.com/me")
            human_delay(5, 8)

            # Simulate human behavior
            self.simulate_human_behavior()

            # Ensure page body loaded
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            human_delay(2, 4)

            # Find and click write box
            write_box = None
            write_box_selectors = get_selector("profile_write_box")

            for selector in write_box_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            write_box = element
                            break
                    if write_box:
                        break
                except Exception:
                    continue

            if not write_box:
                raise Exception("Could not find profile post write box.")

            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", write_box)
            human_delay(1, 2)

            try:
                write_box.click()
            except Exception:
                try:
                    self.driver.execute_script("arguments[0].click();", write_box)
                except Exception:
                    ActionChains(self.driver).move_to_element(write_box).click().perform()

            human_delay(2, 3)

            # Type the post message (specifically locating the dialog textbox to avoid background comments)
            post_input = self.find_and_type_post_message(message)
            human_delay(2, 3)

            # Upload media if available
            if media_path and os.path.exists(media_path):
                if media_path.lower().endswith('.pdf'):
                    log("[WARNING] Facebook profiles do not natively support PDF uploads. We recommend converting the PDF to an image first.")
                
                try:
                    log(f"Attaching file to profile: {media_path}")
                    
                    # Search for the file input directly first (this avoids opening the OS file explorer dialog)
                    file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                    if not file_inputs:
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    # If file input is not found, only then try clicking the Photo/Video button as fallback
                    if not file_inputs:
                        try:
                            # Look for photo/video button inside the dialog
                            photo_video_selectors = get_selector("photo_video_button")
                            photo_video_btn = None
                            for sel in photo_video_selectors:
                                elements = self.driver.find_elements(By.XPATH, sel)
                                for el in elements:
                                    if el.is_displayed():
                                        photo_video_btn = el
                                        break
                                if photo_video_btn:
                                    break
                            if photo_video_btn:
                                try:
                                    photo_video_btn.click()
                                except Exception:
                                    self.driver.execute_script("arguments[0].click();", photo_video_btn)
                                human_delay(2, 3)
                        except Exception as e:
                            log(f"Could not click photo/video button: {str(e)}")

                        # Re-search for the file input after clicking the button
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                        if not file_inputs:
                            file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    if file_inputs:
                        abs_path = os.path.abspath(media_path)
                        self.driver.execute_script("arguments[0].style.display = 'block';", file_inputs[0])
                        file_inputs[0].send_keys(abs_path)
                        log("Attached file to profile post.")
                        human_delay(5, 8)
                    else:
                        log("Could not find any file input fields for profile upload.")
                except Exception as e:
                    log(f"File upload attempt error: {str(e)}")

            # Click post submit button
            post_button = None
            post_button_selectors = get_selector("post_submit_buttons")

            for selector in post_button_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for element in elements:
                        if element.is_displayed():
                            post_button = element
                            break
                    if post_button:
                        break
                except Exception:
                    continue

            if post_button:
                try:
                    post_button.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", post_button)
                
                # Wait 4-5 seconds to check if submission triggers rate limit blocks
                human_delay(4, 5)
                is_blocked, warning_msg = self.check_for_spam_block()
                if is_blocked:
                    raise Exception(f"Post blocked by Facebook rate limit: {warning_msg}")
                    
                log("Successfully posted to profile!")
                human_delay(3, 5)
            else:
                raise Exception("Could not find Post button in profile modal")

        except Exception as e:
            log(f"Failed to post to profile: {str(e)}")
            raise

    def search_and_join_groups(self, keywords, max_join_per_keyword=3, tracker=None):
        for keyword in keywords:
            log(f"Searching for groups with keyword: '{keyword}'")
            search_url = f"https://www.facebook.com/groups/search/?q={keyword.replace(' ', '%20')}"
            self.driver.get(search_url)
            human_delay(5, 8)
            
            # Scroll down a bit to load search results
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/3);")
            human_delay(3, 5)
            
            joined_count = 0
            # Look for Join / Join Group buttons
            join_selectors = get_selector("join_group_search_buttons")
            
            found_buttons = []
            for selector in join_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for el in elements:
                        if el.is_displayed():
                            text = el.text.strip().lower()
                            if text in ['join', 'join group', 'join group']:
                                found_buttons.append(el)
                except Exception:
                    continue
            
            # De-duplicate buttons by location
            unique_buttons = []
            seen_locations = set()
            for btn in found_buttons:
                try:
                    loc = btn.location
                    loc_key = (loc['x'], loc['y'])
                    if loc_key not in seen_locations:
                        seen_locations.add(loc_key)
                        unique_buttons.append(btn)
                except Exception:
                    unique_buttons.append(btn)
            
            log(f"Found {len(unique_buttons)} potential groups to join for keyword '{keyword}'")
            
            for btn in unique_buttons:
                if joined_count >= max_join_per_keyword:
                    break
                
                group_name = keyword  # Default fallback
                group_url = None
                try:
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                    human_delay(2, 3)
                    
                    # Extract the group name and url before clicking join
                    try:
                        parent = btn
                        for i in range(15):  # Go up to 15 levels to find the card container
                            try:
                                parent = parent.find_element(By.XPATH, "..")
                                links = parent.find_elements(By.XPATH, get_selector("dom_traverse_parent_a_link"))
                                for l in links:
                                    href = l.get_attribute("href")
                                    if href and "/groups/" in href and "/search/" not in href:
                                        clean_url = href.split("?")[0]
                                        if clean_url.endswith("/"):
                                            clean_url = clean_url[:-1]
                                        
                                        # Filter out generic groups landing page links
                                        if clean_url.rstrip("/").endswith("/groups"):
                                            continue
                                            
                                        group_url = clean_url
                                        text = l.text.strip()
                                        if text:
                                            group_name = text
                                        break
                                if group_url:
                                    break
                            except Exception:
                                break
                    except Exception as e:
                        log(f"Error during DOM traversal: {str(e)}")

                    try:
                        btn.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", btn)
                    
                    log(f"Clicked Join button for group: {group_name}")
                    joined_count += 1
                    if tracker:
                        tracker.add_breakdown(group_name, group_url or f"https://www.facebook.com/groups/search/?q={keyword}", "join", "SUCCESS", "Clicked Join Group")
                    human_delay(4, 7)
                    
                    # Check if a group rules/questions modal appeared
                    try:
                        submit_btns = self.driver.find_elements(By.XPATH, get_selector("group_rules_submit_buttons"))
                        if submit_btns and submit_btns[0].is_displayed():
                            log("Group rules modal appeared. Clicking Submit/Agree...")
                            try:
                                submit_btns[0].click()
                            except Exception:
                                self.driver.execute_script("arguments[0].click();", submit_btns[0])
                            human_delay(3, 5)
                    except Exception:
                        pass
                    
                    # Save to groups_config.json if group_url is found
                    if group_url:
                        self.save_group_to_config(group_name, group_url)
                    
                    log("Waiting 1 minute before the next action to mimic human delay...")
                    human_delay(50, 60)
                        
                except Exception as e:
                    log(f"Error while joining group: {str(e)}")
                    if tracker:
                        tracker.add_breakdown(group_name, group_url or f"https://www.facebook.com/groups/search/?q={keyword}", "join", "FAILED", str(e))
                    continue

    def is_session_active(self):
        """Checks if the webdriver browser session is still open and active."""
        try:
            # Accessing window_handles will throw an exception if the browser window was closed
            _ = self.driver.window_handles
            return True
        except Exception:
            return False

    def close(self):
        try:
            self.driver.quit()
            log("Browser closed successfully.")
        except Exception as e:
            log(f"Error while closing browser: {str(e)}") 

    def save_group_to_config(self, name, url):
        """Append a newly joined group to groups_config.json if not already present."""
        try:
            config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "groups_config.json"))
            groups = []
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as f:
                    try:
                        groups = json.load(f)
                    except Exception:
                        groups = []
            
            # Check if group already exists in the list
            exists = any(g.get("url") == url for g in groups)
            if not exists:
                groups.append({
                    "name": name,
                    "url": url
                })
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(groups, f, indent=2, ensure_ascii=False)
                log(f"Successfully added group '{name}' ({url}) to groups_config.json.")
            else:
                log(f"Group '{name}' ({url}) is already in groups_config.json.")
        except Exception as e:
            log(f"Error saving group to config: {str(e)}") 