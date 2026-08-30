import unittest
from unittest.mock import patch, MagicMock, mock_open
import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from groups.sync_groups import clean_group_url, sync_joined_groups, main

class TestSyncGroups(unittest.TestCase):
    def setUp(self):
        # Start sleep patcher to avoid test delays from human_delay in sync_joined_groups
        self.sleep_patch = patch('time.sleep')
        self.mock_sleep = self.sleep_patch.start()

    def tearDown(self):
        self.sleep_patch.stop()

    def test_clean_group_url(self):
        self.assertEqual(
            clean_group_url("https://www.facebook.com/groups/somegroup?ref=share"),
            "https://www.facebook.com/groups/somegroup"
        )
        self.assertEqual(
            clean_group_url("https://www.facebook.com/groups/123456789/"),
            "https://www.facebook.com/groups/123456789"
        )
        self.assertIsNone(clean_group_url("https://www.facebook.com/groups/discover"))
        self.assertIsNone(clean_group_url("https://www.facebook.com/groups/search"))

    @patch("groups.sync_groups.os.path.exists")
    @patch("groups.sync_groups.open", new_callable=mock_open, read_data="[]")
    @patch("groups.sync_groups.log")
    def test_sync_joined_groups_logic(self, mock_log, mock_file, mock_exists):
        # Setup mock poster
        mock_poster = MagicMock()
        mock_poster.driver = MagicMock()
        
        # Setup mock links
        link1 = MagicMock()
        link1.get_attribute.return_value = "https://www.facebook.com/groups/newgroup1"
        link1.text = "New Group 1"
        
        mock_poster.driver.find_elements.return_value = [link1]
        mock_exists.return_value = True
        
        total_ext, new_synced, total_conf = sync_joined_groups(mock_poster)
        
        self.assertEqual(total_ext, 1)
        self.assertEqual(new_synced, 1)
        self.assertEqual(total_conf, 1)
        
        # Verify navigating to groups landing page
        mock_poster.driver.get.assert_called_with("https://www.facebook.com/groups/")
        # Verify writing updated list
        mock_file.assert_any_call(mock_file.call_args_list[-1][0][0], "w", encoding="utf-8")

    @patch("groups.sync_groups.FacebookPoster")
    @patch("groups.sync_groups.ExecutionTracker")
    @patch("groups.sync_groups.os.path.exists")
    @patch("groups.sync_groups.open", new_callable=mock_open, read_data="[]")
    @patch("groups.sync_groups.log")
    def test_sync_groups_main_flow(self, mock_log, mock_file, mock_exists, mock_tracker_cls, mock_poster_cls):
        # Setup mock poster
        mock_poster = MagicMock()
        mock_poster_cls.return_value = mock_poster
        mock_poster.driver = MagicMock()
        
        # Setup mock links extracted from driver
        link1 = MagicMock()
        link1.get_attribute.return_value = "https://www.facebook.com/groups/newgroup1"
        link1.text = "New Group 1"
        
        mock_poster.driver.find_elements.return_value = [link1]
        mock_exists.return_value = True
        
        main()
        
        # Verify poster was created, logged in, and sync ran
        mock_poster_cls.assert_called_once()
        mock_poster.login.assert_called_once()
        mock_poster.driver.get.assert_called_with("https://www.facebook.com/groups/")
        mock_poster.close.assert_called_once()

if __name__ == "__main__":
    unittest.main()
