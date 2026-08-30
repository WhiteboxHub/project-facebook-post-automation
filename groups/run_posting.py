from core.config import (
    FACEBOOK_EMAIL, FACEBOOK_PASSWORD, GROUPS,
    KEYWORDS_TO_JOIN, POST_TO_PROFILE,
    PROFILE_MEDIA_PATH, PROFILE_POST_TEXT,
    GROUP_MEDIA_PATH, GROUP_POST_TEXT,
    MAX_GROUPS_TO_JOIN, MAX_GROUPS_TO_POST,
    POST_DELAY_MIN, POST_DELAY_MAX
)
from core.facebook_poster import FacebookPoster
from core.utils import log, get_last_run, set_last_run, human_delay
from core.reporter import ExecutionTracker
import os
import getpass
import json

def resolve_and_store_media(media_path):
    if not media_path:
        return None
    media_path = media_path.strip('\'"')
    if not media_path:
        return None
    
    # media folder resides at the project root
    media_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "media"))
    os.makedirs(media_dir, exist_ok=True)
    
    if media_path.lower().startswith(("http://", "https://")):
        log(f"Media path is a remote URL: {media_path}")
        log("Downloading media and saving to project media/ folder...")
        try:
            import urllib.request
            import urllib.parse
            import time
            parsed_url = urllib.parse.urlparse(media_path)
            _, ext = os.path.splitext(parsed_url.path)
            if not ext or len(ext) > 5:
                ext = ".jpg"
            timestamp = int(time.time())
            filename = f"posted_image_{timestamp}{ext}"
            filepath = os.path.join(media_dir, filename)
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            req = urllib.request.Request(media_path, headers=headers)
            with urllib.request.urlopen(req) as response, open(filepath, 'wb') as out_file:
                out_file.write(response.read())
            log(f"Successfully downloaded and saved media to: {filepath}")
            return filepath
        except Exception as e:
            log(f"Error downloading media from URL: {str(e)}")
            return None
    else:
        resolved_path = None
        if os.path.exists(media_path):
            resolved_path = os.path.abspath(media_path)
        else:
            fallback_path = os.path.join(media_dir, media_path)
            if os.path.exists(fallback_path):
                resolved_path = fallback_path
                log(f"Found media file inside media/ folder: {resolved_path}")
        if resolved_path:
            if os.path.dirname(resolved_path) != media_dir:
                try:
                    import shutil
                    import time
                    _, ext = os.path.splitext(resolved_path)
                    if not ext or len(ext) > 5:
                        ext = ".jpg"
                    timestamp = int(time.time())
                    filename = f"posted_image_{timestamp}{ext}"
                    dest_filepath = os.path.join(media_dir, filename)
                    shutil.copy2(resolved_path, dest_filepath)
                    log(f"Copied local media file to media/ folder: {dest_filepath}")
                    return dest_filepath
                except Exception as copy_err:
                    log(f"Failed to copy local image to media/ folder: {copy_err}")
                    return resolved_path
            else:
                return resolved_path
        else:
            log(f"Warning: Specified local media file not found: {media_path}")
            return None


def process_groups(poster, groups, default_post_text, media_path=None, tracker=None):
    successful_posts = 0
    failed_posts = 0
    consecutive_posting_failures = 0
    
    for group in groups:
        url = group.get("url", "").strip()
        group_name = group.get("name", url)
        
        # Check if browser is still active before continuing
        if not poster.is_session_active():
            log("Browser window was closed or session was lost. Skipping remaining group posts.")
            # Mark all remaining groups as failed due to session loss
            idx = groups.index(group)
            for rem in groups[idx:]:
                rem_url = rem.get("url", "").strip()
                rem_name = rem.get("name", rem_url)
                failed_posts += 1
                if tracker:
                    tracker.add_breakdown(rem_name, rem_url, "post", "FAILED", "Browser session was closed or lost")
            break

        try:
            if not url:
                log(f"Skipping group '{group_name}' - No URL provided in groups_config.json.")
                if tracker:
                    tracker.add_breakdown(group_name, "", "post", "FAILED", "No URL provided")
                continue

            # Use group specific message if defined, otherwise default text
            message = group.get("message", default_post_text)
            
            log(f"\nProcessing group: {group_name}")
            poster.post_to_group(url, message, image_path=media_path)
            successful_posts += 1
            consecutive_posting_failures = 0  # Reset consecutive failures on success
            
            if tracker:
                tracker.add_breakdown(group_name, url, "post", "SUCCESS", "Posted successfully")
            
            # Wait before next group to appear human-like
            log(f"Waiting {POST_DELAY_MIN} to {POST_DELAY_MAX} seconds before the next action to mimic human delay...")
            human_delay(POST_DELAY_MIN, POST_DELAY_MAX)
        
        except Exception as e:
            error_msg = str(e)
            log(f"Failed to process group {group.get('name', url)}: {error_msg}")
            failed_posts += 1
            
            # Determine if it's a membership error or a real posting error
            is_membership_error = "not a member" in error_msg.lower() or "pending approval" in error_msg.lower()
            if not is_membership_error:
                consecutive_posting_failures += 1
                
            if tracker:
                tracker.add_breakdown(group_name, url or "", "post", "FAILED", error_msg)
            
            # Check if we were rate limited by Facebook or hit the consecutive failure limit
            is_rate_limited = "rate limit" in error_msg.lower() or "spam block" in error_msg.lower()
            
            if is_rate_limited or consecutive_posting_failures >= 3:
                reason = "Facebook rate limit/spam block detected" if is_rate_limited else f"Concurred {consecutive_posting_failures} consecutive posting failures (Facebook limit active)"
                log(f"{reason}! Terminating execution immediately to protect the account from further bans.")
                idx = groups.index(group)
                for rem in groups[idx+1:]:
                    rem_url = rem.get("url", "").strip()
                    rem_name = rem.get("name", rem_url)
                    failed_posts += 1
                    if tracker:
                        tracker.add_breakdown(rem_name, rem_url, "post", "FAILED", f"Execution aborted due to posting limit: {reason}")
                break

            # Check if browser was closed during this failed post
            if not poster.is_session_active():
                log("Browser window was closed during posting. Terminating group posting phase immediately.")
                # Mark remaining groups as failed
                idx = groups.index(group)
                for rem in groups[idx+1:]:
                    rem_url = rem.get("url", "").strip()
                    rem_name = rem.get("name", rem_url)
                    failed_posts += 1
                    if tracker:
                        tracker.add_breakdown(rem_name, rem_url, "post", "FAILED", "Browser was closed manually/crashed")
                break
                
            log("Waiting 20-30 Sec after failure...")
            human_delay(20, 30)
            continue
    return successful_posts, failed_posts

def main():
    # Check for last run
    last_run = get_last_run()
    if last_run:
        log(f"Last run was at: {last_run}")
    else:
        log("This is the first run.")

    tracker = ExecutionTracker("Post Automation")
    successful = 0
    failed = 0
    profile_posted = False
    run_status = "SUCCESS"

    print("\n" + "="*50)
    print("      FACEBOOK POST AUTOMATION (NON-INTERACTIVE)      ")
    print("="*50)

    try:
        # Load from config without interactive terminal prompts
        email = FACEBOOK_EMAIL
        if not email:
            log("Error: FACEBOOK_EMAIL is required. Please check cred.env or .env.")
            run_status = "FAILED"
            return

        password = FACEBOOK_PASSWORD
        if not password:
            log("Error: FACEBOOK_PASSWORD is required. Please check cred.env or .env.")
            run_status = "FAILED"
            return

        keywords = KEYWORDS_TO_JOIN
        profile_text = PROFILE_POST_TEXT
        group_text = GROUP_POST_TEXT
        profile_media = PROFILE_MEDIA_PATH
        group_media = GROUP_MEDIA_PATH
        post_to_profile = POST_TO_PROFILE

        if post_to_profile and not profile_text:
            log("Error: PROFILE_POST_TEXT is required when POST_TO_PROFILE is True. Please check info.json.")
            run_status = "FAILED"
            return

        if not group_text:
            log("Error: GROUP_POST_TEXT / DEFAULT_POST_TEXT is required. Please check info.json.")
            run_status = "FAILED"
            return

        log("Resolving profile media path...")
        profile_media_path = resolve_and_store_media(profile_media)
        
        log("Resolving group media path...")
        group_media_path = resolve_and_store_media(group_media)

        downloaded_temp_file = None

        print("="*50 + "\n")

        poster = None
        try:
            # Initialize the poster with headless=False for better visibility
            poster = FacebookPoster(email, password, headless=False)
            
            # Login to Facebook
            poster.login()

            # Run Group Synchronization to capture manually joined groups
            try:
                from groups.sync_groups import sync_joined_groups
                log("Automatically synchronizing joined groups from Facebook account...")
                sync_joined_groups(poster, tracker=tracker)
            except Exception as sync_err:
                log(f"Warning: Auto group synchronization failed: {sync_err}")

            # Phase 1: Auto-join groups by keywords
            if keywords:
                log(f"Starting group auto-joining for keywords: {keywords}")
                poster.search_and_join_groups(keywords, max_join_overall=MAX_GROUPS_TO_JOIN, tracker=tracker)
                log(f"Completed auto-joining phase. Waiting {POST_DELAY_MIN} to {POST_DELAY_MAX} seconds before posting...")
                human_delay(POST_DELAY_MIN, POST_DELAY_MAX)

            # Phase 2: Post to own profile/account
            if post_to_profile:
                if not poster.is_session_active():
                    log("Browser window was closed or session lost. Skipping profile post.")
                    tracker.add_breakdown("Personal Profile", "https://www.facebook.com/me", "profile_post", "FAILED", "Browser window was closed or session lost")
                    run_status = "FAILED"
                    return
                
                log("Posting to personal profile page...")
                try:
                    poster.post_to_profile(profile_text, profile_media_path)
                    profile_posted = True
                    log(f"Successfully posted to profile. Waiting {POST_DELAY_MIN} to {POST_DELAY_MAX} seconds before posting to groups...")
                    tracker.add_breakdown("Personal Profile", "https://www.facebook.com/me", "profile_post", "SUCCESS", "Posted to profile successfully")
                    human_delay(POST_DELAY_MIN, POST_DELAY_MAX)
                except Exception as e:
                    error_msg = str(e)
                    log(f"Failed to post to profile: {error_msg}")
                    tracker.add_breakdown("Personal Profile", "https://www.facebook.com/me", "profile_post", "FAILED", error_msg)
                    run_status = "WARNINGS"
                    
                    if "rate limit" in error_msg.lower() or "spam block" in error_msg.lower():
                        log("Facebook rate limit/spam block detected during profile posting! Terminating execution immediately.")
                        run_status = "FAILED"
                        return

                    # If browser was closed, stop execution immediately
                    if not poster.is_session_active():
                        log("Browser was closed during profile posting. Terminating execution.")
                        run_status = "FAILED"
                        return
            
            # Phase 3: Process all listed groups (Reloading to include any newly auto-joined groups from Phase 1)
            if not poster.is_session_active():
                log("Browser window was closed or session lost. Skipping group posting phase.")
                run_status = "FAILED"
                return

            from core.config import config_path
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    active_groups = json.load(f)
                log(f"Reloaded target groups from {config_path} (Total groups: {len(active_groups)}).")
            except Exception as e:
                log(f"Error reloading group config: {str(e)}. Using initial list instead.")
                active_groups = GROUPS

            # Process groups present in groups_config.json, up to MAX_GROUPS_TO_POST limit in order
            if active_groups:
                from core.utils import get_recently_posted_groups
                report_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "core", "report.json"))
                recently_posted = get_recently_posted_groups(report_path, hours=24)
                
                filtered_groups = []
                for g in active_groups:
                    url = g.get("url")
                    if url:
                        normalized_url = url.strip().rstrip("/").lower()
                        if normalized_url in recently_posted:
                            continue
                    filtered_groups.append(g)
                
                # Select the first MAX_GROUPS_TO_POST groups sequentially from the filtered list
                target_groups = filtered_groups[:MAX_GROUPS_TO_POST]
                log(f"Selected {len(target_groups)} groups to post to after filtering out {len(active_groups) - len(filtered_groups)} recently posted groups: {[g.get('name', g.get('url')) for g in target_groups]}")
            else:
                target_groups = []
                log("No groups present in groups_config.json.")
            
            successful, failed = process_groups(poster, target_groups, group_text, group_media_path, tracker=tracker)
            
            # Log summary
            log(f"\nAutomation Summary:")
            log(f"Successfully posted to {successful} groups")
            log(f"Failed to post to {failed} groups")
            
            if failed > 0:
                run_status = "WARNINGS"
            
        except Exception as e:
            log(f"An error occurred during automation: {str(e)}")
            run_status = "FAILED"
        finally:
            if poster:
                poster.close()
            # Clean up downloaded temp file if it exists
            if downloaded_temp_file and os.path.exists(downloaded_temp_file):
                try:
                    os.remove(downloaded_temp_file)
                    log(f"Cleaned up temporary media file: {downloaded_temp_file}")
                except Exception as e:
                    log(f"Failed to delete temp media file: {str(e)}")
            now = set_last_run()
            log(f"Updated last run to: {now}")
            
    except Exception as e:
        log(f"Outer process error: {str(e)}")
        run_status = "FAILED"
    finally:
        # Complete tracker session
        joined_count = sum(1 for item in tracker.breakdown if item["action"] == "join" and item["status"] == "SUCCESS")
        summary_info = {
            "groups_joined": joined_count,
            "profile_posted": "Yes" if profile_posted else "No",
            "successful_group_posts": successful,
            "failed_group_posts": failed,
        }
        tracker.complete(status=run_status, summary=summary_info)

if __name__ == "__main__":
    main()
