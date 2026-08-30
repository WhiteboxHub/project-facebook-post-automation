import unittest
from unittest.mock import patch, MagicMock, mock_open, PropertyMock
import sys
import os

# Add project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.facebook_poster import FacebookPoster
from core.base_poster import any_element_to_be_visible, any_element_to_be_clickable, get_selector

class TestFacebookPosterExpectedConditions(unittest.TestCase):
    def test_any_element_to_be_visible_success(self):
        mock_driver = MagicMock()
        mock_element1 = MagicMock()
        mock_element1.is_displayed.return_value = False
        mock_element2 = MagicMock()
        mock_element2.is_displayed.return_value = True
        
        # First selector fails, second finds element but hidden, third finds visible element
        mock_driver.find_elements.side_effect = [
            [],
            [mock_element1],
            [mock_element2]
        ]
        
        condition = any_element_to_be_visible(["xpath1", "xpath2", "xpath3"])
        result = condition(mock_driver)
        
        self.assertEqual(result, mock_element2)
        self.assertEqual(mock_driver.find_elements.call_count, 3)

    def test_any_element_to_be_visible_failure(self):
        mock_driver = MagicMock()
        mock_driver.find_elements.return_value = []
        
        condition = any_element_to_be_visible(["xpath1", "xpath2"])
        result = condition(mock_driver)
        
        self.assertFalse(result)

    def test_any_element_to_be_clickable_success(self):
        mock_driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True
        mock_element.is_enabled.return_value = True
        
        mock_driver.find_elements.return_value = [mock_element]
        
        condition = any_element_to_be_clickable(["xpath1"])
        result = condition(mock_driver)
        
        self.assertEqual(result, mock_element)

class TestFacebookPoster(unittest.TestCase):
    @patch('core.base_poster.uc.Chrome')
    @patch('core.base_poster.os.path.exists')
    @patch('core.base_poster.open', new_callable=mock_open, read_data='{"last_email": "test@example.com"}')
    def setUp(self, mock_open_file, mock_exists, mock_chrome):
        mock_exists.return_value = False
        self.mock_driver = MagicMock()
        mock_chrome.return_value = self.mock_driver
        
        # Start sleep patcher to avoid test delays
        self.sleep_patch = patch('time.sleep')
        self.mock_sleep = self.sleep_patch.start()
        
        # Instantiate poster
        self.poster = FacebookPoster(email="test@example.com", password="password123", headless=True)

    def tearDown(self):
        self.sleep_patch.stop()

    def test_init_sets_options(self):
        self.assertEqual(self.poster.email, "test@example.com")
        self.assertEqual(self.poster.password, "password123")
        self.assertEqual(self.poster.driver, self.mock_driver)

    @patch('core.utils.log')
    def test_is_logged_in_true(self, mock_log):
        self.mock_driver.current_url = "https://www.facebook.com/home"
        self.mock_driver.find_elements.side_effect = [
            [], # email input check returns empty
            [MagicMock()] # logged_in_elements returns one match
        ]
        
        self.assertTrue(self.poster.is_logged_in())

    @patch('core.utils.log')
    def test_is_logged_in_false(self, mock_log):
        self.mock_driver.current_url = "https://www.facebook.com/login"
        self.mock_driver.find_elements.side_effect = [
            [MagicMock()], # email input visible
        ]
        
        self.assertFalse(self.poster.is_logged_in())

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_login_already_logged_in(self, mock_delay, mock_log):
        with patch.object(self.poster, 'is_logged_in', return_value=True):
            self.poster.login()
            self.mock_driver.get.assert_called_with("https://www.facebook.com/")
            self.mock_driver.find_element.assert_not_called()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_login_normal_flow(self, mock_delay, mock_log):
        # Setup mocks
        mock_email_field = MagicMock()
        mock_pass_field = MagicMock()
        mock_submit_btn = MagicMock()
        
        email_selector = get_selector("email_input")
        pass_selector = get_selector("password_input")
        
        # Mock wait_for_element to match specific selectors to return fields
        def mock_wait(selectors, timeout=15, condition="visible"):
            if selectors == email_selector:
                return mock_email_field
            elif selectors == pass_selector:
                return mock_pass_field
            elif isinstance(selectors, list) and email_selector in selectors:
                return mock_email_field
            elif "@name='login'" in str(selectors):
                return mock_submit_btn
            else:
                raise Exception(f"Not found: {selectors}")
                
        self.poster.wait_for_element = MagicMock(side_effect=mock_wait)
        
        # Mock is_logged_in to first return False, then True (logged in successfully)
        with patch.object(self.poster, 'is_logged_in', side_effect=[False, True]):
            self.poster.login()
            
            mock_email_field.clear.assert_called_once()
            mock_pass_field.clear.assert_called_once()
            mock_submit_btn.click.assert_called_once()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_login_profile_chooser(self, mock_delay, mock_log):
        mock_continue_btn = MagicMock()
        mock_email_field = MagicMock()
        mock_pass_field = MagicMock()
        mock_submit_btn = MagicMock()
        
        email_selector = get_selector("email_input")
        pass_selector = get_selector("password_input")
        continue_selector = get_selector("continue_buttons")
        
        def mock_wait(selectors, timeout=15, condition="visible"):
            if selectors == continue_selector:
                return mock_continue_btn
            elif selectors == email_selector:
                return mock_email_field
            elif selectors == pass_selector:
                return mock_pass_field
            elif isinstance(selectors, list) and email_selector in selectors:
                return mock_continue_btn
            elif "@name='login'" in str(selectors):
                return mock_submit_btn
            else:
                raise Exception(f"Not found: {selectors}")
        
        self.poster.wait_for_element = MagicMock(side_effect=mock_wait)
        
        with patch.object(self.poster, 'is_logged_in', side_effect=[False, True]):
            self.poster.login()
            mock_continue_btn.click.assert_called_once()
            mock_submit_btn.click.assert_called_once()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_post_to_group_success_without_image(self, mock_delay, mock_log):
        mock_write_box = MagicMock()
        mock_post_textbox = MagicMock()
        mock_post_button = MagicMock()
        
        self.poster.wait_for_element = MagicMock(side_effect=[
            mock_write_box, # write box wait
            mock_post_button # submit btn wait
        ])
        
        self.mock_driver.find_elements.side_effect = [
            [], # join_buttons is empty (membership check passes)
            []  # pending_membership is empty (passes check)
        ]
        
        with patch.object(self.poster, 'find_and_type_post_message', return_value=mock_post_textbox) as mock_type:
            with patch.object(self.poster, 'check_for_spam_block', return_value=(False, None)):
                self.poster.post_to_group("https://facebook.com/groups/123", "Hello World", None)
                
                self.mock_driver.execute_script.assert_any_call("arguments[0].click();", mock_write_box)
                mock_type.assert_called_with("Hello World")
                mock_post_button.click.assert_called_once()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_post_to_group_not_a_member(self, mock_delay, mock_log):
        mock_write_box = MagicMock()
        self.poster.wait_for_element = MagicMock(return_value=mock_write_box)
        
        # Membership check: join button is visible
        mock_join_btn = MagicMock()
        mock_join_btn.is_displayed.return_value = True
        self.mock_driver.find_elements.return_value = [mock_join_btn]
        
        with self.assertRaises(Exception) as context:
            self.poster.post_to_group("https://facebook.com/groups/123", "Hello World")
            
        self.assertIn("Not a member of this group", str(context.exception))

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_post_to_group_pending_membership(self, mock_delay, mock_log):
        # Membership check: join button is empty, but pending button is visible
        mock_pending_btn = MagicMock()
        mock_pending_btn.is_displayed.return_value = True
        self.mock_driver.find_elements.side_effect = [
            [],                 # join buttons check (empty, passes check)
            [mock_pending_btn]  # pending buttons check (has visible button)
        ]
        
        with self.assertRaises(Exception) as context:
            self.poster.post_to_group("https://facebook.com/groups/123", "Hello World")
            
        self.assertIn("pending approval", str(context.exception))

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    @patch('core.base_poster.os.path.exists', return_value=True)
    def test_post_to_group_with_image(self, mock_exists, mock_delay, mock_log):
        mock_write_box = MagicMock()
        mock_post_textbox = MagicMock()
        mock_file_input = MagicMock()
        mock_post_button = MagicMock()
        
        self.poster.wait_for_element = MagicMock(side_effect=[
            mock_write_box, # write box wait
            mock_post_button # submit btn wait
        ])
        
        # Membership check (empty lists), then file inputs (non-empty list)
        self.mock_driver.find_elements.side_effect = [
            [], # join buttons check
            [], # pending buttons check
            [mock_file_input] # file inputs check
        ]
        
        with patch.object(self.poster, 'find_and_type_post_message', return_value=mock_post_textbox):
            with patch.object(self.poster, 'check_for_spam_block', return_value=(False, None)):
                self.poster.post_to_group("https://facebook.com/groups/123", "Hello World", "test_image.png")
                
                mock_file_input.send_keys.assert_called_once()
                mock_post_button.click.assert_called_once()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_post_to_profile_success(self, mock_delay, mock_log):
        mock_write_box = MagicMock()
        mock_post_textbox = MagicMock()
        mock_post_button = MagicMock()
        
        self.poster.wait_for_element = MagicMock(side_effect=[
            mock_write_box, # write box wait
            mock_post_button # submit button wait
        ])
        
        with patch.object(self.poster, 'find_and_type_post_message', return_value=mock_post_textbox) as mock_type:
            with patch.object(self.poster, 'check_for_spam_block', return_value=(False, None)):
                self.poster.post_to_profile("My Profile Post")
                
                self.mock_driver.get.assert_called_with("https://www.facebook.com/me")
                self.mock_driver.execute_script.assert_any_call("arguments[0].click();", mock_write_box)
                mock_type.assert_called_with("My Profile Post")
                mock_post_button.click.assert_called_once()

    @patch('core.utils.log')
    @patch('core.utils.human_delay')
    def test_search_and_join_groups_flow(self, mock_delay, mock_log):
        mock_join_btn = MagicMock()
        mock_join_btn.is_displayed.return_value = True
        mock_join_btn.text = "Join"
        mock_join_btn.location = {'x': 100, 'y': 200}
        
        # First return list with join button
        self.mock_driver.find_elements.side_effect = [
            [mock_join_btn], # find_elements for join buttons
        ]
        
        # wait_for_element raises exception on group rules modal check (simulating no rules modal)
        self.poster.wait_for_element = MagicMock(side_effect=Exception("No rules modal"))
        
        with patch.object(self.poster, 'save_group_to_config') as mock_save:
            self.poster.search_and_join_groups(["AI ML"], max_join_overall=1)
            
            self.mock_driver.get.assert_called_with("https://www.facebook.com/groups/search/?q=AI%20ML")
            mock_join_btn.click.assert_called_once()

    def test_is_session_active_true(self):
        self.mock_driver.window_handles = ["window1"]
        self.assertTrue(self.poster.is_session_active())

    def test_is_session_active_false(self):
        # Trigger exception on access using PropertyMock
        type(self.mock_driver).window_handles = PropertyMock(side_effect=Exception("Browser closed"))
        self.assertFalse(self.poster.is_session_active())

    def test_close(self):
        self.poster.close()
        self.mock_driver.quit.assert_called_once()

if __name__ == '__main__':
    unittest.main()
