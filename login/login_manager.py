import time
from selenium.webdriver.common.by import By
from core.utils import log, human_delay
from core.base_poster import get_selector

class LoginManager:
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
            # Poll is_logged_in() once per second for up to 60 seconds
            for attempt in range(60):
                if self.is_logged_in():
                    log("Login appears successful.")
                    return True
                if (attempt + 1) % 15 == 0:
                    log("Login verification/2FA may be required. Please complete verification in the browser window...")
                time.sleep(1)
            return self.is_logged_in()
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
            
            # Wait up to 10 seconds for login inputs, profile chooser, or continue buttons
            all_possible_selectors = [get_selector("email_input")]
            
            continue_sel = get_selector("continue_buttons")
            if isinstance(continue_sel, list):
                all_possible_selectors.extend(continue_sel)
            else:
                all_possible_selectors.append(continue_sel)

            use_another_sel = get_selector("use_another_profile_buttons")
            if isinstance(use_another_sel, list):
                all_possible_selectors.extend(use_another_sel)
            else:
                all_possible_selectors.append(use_another_sel)

            try:
                self.wait_for_element(all_possible_selectors, timeout=10, condition="visible")
            except Exception:
                log("Wait for login fields timed out. Attempting to check standard fields...")

            # Handle the 'Continue' button on saved profile chooser if present
            try:
                continue_btn = self.wait_for_element(get_selector("continue_buttons"), timeout=3, condition="clickable")
                log("Found saved profile 'Continue' button. Clicking it...")
                try:
                    continue_btn.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", continue_btn)
                human_delay(3, 4)
            except Exception:
                pass

            # Handle other profile-based logins 'Use another account' if present
            try:
                use_another_btn = self.wait_for_element(get_selector("use_another_profile_buttons"), timeout=3, condition="clickable")
                log("Found device-based or saved profile login element. Clicking it...")
                try:
                    use_another_btn.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", use_another_btn)
                human_delay(3, 4)
            except Exception:
                pass

            # Wait explicitly for email field to be visible (or login fields)
            try:
                email_field = self.wait_for_element(get_selector("email_input"), timeout=5, condition="visible")
                if self.email and self.email != "your_email@example.com":
                    log(f"Filling email: {self.email}")
                    email_field.clear()
                    self.type_like_human(email_field, self.email)
                    human_delay(1, 2)
            except Exception:
                log("Email input field not found or not visible.")

            # Wait explicitly for password field
            try:
                password_field = self.wait_for_element(get_selector("password_input"), timeout=5, condition="visible")
                if self.password:
                    log("Filling password...")
                    password_field.clear()
                    self.type_like_human(password_field, self.password)
                    human_delay(1, 2)
            except Exception:
                log("Password input field not found.")

            # Wait explicitly for login button
            try:
                login_btn = self.wait_for_element(
                    "//button[@name='login' or @type='submit' or @id='loginbutton'] | "
                    "//div[@role='button' and @name='login'] | "
                    "//button[text()='Log in' or text()='Log In'] | "
                    "//div[@role='button']//*[text()='Log in' or text()='Log In'] | "
                    "//*[text()='Log in' or text()='Log In']",
                    timeout=5,
                    condition="clickable"
                )
                log("Clicking login button...")
                try:
                    login_btn.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", login_btn)
                human_delay(4, 6)
            except Exception:
                log("Login button not found or not clickable.")

            # Auto-check loop: Wait up to 120 seconds for redirection/verification
            logged_in_verified = False
            log("Waiting up to 120 seconds for login redirection/verification to complete...")
            for attempt in range(120):
                if self.is_logged_in():
                    logged_in_verified = True
                    break
                if (attempt + 1) % 15 == 0:
                    log(f"Still waiting for login success (attempt {attempt+1}/120). Please complete any CAPTCHAs/verification in the browser...")
                time.sleep(1)

            if not logged_in_verified:
                raise Exception("Login redirection timeout. Please verify your credentials or complete security checks.")
            
            log("Successfully logged in to Facebook.")
            human_delay(2, 4)
            
        except Exception as e:
            log(f"Login process update: {str(e)}")
            # Redirection verification loop on catch block fallback
            logged_in_verified = False
            for attempt in range(15):
                if self.is_logged_in():
                    logged_in_verified = True
                    break
                time.sleep(1)

            if not logged_in_verified:
                raise Exception("Redirection verification failed. The session is not logged in.")
