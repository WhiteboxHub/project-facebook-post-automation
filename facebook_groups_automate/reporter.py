import os
import json
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from utils import log, get_run_logs, clear_run_logs
import config

class ExecutionTracker:
    def __init__(self, run_type="Post Automation"):
        self.run_type = run_type
        self.start_time = datetime.now()
        self.status = "SUCCESS"
        self.summary = {}
        self.breakdown = []  # List of dicts: {"name": ..., "url": ..., "action": ..., "status": ..., "notes": ...}
        clear_run_logs()
        log(f"Started execution session tracker for '{self.run_type}'")

    def add_breakdown(self, name, url, action, status, notes=""):
        self.breakdown.append({
            "name": name,
            "url": url,
            "action": action,
            "status": status,
            "notes": notes
        })

    def complete(self, status="SUCCESS", summary=None):
        self.end_time = datetime.now()
        self.duration_seconds = (self.end_time - self.start_time).total_seconds()
        self.status = status
        if summary:
            self.summary = summary
        
        # Format duration
        mins = int(self.duration_seconds // 60)
        secs = int(self.duration_seconds % 60)
        self.duration_str = f"{mins}m {secs}s" if mins > 0 else f"{secs}s"
        
        log(f"Completed execution session '{self.run_type}' in {self.duration_str} with status: {self.status}")
        
        # Save results locally and email
        self.save_and_notify()

    def save_and_notify(self):
        # Prepare the report payload
        timestamp_str = self.start_time.strftime("%Y-%m-%d %H:%M:%S")
        
        run_data = {
            "timestamp": timestamp_str,
            "run_type": self.run_type,
            "status": self.status,
            "duration": self.duration_str,
            "summary": self.summary,
            "breakdown": self.breakdown,
            "logs": list(get_run_logs())
        }

        # Resolve paths
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        report_path = os.path.join(root_dir, "report.json")

        # 1. Update single report.json file (appends new run at index 0)
        history = []
        if os.path.exists(report_path):
            try:
                with open(report_path, "r", encoding="utf-8") as f:
                    history = json.load(f)
                    if not isinstance(history, list):
                        history = []
            except Exception as e:
                log(f"Error loading report.json: {e}")
        
        history.insert(0, run_data) # Insert new run at the top
        
        try:
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
            log(f"Successfully updated single JSON report file: {report_path}")
        except Exception as e:
            log(f"Error writing report.json: {e}")

        # 2. Send email report with JSON report file attached
        self.send_email_report(run_data, report_path)

    def send_email_report(self, run_data, json_report_path):
        """Dispatches email notifications using the layout style from the user screenshot with JSON attachment."""
        smtp_sender = config.SMTP_SENDER_EMAIL
        smtp_password = config.SMTP_SENDER_PASSWORD
        smtp_recipient = config.SMTP_RECIPIENT_EMAIL
        
        # Check if email notifications are configured
        if not smtp_sender or not smtp_password or not smtp_recipient:
            log("[WARNING] SMTP settings (sender, password, recipient) are not fully configured in cred.env. Email notification skipped.")
            return

        timestamp = run_data["timestamp"]
        status = run_data["status"]
        duration = run_data["duration"]
        
        # Determine color for the status text in email
        status_color = "#10b981" if status == "SUCCESS" else ("#f59e0b" if status == "WARNINGS" else "#ef4444")

        # Create message container
        msg = MIMEMultipart("mixed")
        msg["Subject"] = f"[{self.run_type} Report] Status: {status} - {timestamp}"
        msg["From"] = smtp_sender
        msg["To"] = smtp_recipient

        # Build Summary Rows for the HTML email table
        summary_rows_html = ""
        summary_rows_html += f"""
        <tr>
            <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold; width: 40%;">Run Type</td>
            <td style="padding: 10px; border: 1px solid #dddddd;">{self.run_type}</td>
        </tr>
        <tr>
            <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold;">Execution Status</td>
            <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold; color: {status_color};">{status}</td>
        </tr>
        <tr>
            <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold;">Run Duration</td>
            <td style="padding: 10px; border: 1px solid #dddddd;">{duration}</td>
        </tr>
        """
        
        # Add dynamic metrics
        for key, val in run_data["summary"].items():
            display_name = key.replace("_", " ").title()
            summary_rows_html += f"""
            <tr>
                <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold;">{display_name}</td>
                <td style="padding: 10px; border: 1px solid #dddddd;">{val}</td>
            </tr>
            """

        # Build Breakdown Rows for the HTML email table
        breakdown_rows_html = ""
        if run_data["breakdown"]:
            for item in run_data["breakdown"]:
                item_status = item["status"]
                badge_style = f"padding: 2px 6px; border-radius: 4px; font-weight: bold; font-size: 11px; display: inline-block;"
                if item_status == "SUCCESS":
                    badge_style += " background-color: #d1fae5; color: #065f46;"
                elif item_status == "FAILED":
                    badge_style += " background-color: #fee2e2; color: #991b1b;"
                else:
                    badge_style += " background-color: #f3f4f6; color: #374151;"
                
                breakdown_rows_html += f"""
                <tr>
                    <td style="padding: 10px; border: 1px solid #dddddd; font-weight: bold;">{item['name']}</td>
                    <td style="padding: 10px; border: 1px solid #dddddd;"><a href="{item['url']}" style="color: #1a0dab; text-decoration: none;">{item['url']}</a></td>
                    <td style="padding: 10px; border: 1px solid #dddddd; text-transform: uppercase; font-size: 12px; color: #4b5563;">{item['action']}</td>
                    <td style="padding: 10px; border: 1px solid #dddddd;"><span style="{badge_style}">{item_status}</span></td>
                    <td style="padding: 10px; border: 1px solid #dddddd; font-size: 13px; color: #4b5563;">{item['notes']}</td>
                </tr>
                """
        else:
            breakdown_rows_html = """
            <tr>
                <td colspan="5" style="padding: 15px; border: 1px solid #dddddd; text-align: center; color: #6b7280;">No execution breakdown available.</td>
            </tr>
            """

        # Assemble clean, professional layout matching the user screenshot
        email_body_html = f"""<html>
<body style="font-family: Arial, Helvetica, sans-serif; color: #333333; line-height: 1.4; padding: 20px;">
    <h2 style="color: #1e3a8a; margin-top: 0; font-size: 22px;">{self.run_type} Run Report</h2>
    <p style="font-size: 14px; color: #555555; margin-bottom: 25px;"><strong>Date:</strong> {timestamp}</p>
    
    <h3 style="font-size: 16px; margin: 20px 0 10px 0; color: #333333;">Total Summary</h3>
    <table style="width: 100%; max-width: 600px; border-collapse: collapse; margin-bottom: 30px;">
        <tbody>
            {summary_rows_html}
        </tbody>
    </table>
    
    <h3 style="font-size: 16px; margin: 20px 0 10px 0; color: #333333;">Execution Breakdown</h3>
    <table style="width: 100%; border-collapse: collapse;">
        <thead>
            <tr style="background-color: #f8f9fa;">
                <th style="padding: 10px; border: 1px solid #dddddd; text-align: left; font-size: 13px; font-weight: bold; color: #4b5563; width: 22%;">Target</th>
                <th style="padding: 10px; border: 1px solid #dddddd; text-align: left; font-size: 13px; font-weight: bold; color: #4b5563; width: 30%;">URL</th>
                <th style="padding: 10px; border: 1px solid #dddddd; text-align: left; font-size: 13px; font-weight: bold; color: #4b5563; width: 10%;">Action</th>
                <th style="padding: 10px; border: 1px solid #dddddd; text-align: left; font-size: 13px; font-weight: bold; color: #4b5563; width: 13%;">Status</th>
                <th style="padding: 10px; border: 1px solid #dddddd; text-align: left; font-size: 13px; font-weight: bold; color: #4b5563; width: 25%;">Notes</th>
            </tr>
        </thead>
        <tbody>
            {breakdown_rows_html}
        </tbody>
    </table>
    
    <p style="font-size: 12px; color: #888888; margin-top: 30px; border-top: 1px solid #eeeeee; padding-top: 10px;">
        * This email was automatically generated by the Facebook Post Automation system. The updated execution history report JSON file has been attached.
    </p>
</body>
</html>
"""

        # Attach the HTML body
        msg.attach(MIMEText(email_body_html, "html"))

        # Attach the single report.json file
        if os.path.exists(json_report_path):
            try:
                with open(json_report_path, "rb") as f:
                    part = MIMEApplication(f.read(), Name="report.json")
                part['Content-Disposition'] = 'attachment; filename="report.json"'
                msg.attach(part)
                log(f"Attached report {json_report_path} to email.")
            except Exception as e:
                log(f"Failed to attach report to email: {e}")

        # Send the mail using SMTP
        try:
            log(f"Connecting to SMTP server {config.SMTP_SERVER}:{config.SMTP_PORT}...")
            server = smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT, timeout=15)
            server.ehlo()
            if config.SMTP_PORT == 587:
                server.starttls()
                server.ehlo()
            
            log(f"Logging into SMTP server as {smtp_sender}...")
            server.login(smtp_sender, smtp_password)
            
            log(f"Sending email notification to {smtp_recipient}...")
            server.send_message(msg)
            server.quit()
            log("Email notification dispatched successfully.")
        except Exception as e:
            log(f"[WARNING] SMTP delivery failed: {str(e)}. (The execution completes successfully and logs are still saved locally).")
