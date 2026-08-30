import os
import json
from selenium.webdriver.common.by import By
from core.utils import log, human_delay
from core.base_poster import get_selector

class GroupJoiner:
    def save_group_to_config(self, name, url):
        """Append a newly joined group to groups_config.json if not already present."""
        try:
            # Resolve groups_config.json relative to groups folder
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

    def search_and_join_groups(self, keywords, max_join_overall=10, tracker=None):
        total_joined = 0
        for keyword in keywords:
            if total_joined >= max_join_overall:
                log("Overall daily join limit reached. Stopping search and join phase.")
                break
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
                if total_joined >= max_join_overall:
                    break
                
                # Verify browser session is still active
                if not self.is_session_active():
                    log("Browser window was closed or lost. Terminating group join loop.")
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
                    total_joined += 1
                    if tracker:
                        tracker.add_breakdown(group_name, group_url or f"https://www.facebook.com/groups/search/?q={keyword}", "join", "SUCCESS", "Clicked Join Group")
                    human_delay(4, 7)
                    
                    # Check if a group rules/questions modal appeared
                    try:
                        submit_btn = self.wait_for_element(get_selector("group_rules_submit_buttons"), timeout=3, condition="clickable")
                        log("Group rules modal appeared. Clicking Submit/Agree...")
                        try:
                            submit_btn.click()
                        except Exception:
                            self.driver.execute_script("arguments[0].click();", submit_btn)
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
                    if not self.is_session_active():
                        log("Browser was closed. Terminating join operations.")
                        break
                    continue
