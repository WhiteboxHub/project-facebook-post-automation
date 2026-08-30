import unittest
from unittest.mock import patch, mock_open
import sys
import os
from datetime import datetime, timedelta

# Add project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.utils import get_recently_posted_groups

class TestPostFilter(unittest.TestCase):
    @patch("core.utils.os.path.exists", return_value=False)
    def test_file_not_found(self, mock_exists):
        result = get_recently_posted_groups("dummy_report.json")
        self.assertEqual(result, set())

    @patch("core.utils.os.path.exists", return_value=True)
    @patch("core.utils.open", new_callable=mock_open, read_data="invalid json")
    def test_invalid_json(self, mock_file, mock_exists):
        result = get_recently_posted_groups("dummy_report.json")
        self.assertEqual(result, set())

    @patch("core.utils.os.path.exists", return_value=True)
    @patch("core.utils.open", new_callable=mock_open)
    def test_filtering_logic(self, mock_file, mock_exists):
        # Setup mock report.json content
        now = datetime.now()
        recent_time_str = (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        old_time_str = (now - timedelta(hours=26)).strftime("%Y-%m-%d %H:%M:%S")
        
        mock_report_data = [
            {
                "timestamp": recent_time_str,
                "breakdown": [
                    {
                        "name": "Group A",
                        "url": "https://www.facebook.com/groups/groupa/",
                        "action": "post",
                        "status": "SUCCESS"
                    },
                    {
                        "name": "Group B",
                        "url": "https://www.facebook.com/groups/groupb",
                        "action": "post",
                        "status": "FAILED"  # Should be ignored (failed post)
                    },
                    {
                        "name": "Group C",
                        "url": "https://www.facebook.com/groups/groupc",
                        "action": "join",   # Should be ignored (join action)
                        "status": "SUCCESS"
                    }
                ]
            },
            {
                "timestamp": old_time_str,
                "breakdown": [
                    {
                        "name": "Group D",
                        "url": "https://www.facebook.com/groups/groupd",
                        "action": "post",
                        "status": "SUCCESS"  # Should be ignored (older than 24 hours)
                    }
                ]
            }
        ]
        
        import json
        mock_file.return_value.read.return_value = json.dumps(mock_report_data)
        
        result = get_recently_posted_groups("dummy_report.json", hours=24)
        
        # Should only contain normalized Group A URL
        self.assertIn("https://www.facebook.com/groups/groupa", result)
        self.assertNotIn("https://www.facebook.com/groups/groupb", result)
        self.assertNotIn("https://www.facebook.com/groups/groupc", result)
        self.assertNotIn("https://www.facebook.com/groups/groupd", result)
        self.assertEqual(len(result), 1)

if __name__ == "__main__":
    unittest.main()
