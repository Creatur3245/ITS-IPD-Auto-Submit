import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import auto_fill
from auto_fill import confirm_submission


class SubmissionSafetyTests(unittest.TestCase):
    def test_default_mode_never_prompts_or_submits(self):
        prompt = Mock()
        self.assertFalse(confirm_submission(False, "course 101", prompt))
        prompt.assert_not_called()


    def test_default_preview_never_reads_settings_or_logs_in(self):
        args = Namespace(submit=False, live_preview=False, limit=None, debug=False)
        with patch("auto_fill.parse_args", return_value=args), \
             patch("auto_fill.validate_settings") as validate, \
             patch("auto_fill.login") as login:
            self.assertEqual(auto_fill.main(), 0)
            validate.assert_not_called()
            login.assert_not_called()

    def test_live_preview_logs_in_but_never_submits(self):
        args = Namespace(submit=False, live_preview=True, limit=None, debug=False)
        with patch("auto_fill.parse_args", return_value=args), \
             patch("auto_fill.validate_settings") as validate, \
             patch("auto_fill.requests.Session") as session_factory, \
             patch("auto_fill.login") as login, \
             patch("auto_fill.get_courses", return_value=[]) as get_courses, \
             patch("auto_fill.submit_course") as submit_course, \
             patch("auto_fill.submit_lecturer") as submit_lecturer:
            session = session_factory.return_value.__enter__.return_value
            self.assertEqual(auto_fill.main(), 0)
            validate.assert_called_once()
            login.assert_called_once_with(session)
            get_courses.assert_called_once_with(session)
            submit_course.assert_not_called()
            submit_lecturer.assert_not_called()


    def test_submission_attempt_ledger_blocks_duplicate_attempts(self):
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "attempts.sqlite3"
            with patch.object(auto_fill, "ATTEMPT_LEDGER_PATH", ledger), \
                 patch.object(auto_fill, "NRP", "test-account"), \
                 patch.object(auto_fill, "TAHUN_AJARAN", "2026"), \
                 patch.object(auto_fill, "SEMESTER_TERM", "1"):
                attempt_id = auto_fill.reserve_submission_attempt("course", "CS101")
                auto_fill.update_submission_attempt(attempt_id, "response_received", 200)
                auto_fill.update_submission_attempt(attempt_id, "portal_verified", 200)
                with self.assertRaisesRegex(RuntimeError, "automatic retry is blocked"):
                    auto_fill.reserve_submission_attempt("course", "CS101")

    def test_submission_attempt_ledger_scopes_attempts_to_term(self):
        with TemporaryDirectory() as directory:
            ledger = Path(directory) / "attempts.sqlite3"
            with patch.object(auto_fill, "ATTEMPT_LEDGER_PATH", ledger), \
                 patch.object(auto_fill, "NRP", "test-account"), \
                 patch.object(auto_fill, "TAHUN_AJARAN", "2026"), \
                 patch.object(auto_fill, "SEMESTER_TERM", "1"):
                first = auto_fill.reserve_submission_attempt("lecturer", "/lecturer/42")
                self.assertTrue(first)
            with patch.object(auto_fill, "ATTEMPT_LEDGER_PATH", ledger), \
                 patch.object(auto_fill, "NRP", "test-account"), \
                 patch.object(auto_fill, "TAHUN_AJARAN", "2026"), \
                 patch.object(auto_fill, "SEMESTER_TERM", "2"):
                second = auto_fill.reserve_submission_attempt("lecturer", "/lecturer/42")
                self.assertNotEqual(first, second)

    def test_submit_flag_still_requires_exact_yes(self):
        self.assertFalse(confirm_submission(True, "course 101", lambda _: "y"))
        self.assertFalse(confirm_submission(True, "course 101", lambda _: "yes"))
        self.assertTrue(confirm_submission(True, "course 101", lambda _: "YES"))


if __name__ == "__main__":
    unittest.main()
