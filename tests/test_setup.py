"""The setup command. Every value here is invented, and the real .env is never read."""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from twiggy import setup

ROOT = Path(__file__).resolve().parents[1]
KEY = "sk-or-v1-invented-0123456789"
ADDRESS = "postgresql://asha:p%23w!x*@db.example:5432/food?sslmode=require&connect_timeout=5"


class Setup(unittest.TestCase):
    """Run the command in a disposable folder that holds the real .env.example."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.template = (ROOT / ".env.example").read_text(encoding="utf-8")
        (self.folder / ".env.example").write_text(self.template, encoding="utf-8")
        self.env = self.folder / ".env"

    def run_setup(self, *answers):
        """Answer each question in order. Return the exit code, printed text and questions."""
        asked, answers, printed = [], list(answers), io.StringIO()

        def ask(prompt):
            """Give the next answer or raise it."""
            asked.append(prompt)
            answer = answers.pop(0)
            if isinstance(answer, type):
                raise answer
            return answer
        with contextlib.redirect_stdout(printed):
            code = setup.main(self.folder, ask)
        self.assertEqual(answers, [], "Fewer questions than expected")
        return code, printed.getvalue(), asked

    def test_new_developer(self):
        """Two pasted values give a complete file with every default, and neither is ever shown."""
        code, printed, asked = self.run_setup(ADDRESS, f"  {KEY}\n", "", "", "", "")
        self.assertEqual((code, asked), (0, [f"{name}: " for name in (
            "TWIGGY_DATABASE", "OPENROUTER_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "BEDROCK_API_KEY",
            "CLAUDE_CODE_OAUTH_TOKEN")]))
        self.assertNotIn(KEY, printed)
        self.assertNotIn("p%23w", printed)
        self.assertIn("low credit limit", printed)
        self.assertEqual(self.env.read_text(encoding="utf-8"),
                         self.template.replace("OPENROUTER_API_KEY=", f"OPENROUTER_API_KEY={KEY}")
                         .replace("TWIGGY_DATABASE=twiggy.db", f"TWIGGY_DATABASE={ADDRESS}"))
        self.assertEqual(sorted(file.name for file in self.folder.iterdir()), [".env", ".env.example"])
        if os.name == "posix":
            self.assertEqual(self.env.stat().st_mode & 0o077, 0)

    def test_existing_file_is_kept(self):
        """A complete file is not touched. An older one gains only what is missing."""
        mine = (f"# mine\nTWIGGY_DATABASE={ADDRESS}\nGENIE_MODEL=my/model\nOPENROUTER_API_KEY={KEY}\n"
                f"GROQ_API_KEY=groq\nGEMINI_API_KEY=google\nBEDROCK_API_KEY=aws\nCLAUDE_CODE_OAUTH_TOKEN=sign-in\nEXTRA='a b'\n")
        self.env.write_text(mine, encoding="utf-8")
        self.assertEqual(self.run_setup()[2], [])
        text = self.env.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(mine))
        self.assertEqual(text.count("GENIE_MODEL="), 1)
        self.assertIn("TWIGGY_STAGE_SECONDS=30", text)
        before = self.env.stat().st_mtime_ns
        self.assertIn("already complete", self.run_setup()[1])
        self.assertEqual((self.env.read_text(encoding="utf-8"), self.env.stat().st_mtime_ns), (text, before))

    def test_skip_then_add_later(self):
        """Skipping still writes the defaults, and the next run asks again."""
        printed = self.run_setup("", "", "", "", "", "")[1]
        self.assertIn("still empty", printed)
        self.assertIn("SQLite", printed)
        self.assertEqual(self.env.read_text(encoding="utf-8"), self.template)
        self.run_setup("", KEY, "groq", "google", "aws", "")
        self.assertIn(f"\nOPENROUTER_API_KEY={KEY}\n", self.env.read_text(encoding="utf-8"))
        self.assertIn("\nTWIGGY_DATABASE=twiggy.db\n", self.env.read_text(encoding="utf-8"))
        self.assertEqual(self.run_setup(ADDRESS, "sign-in")[2], ["TWIGGY_DATABASE: ", "CLAUDE_CODE_OAUTH_TOKEN: "])
        text = self.env.read_text(encoding="utf-8")
        self.assertEqual((text.count("TWIGGY_DATABASE="), text.count(ADDRESS), text.count(KEY)), (1, 1, 1))
        self.assertEqual(self.run_setup()[2], [])

    def test_database_answers(self):
        """Only a PostgreSQL address or a database file name is accepted, and a password is never repeated."""
        bad = ("localhost:5432/food", "mysql://a:hidden@h/food", "postgresql+psycopg2://a:hidden@h/food",
               "postgresql://a:hidden@h", "postgresql://a:hid/den@h/food", "postgresql://a:hid#den@h/food",
               "psql 'postgresql://a:hidden@h/food'", "postgresql:///food")
        _, printed, asked = self.run_setup(*bad, "postgres://a:b@[::1]/food", "", "", "", "", "")
        self.assertEqual(len(asked), len(bad) + 6)
        self.assertNotIn("hid", printed.replace("It stays hidden", ""))
        self.assertIn("\nTWIGGY_DATABASE=postgres://a:b@[::1]/food\n", self.env.read_text(encoding="utf-8"))

    def test_bad_paste_is_asked_again(self):
        """Text that could break the file or add another setting is refused without repeating it."""
        bad = ("two words", "a\nTWIGGY_DATABASE=evil.db", '"quoted"', "a#b", "$HOME", "ключ")
        _, printed, asked = self.run_setup("", *bad, KEY, "", "", "", "")
        self.assertEqual(len(asked), len(bad) + 6)
        for value in bad:
            self.assertNotIn(value, printed)
        self.assertNotIn("evil", self.env.read_text(encoding="utf-8"))

    def test_stopping_saves_nothing(self):
        """Ctrl+C or a closed terminal leaves an existing file as it was."""
        for stop in (KeyboardInterrupt, EOFError):
            self.assertEqual(self.run_setup(stop)[0], 1)
            self.assertFalse(self.env.exists())
        self.env.write_text("GENIE_MODEL=mine\n", encoding="utf-8")
        with mock.patch.object(setup.os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            self.run_setup("", KEY, "", "", "", "")
        self.assertEqual(self.env.read_text(encoding="utf-8"), "GENIE_MODEL=mine\n")
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_real_loader_reads_the_file(self):
        """The documented uv command passes the pasted values to a program unchanged."""
        self.run_setup(ADDRESS + "&x=[a],b", KEY + "+/=:@%~", "", "", "", "")
        code = "import os; print(*(os.environ[n] for n in ('OPENROUTER_API_KEY', 'TWIGGY_DATABASE', 'TWIGGY_STAGE_SECONDS')))"
        clean = {name: value for name, value in os.environ.items() if not name.startswith(("OPENROUTER", "TWIGGY"))}
        result = subprocess.run(["uv", "run", "--no-project", "--env-file", self.env.as_posix(), sys.executable, "-c", code],
                                capture_output=True, text=True, env=clean, timeout=60)
        self.assertEqual(result.stdout.split(), [KEY + "+/=:@%~", ADDRESS + "&x=[a],b", "30"], result.stderr)

    def test_example_covers_every_setting(self):
        """Every setting the application reads is in .env.example, and Git ignores .env."""
        used = {name for file in (ROOT / "twiggy").glob("*.py")
                for name in re.findall(r'os\.environ\.get\("([A-Z_]+)"', file.read_text(encoding="utf-8"))}
        self.assertEqual(used, set(setup._settings(self.template)))
        for name in (".env", ".env.abc123"):
            self.assertEqual(subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", name]).returncode, 0, name)


if __name__ == "__main__":
    unittest.main()
