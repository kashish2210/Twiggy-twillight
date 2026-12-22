"""EXTRA-03: follow an order live, lose the connection, come back, cancel, log out and stop the server."""
import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path
from unittest import mock

import httpx2

from tests import test_genie
from tests.live import running_server
from tests.test_genie import NOW, PREVIEW, ROOT
from twiggy import accounts
from twiggy.api import create_app
from twiggy.approval import preview_order
from twiggy.cart import edit_cart
from twiggy.database import open_database
from twiggy.orders import OrderError, cancel_order, order_progress, place_order, track_order

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def read(lines):
    """Turn server-sent lines into (id, event) pairs."""
    events, number = [], None
    for line in lines:
        if line.startswith("id: "):
            number = line[4:]
        elif line.startswith("data: "):
            events.append((number, json.loads(line[6:])))
            number = None
    return events


class Following(test_genie.Chat):
    """Place real orders and follow them."""

    def place(self, stage_seconds=30, now=NOW, token=None):
        """Place one order for the owner of a token and return its ID."""
        with closing(open_database(self.path, create=False)) as db:
            self.user = accounts.authenticate(db, token or self.token, now=NOW)
            edit_cart(db, self.user, "D0001")
            offer = preview_order(db, self.user, now=now)
            return place_order(db, self.user, offer["confirmation_id"], now=now, stage_seconds=stage_seconds)["order"]["order_id"]

    def follow(self, order_id, last=None, auth=None):
        """Read a stream that ends by itself."""
        return self.client.get(f"/api/orders/{order_id}/stream", headers={
            **(self.auth if auth is None else auth), **({"Last-Event-ID": last} if last else {})})

    @contextlib.contextmanager
    def viewer(self, base, order_id, results, last=None, stop_after=None):
        """Follow over a real connection in another thread. Keep each line with its arrival time."""
        opened = threading.Event()

        def listen():
            """Read until the end, or leave after some events."""
            with httpx2.stream("GET", f"{base}/api/orders/{order_id}/stream", timeout=20, headers={
                    **self.auth, **({"Last-Event-ID": last} if last else {})}) as response:
                seen = 0
                for line in response.iter_lines():
                    results.append((time.time(), line))
                    opened.set()
                    seen += line.startswith("data: ")
                    if stop_after and seen == stop_after:
                        return
        thread = threading.Thread(target=listen, daemon=True)
        thread.start()
        self.assertTrue(opened.wait(10), "The stream sent nothing")
        yield
        thread.join(15)
        self.assertFalse(thread.is_alive(), "The stream did not end")

    def test_the_list_agrees_with_tracking(self):
        """At every half second the last step is the tracked status, and next_in names the next change."""
        order_id = self.place()
        with closing(open_database(self.path, create=False)) as db:
            for half in range(0, 301):
                now = NOW + half / 2
                view, tracked = (read(db, self.user, order_id, now=now) for read in (order_progress, track_order))
                self.assertEqual([step["status"] for step in view["steps"]], STAGES[:len(view["steps"])])
                self.assertEqual((view["steps"][-1]["status"], view["steps"][-1]["since"], view["can_cancel"]),
                                 (tracked["status"], tracked["status_since"], tracked["can_cancel"]))
                if view["final"]:
                    self.assertIsNone(view["next_in"])
                    self.assertEqual(tracked["status"], "DELIVERED")
                    continue
                self.assertEqual(len(order_progress(db, self.user, order_id, now=now + view["next_in"])["steps"]),
                                 len(view["steps"]) + 1)
                self.assertEqual(len(order_progress(db, self.user, order_id, now=now + view["next_in"] - 0.01)["steps"]),
                                 len(view["steps"]))

    def test_everything_missed_is_sent_once(self):
        """A late viewer gets the whole story. A returning viewer gets only the rest."""
        self.client.put("/api/profile", headers=self.auth, json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000, "address": "7 Sample Lane"})
        order_id = self.place()
        type(self).now = NOW + 1000
        response = self.follow(order_id)
        self.assertEqual((response.status_code, response.headers["content-type"], response.headers["cache-control"]),
                         (200, "text/event-stream; charset=utf-8", "no-store"))
        events = read(response.text.splitlines())
        self.assertEqual([number for number, _ in events], [f"{order_id}:{number}" for number in range(5)])
        self.assertEqual([event["status"] for _, event in events], STAGES)
        self.assertEqual([event["final"] for _, event in events], [False] * 4 + [True])
        self.assertEqual({(event["can_cancel"], event["total"], event["order_id"]) for _, event in events}, {(False, 343, order_id)})
        for secret in ("Sample Lane", self.token):
            self.assertNotIn(secret, response.text)
        self.assertEqual(read(self.follow(order_id, f"{order_id}:2").text.splitlines()), events[3:])
        finished = self.follow(order_id, f"{order_id}:4")
        self.assertEqual((finished.status_code, finished.text), (204, ""))
        for other in ("ORD-0000000000:4", f"{order_id}:x", f"{order_id}:-1", "4", "x" * 500):
            self.assertEqual(read(self.follow(order_id, other).text.splitlines()), events)
        self.assertEqual(read(self.follow(order_id.lower()).text.splitlines()), events)

    def test_latest_is_the_newest_order(self):
        """'latest' follows the newest order, and an ID from the older one hides nothing."""
        self.assertEqual((self.follow("latest").status_code, self.follow("latest").json()["detail"]), (404, "You have no orders yet"))
        old, new = self.place(), self.place(now=NOW + 5)
        type(self).now = NOW + 1000
        events = read(self.follow("latest", f"{old}:4").text.splitlines())
        self.assertEqual([event["order_id"] for _, event in events], [new] * 5)

    def test_only_the_owner_may_follow(self):
        """Another user's order looks unknown, even with its event ID, and a token is always needed."""
        order_id = self.place()
        type(self).now = NOW + 1000
        self.assertEqual(self.follow(order_id, auth={}).status_code, 401)
        self.start()
        answers = [self.follow(order_id), self.follow(order_id, f"{order_id}:4"), self.follow("ORD-0000000000")]
        self.assertEqual({(answer.status_code, answer.json()["detail"]) for answer in answers}, {(404, "You have no order with this ID")})
        self.assertEqual(self.follow("a%00b").status_code, 422)
        with closing(open_database(self.path, create=False)) as db, self.assertRaises(OrderError):
            order_progress(db, accounts.authenticate(db, self.token, now=NOW), order_id)

    def test_live_with_a_lost_connection(self):
        """Stages arrive when they start. A viewer who left continues without a gap or a repeat."""
        with running_server(create_app(self.path, ask_model=self.model)) as (base, _), mock.patch("twiggy.api.LOOK_SECONDS", 60):
            self.token = httpx2.post(f"{base}/api/eval/token", json={
                "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]
            self.auth = {"Authorization": f"Bearer {self.token}"}
            start = time.time()
            with closing(open_database(self.path, create=False)) as db:
                user = accounts.authenticate(db, self.token)
                edit_cart(db, user, "D0001")
                order_id = place_order(db, user, preview_order(db, user, now=start)["confirmation_id"], now=start,
                                       stage_seconds=0.6)["order"]["order_id"]
            whole, first, rest = [], [], []
            with self.viewer(base, order_id, whole):
                with self.viewer(base, order_id, first, stop_after=2):
                    pass
                with self.viewer(base, order_id, rest, last=read(line for _, line in first)[-1][0]):
                    pass
        events = read(line for _, line in whole)
        self.assertEqual([event["status"] for _, event in events], STAGES)
        self.assertEqual([number for number, _ in read(line for _, line in first) + read(line for _, line in rest)],
                         [number for number, _ in events])
        for number, (at, _) in enumerate(pair for pair in whole if pair[1].startswith("data: ")):
            self.assertGreaterEqual(at - start, number * 0.6 - 0.02)
            self.assertLess(at - start, number * 0.6 + 1.5)

    def test_cancelled_while_watching(self):
        """Two viewers see a cancellation made elsewhere, and the stream ends there."""
        order_id, one, two = self.place(), [], []
        with running_server(create_app(self.path, clock=lambda: self.now, ask_model=self.model)) as (base, _), \
                mock.patch("twiggy.api.LOOK_SECONDS", 0.05):
            with self.viewer(base, order_id, one), self.viewer(base, order_id, two):
                self.assertEqual(self.mcp("cancel_order", order_id=order_id)["status"], "CANCELLED")
        events = read(line for _, line in one)
        self.assertEqual([(number, event["status"], event["can_cancel"], event["final"]) for number, event in events],
                         [(f"{order_id}:0", "PLACED", True, False), (f"{order_id}:5", "CANCELLED", False, True)])
        self.assertEqual(read(line for _, line in two), events)
        type(self).now = NOW + 1000
        self.assertEqual(read(self.follow(order_id).text.splitlines())[-1][1]["status"], "CANCELLED")

    def test_an_order_placed_in_the_chat(self):
        """The order in Genie's answer can be followed, and 'cancel it' in the chat reaches the viewer."""
        self.say("one dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        order_id, lines = self.say("yes")["order"]["order_id"], []
        with running_server(create_app(self.path, clock=lambda: self.now, ask_model=self.model)) as (base, _), \
                mock.patch("twiggy.api.LOOK_SECONDS", 0.05):
            with self.viewer(base, "latest", lines):
                self.say("cancel it", ("cancel_order", {"order_id": order_id}), "It is cancelled.")
        self.assertEqual([event["status"] for _, event in read(line for _, line in lines)], ["PLACED", "CANCELLED"])

    def test_logging_out_ends_the_stream(self):
        """After the token ends, nothing about the order is sent, even if it has changed."""
        order_id, lines = self.place(), []
        with running_server(create_app(self.path, clock=lambda: self.now, ask_model=self.model)) as (base, _), \
                mock.patch("twiggy.api.LOOK_SECONDS", 0.05), mock.patch("twiggy.api.QUIET_SECONDS", 0.1):
            with self.viewer(base, order_id, lines):
                time.sleep(0.4)
                self.client.post("/api/auth/logout", headers=self.auth)
                type(self).now = NOW + 1000
        self.assertEqual([(number, event["type"], event["status"]) for number, event in read(line for _, line in lines)],
                         [(f"{order_id}:0", "status", "PLACED"), (None, "stopped", 401)])
        self.assertIn(": still following", [line for _, line in lines])

    def test_stopping_the_server_ends_the_stream(self):
        """A server that is told to stop does not wait for an order that takes hours."""
        order_id = self.place(stage_seconds=10_000, now=time.time())
        with closing(open_database(self.path, create=False)) as db:
            # The class clock is ahead of the real one, so the token is current for both.
            self.assertEqual(accounts.authenticate(db, self.token), self.user)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        windows = sys.platform == "win32"
        # A virtual environment's python.exe only launches the real one, which would not get the signal.
        python, extra = (sys._base_executable, {"__PYVENV_LAUNCHER__": sys.executable}) if windows else (sys.executable, {})
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen(
                [python, "-B", "-m", "uvicorn", "twiggy.api:create_app", "--factory", "--port", str(port)], cwd=ROOT,
                stdout=log, stderr=log, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if windows else 0,
                env={**os.environ, "TWIGGY_DATABASE": str(self.path), **extra})
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline and process.poll() is None:
                    with contextlib.suppress(OSError):
                        socket.create_connection(("127.0.0.1", port), 1).close()
                        break
                    time.sleep(0.05)
                lines = []
                with self.viewer(f"http://127.0.0.1:{port}", order_id, lines):
                    time.sleep(0.3)
                    process.send_signal(signal.CTRL_BREAK_EVENT if windows else signal.SIGTERM)
                process.wait(10)
            finally:
                process.kill()
                process.wait(10)
            log.seek(0)
            said = log.read().decode(errors="replace")
        self.assertEqual([event["status"] for _, event in read(line for _, line in lines)], ["PLACED"])
        self.assertIn("Application shutdown complete", said)
        self.assertNotIn("Traceback", said)


if __name__ == "__main__":
    import unittest
    unittest.main()
