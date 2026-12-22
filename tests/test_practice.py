"""EVAL-05: the practice tasks that need no AI model."""
import contextlib
import io
import unittest

from tests import practice_check


@unittest.skipUnless((practice_check.ROOT / "dataset" / "dishes.json").is_file(), "challenge dataset is not installed")
class Practice(unittest.TestCase):
    """Run the same check as the command line."""

    def test_the_eleven_tasks_without_a_model(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = practice_check.main([])
        self.assertEqual(code, 0, output.getvalue())
        self.assertIn("11 of 15 passed, 4 not run", output.getvalue())
