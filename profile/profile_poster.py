import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from core.utils import log, human_delay
from core.base_poster import get_selector

class ProfilePoster:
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

            # Find and click write box using explicit wait
            try:
                write_box = self.wait_for_element(get_selector("profile_write_box"), timeout=15, condition="clickable")
            except Exception:
                raise Exception("Could not find profile post write box.")

            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", write_box)
            human_delay(1, 2)

            dialog_opened = False
            for click_attempt in range(3):
                try:
                    try:
                        self.driver.execute_script("arguments[0].click();", write_box)
                    except Exception:
                        try:
                            write_box.click()
                        except Exception:
                            ActionChains(self.driver).move_to_element(write_box).click().perform()
                    
                    human_delay(3, 5)
                    # Type the post message (specifically locating the dialog textbox to avoid background comments)
                    post_input = self.find_and_type_post_message(message)
                    dialog_opened = True
                    break
                except Exception as e:
                    if click_attempt < 2:
                        log(f"Failed to focus profile dialog textbox on attempt {click_attempt+1}. Retrying write box click...")
                        human_delay(2, 3)
                    else:
                        raise Exception(f"Failed to open profile post dialog: {str(e)}")

            human_delay(2, 3)

            # Upload media if available
            if media_path and os.path.exists(media_path):
                if media_path.lower().endswith('.pdf'):
                    log("[WARNING] Facebook profiles do not natively support PDF uploads. We recommend converting the PDF to an image first.")
                
                try:
                    log(f"Attaching file to profile: {media_path}")
                    
                    # Search for the file input directly first
                    file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                    if not file_inputs:
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    # If file input is not found, try clicking the Photo/Video button
                    if not file_inputs:
                        try:
                            photo_video_btn = self.wait_for_element(get_selector("photo_video_button"), timeout=5, condition="clickable")
                            try:
                                photo_video_btn.click()
                            except Exception:
                                self.driver.execute_script("arguments[0].click();", photo_video_btn)
                            human_delay(2, 3)
                        except Exception as e:
                            log(f"Could not click photo/video button: {str(e)}")

                        # Re-locate the file input
                        try:
                            file_inputs = [self.wait_for_element(get_selector("dialog_file_input") + " | " + get_selector("general_file_input"), timeout=5, condition="presence")]
                        except Exception:
                            file_inputs = []
                    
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

            # Click post submit button using explicit wait
            try:
                post_button = self.wait_for_element(get_selector("post_submit_buttons"), timeout=10, condition="clickable")
            except Exception:
                raise Exception("Could not find Post button in profile modal")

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

        except Exception as e:
            log(f"Failed to post to profile: {str(e)}")
            raise
