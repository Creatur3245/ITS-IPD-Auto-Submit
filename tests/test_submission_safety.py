import unittest
from unittest.mock import Mock

from auto_fill import confirm_submission


class SubmissionSafetyTests(unittest.TestCase):
    def test_default_mode_never_prompts_or_submits(self):
        prompt = Mock()
        self.assertFalse(confirm_submission(False, "course 101", prompt))
        prompt.assert_not_called()

    def test_submit_flag_still_requires_exact_yes(self):
        self.assertFalse(confirm_submission(True, "course 101", lambda _: "y"))
        self.assertFalse(confirm_submission(True, "course 101", lambda _: "yes"))
        self.assertTrue(confirm_submission(True, "course 101", lambda _: "YES"))


if __name__ == "__main__":
    unittest.main()
