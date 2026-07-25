import os
import json
import time
from config import FACEBOOK_EMAIL, FACEBOOK_PASSWORD, config_path
from facebook_poster import FacebookPoster, get_selector
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from utils import log, human_delay
from reporter import ExecutionTracker


def clean_group_url(url):
    if not url:
        return None
    url = url.split("?")[0].split("#")[0].strip()
    if url.endswith("/"):
        url = url[:-1]
    parts = url.split("/")
    if len(parts) >= 5 and parts[3] == "groups":
        sub = parts[4].lower()
        if sub in ["feed", "discover", "joins", "search", "create", "categories", "dir"]:
            return None
        return "/".join(parts[:5])
    return None

def main():
    log("Starting Group Synchronization Utility...")
    
    tracker = ExecutionTracker("Group Sync")
    run_status = "SUCCESS"
    total_extracted = 0
    new_synced = 0
    total_config = 0

    try:
        email = FACEBOOK_EMAIL
        password = FACEBOOK_PASSWORD
        if not email or not password:
            log("Error: Credentials (FACEBOOK_EMAIL and FACEBOOK_PASSWORD) are required in cred.env.")
            run_status = "FAILED"
            return
            
        poster = None
        try:
            poster = FacebookPoster(email, password, headless=False)
            poster.login()
            
            log("Navigating to Facebook groups landing page...")
            poster.driver.get("https://www.facebook.com/groups/")
            human_delay(5, 8)
            
            log("Scrolling page and side panels to load all joined groups...")
            # Scroll scrollable panels 10 times to load dynamic contents fully
            for i in range(10):
                log(f"Scroll iteration {i+1}/10...")
                # Scroll main window
                poster.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                # Scroll scrollable inner panels (like the sidebar)
                poster.driver.execute_script("""
                    var scrollableDivs = Array.from(document.querySelectorAll('div')).filter(el => 
                        el.scrollHeight > el.clientHeight && 
                        window.getComputedStyle(el).overflowY !== 'hidden'
                    );
                    scrollableDivs.forEach(el => el.scrollTop = el.scrollHeight);
                """)
                human_delay(2, 3)
                
            log("Extracting group links...")
            links = poster.driver.find_elements(By.XPATH, "//a[contains(@href, '/groups/')]")
            extracted_groups = {}
            
            for link in links:
                try:
                    href = link.get_attribute("href")
                    clean_url = clean_group_url(href)
                    if clean_url:
                        # Get text of link (which is the group name)
                        name = link.text.strip()
                        if not name:
                            # Fallback: check inner spans
                            spans = link.find_elements(By.XPATH, ".//span")
                            for s in spans:
                                name = s.text.strip()
                                if name:
                                    break
                        if not name:
                            name = "Facebook Group"
                        
                        # Store unique group URL (keeps the first/longest name found)
                        if clean_url not in extracted_groups or (name and extracted_groups[clean_url] == "Facebook Group"):
                            extracted_groups[clean_url] = name
                except Exception:
                    continue
                    
            total_extracted = len(extracted_groups)
            log(f"Extracted {total_extracted} unique groups from page.")
            
            # Load current groups_config.json
            existing_groups = []
            if os.path.exists(config_path):
                try:
                    with open(config_path, "r", encoding="utf-8") as f:
                        existing_groups = json.load(f)
                except Exception:
                    existing_groups = []
                    
            existing_urls = {g.get("url").rstrip("/") for g in existing_groups if g.get("url")}
            
            new_groups_added = []
            for url, name in extracted_groups.items():
                normalized_url = url.rstrip("/")
                if normalized_url not in existing_urls:
                    new_group = {"name": name, "url": url}
                    existing_groups.append(new_group)
                    new_groups_added.append(new_group)
                    existing_urls.add(normalized_url)
                    
            new_synced = len(new_groups_added)
            total_config = len(existing_groups)

            if new_groups_added:
                log(f"Found {new_synced} new joined groups not present in groups_config.json:")
                for g in new_groups_added:
                    log(f" - {g['name']} ({g['url']})")
                    tracker.add_breakdown(g['name'], g['url'], "sync", "SUCCESS", "Added newly found group to configuration")
                    
                # Write back to groups_config.json
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(existing_groups, f, indent=2, ensure_ascii=False)
                log(f"Successfully updated {config_path} with new groups.")
            else:
                log("No new joined groups found. groups_config.json is already up to date.")
                tracker.add_breakdown("Config Synchronization", "https://www.facebook.com/groups/", "sync", "SUCCESS", "Synced: no new groups found")
                
        except Exception as e:
            log(f"An error occurred during synchronization: {str(e)}")
            run_status = "FAILED"
        finally:
            if poster:
                poster.close()
            log("Group synchronization utility finished.")
            
    except Exception as e:
        log(f"Outer sync exception: {str(e)}")
        run_status = "FAILED"
    finally:
        summary_info = {
            "total_extracted_groups": total_extracted,
            "new_groups_synced": new_synced,
            "total_groups_in_config": total_config,
        }
        tracker.complete(status=run_status, summary=summary_info)

if __name__ == "__main__":
    main()
