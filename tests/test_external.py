"""MCP-01 to MCP-10 with AUTH, SAFE and PAY, from outside a separate server process."""
import asyncio
import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from tests import external_check
from tests.databases import new_database
from twiggy import seed
from twiggy.database import open_database

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class Outside(unittest.TestCase):
    """Start the documented command as its own process, with three-second stages."""

    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path, self.log = new_database(self), folder / "server.log"
        with closing(open_database(self.path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"

    @contextlib.contextmanager
    def server(self):
        """Run the server, then stop it at once without a clean shutdown."""
        python, extra = sys.executable, {}
        if sys.platform == "win32":
            # A virtual environment's python.exe only launches the real one, which would outlive a kill.
            python, extra = sys._base_executable, {"__PYVENV_LAUNCHER__": sys.executable}
        with self.log.open("ab") as log:
            process = subprocess.Popen(
                [python, "-B", "-m", "uvicorn", "twiggy.api:create_app", "--factory", "--port", str(self.port)],
                cwd=ROOT, stdout=log, stderr=log,
                env={**os.environ, "TWIGGY_DATABASE": str(self.path), "TWIGGY_STAGE_SECONDS": "3", **extra})
            try:
                deadline = time.monotonic() + 30
                while True:
                    try:
                        socket.create_connection(("127.0.0.1", self.port), 1).close()
                        break
                    except OSError:
                        if process.poll() is not None or time.monotonic() > deadline:
                            self.fail(self.log.read_text(encoding="utf-8", errors="replace"))
                        time.sleep(0.05)
                yield
            finally:
                process.kill()
                process.wait(10)
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", self.port), 1)

    def test_every_check_and_the_stored_result(self):
        """All checks pass, and the database agrees with what the client was told."""
        with self.server():
            run, rows = asyncio.run(external_check.check(self.url, DATASET))
        self.assertEqual([row for row in rows if not row["passed"]], [])
        self.assertEqual(len(rows), 16)
        record = json.loads(external_check.evidence(run, rows))
        self.assertEqual({call["tool"] for call in record["calls"]}, {*external_check.REQUIRED, "no_such_tool"})
        log = self.log.read_text(encoding="utf-8", errors="replace")
        self.assertNotIn("Traceback", log)
        self.assertEqual([label for value, label in run.secrets.items() if value in log], [])
        with closing(open_database(self.path, create=False)) as connection:
            orders = connection.execute("SELECT orders.id, facts, diet, allergens FROM orders "
                                        "JOIN profiles USING (user_id)").fetchall()
            self.assertEqual({row["id"] for row in orders}, run.orders)
            self.assertEqual(len(orders), 9)
            for row in orders:
                for line in json.loads(row["facts"])["lines"]:
                    self.assertTrue(external_check.allowed(
                        run.dishes[line["dish_id"]], row["diet"], json.loads(row["allergens"])), row["id"])

    def test_reconnect_after_a_crash(self):
        """The same token finds its cart, approval and order after the server is killed."""
        run = external_check.Run(self.url, DATASET)

        async def before():
            """Order once, then leave a previewed cart."""
            token = await run.token()
            async with run.connect(token) as user:
                order = await user.buy()
                return token, order, await user.fill(("D0004", 1))

        async def after(token, order, offer):
            """Come back with a new connection."""
            async with run.connect(token) as user:
                self.assertEqual((await user.ok("track_order"))["order_id"], order["order_id"])
                self.assertEqual((await user.ok("view_cart"))["total"], offer["total"])
                placed = await user.ok("place_order", confirmation_id=offer["confirmation_id"])
                self.assertEqual(placed["order"]["total"], 286)
        with self.server():
            state = asyncio.run(before())
        with self.server():
            asyncio.run(after(*state))

    def test_evidence_and_address_are_safe(self):
        """Secrets become labels, and a token never crosses a network unencrypted."""
        run = external_check.Run(self.url, DATASET)
        run.hide("secret-value", "<token>")
        run.log("A", "place_order", {"confirmation_id": "secret-value"}, False, "secret-value is bad")
        text = external_check.evidence(run, [])
        self.assertNotIn("secret-value", text)
        self.assertEqual(text.count("<token>"), 2)
        with self.assertRaisesRegex(RuntimeError, "still holds a secret"):
            external_check.evidence(run, [{"check": "secret-value"}])
        for url in ("http://twiggy.example", "ftp://localhost", "http://localhost.evil.example"):
            with self.assertRaisesRegex(ValueError, "https"):
                external_check.Run(url, DATASET)


if __name__ == "__main__":
    unittest.main()
