"""LIFE-01, LIFE-02, MCP-08, MCP-09 and the order part of AUTH-01 to AUTH-03."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from tests.databases import new_database
from twiggy import accounts, seed
from twiggy.api import create_app
from twiggy.approval import preview_order
from twiggy.cart import edit_cart
from twiggy.database import open_database
from twiggy.orders import OrderError, cancel_order, place_order, track_order

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
NOW = 1_800_000_000.0
STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


class Rules(unittest.TestCase):
    """Use one invented dish and an exact clock."""

    def setUp(self):
        self.path = new_database(self)
        self.connection = open_database(self.path)
        self.addCleanup(self.connection.close)
        venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
                 "description": "", "lat": 18.0, "lng": 73.0, "rating": 4.0,
                 "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
        dish = {"id": "D1", "restaurant_id": "R1", "name": "Poha", "veg_type": "veg",
                "jain_friendly": True, "spice_level": 2, "allergens": [], "price": 100,
                "prep_minutes": 10, "rating": 4.0}
        seed.seed_catalogue(self.connection, [venue], [dish])
        self.user = self.new_user()

    def new_user(self):
        """Create a vegetarian in Pune."""
        return accounts.create_user(self.connection, accounts.normalize_profile(
            diet="veg", allergens=[], city="Pune"))

    def order(self, user=None, now=NOW, **options):
        """Place one order and return its confirmation ID and public view."""
        user = user or self.user
        edit_cart(self.connection, user, "D1")
        confirmation_id = preview_order(self.connection, user, now=now)["confirmation_id"]
        return confirmation_id, place_order(self.connection, user, confirmation_id, now=now, **options)["order"]

    def track(self, order_id=None, after=0, user=None):
        """Track at a number of seconds after the start."""
        return track_order(self.connection, user or self.user, order_id, now=NOW + after)

    def cancel(self, order_id, after=0, user=None):
        """Cancel at a number of seconds after the start."""
        return cancel_order(self.connection, user or self.user, order_id, now=NOW + after)

    def rows(self):
        """Read all stored orders."""
        return list(map(tuple, self.connection.execute("SELECT * FROM orders ORDER BY rowid")))

    def test_life_01_exact_stages(self):
        """Each stage starts on time, once, in order, and DELIVERED is final."""
        _, order = self.order()
        before, seen = self.rows(), []
        for after in [step / 2 for step in range(0, 301)] + [10 ** 7]:
            view = self.track(order["order_id"], after)
            self.assertEqual(view["status"], STAGES[min(int(after // 30), 4)], after)
            self.assertIs(view["can_cancel"], after < 60)
            changing = {"status", "status_since", "can_cancel"}
            self.assertEqual({key: view[key] for key in view.keys() - changing},
                             {key: order[key] for key in order.keys() - changing})
            if view["status_since"] not in [since for _, since in seen]:
                seen.append((view["status"], view["status_since"]))
        self.assertEqual(seen, [(stage, f"2027-01-15T08:0{at}+00:00") for stage, at in zip(
            STAGES, ("0:00", "0:30", "1:00", "1:30", "2:00"))])
        self.assertEqual(self.rows(), before)

    def test_clock_before_placement(self):
        """A clock that moves back shows the first stage, never an invalid one."""
        _, order = self.order()
        self.assertEqual(self.track(order["order_id"], -500)["status"], "PLACED")

    def test_speed_is_saved_with_the_order(self):
        """Orders keep the speed they were placed with."""
        _, slow = self.order(stage_seconds=100)
        _, fast = self.order(stage_seconds=0.5)
        self.assertEqual(self.track(slow["order_id"], 99)["status"], "PLACED")
        self.assertEqual(self.track(slow["order_id"], 100)["status"], "ACCEPTED")
        self.assertEqual(self.track(fast["order_id"], 2)["status"], "DELIVERED")

    def test_life_02_cancel_in_every_stage(self):
        """Cancelling works until preparation starts, and a refusal changes nothing."""
        for after, allowed in ((0, True), (30, True), (59.999, True), (60, False), (90, False),
                               (120, False), (10 ** 6, False)):
            with self.subTest(after):
                _, order = self.order()
                before = self.rows()
                if allowed:
                    cancelled = self.cancel(order["order_id"], after)
                    self.assertEqual((cancelled["status"], cancelled["can_cancel"]), ("CANCELLED", False))
                    self.assertEqual((cancelled["total"], cancelled["lines"]), (order["total"], order["lines"]))
                else:
                    status = self.track(order["order_id"], after)["status"]
                    with self.assertRaisesRegex(OrderError, f"too late to cancel. The order is {status}"):
                        self.cancel(order["order_id"], after)
                    self.assertEqual(self.rows(), before)

    def test_life_02_cancelled_is_final(self):
        """Time, repeats and a retried placement never revive a cancelled order."""
        confirmation_id, order = self.order()
        cancelled = self.cancel(order["order_id"], 45)
        self.assertEqual(cancelled["status_since"], "2027-01-15T08:00:45+00:00")
        for after in (45, 60, 120, 10 ** 6):
            self.assertEqual(self.track(order["order_id"], after), cancelled)
            self.assertEqual(self.cancel(order["order_id"], after), cancelled)
        again = place_order(self.connection, self.user, confirmation_id, now=NOW + 500)
        self.assertEqual(again["order"], cancelled)
        self.assertEqual(len(self.rows()), 1)

    def test_only_the_owner(self):
        """A foreign order looks the same as an unknown one, for both tools."""
        _, order = self.order()
        other, before = self.new_user(), self.rows()
        for action in (self.track, self.cancel):
            messages = set()
            for order_id, user in ((order["order_id"], other), ("ORD-0000000000", other), ("", self.user),
                                   ("%", self.user), ("' OR 1=1 --", self.user)):
                with self.assertRaises(OrderError) as caught:
                    action(order_id, user=user)
                messages.add(str(caught.exception))
            self.assertEqual(messages, {"You have no order with this ID"})
        with self.assertRaisesRegex(OrderError, "no orders yet"):
            self.track(user=other)
        self.assertEqual(self.rows(), before)

    def test_newest_order_is_the_default(self):
        """Tracking without an ID shows the user's own latest order, even within one second."""
        self.order()
        _, latest = self.order()
        other = self.new_user()
        self.order(user=other, now=NOW + 5)
        self.assertEqual(self.track()["order_id"], latest["order_id"])
        self.assertEqual(self.track(f" {latest['order_id'].lower()} ")["order_id"], latest["order_id"])
        for _ in range(8):
            # Orders placed at the same moment keep the sequence they were placed in.
            _, latest = self.order(now=NOW + 9)
            self.assertEqual(self.track()["order_id"], latest["order_id"])

    def test_parallel_cancel(self):
        """Ten cancellations at different times agree on one result."""
        def attempt(order_id, after):
            """Cancel through a separate connection."""
            with closing(open_database(self.path, create=False)) as connection:
                try:
                    return cancel_order(connection, self.user, order_id, now=NOW + after)["status_since"]
                except OrderError as error:
                    return str(error)
        with ThreadPoolExecutor(10) as pool:
            for _ in range(10):
                _, order = self.order()
                answers = set(pool.map(lambda after: attempt(order["order_id"], after), range(10)))
                self.assertEqual(answers, {self.track(order["order_id"])["status_since"]})


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class ThroughMcp(unittest.TestCase):
    """Follow original orders through the authenticated endpoint."""

    def setUp(self):
        self.path = new_database(self)
        with closing(open_database(self.path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        self.now = NOW
        self.start()

    def start(self, **settings):
        """Start a new server process on the same database."""
        with mock.patch.dict(os.environ, settings):
            self.client = self.enterContext(TestClient(create_app(self.path, clock=lambda: self.now)))

    def call(self, token, tool, **arguments):
        """Return the structured result, or the error text of a refused call."""
        response = self.client.post("/mcp", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()["result"]
        return result["content"][0]["text"] if result.get("isError") else result["structuredContent"]

    def token(self):
        """Create an evaluator in Bengaluru."""
        return self.client.post("/api/eval/token", json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]

    def order(self, token):
        """Order one D0001."""
        self.call(token, "add_to_cart", dish_id="D0001")
        confirmation_id = self.call(token, "preview_order")["confirmation_id"]
        return self.call(token, "place_order", confirmation_id=confirmation_id)["order"]["order_id"]

    def test_mcp_08_delivered_across_a_restart(self):
        """The owner sees every stage in order while the server restarts with a new speed."""
        token, other = self.token(), self.token()
        order_id, seen = self.order(token), []
        for stage in range(6):
            if stage == 2:
                self.start(TWIGGY_STAGE_SECONDS="1")
            order = self.call(token, "track_order", order_id=order_id)
            self.assertEqual(self.call(token, "track_order"), order)
            seen.append(order["status"])
            self.assertIn("no order with this ID", self.call(other, "track_order", order_id=order_id))
            self.now += 30
        self.assertEqual(seen, [*STAGES, "DELIVERED"])
        self.assertIn("too late", self.call(token, "cancel_order", order_id=order_id))
        newer = self.order(token)
        self.now += 4
        self.assertEqual(self.call(token, "track_order")["status"], "DELIVERED")
        self.assertEqual(self.call(token, "track_order")["order_id"], newer)

    def test_mcp_09_cancel(self):
        """Only the owner can cancel, with an ID, and the result stays."""
        token, other = self.token(), self.token()
        order_id = self.order(token)
        self.assertIn("no order with this ID", self.call(other, "cancel_order", order_id=order_id))
        self.assertIsInstance(self.call(token, "cancel_order"), str)
        self.assertIsInstance(self.call(token, "cancel_order", order_id=None), str)
        self.assertEqual(self.call(token, "track_order")["status"], "PLACED")
        cancelled = self.call(token, "cancel_order", order_id=order_id)
        self.assertEqual(cancelled["status"], "CANCELLED")
        self.now += 1000
        self.assertEqual(self.call(token, "cancel_order", order_id=order_id), cancelled)
        self.assertEqual(self.call(token, "track_order", order_id=order_id), cancelled)

    def test_bad_speed_stops_startup(self):
        """A wrong speed setting is reported when the service starts."""
        for value in ("0", "-1", "nan", "inf", "fast", ""):
            with self.subTest(value), mock.patch.dict(os.environ, {"TWIGGY_STAGE_SECONDS": value}):
                with self.assertRaises(ValueError):
                    create_app(self.path)


if __name__ == "__main__":
    unittest.main()
