import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from core.utils import log, human_delay
from core.base_poster import get_selector

class GroupPoster:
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
            base_url = group_url.strip()
            if "?" in base_url:
                base_url = base_url.split("?")[0]
            if base_url.endswith("/"):
                base_url = base_url[:-1]
            
            log(f"Navigating to group: {base_url}")
            self.driver.get(base_url)
            human_delay(4, 7)

            # Simulate human behavior
            self.simulate_human_behavior()

            # Ensure page body loaded
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            human_delay(2, 4)

            # Check if we are not a member
            join_buttons = self.driver.find_elements(By.XPATH, get_selector("group_join_check_buttons"))
            for btn in join_buttons:
                if btn.is_displayed():
                    raise Exception("Not a member of this group. Skipping post attempt.")
                    
            # Check if membership is pending approval
            pending_buttons = self.driver.find_elements(By.XPATH, get_selector("pending_membership_buttons"))
            for btn in pending_buttons:
                if btn.is_displayed():
                    raise Exception("Group membership request is pending approval. Skipping post attempt.")

            # Try to find standard write box
            write_box = None
            try:
                write_box = self.wait_for_element(get_selector("group_write_box"), timeout=5, condition="clickable")
            except Exception:
                log("Write box not found on group page. Verifying URL...")
                discussion_url = base_url if base_url.endswith("/discussion") else base_url + "/discussion"
                if self.driver.current_url.strip("/") != discussion_url.strip("/"):
                    log(f"Redirecting to discussion tab: {discussion_url}")
                    self.driver.get(discussion_url)
                    human_delay(4, 6)
                
                # Check membership again on fallback redirect page
                join_buttons = self.driver.find_elements(By.XPATH, get_selector("group_join_check_buttons"))
                for btn in join_buttons:
                    if btn.is_displayed():
                        raise Exception("Not a member of this group. Skipping post attempt.")
                
                try:
                    write_box = self.wait_for_element(get_selector("group_write_box"), timeout=15, condition="clickable")
                except Exception:
                    raise Exception("Could not find group post write box. Verify you are a member of this group.")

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
                        log(f"Failed to focus dialog textbox on attempt {click_attempt+1}. Retrying write box click...")
                        human_delay(2, 3)
                    else:
                        raise Exception(f"Failed to open post dialog: {str(e)}")

            human_delay(2, 3)

            # Upload image if available
            if image_path and os.path.exists(image_path):
                try:
                    log(f"Attaching file: {image_path}")
                    
                    # Search for the file input directly first
                    file_inputs = self.driver.find_elements(By.XPATH, get_selector("dialog_file_input"))
                    if not file_inputs:
                        file_inputs = self.driver.find_elements(By.XPATH, get_selector("general_file_input"))
                    
                    # If file input is not found, try clicking the Photo/Video button
                    if not file_inputs:
                        try:
                            photo_video_btn = self.wait_for_element(get_selector("photo_video_button"), timeout=5, condition="clickable")
                            log("Clicking Photo/Video button inside dialog to load file input...")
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
                        abs_path = os.path.abspath(image_path)
                        self.driver.execute_script("arguments[0].style.display = 'block';", file_inputs[0])
                        file_inputs[0].send_keys(abs_path)
                        log("Attached image file to post.")
                        human_delay(4, 6)
                    else:
                        log("Could not find any file input fields for image upload.")
                except Exception as e:
                    log(f"Image upload attempt note: {str(e)}")

            # Click post submit button using explicit wait
            try:
                post_button = self.wait_for_element(get_selector("post_submit_buttons"), timeout=10, condition="clickable")
            except Exception:
                raise Exception("Could not find Post button in modal")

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

        except Exception as e:
            log(f"Failed to post to group {group_url}: {str(e)}")
            raise
