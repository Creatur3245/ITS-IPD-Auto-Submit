"""Offline regression tests for the legacy script's fail-closed entry point."""

import ast
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "auto-fill.py"


class SafetyGuardTests(unittest.TestCase):
    def test_cli_entrypoint_exits_before_calling_legacy_main(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        entrypoint = [
            node
            for node in tree.body
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name)
            and node.test.left.id == "__name__"
        ]

        self.assertEqual(len(entrypoint), 1, "expected one module CLI guard")
        guard = entrypoint[0]
        self.assertEqual(len(guard.body), 1)
        statement = guard.body[0]
        self.assertIsInstance(statement, ast.Raise)
        self.assertIsInstance(statement.exc, ast.Call)
        self.assertIsInstance(statement.exc.func, ast.Name)
        self.assertEqual(statement.exc.func.id, "SystemExit")
        self.assertTrue(statement.exc.args)
        self.assertIsInstance(statement.exc.args[0], ast.Constant)
        self.assertIn("SAFETY BLOCK", statement.exc.args[0].value)

        self.assertFalse(
            any(
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "main"
                for node in guard.body
            ),
            "the CLI guard must not invoke the legacy main routine",
        )


if __name__ == "__main__":
    unittest.main()
