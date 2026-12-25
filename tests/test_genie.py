"""The code-enforced parts of CHAT-02 to CHAT-07, with a scripted model and no paid calls.

The script stands in for a model, so these tests cannot show that a real model
asks good questions or picks good dishes. That needs the live evaluation.
"""
import asyncio
import json
import os
import shutil
import subprocess
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

import httpx2
from fastapi.testclient import TestClient

from tests.databases import new_database
from twiggy import genie, relay, seed
from twiggy.api import create_app
from twiggy.database import open_database
from twiggy.genie import ModelError, read_answer
from twiggy.model import (ADDRESS, GEMINI_ADDRESS, GROQ_ADDRESS, bedrock, claude_cli, connect_model, gemini, groq,
                          openrouter)

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(os.environ.get("TWIGGY_DATASET", ROOT / "dataset"))
NOW = 1_800_000_000.0
PREVIEW = ("preview_order", {})


class Script:
    """Answer with prepared steps: text, one tool call, a list of tool calls or an error."""

    def __init__(self):
        self.steps, self.seen, self.tools = [], [], []

    async def __call__(self, messages, tools):
        """Play the next step and keep what the model was shown."""
        self.seen.append(json.dumps(messages, ensure_ascii=False))
        self.tools = [tool["name"] for tool in tools]
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        usage = {"prompt_tokens": 100, "completion_tokens": 10, "cost": 0.001}
        if isinstance(step, str):
            return {"content": step}, usage
        calls = step if isinstance(step, list) else [step]
        return {"content": None, "tool_calls": [
            {"id": f"call-{len(self.seen)}-{number}", "type": "function", "function": {
                "name": name, "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments)}}
            for number, (name, arguments) in enumerate(calls)]}, usage


@unittest.skipUnless((DATASET / "dishes.json").is_file(), "challenge dataset is not installed")
class Chat(unittest.TestCase):
    """Talk through the chat route and read the results through MCP. It holds no tests itself."""

    @classmethod
    def setUpClass(cls):
        cls.path = new_database(cls)
        with closing(open_database(cls.path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(DATASET))
        cls.model, cls.now = Script(), NOW
        cls.client = cls.enterClassContext(TestClient(create_app(
            cls.path, clock=lambda: cls.now, ask_model=lambda *call: cls.model(*call))))

    def setUp(self):
        type(self).model, type(self).now = Script(), NOW
        self.start()

    def start(self, **profile):
        """Begin as a new user."""
        self.token = self.client.post("/api/eval/token", json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000, **profile}).json()["token"]
        self.auth, self.turn = {"Authorization": f"Bearer {self.token}"}, 0

    def send(self, text, turn=None):
        """Post one message without changing the local turn."""
        return self.client.post("/api/chat", headers=self.auth, json={
            "turn": self.turn if turn is None else turn, "text": text})

    def say(self, text, *steps):
        """Send a message while the model follows the given steps, and require it to use them all."""
        self.model.steps = list(steps)
        response = self.send(text)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.model.steps, [], "The model was asked fewer times than expected")
        self.turn = response.json()["turn"]
        return response.json()

    def mcp(self, tool, **arguments):
        """Call a tool directly, outside the chat."""
        result = self.client.post("/mcp", headers={**self.auth, "Accept": "application/json, text/event-stream"}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": arguments}}).json()["result"]
        return result["content"][0]["text"] if result.get("isError") else result["structuredContent"]

    def cart(self):
        """Read the cart as dish quantities."""
        return {line["dish_id"]: line["quantity"] for line in self.mcp("view_cart")["lines"]}

    def orders(self):
        """Count this user's orders in the database."""
        with closing(open_database(self.path, create=False)) as connection:
            user = connection.execute("SELECT max(id) FROM users").fetchone()[0]
            return connection.execute("SELECT count(*) FROM orders WHERE user_id = ?", (user,)).fetchone()[0]


class Conversation(Chat):
    """Check the rules of the conversation."""

    def test_chat_02_quantities_and_fresh_previews(self):
        """Pick, make it two, then 'yes, but only one' gives 1, 2 and 1 with no early order."""
        first = self.say("the Mysore masala dosa from Chaat Hub 1", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual((first["kind"], first["preview"]["total"], self.cart()), ("approval", 343, {"D0001": 1}))
        self.assertIn("1 × Mysore Masala Dosa, ₹343", first["reply"])
        self.say("make it two", ("add_to_cart", {"dish_id": "D0001", "mode": "set", "quantity": 2}), PREVIEW)
        self.assertEqual(self.cart(), {"D0001": 2})
        third = self.say("yes, but only one", ("add_to_cart", {"dish_id": "D0001", "mode": "set", "quantity": 1}), PREVIEW)
        self.assertEqual((third["kind"], self.cart(), self.orders()), ("approval", {"D0001": 1}, 0))
        placed = self.say("Yes!")
        self.assertEqual((placed["kind"], placed["order"]["total"], self.orders()), ("placed", 343, 1))
        self.assertEqual((self.cart(), placed["usage"]["model_calls"]), ({}, 0))
        self.assertIn(placed["order"]["order_id"], placed["reply"])

    def test_chat_03_swap(self):
        """A swap keeps the quantity. A refused swap keeps the old line."""
        self.say("two of D0601", ("add_to_cart", {"dish_id": "D0601", "quantity": 2}), PREVIEW)
        self.say("swap it for something less spicy", ("add_to_cart", {"dish_id": "D0602", "replace_dish_id": "D0601"}), PREVIEW)
        self.assertEqual(self.cart(), {"D0602": 2})
        answer = self.say("swap it for D0002", ("add_to_cart", {"dish_id": "D0002", "replace_dish_id": "D0602"}),
                          "That dish is not vegetarian.")
        self.assertEqual((answer["kind"], self.cart()), ("answer", {"D0602": 2}))
        self.assertIn("not allowed", answer["calls"][-1]["note"])

    def test_chat_05_only_a_clear_yes_to_the_latest_preview(self):
        """Refusals, conditions, quotes, an early yes and an old yes order nothing."""
        self.say("yes", "What would you like?")
        for text in ("no", "maybe", '"yes"', "my friend said yes", "yes?", "yes and add a dosa", "not yes", "ye s"):
            with self.subTest(text):
                self.say("dosa", ("add_to_cart", {"dish_id": "D0001", "replace_cart": True}), PREVIEW)
                self.say(text, *([] if read_answer(text) else ["Okay."]))
                late = self.say("yes", "Shall I show the order again?")
                self.assertEqual((late["kind"], self.orders()), ("answer", 0))
        self.assertTrue(self.cart())
        self.say("order it now", PREVIEW)
        self.assertEqual(self.say("yes please")["kind"], "placed")
        self.assertEqual(self.orders(), 1)

    def test_chat_05_duplicates_and_old_tabs(self):
        """A repeated message gives the same answer. A yes must answer the newest reply."""
        self.say("five dosas and an upma", [("add_to_cart", {"dish_id": "D0001", "quantity": 5}),
                                            ("add_to_cart", {"dish_id": "D0004"})], PREVIEW)
        seen = self.turn
        first = self.say("yes")
        self.assertEqual((first["kind"], self.orders()), ("approval", 0))
        self.assertIn("₹2,001 is above ₹2,000", first["reply"])
        for _ in range(3):
            self.assertEqual(self.send("yes", seen).json(), first)
        for turn, text in ((seen, "ok"), (seen - 1, "yes"), (seen + 5, "yes")):
            self.assertEqual(self.send(text, turn).status_code, 409)
        self.assertEqual(self.orders(), 0)
        placed = self.say("yes")
        self.assertEqual((placed["kind"], placed["order"]["total"], self.orders()), ("placed", 2001, 1))
        self.assertEqual(self.send("yes", self.turn - 1).json(), placed)
        self.assertEqual(self.orders(), 1)

    def test_parallel_yes(self):
        """The same yes sent ten times at once orders once and answers alike."""
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        with ThreadPoolExecutor(10) as pool:
            answers = [response.json() for response in pool.map(lambda _: self.send("yes"), range(10))]
        self.assertEqual({answer["order"]["order_id"] for answer in answers}, {answers[0]["order"]["order_id"]})
        self.assertEqual(self.orders(), 1)

    def test_pay_07_budget_is_a_separate_question(self):
        """Agreeing to pass the saved budget does not order. The saved budget stays."""
        self.start(budget=500)
        shown = self.say("two dosas", ("add_to_cart", {"dish_id": "D0001", "quantity": 2}), PREVIEW)
        self.assertIn("₹186 over your budget", shown["reply"])
        self.assertTrue(shown["preview"]["over_budget"])
        agreed = self.say("yes")
        self.assertEqual((agreed["kind"], self.orders()), ("approval", 0))
        self.assertIn("Reply yes to place this order", agreed["reply"])
        self.assertFalse(agreed["preview"]["over_budget"])
        self.say("make it three", ("add_to_cart", {"dish_id": "D0001", "mode": "set", "quantity": 3}), PREVIEW)
        self.assertEqual((self.say("yes")["kind"], self.orders()), ("approval", 0))
        self.assertEqual((self.say("yes")["kind"], self.orders()), ("placed", 1))
        self.assertEqual(self.client.get("/api/profile", headers=self.auth).json()["budget"], 500)

    def test_pay_04_changed_or_expired_offer(self):
        """A yes to an offer that changed or expired shows the current one instead."""
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.mcp("add_to_cart", dish_id="D0004")
        answer = self.say("yes")
        self.assertEqual((answer["kind"], answer["preview"]["total"], self.orders()), ("approval", 629, 0))
        type(self).now += 300
        answer = self.say("yes")
        self.assertEqual((answer["kind"], self.orders()), ("approval", 0))
        self.assertIn("Nothing is ordered", answer["reply"])
        self.client.put("/api/profile", headers=self.auth, json={
            "diet": "jain", "allergens": [], "city": "Bengaluru", "budget": 5000})
        answer = self.say("yes")
        self.assertEqual((answer["kind"], self.orders()), ("answer", 0))
        self.assertIn("D0001 is no longer allowed", answer["reply"])

    def test_model_cannot_order(self):
        """The model has no order tool, never sees a confirmation ID and cannot say yes for the user."""
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual(set(self.model.tools), {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
                                                 "preview_order", "track_order", "cancel_order", "past_orders"})
        with closing(open_database(self.path, create=False)) as connection:
            state = connection.execute("SELECT state FROM chats ORDER BY user_id DESC").fetchone()[0]
        secret = json.loads(state)["pending"]["confirmation_id"]
        self.say("thanks", "What next?")
        self.assertIn("preview_order", self.model.seen[-1])
        self.assertNotIn(secret, "".join(self.model.seen))
        # Even a model that somehow learned the ID cannot use it.
        answer = self.say("hmm, how spicy is it?", ("place_order", {"confirmation_id": secret}), ("place_order", "{}"),
                          "yes. Your order has been placed!")
        self.assertEqual(([call["ok"] for call in answer["calls"] if call["tool"] == "place_order"], self.orders()),
                         ([False, False], 0))
        self.assertIn("nothing in your current cart has been ordered", answer["reply"])
        self.assertNotIn(secret, json.dumps(answer))
        self.assertNotIn(secret, self.client.get("/api/chat", headers=self.auth).text)

    def test_address_stays_in_the_app(self):
        """The user sees the delivery address. The model never receives it, now or in later turns."""
        self.client.put("/api/profile", headers=self.auth, json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000, "address": "7 Private Lane"})
        shown = self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertIn("to 7 Private Lane", shown["reply"])
        self.assertEqual(shown["preview"]["deliver_to"], "7 Private Lane")
        self.say("is it spicy?", "A little.")
        self.say("order it", PREVIEW)
        self.say("yes")
        for number in range(4):
            self.say(f"where is it? {number}", ("track_order", {}), "On its way.")
        self.assertIn("the saved delivery place", "".join(self.model.seen))
        self.assertNotIn("Private Lane", "".join(self.model.seen))
        self.assertIn("7 Private Lane", self.client.get("/api/chat", headers=self.auth).text)

    def test_model_cannot_hide_the_preview(self):
        """The shown order comes from the tool, and calls after a preview do not run."""
        answer = self.say("a dosa", [("add_to_cart", {"dish_id": "D0001"}), PREVIEW,
                                     ("add_to_cart", {"dish_id": "D0004", "quantity": 9})])
        self.assertEqual((self.cart(), answer["preview"]["total"]), ({"D0001": 1}, 343))
        self.assertIn("Total ₹343, about 38 minutes, to Central point in Bengaluru", answer["reply"])

    def test_safe_limits_from_the_chat_stay(self):
        """A model that forgets an earlier exclusion is still held to it, until an order is placed."""
        self.start(diet="nonveg")
        self.say("no dairy please", ("search_restaurants", {"exclude_allergens": ["dairy"], "diet": "veg"}), "Try these.")
        # D0153 contains dairy and D0002 is not vegetarian. This user could otherwise have both.
        for dish_id in ("D0153", "D0002"):
            answer = self.say("add that", ("add_to_cart", {"dish_id": dish_id, "diet": "nonveg", "exclude_allergens": []}),
                              "I cannot add it.")
            self.assertIn("not allowed", answer["calls"][-1]["note"])
        self.assertEqual(self.cart(), {})
        self.say("bad tag", ("search_restaurants", {"exclude_allergens": ["sesame"]}), "Unknown allergen.")
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual(self.say("yes")["kind"], "placed")
        self.say("now D0002", ("add_to_cart", {"dish_id": "D0002"}), PREVIEW)
        self.assertEqual(self.cart(), {"D0002": 1})

    def test_cancel_needs_the_users_word(self):
        """Genie cancels only when this message says so."""
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        order_id = self.say("yes")["order"]["order_id"]
        self.say("thanks", ("cancel_order", {"order_id": order_id}), "Enjoy!")
        self.assertEqual(self.mcp("track_order")["status"], "PLACED")
        self.say("please cancel my order", ("cancel_order", {"order_id": order_id}), "Cancelled.")
        self.assertEqual(self.mcp("track_order")["status"], "CANCELLED")

    def test_chat_06_model_faults(self):
        """Faults end with the real cart, no order and a chat that still works."""
        broken = ModelError("down")
        for steps, cart in (([broken], {}), ([ModelError("busy", True)] * 2, {}), ([""], {}), ([ValueError("bug")], {}),
                            ([("add_to_cart", {"dish_id": "D0001"}), broken], {"D0001": 1})):
            with self.subTest(steps):
                answer = self.say("a dosa", *steps)
                self.assertEqual((answer["kind"], self.cart(), self.orders()), ("error", cart, 0))
        self.assertIn("1 × Mysore Masala Dosa", answer["reply"])
        self.assertEqual(self.say("wrong key", broken)["usage"]["cost"], 0)
        with self.assertLogs("twiggy.genie", "WARNING") as logged:
            answer = self.say("again", ModelError("busy", True), "I am back.")
        self.assertIn("busy", logged.output[0])
        self.assertEqual((answer["reply"], answer["usage"]["model_calls"]), ("I am back.", 2))
        self.assertIsNone(answer["usage"]["cost"], "A lost call may have been billed")
        self.assertEqual(self.say("hello", "Hi.")["usage"]["cost"], 0.001)

    def test_chat_06_bad_calls_and_loops(self):
        """Malformed, unknown and repeated calls are stopped, and loops end."""
        add = ("add_to_cart", {"dish_id": "D0001"})
        answer = self.say("a dosa", [("add_to_cart", "{"), ("add_to_cart", "[1]"), ("drop_tables", {}), add, add, add],
                          ("add_to_cart", {"dish_id": "D0001", "quantity": 1.5}), ("add_to_cart", {"dish_id": None}), "Added.")
        self.assertEqual(self.cart(), {"D0001": 1})
        self.assertEqual(sum(call["ok"] and call["tool"] == "add_to_cart" for call in answer["calls"]), 1)
        answer = self.say("loop", *[("view_cart", {})] * genie.MODEL_CALLS)
        self.assertEqual(answer["kind"], "error")
        answer = self.say("flood", [("get_menu", {"restaurant_id": "R001"})] * 40, "Done.")
        self.assertEqual(sum(call["ok"] and call["tool"] == "get_menu" for call in answer["calls"]), genie.TOOL_CALLS)

    def test_chat_06_slow_model(self):
        """A turn has a time limit, and an edit made before it is reported."""
        async def slow(messages, tools):
            """Edit the cart, then hang."""
            if "tool_calls" not in str(messages):
                return {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
                    "name": "add_to_cart", "arguments": '{"dish_id": "D0001"}'}}]}, {}
            await asyncio.sleep(60)
        type(self).model = slow
        with mock.patch.object(genie, "TURN_SECONDS", 1):
            answer = self.send("a dosa").json()
        self.assertEqual((answer["kind"], self.cart()), ("error", {"D0001": 1}))
        self.assertIn("Mysore Masala Dosa", answer["reply"])
        self.assertIsNone(answer["usage"]["cost"])

    def test_chat_07_every_effect_has_a_call(self):
        """A recommendation writes nothing. The trace matches the cart."""
        answer = self.say("any ideas?", ("search_restaurants", {"max_price": 200}), "Try the poha.")
        self.assertEqual([call["tool"] for call in answer["calls"]], ["view_cart", "search_restaurants"])
        self.assertEqual((self.cart(), answer["preview"], answer["kind"]), ({}, None, "answer"))
        answer = self.say("order a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        self.assertEqual([(call["tool"], call["ok"]) for call in answer["calls"]],
                         [("view_cart", True), ("add_to_cart", True), ("preview_order", True)])
        self.assertEqual(self.cart(), {"D0001": 1})

    def test_the_model_sees_the_cart_and_recent_turns(self):
        """'Make it two' can be understood. Old tool results are dropped to save money."""
        self.say("a dosa", ("search_restaurants", {}), ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        for number in range(3):
            self.say(f"question {number}", f"answer {number}")
        shown = json.loads(self.model.seen[-1])
        self.assertIn('"dish_id": "D0001"', shown[0]["content"])
        self.assertEqual([message["role"] for message in shown],
                         ["system", "user", "assistant", "user", "assistant", "user", "assistant", "user"])
        self.assertEqual((shown[1]["content"], shown[-1]["content"]), ("a dosa", "question 2"))
        self.assertNotIn("tool_calls", self.model.seen[-1])

    def test_the_model_is_told_which_letters_to_use(self):
        """The reminder follows the latest message, not the earlier ones, and stands at the end of the instructions."""
        for text, letters in (("मुझे कुछ तीखा चाहिए", "Devanagari"), ("something spicy", "Latin"), ("mujhe dosa chahiye", "Latin"),
                              ("ஒரு தோசை வேண்டும்", "Tamil"), ("एक plain dosa चाहिए मुझे अभी", "Devanagari"), ("2 🍕?", None)):
            with self.subTest(text):
                self.say(text, "Okay.")
                system = json.loads(self.model.seen[-1])[0]["content"]
                self.assertIn("in the language of the user's latest message", system)
                self.assertEqual(system.rpartition("latest message is in ")[2].partition(" letters")[0] if letters else
                                 "latest message is in " in system, letters or False)

    def test_chats_are_private_and_can_be_forgotten(self):
        """Another user sees nothing. Forgetting a chat ends its approval but keeps the cart."""
        self.say("a dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW)
        history = self.client.get("/api/chat", headers=self.auth).json()
        self.assertEqual(([line["role"] for line in history["lines"]], history["last"]["kind"]),
                         (["user", "assistant"], "approval"))
        first = self.auth
        self.start()
        self.assertEqual(self.client.get("/api/chat", headers=self.auth).json(), {"turn": 0, "lines": [], "last": None})
        self.assertEqual(self.say("yes", "Yes to what?")["kind"], "answer")
        self.auth, self.turn = first, 0
        self.assertEqual(self.client.delete("/api/chat", headers=self.auth).status_code, 204)
        self.assertEqual(self.say("yes", "Yes to what?")["kind"], "answer")
        self.assertEqual(self.cart(), {"D0001": 1})

    def test_bad_requests(self):
        """Chat needs a bearer, a turn and real text."""
        self.assertEqual(self.client.post("/api/chat", json={"turn": 0, "text": "hi"}).status_code, 401)
        for body in ({"text": "hi"}, {"turn": 0}, {"turn": 0, "text": "  "}, {"turn": -1, "text": "hi"},
                     {"turn": 0, "text": "x" * 1001}, {"turn": 0, "text": "hi", "user_id": 1}, {"turn": "0", "text": "hi"}):
            with self.subTest(body):
                self.assertEqual(self.client.post("/api/chat", headers=self.auth, json=body).status_code, 422)
        self.assertEqual(self.model.seen, [])

    def test_daily_limits(self):
        """A full day is refused before the model is asked, but a waiting yes still counts and works."""
        now = [NOW]
        script = Script()
        with mock.patch.dict(os.environ, {"TWIGGY_DAILY_CHATS": "4", "TWIGGY_DAILY_CHATS_EACH": "2"}), \
                TestClient(create_app(self.path, clock=lambda: now[0], ask_model=script)) as client:
            def new_user():
                """Get a token for another user."""
                sent = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
                return {"Authorization": f"Bearer {sent.json()['token']}"}

            def say(auth, turn, text="hi", *steps):
                """Send one message with a prepared answer."""
                script.steps[:] = steps or ["Hello."]
                return client.post("/api/chat", headers=auth, json={"turn": turn, "text": text})
            first, second, third = new_user(), new_user(), new_user()
            self.assertEqual(say(first, 0).status_code, 200)
            self.assertEqual(say(first, 0).json()["turn"], 1, "a repeat is not a new message")
            shown = say(first, 1, "one dosa", ("add_to_cart", {"dish_id": "D0001"}), PREVIEW).json()
            self.assertEqual(shown["kind"], "approval")
            self.assertEqual(say(first, 2, "yes").json()["kind"], "placed")
            asked = len(script.seen)
            refused = say(first, 3)
            self.assertEqual((refused.status_code, len(script.seen)), (429, asked))
            self.assertEqual(client.get("/api/chat", headers=first).json()["turn"], 3)
            self.assertEqual(say(second, 0).status_code, 200)
            self.assertEqual(say(third, 0).status_code, 429, "everyone together reached four")
            self.assertEqual(client.get("/api/profile", headers=third).status_code, 200)
            now[0] += 86400
            self.assertEqual(say(third, 0).status_code, 200)
        for wrong in ("-1", "many", "1.5"):
            with mock.patch.dict(os.environ, {"TWIGGY_DAILY_CHATS": wrong}), self.assertRaises(ValueError):
                create_app(self.path)

    def test_demo_ends(self):
        """A demo has three answers. A failed one is free, and signing up continues the same chat and cart."""
        script = Script()
        person = {"diet": "veg", "allergens": [], "city": "Bengaluru"}
        with TestClient(create_app(self.path, clock=lambda: NOW, ask_model=script)) as client:
            auth = {"Authorization": f"Bearer {client.post('/api/auth/demo', json=person).json()['token']}"}

            def say(turn, *steps, text="hi"):
                """Send one message with a prepared answer."""
                script.steps[:] = steps
                return client.post("/api/chat", headers=auth, json={"turn": turn, "text": text})

            def left():
                """Read how many messages the demo still has."""
                return client.get("/api/profile", headers=auth).json().get("demo_messages_left")
            self.assertEqual(say(0, ModelError("down", retry=False)).json()["kind"], "error")
            self.assertEqual(left(), 3)
            say(1, "Hello.")
            say(2, "Hello again.")
            self.assertEqual(left(), 1)
            client.post("/api/chat", headers=auth, json={"turn": 3, "text": "Review my order", "action": "preview"})
            self.assertEqual(left(), 1, "a review uses no message")
            self.assertEqual(say(4, ("add_to_cart", {"dish_id": "D0001"}), PREVIEW, text="one dosa").json()["kind"], "approval")
            asked = len(script.seen)
            refused = say(5, "Never sent.", text="yes")
            self.assertEqual((refused.status_code, len(script.seen), left()), (403, asked, 0))
            self.assertIn("Create a free account", refused.json()["detail"])
            token = client.post("/api/auth/signup", headers=auth, json={
                "email": "a@example.com", "password": "eight or more", "profile": person}).json()["token"]
            auth = {"Authorization": f"Bearer {token}"}
            self.assertIsNone(left())
            self.assertEqual(say(5, text="yes").json()["kind"], "placed")
            with mock.patch.dict(os.environ, {"TWIGGY_DEMO_CHATS": "0"}), \
                    TestClient(create_app(self.path, clock=lambda: NOW, ask_model=script)) as free:
                demo = {"Authorization": f"Bearer {free.post('/api/auth/demo', json=person).json()['token']}"}
                self.assertIsNone(free.get("/api/profile", headers=demo).json().get("demo_messages_left"))

    def test_choosing_a_model(self):
        """Only offered models can be chosen, the first is the default, and no thoughts reach the next model."""
        first, second = Script(), Script()
        with TestClient(create_app(self.path, clock=lambda: NOW, ask_model={
                "claude-cli/sonnet": first, "bedrock/global.openai.gpt-6-luna": second})) as client:
            self.assertEqual(client.get("/api/models").status_code, 401)
            offered = client.get("/api/models", headers=self.auth).json()
            self.assertEqual([one["name"] for one in offered], ["Claude Sonnet on this computer", "GPT-6 Luna"])

            def say(turn, **extra):
                """Send one message."""
                return client.post("/api/chat", headers=self.auth, json={"turn": turn, "text": "hi", **extra})
            self.assertEqual(say(0, model="bedrock/anything-else").status_code, 422)
            self.assertEqual((first.seen, second.seen), ([], []))

            async def thinking(messages, tools):
                """Look at the cart with a hidden thought, then answer."""
                if messages[-1]["role"] == "tool":
                    self.assertEqual(messages[-2]["thoughts"], ["secret"])
                    return {"content": "Hello from one."}, {}
                return {"content": None, "thoughts": ["secret"], "reasoning_details": ["secret"], "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "view_cart", "arguments": "{}"}}]}, {}
            with mock.patch.object(Script, "__call__", lambda script, *call: thinking(*call)):
                self.assertEqual(say(0).json()["reply"], "Hello from one.")
            second.steps[:] = ["Hello from two."]
            self.assertEqual(say(1, model=offered[1]["id"]).json()["reply"], "Hello from two.")
            self.assertEqual((first.seen, len(second.seen)), ([], 1))
            self.assertIn("view_cart", str(second.seen))
            self.assertNotIn("secret", str(second.seen))

    def test_a_model_at_its_limit(self):
        """Another model answers. The one at its limit is not asked again until the limit ends."""
        now, calls = [NOW], []

        async def limited(messages, tools):
            """Report a limit that lasts an hour."""
            calls.append(1)
            raise ModelError("limit", retry=True, limited=True, wait=3600)
        other = Script()
        other.steps[:] = ["Hello from two.", "Two again.", "Still two."]
        with TestClient(create_app(self.path, clock=lambda: now[0], ask_model={"groq/a": limited, "gemini/b": other})) as client:
            def say(turn, **extra):
                """Send one message."""
                return client.post("/api/chat", headers=self.auth, json={"turn": turn, "text": "hi", **extra})

            def offered():
                """Read which models can answer now."""
                return [one["available"] for one in client.get("/api/models", headers=self.auth).json()]
            self.assertEqual(offered(), [True, True])
            answer = say(0, model="groq/a").json()
            self.assertEqual((answer["kind"], answer["reply"]), ("answer", "Hello from two."))
            self.assertEqual((len(calls), offered()), (1, [False, True]), "a long limit is not tried twice")
            self.assertEqual((say(1, model="groq/a").json()["reply"], len(calls)), ("Two again.", 1))
            now[0] += 3601
            self.assertEqual(offered(), [True, True])
            self.assertEqual((say(2, model="groq/a").json()["reply"], len(calls)), ("Still two.", 2))

    def test_every_model_at_its_limit(self):
        """Only when no model is left does the user read that, and the next message is refused without counting."""
        calls = []

        def busy(name):
            """Build a model that reports a long limit."""
            async def model(messages, tools):
                calls.append(name)
                raise ModelError("limit", retry=True, limited=True, wait=3600)
            return model
        with TestClient(create_app(self.path, clock=lambda: NOW, ask_model={name: busy(name) for name in "abc"})) as client:
            answer = client.post("/api/chat", headers=self.auth, json={"turn": 0, "text": "hi", "model": "b"}).json()
            self.assertEqual((answer["kind"], calls), ("error", ["b", "a", "c"]), "the choice first, then the given order")
            self.assertIn("currently not available", answer["reply"])
            refused = client.post("/api/chat", headers=self.auth, json={"turn": 1, "text": "hi"})
            self.assertEqual((refused.status_code, len(calls)), (503, 3))
            self.assertIn("currently not available", refused.json()["detail"])

    def test_switch_in_the_middle_of_an_answer(self):
        """The next model goes on from the finished steps. Nothing is added twice, and private notes stay behind."""
        asked = []

        async def first(messages, tools):
            """Add a dish, then reach a limit."""
            asked.append("first")
            if len(asked) > 1:
                raise ModelError("limit", retry=True, limited=True, wait=30)
            return {"content": None, "reasoning_details": ["SECRET"], "tool_calls": [{
                "id": "1", "type": "function", "extra_content": {"google": {"thought_signature": "SECRET"}},
                "function": {"name": "add_to_cart", "arguments": '{"dish_id": "D0001"}'}}]}, {}
        second = Script()
        second.steps[:] = [PREVIEW]
        with TestClient(create_app(self.path, clock=lambda: NOW, ask_model={"a": first, "b": second})) as client:
            answer = client.post("/api/chat", headers=self.auth, json={"turn": 0, "text": "add the dosa"}).json()
        self.assertEqual((answer["kind"], answer["preview"]["item_count"], self.cart()), ("approval", 1, {"D0001": 1}))
        self.assertEqual((asked, answer["usage"]["model_calls"]), (["first", "first"], 3))
        self.assertIn("add_to_cart", second.seen[0])
        self.assertNotIn("SECRET", second.seen[0])

    def test_every_fault_switches(self):
        """A wrong key, a crash, silence or an empty answer moves on. That model is asked last for a while."""
        async def silent():
            """Never answer."""
            await asyncio.sleep(30)

        async def crash():
            """Fail in a way that nobody planned."""
            raise ValueError("bug")

        async def refuse():
            """Refuse the key."""
            raise ModelError("refused (401)")

        async def empty():
            """Answer with nothing."""
            return {"content": " "}, {}
        for number, fault in enumerate((silent, crash, refuse, empty)):
            calls, second = [], Script()
            second.steps[:] = ["Here.", "Again."]

            async def broken(messages, tools, fault=fault, calls=calls):
                """Fail in the chosen way."""
                calls.append(1)
                return await fault()
            with self.subTest(fault.__name__), mock.patch.object(relay, "SWITCH_SECONDS", 0.2), \
                    TestClient(create_app(self.path, clock=lambda: NOW, ask_model={"a": broken, "b": second})) as client:
                replies = [client.post("/api/chat", headers=self.auth, json={"turn": 2 * number + turn, "text": "hi"}).json()["reply"]
                           for turn in (0, 1)]
                self.assertEqual((replies, len(calls)), (["Here.", "Again."], 1))
                self.assertTrue(client.get("/api/models", headers=self.auth).json()[0]["available"], "no limit was reported")

    def test_a_short_limit_is_waited_out(self):
        """A limit of a moment costs a moment, and the user never sees it."""
        script = Script()
        script.steps[:] = ["Here I am."]
        failures = [ModelError("limit", retry=True, limited=True, wait=0.01)]

        async def busy(messages, tools):
            """Fail once, then answer."""
            if failures:
                raise failures.pop()
            return await script(messages, tools)
        with TestClient(create_app(self.path, clock=lambda: NOW, ask_model={"groq/a": busy})) as client:
            answer = client.post("/api/chat", headers=self.auth, json={"turn": 0, "text": "hi"}).json()
            self.assertEqual(answer["reply"], "Here I am.")
            self.assertTrue(client.get("/api/models", headers=self.auth).json()[0]["available"])

    def test_choices_come_from_the_settings(self):
        """A choice without its key is left out, and the first one that works is the default."""
        haiku, luna = "bedrock/global.anthropic.claude-haiku-5-5", "bedrock/global.openai.gpt-6-luna"
        settings = {"GENIE_MODEL": "some/model", "GENIE_CHOICES": f" {haiku}, {luna},,{haiku}", "OPENROUTER_API_KEY": ""}
        for key, expected in (("k", [haiku, luna]), ("", [])):
            with mock.patch.dict(os.environ, {**settings, "BEDROCK_API_KEY": key}), \
                    TestClient(create_app(self.path, clock=lambda: NOW)) as client:
                self.assertEqual([one["id"] for one in client.get("/api/models", headers=self.auth).json()], expected)

    def test_no_model_configured(self):
        """Without a key, chat says so and everything else works."""
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": " "}), \
                TestClient(create_app(self.path, clock=lambda: NOW)) as client:
            self.assertEqual(client.post("/api/chat", headers=self.auth, json={"turn": 0, "text": "hi"}).status_code, 503)
            self.assertEqual(client.get("/api/profile", headers=self.auth).status_code, 200)


class DishCards(Chat):
    """Check the facts that the page shows beside a reply, and the order review without the model."""

    def test_named_dishes_come_from_the_tools(self):
        """Only dishes that the reply names and the search found become cards, and the model never sees them."""
        found = self.mcp("search_restaurants", dish_name="dosa", page_size=20)["restaurants"]
        first, second = [(venue, venue["dishes"][0]) for venue in found][:2]
        words = "\n".join(f"- **{dish['name']}** from {venue['name']}, ₹{dish['price']}" for venue, dish in (second, first))
        search = ("search_restaurants", {"dish_name": "dosa", "page_size": 20, "exclude_allergens": ["peanut"]})
        answer = self.say("a dosa without peanut", search, f"Try these:\n{words}\n- Made Up Dosa, ₹10")
        self.assertEqual([card["id"] for card in answer["dishes"]], [second[1]["id"], first[1]["id"]])
        card = answer["dishes"][0]
        self.assertEqual((card["name"], card["price"], card["allergens"], card["eta_minutes"], card["restaurant"]),
                         (second[1]["name"], second[1]["price"], second[1]["allergens"], second[1]["eta_minutes"],
                          {"id": second[0]["id"], "name": second[0]["name"]}))
        self.assertEqual(answer["limits"], {"diet": None, "allergens": ["peanut"]})
        history = self.client.get("/api/chat", headers=self.auth).json()
        self.assertEqual([len(line["dishes"]) for line in history["lines"]], [0, 2])
        self.assertEqual(self.say("thanks", "You are welcome.")["dishes"], [])
        shown = [said for said in json.loads(self.model.seen[-1]) if said["role"] == "assistant"]
        self.assertTrue(shown and all("dishes" not in said for said in shown))

    def test_review_needs_no_model(self):
        """A tap on Review order shows the real cart, and only a yes to it orders."""
        def review(text="Review my order"):
            """Ask for the preview as the page does."""
            response = self.client.post("/api/chat", headers=self.auth, json={
                "turn": self.turn, "text": text, "action": "preview"})
            self.turn = response.json()["turn"]
            return response.json()
        empty = review()
        self.assertEqual((empty["kind"], empty["usage"]["model_calls"]), ("answer", 0))
        self.mcp("add_to_cart", dish_id="D0001", quantity=2)
        shown = review()
        self.assertEqual((shown["kind"], shown["preview"]["item_count"], shown["usage"]["model_calls"]), ("approval", 2, 0))
        self.assertNotIn("confirmation_id", json.dumps(shown))
        self.assertEqual((review("yes")["kind"], self.orders()), ("approval", 0), "a review never approves")
        self.mcp("add_to_cart", dish_id="D0001", quantity=1, mode="set")
        changed = self.say("yes")
        self.assertEqual((changed["kind"], changed["preview"]["item_count"], self.orders()), ("approval", 1, 0),
                         "a yes to an old amount orders nothing")
        self.assertEqual((self.say("yes")["kind"], self.orders()), ("placed", 1))
        self.assertEqual(self.client.post("/api/chat", headers=self.auth, json={
            "turn": self.turn, "text": "x", "action": "place"}).status_code, 422)


class LostReplies(unittest.TestCase):
    """Break the connection to the tools at the worst moments."""

    def turn(self, answers, state, text="yes"):
        """Run one turn whose tool calls give prepared answers. Return the answer and the calls."""
        calls = []

        async def call(tool, arguments):
            """Give the next prepared answer or raise it."""
            calls.append((tool, arguments))
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        async def model(messages, tools):
            """Add a dish once, then answer."""
            if len(calls) > 1:
                return {"content": "Done."}, {}
            return {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
                "name": "add_to_cart", "arguments": '{"dish_id": "D1"}'}}]}, {}
        tools = [{"name": "add_to_cart", "description": "", "parameters": {}}]
        return asyncio.run(genie.take_turn(call, tools, model, state, text)), calls

    def pending(self):
        """Return a chat that awaits a yes."""
        return {**genie.new_chat(), "pending": {"step": "order", "confirmation_id": "secret", "total": 100}}

    def test_lost_order_reply(self):
        """One lost reply is retried with the same ID. Two keep the approval and claim nothing."""
        order = {"order_id": "ORD-1", "status": "PLACED", "total": 100, "restaurant": {"name": "Demo"}, "lines": []}
        placed = (True, {"placed": True, "total": 100, "order": order})
        answer, calls = self.turn([OSError("lost"), placed], self.pending())
        self.assertEqual((answer["kind"], calls), ("placed", [("place_order", {"confirmation_id": "secret"})] * 2))
        state = self.pending()
        answer, _ = self.turn([OSError("lost"), OSError("lost")], state)
        self.assertEqual((answer["kind"], state["pending"]["confirmation_id"]), ("error", "secret"))
        self.assertIn("could not confirm", answer["reply"])
        self.assertNotIn("secret", json.dumps(answer))
        self.assertEqual(self.turn([placed], state)[0]["kind"], "placed")

    def test_lost_edit_reply(self):
        """An edit with an unknown result is not repeated blindly."""
        empty = (True, {"lines": [], "total": 0})
        answer, calls = self.turn([empty, OSError("lost")], genie.new_chat(), "add D1")
        self.assertEqual([tool for tool, _ in calls], ["view_cart", "add_to_cart"])
        self.assertIn("unknown", answer["calls"][-1]["note"])


class OpenRouter(unittest.TestCase):
    """Check the request and every kind of bad answer without a network."""

    def ask(self, handler, tools=()):
        """Call the model with a fake server."""
        model = openrouter("sk-test-secret", "some/model", transport=httpx2.MockTransport(handler))
        return asyncio.run(model([{"role": "user", "content": "hi"}], list(tools)))

    def test_request_and_answer(self):
        """The request has the key, model, tools and cost option. The answer keeps only known fields."""
        sent = []

        def handler(request):
            """Record the request and answer with a tool call."""
            sent.append(request)
            return httpx2.Response(200, json={"choices": [{"message": {
                "role": "assistant", "content": None, "extra": 1, "tool_calls": [
                    {"id": "a", "index": 0, "type": "function", "function": {"name": "view_cart", "arguments": "{}"}}]}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2, "cost": 0.01}})
        message, usage = self.ask(handler, [{"name": "view_cart", "description": "d", "parameters": {"type": "object"}}])
        body = json.loads(sent[0].content)
        self.assertEqual((str(sent[0].url), sent[0].headers["Authorization"]), (ADDRESS, "Bearer sk-test-secret"))
        self.assertEqual((body["model"], body["usage"], body["tools"][0]["function"]["name"]),
                         ("some/model", {"include": True}, "view_cart"))
        self.assertEqual(message, {"content": None, "tool_calls": [
            {"id": "a", "type": "function", "function": {"name": "view_cart", "arguments": "{}"}}]})
        self.assertEqual(usage, {"prompt_tokens": 5, "completion_tokens": 2, "cost": 0.01})
        several = openrouter("k", "a/one:free, b/two:free", transport=httpx2.MockTransport(handler))
        asyncio.run(several([{"role": "user", "content": "hi"}], []))
        body = json.loads(sent[1].content)
        self.assertEqual((body["models"], "model" in body), (["a/one:free", "b/two:free"], False))

    def test_faults(self):
        """Each fault is a clean error that never holds the key, and only passing faults are retried."""
        def fail(error):
            """Build a handler that raises."""
            def handler(request):
                raise error
            return handler
        good = {"choices": [{"message": {"content": "hi"}}]}
        for handler, retry in ((lambda _: httpx2.Response(401, json={"error": {"message": "sk-test-secret"}}), False),
                               (lambda _: httpx2.Response(402, json={"error": {"message": "no credit"}}), False),
                               (lambda _: httpx2.Response(429, json={"error": {}}), True),
                               (lambda _: httpx2.Response(503, json={"error": {}}), True),
                               (lambda _: httpx2.Response(200, json={"error": {"message": "sk-test-secret"}}), True),
                               (lambda _: httpx2.Response(200, content=b"<html>"), True),
                               (lambda _: httpx2.Response(200, json=[]), True),
                               (lambda _: httpx2.Response(200, json={"choices": []}), True),
                               (lambda _: httpx2.Response(200, json={"choices": [
                                   {"finish_reason": "length", "message": {"content": "Here are three: one"}}]}), True),
                               (fail(httpx2.ConnectError("sk-test-secret")), True),
                               (fail(httpx2.ReadTimeout("slow")), True)):
            with self.assertRaises(ModelError) as caught:
                self.ask(handler)
            self.assertIs(caught.exception.retry, retry, caught.exception)
            self.assertNotIn("secret", str(caught.exception))

        async def stall(request):
            """Never answer, and ignore the client's own timeout."""
            await asyncio.sleep(5)
        with mock.patch("twiggy.model.CALL_SECONDS", 0.05), self.assertRaisesRegex(ModelError, "TimeoutError") as caught:
            self.ask(stall)
        self.assertTrue(caught.exception.retry)
        with self.assertRaisesRegex(ModelError, r"\(402\)\. The OpenRouter account or key has no credit left"):
            self.ask(lambda _: httpx2.Response(402, json={}))
        self.assertEqual(self.ask(lambda _: httpx2.Response(200, json=good)),
                         ({"content": "hi"}, {"prompt_tokens": None, "completion_tokens": None, "cost": None}))


class GroqAndGemini(unittest.TestCase):
    """Check what differs from OpenRouter, without a network."""

    TOOL = {"name": "view_cart", "description": "d", "parameters": {"type": "object", "properties": {
        "note": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None}}}}

    def ask(self, connect, name, handler, heard=None, messages=None):
        """Call a model with a fake server."""
        ask = connect("secret-key", name, transport=httpx2.MockTransport(handler))
        return asyncio.run(ask(messages or [{"role": "user", "content": "hi"}], [self.TOOL], heard))

    def test_requests(self):
        """Each service gets its own address, key, limits and no field that it refuses."""
        sent = []

        def handler(request):
            """Record the request and answer."""
            sent.append(request)
            return httpx2.Response(200, json={"choices": [{"message": {"content": "hello"}}],
                                              "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
        for connect, name, address, most in ((groq, "openai/gpt-oss-120b", GROQ_ADDRESS, 1500),
                                             (gemini, "gemini-helium", GEMINI_ADDRESS, 4000)):
            message, usage = self.ask(connect, name, handler, print)
            body = json.loads(sent[-1].content)
            self.assertEqual((str(sent[-1].url), sent[-1].headers["Authorization"]), (address, "Bearer secret-key"))
            self.assertEqual((body["model"], body["max_tokens"], body["reasoning_effort"]), (name, most, "low"))
            self.assertEqual((body["stream"], body["stream_options"], "usage" in body), (True, {"include_usage": True}, False))
            self.assertEqual((message, usage["cost"]), ({"content": "hello"}, None))
            field = body["tools"][0]["function"]["parameters"]["properties"]["note"]
            self.assertEqual("anyOf" in field, connect is groq)

    def test_gemini_takes_over_from_another_model(self):
        """Google refuses an unsigned request of this turn, so its documented placeholder stands in."""
        def request(call_id, **extra):
            """Build one tool request."""
            return {"id": call_id, "type": "function", "function": {"name": "view_cart", "arguments": "{}"}, **extra}
        signed = {"extra_content": {"google": {"thought_signature": "S"}}}
        messages = [{"role": "user", "content": "one"}, {"role": "assistant", "content": None, "tool_calls": [request("old")]},
                    {"role": "user", "content": "two"}, {"role": "assistant", "content": None, "tool_calls": [request("a"), request("b")]},
                    {"role": "assistant", "content": None, "tool_calls": [request("c", **signed)]}]
        sent, before = [], json.dumps(messages)

        def handler(sending):
            """Record the request and answer."""
            sent.append(json.loads(sending.content)["messages"])
            return httpx2.Response(200, json={"choices": [{"message": {"content": "hello"}}]})
        for connect in (gemini, groq):
            self.ask(connect, "some-model", handler, messages=messages)
        marks = [call.get("extra_content", {}).get("google", {}).get("thought_signature")
                 for said in sent[0] for call in said.get("tool_calls", [])]
        self.assertEqual(marks, [None, "skip_thought_signature_validator", None, "S"])
        self.assertEqual(json.dumps(sent[1]), before)
        self.assertEqual(json.dumps(messages), before, "the conversation itself is unchanged")

    def test_gemini_signatures_in_a_stream(self):
        """Two requests with the same number stay apart, and each keeps its own signature."""
        def part(finish=None, **delta):
            """Build one piece of the stream."""
            return "data: " + json.dumps({"choices": [{"delta": delta, "finish_reason": finish}]}) + "\n\n"

        def request(name, call_id, **extra):
            """Build one finished tool request."""
            return part(tool_calls=[{"index": 0, "id": call_id, "function": {"name": name, "arguments": "{}"}, **extra}])
        signed = {"google": {"thought_signature": "S"}}
        content = request("view_cart", "a", extra_content=signed) + request("get_menu", "b") + part("stop") + "data: [DONE]\n\n"
        message, _ = self.ask(gemini, "gemini-helium", lambda _: httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=content), print)
        self.assertEqual([(call["id"], call["function"], call.get("extra_content")) for call in message["tool_calls"]], [
            ("a", {"name": "view_cart", "arguments": "{}"}, signed), ("b", {"name": "get_menu", "arguments": "{}"}, None)])

    def test_limits(self):
        """Every form of a reached limit is recognized, with its time if the service gives one."""
        google = [{"error": {"code": 429, "message": "secret-key", "details": [{"@type": "x"}, {"retryDelay": "37s"}]}}]
        for connect, answer, retry, limited, wait in (
                (groq, httpx2.Response(429, headers={"retry-after": "7"}, json={"error": {}}), True, True, 7),
                (groq, httpx2.Response(413, json={"error": {"code": "rate_limit_exceeded"}}), False, True, 0),
                (groq, httpx2.Response(400, json={"error": {"code": "tool_use_failed"}}), True, False, None),
                (groq, httpx2.Response(401, json={"error": {"message": "secret-key"}}), False, False, None),
                (gemini, httpx2.Response(429, json=google), True, True, 37),
                (gemini, httpx2.Response(429, text="busy"), True, True, None),
                (gemini, httpx2.Response(503, json=[]), True, False, None)):
            with self.subTest(answer=answer), self.assertRaises(ModelError) as caught:
                self.ask(connect, "some/model", lambda _: answer)
            error = caught.exception
            self.assertNotIn("secret", str(error))
            self.assertEqual((error.retry, error.limited, error.wait), (retry, limited, wait))
        later = str(int((time.time() + 5000) * 1000))
        body = {"error": {"code": 429, "metadata": {"headers": {"X-RateLimit-Reset": later}}}}
        for status in (200, 429):
            with self.assertRaises(ModelError) as caught:
                self.ask(openrouter, "a/b:free", lambda _: httpx2.Response(status, json=body))
            self.assertTrue(caught.exception.limited)
            self.assertAlmostEqual(caught.exception.wait, 5000, delta=5)

    def test_choice(self):
        """Each name needs the key of its own service."""
        for name, place in (("groq/openai/gpt-oss-120b", 3), ("gemini/gemini-helium", 4)):
            keys = ["k"] * 5
            self.assertTrue(callable(connect_model(name, *keys)))
            keys[place] = ""
            self.assertIsNone(connect_model(name, *keys))


class Bedrock(unittest.TestCase):
    """Check the request to Amazon Bedrock and every kind of bad answer without a network."""

    def ask(self, handler, messages=({"role": "system", "content": "rules"}, {"role": "user", "content": "hi"}), tools=(),
            name="global.amazon.nova-2-lite-v1:0"):
        """Call the model with a fake server."""
        model = bedrock("secret-key", name, transport=httpx2.MockTransport(handler))
        return asyncio.run(model(list(messages), list(tools)))

    @staticmethod
    def said(*blocks, stop="end_turn"):
        """Build an answer from Bedrock."""
        return httpx2.Response(200, json={"stopReason": stop, "usage": {"inputTokens": 5, "outputTokens": 2},
                                          "output": {"message": {"role": "assistant", "content": list(blocks)}}})

    def test_request_and_answer(self):
        """The conversation, tools and answer are translated both ways, and hidden thoughts are dropped."""
        sent = []

        def handler(request):
            """Record the request and answer with a tool call."""
            sent.append(request)
            return self.said({"text": "<thinking>secret plan</thinking>\nLooking."},
                             {"toolUse": {"toolUseId": "t1", "name": "get_menu", "input": {"restaurant_id": "R001"}}}, stop="tool_use")

        def wants(number, arguments):
            """Build a tool call from an earlier step."""
            return {"id": f"c{number}", "type": "function", "function": {"name": "get_menu", "arguments": arguments}}
        history = [{"role": "system", "content": "rules"}, {"role": "user", "content": "menu"},
                   {"role": "assistant", "content": None, "tool_calls": [wants(1, '{"a": 1}'), wants(2, "[broken")]},
                   {"role": "tool", "tool_call_id": "c1", "content": "one"}, {"role": "tool", "tool_call_id": "c2", "content": "two"},
                   {"role": "user", "content": "thanks"}]
        optional = {"anyOf": [{"type": "string", "enum": ["veg"]}, {"type": "null"}], "default": None, "description": "Diet."}
        message, usage = self.ask(handler, history, [{"name": "get_menu", "description": "d", "parameters": {
            "type": "object", "title": "Menu", "additionalProperties": False, "required": ["a"],
            "properties": {"a": {"type": "integer", "default": 0}, "diet": optional}}}])
        self.assertEqual(str(sent[0].url), "https://bedrock-runtime.ap-south-1.amazonaws.com/model/"
                                           "global.amazon.nova-2-lite-v1%3A0/converse")
        self.assertEqual(sent[0].headers["Authorization"], "Bearer secret-key")
        body = json.loads(sent[0].content)
        self.assertEqual(body["system"], [{"text": "rules"}])
        self.assertEqual([turn["role"] for turn in body["messages"]], ["user", "assistant", "user"])
        self.assertEqual([block["toolUse"]["input"] for block in body["messages"][1]["content"]], [{"a": 1}, {}])
        self.assertEqual(body["messages"][2]["content"], [
            {"toolResult": {"toolUseId": "c1", "content": [{"text": "one"}]}},
            {"toolResult": {"toolUseId": "c2", "content": [{"text": "two"}]}}, {"text": "thanks"}])
        self.assertEqual(body["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"], {
            "type": "object", "required": ["a"], "properties": {
                "a": {"type": "integer", "default": 0}, "diet": {"type": "string", "enum": ["veg"], "description": "Diet."}}})
        self.assertEqual(message, {"content": "Looking.", "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "get_menu", "arguments": '{"restaurant_id": "R001"}'}}]})
        self.assertEqual(usage, {"prompt_tokens": 5, "completion_tokens": 2, "cost": None})

    def test_faults(self):
        """Each fault is a clean error that never holds the key, and only passing faults are retried."""
        def lost(request):
            """Lose the connection."""
            raise httpx2.ConnectError("secret-key")
        for handler, retry in ((lambda _: httpx2.Response(403, json={"message": "secret-key"}), False),
                               (lambda _: httpx2.Response(400, json={"message": "secret-key"}), False),
                               (lambda _: httpx2.Response(429, json={}), True), (lambda _: httpx2.Response(503, json={}), True),
                               (lambda _: httpx2.Response(200, content=b"<html>"), True),
                               (lambda _: httpx2.Response(200, json=[]), True),
                               (lambda _: self.said({"text": "Here are three: one"}, stop="max_tokens"), True),
                               (lambda _: self.said({"toolUse": {}}, stop="tool_use"), True), (lost, True)):
            with self.assertRaises(ModelError) as caught:
                self.ask(handler)
            self.assertIs(caught.exception.retry, retry, caught.exception)
            self.assertNotIn("secret", str(caught.exception))
        self.assertIsNone(self.ask(lambda _: self.said({"text": "<thinking>only this"}))[0]["content"])
        for said, hint in (("Operation not allowed", "AWS Support"), ("Bad model", "GENIE_MODEL")):
            with self.assertRaisesRegex(ModelError, hint):
                self.ask(lambda _, said=said: httpx2.Response(400, json={"message": said}))

    def test_models_that_think(self):
        """A thought goes back unchanged with its tool request, is not part of the reply, and no temperature is sent."""
        answer = [{"reasoningContent": {"reasoningText": {"text": "secret plan", "signature": "s"}}}, {"text": "Looking."},
                  {"toolUse": {"toolUseId": "t1", "name": "view_cart", "input": {}}}]
        bodies = []

        def handler(request):
            """Record the request. Ask for a tool first, then answer."""
            bodies.append(json.loads(request.content))
            return self.said(*answer, stop="tool_use") if len(bodies) == 1 else self.said(answer[0], {"text": "Empty."})
        history = [{"role": "system", "content": "rules"}, {"role": "user", "content": "cart?"}]
        for name in ("global.anthropic.claude-haiku-5-5", "global.openai.gpt-6-luna"):
            bodies.clear()
            message, _ = self.ask(handler, history, name=name)
            self.assertEqual((message["content"], len(message["tool_calls"])), ("Looking.", 1))
            last, _ = self.ask(handler, [*history, {"role": "assistant", **message},
                                         {"role": "tool", "tool_call_id": "t1", "content": "{}"}], name=name)
            self.assertEqual(last, {"content": "Empty."})
            self.assertEqual([turn["role"] for turn in bodies[1]["messages"]], ["user", "assistant", "user"])
            self.assertEqual(bodies[1]["messages"][1]["content"], answer)
            self.assertNotIn("temperature", bodies[0]["inferenceConfig"])
        self.ask(handler)
        self.assertEqual(bodies[-1]["inferenceConfig"]["temperature"], 0)

    def test_the_key_goes_only_to_amazon(self):
        """A model or Region name cannot change the address."""
        for name, region in (("a/../b", "ap-south-1"), ("", "ap-south-1"), ("a", "x.example.com/"), ("a", "ap-south-1.example.com")):
            with self.assertRaises(ValueError):
                bedrock("k", name, region)


class ClaudeCode(unittest.TestCase):
    """Check how Claude Code is started and every kind of bad answer, without running it."""

    def ask(self, result, program="claude.exe"):
        """Ask with a fake program. Return the answer and what the program was given."""
        given = {}

        def run(command, **options):
            """Record the call, then answer or fail."""
            given.update(options, command=command, files=os.listdir(options["cwd"]),
                         system=Path(options["cwd"], "system.txt").read_text(encoding="utf-8"))
            if isinstance(result, Exception):
                raise result
            return subprocess.CompletedProcess(command, 0, result if isinstance(result, str) else json.dumps(result), "")
        messages = [{"role": "system", "content": "Rules ₹"}, {"role": "user", "content": "नमस्ते \"} hi"}]
        with mock.patch.object(shutil, "which", return_value=program), mock.patch.dict(os.environ, {
                "OPENROUTER_API_KEY": "sk-test-secret", "TWIGGY_DATABASE": "postgresql://a:secret@h/d",
                "ANTHROPIC_API_KEY": "secret", "CLAUDE_CONFIG_DIR": "secret"}):
            return asyncio.run(claude_cli("sonnet", run=run)(messages, [{"name": "view_cart"}])), given

    def test_request_and_answer(self):
        """It gets the rules, the conversation and no secret, tool or project file. Its proposals become tool calls."""
        (message, usage), given = self.ask({"is_error": False, "structured_output": {
            "reply": "", "tool_calls": [{"name": "view_cart", "arguments": {}}]},
            "usage": {"input_tokens": 1, "cache_read_input_tokens": 2, "cache_creation_input_tokens": 3, "output_tokens": 4}})
        self.assertEqual((message["content"], message["tool_calls"][0]["function"]), (None, {"name": "view_cart", "arguments": "{}"}))
        self.assertEqual(usage, {"prompt_tokens": 6, "completion_tokens": 4, "cost": None})
        command = given["command"]
        self.assertEqual(command[command.index("--tools") + 1], "")
        for option in ("--strict-mcp-config", "--safe-mode", "--no-session-persistence"):
            self.assertIn(option, command)
        self.assertEqual(given["files"], ["system.txt"])
        self.assertTrue(given["system"].startswith("Rules ₹"))
        self.assertEqual(json.loads(given["input"]), [{"role": "user", "content": "नमस्ते \"} hi"}])
        self.assertNotIn("secret", json.dumps([command, dict(given["env"])]))
        self.assertFalse(os.path.exists(given["cwd"]))

    def test_sign_in_token(self):
        """The owner's sign-in token reaches Claude Code, and an empty one from .env does not hide the saved sign-in."""
        for token in ("sign-in-token", ""):
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_OAUTH_TOKEN": token}):
                env = self.ask({"is_error": False, "structured_output": {"reply": "Hi", "tool_calls": []}})[1]["env"]
            self.assertEqual(env.get("CLAUDE_CODE_OAUTH_TOKEN", ""), token)
            self.assertEqual("CLAUDE_CODE_OAUTH_TOKEN" in env, bool(token))

    def test_faults(self):
        """Each fault is a clean error, and only passing faults are retried."""
        for result, retry in ((subprocess.TimeoutExpired("claude", 1), True), (OSError("secret"), False), ("oops", True),
                              ({"is_error": True, "api_error_status": 401, "result": "secret"}, False),
                              ({"is_error": True, "api_error_status": 429}, False),
                              ({"is_error": True, "api_error_status": 529}, True), ({"is_error": False}, True), ([], False)):
            with self.subTest(str(result)), self.assertRaises(ModelError) as caught:
                self.ask(result)
            self.assertIs(caught.exception.retry, retry)
            self.assertNotIn("secret", str(caught.exception))
        for program in (None, "C:/npm/claude.CMD"):
            with self.assertRaisesRegex(ModelError, "not installed"):
                self.ask({}, program)

    def test_choice(self):
        """The model's name decides how it is reached."""
        self.assertIsNone(connect_model("some/model"))
        self.assertTrue(callable(connect_model("claude-cli/sonnet")))
        self.assertIsNone(connect_model("bedrock/amazon.nova-lite-v1:0", "openrouter-key"))
        self.assertTrue(callable(connect_model("bedrock/amazon.nova-lite-v1:0", "", "k")))
        for name in ("claude-cli/", "claude-cli/--help", "claude-cli/a b"):
            with self.assertRaises(ValueError):
                connect_model(name)


if __name__ == "__main__":
    unittest.main()
