from core.config import (
    FACEBOOK_EMAIL, FACEBOOK_PASSWORD, KEYWORDS_TO_JOIN, MAX_GROUPS_TO_JOIN
)
from core.facebook_poster import FacebookPoster
from core.utils import log, set_last_run, human_delay
from core.reporter import ExecutionTracker
import sys

def main():
    log("Starting Group Auto-Joining Utility...")
    
    tracker = ExecutionTracker("Group Join Automation")
    run_status = "SUCCESS"
    
    try:
        email = FACEBOOK_EMAIL
        password = FACEBOOK_PASSWORD
        keywords = KEYWORDS_TO_JOIN
        
        if not email or not password:
            log("Error: Credentials (FACEBOOK_EMAIL and FACEBOOK_PASSWORD) are required in cred.env or .env.")
            run_status = "FAILED"
            return
            
        if not keywords:
            log("No keywords specified for joining in keywords.json or info.json.")
            return

        print(f"Keywords to join: {keywords}")
        
        poster = None
        try:
            poster = FacebookPoster(email, password, headless=False)
            poster.login()
            
            log(f"Starting group auto-joining for keywords: {keywords} with daily limit of {MAX_GROUPS_TO_JOIN} joins.")
            poster.search_and_join_groups(keywords, max_join_overall=MAX_GROUPS_TO_JOIN, tracker=tracker)
            log("Completed auto-joining phase.")
            
        except Exception as e:
            log(f"An error occurred during group joining: {str(e)}")
            run_status = "FAILED"
        finally:
            if poster:
                poster.close()
            now = set_last_run()
            log(f"Updated last run to: {now}")
            
    except Exception as e:
        log(f"Outer process error: {str(e)}")
        run_status = "FAILED"
    finally:
        joined_count = sum(1 for item in tracker.breakdown if item["action"] == "join" and item["status"] == "SUCCESS")
        summary_info = {
            "groups_joined": joined_count
        }
        tracker.complete(status=run_status, summary=summary_info)

if __name__ == "__main__":
    main()
