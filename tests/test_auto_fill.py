import base64
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, call, patch

# unittest discovery starts with tests/ on sys.path; add the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

settings = types.ModuleType("settings")
settings.CLIENT_ID = "test-client"
settings.NONCE = "test-nonce"
settings.STATE = "test-state"
settings.NRP = "test-user"
settings.PASSWORD = "test-password"
settings.DEFAULT_PENILAIAN = 3
settings.TAHUN_AJARAN = "2026"
settings.SEMESTER_TERM = "1"
sys.modules["settings"] = settings

module_path = Path(__file__).resolve().parents[1] / "auto-fill.py"
spec = importlib.util.spec_from_file_location("auto_fill", module_path)
auto_fill = importlib.util.module_from_spec(spec)
sys.modules["auto_fill"] = auto_fill
spec.loader.exec_module(auto_fill)


class AutoFillTests(unittest.TestCase):
    def test_validate_settings_accepts_valid_score(self):
        auto_fill.validate_settings()

    def test_validate_settings_rejects_out_of_range_score(self):
        settings.DEFAULT_PENILAIAN = 6
        try:
            with self.assertRaises(ValueError):
                auto_fill.validate_settings()
        finally:
            settings.DEFAULT_PENILAIAN = 3

    def test_encrypt_returns_base64_ciphertext(self):
        from Crypto.PublicKey import RSA

        key = RSA.generate(1024)
        result = auto_fill.encrypt("user", "password", key.public_key().export_key().decode())
        decoded = base64.b64decode(result, validate=True)
        self.assertTrue(decoded)

    def test_get_courses_extracts_option_values_and_text(self):
        client = MagicMock()
        first = MagicMock()
        first.text = "<html>home</html>"
        second = MagicMock()
        second.text = """
        <select name="mk_kuesioner" id="mk_kuesioner">
          <option value="">Choose</option>
          <option value="CS101">Computer Science 101</option>
          <option value="MA202">Mathematics 202</option>
        </select>
        """
        client.get.side_effect = [first, second]
        codes, details = auto_fill.get_courses(client)
        self.assertEqual(codes, ["CS101", "MA202"])
        self.assertEqual(details, ["Computer Science 101", "Mathematics 202"])
        self.assertEqual(client.get.call_count, 2)

    def test_get_lecturer_list_only_returns_row_links(self):
        client = MagicMock()
        response = MagicMock()
        response.text = """
        <form name="form2" id="form2">
          <table class="FilterBox">
            <tr><td>Isi Kuesioner <a href="skip.php">Open</a></td></tr>
            <tr><td>Lecturer One <a href="lecturer.php?id=1">Open</a></td></tr>
            <tr><td>Lecturer Two <a href="lecturer.php?id=2">Open</a></td></tr>
          </table>
        </form>
        """
        client.post.return_value = response
        self.assertEqual(
            auto_fill.get_lecturer_list(client, "CS101"),
            ["lecturer.php?id=1", "lecturer.php?id=2"],
        )

    def test_lecturer_page_returns_heading(self):
        client = MagicMock()
        response = MagicMock()
        response.text = """
        <form name="form2" id="form2"><h3>Dr Example</h3></form>
        """
        client.get.return_value = response
        self.assertEqual(
            auto_fill.change_to_lecturer_ipd(client, "lecturer.php?id=1"),
            "Dr Example",
        )

    def test_dry_run_iterates_course_strings_without_submitting(self):
        session = MagicMock()
        session.__enter__.return_value = session
        with (
            patch.object(auto_fill.requests, "Session", return_value=session),
            patch.object(auto_fill, "login"),
            patch.object(auto_fill, "get_courses", return_value=(["A", "B"], ["Course A", "Course B"])),
            patch.object(auto_fill, "change_to_course_ipd", return_value=True) as change_course,
            patch.object(auto_fill, "get_lecturer_list", return_value=[]) as lecturers,
            patch.object(auto_fill, "submit_course_ipd") as submit_course,
            patch.object(auto_fill, "submit_lecturer_ipd") as submit_lecturer,
        ):
            auto_fill.main(submit=False)
        self.assertEqual(change_course.call_args_list, [call(session, "A"), call(session, "B")])
        self.assertEqual(lecturers.call_args_list, [call(session, "A"), call(session, "B")])
        submit_course.assert_not_called()
        submit_lecturer.assert_not_called()

    def test_submit_mode_still_requires_per_form_confirmation(self):
        session = MagicMock()
        session.__enter__.return_value = session
        with (
            patch.object(auto_fill.requests, "Session", return_value=session),
            patch.object(auto_fill, "login"),
            patch.object(auto_fill, "get_courses", return_value=(["A"], ["Course A"])),
            patch.object(auto_fill, "change_to_course_ipd", return_value=True),
            patch.object(auto_fill, "get_lecturer_list", return_value=["lecturer.php?id=1"]),
            patch.object(auto_fill, "change_to_lecturer_ipd", return_value="Dr Example"),
            patch.object(auto_fill, "confirm_submission", return_value=False) as confirm,
            patch.object(auto_fill, "submit_course_ipd") as submit_course,
            patch.object(auto_fill, "submit_lecturer_ipd") as submit_lecturer,
        ):
            auto_fill.main(submit=True)
        self.assertEqual(confirm.call_count, 2)
        submit_course.assert_not_called()
        submit_lecturer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
