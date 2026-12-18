import contextlib
import io
import unittest
from unittest.mock import patch

import launcher


class LauncherTests(unittest.TestCase):
    def test_installed_files_and_sessions(self):
        output = io.StringIO()
        with patch("launcher.read_key", side_effect=AssertionError), contextlib.redirect_stdout(output):
            launcher.check_install()
        self.assertIn("owner=1 guest=1 model=off", output.getvalue())

    def test_preconfigured_session_does_not_prompt(self):
        with patch("launcher.read_key", return_value="configured"), patch(
                "launcher.getpass.getpass", side_effect=AssertionError):
            self.assertEqual(launcher.choose_key(), "configured")

    def test_session_prompt_does_not_echo_or_store(self):
        output = io.StringIO()
        with patch("launcher.read_key", return_value=""), patch("launcher.sys.stdin") as stream, \
                patch("launcher.getpass.getpass", side_effect=["invalid input", "temporary-test-value", ""]), \
                contextlib.redirect_stdout(output):
            stream.isatty.return_value = True
            self.assertEqual(launcher.choose_key(), "temporary-test-value")
            self.assertEqual(launcher.choose_key(), "")
        self.assertNotIn("temporary-test-value", output.getvalue())
        self.assertNotIn("invalid input", output.getvalue())

    def test_unattended_launch_never_prompts(self):
        with patch("launcher.read_key", return_value=""), patch("launcher.sys.stdin") as stream, \
                patch("launcher.getpass.getpass", side_effect=AssertionError):
            stream.isatty.return_value = False
            self.assertEqual(launcher.choose_key(), "")

    def test_preview_skips_reading_local_credentials(self):
        with patch("sys.argv", ["launcher", "--preview", "--no-browser"]), \
                patch("launcher.server.Demo") as demo, patch("launcher.read_key", side_effect=AssertionError), \
                contextlib.redirect_stdout(io.StringIO()):
            launcher.server.main(launcher.choose_key)
            self.assertFalse(demo.call_args.args[1].state(False)["enabled"])
