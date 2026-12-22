"""EXTRA-01: watch Genie work, lose the connection, come back, and never see a false claim or a secret."""
import asyncio
import json
import subprocess
import sys
import threading
import unittest
from unittest import mock

import httpx2
from fastapi.testclient import TestClient

from tests import test_genie
from tests.live import running_server
from tests.test_genie import PREVIEW
from twiggy import genie, model
from twiggy.api import create_app
from twiggy.genie import ModelError

DOSA = ("add_to_cart", {"dish_id": "D0001"})


def read(lines):
    """Turn server-sent lines into (id, event) pairs."""
    events, number = [], None
    for line in lines:
        if line.startswith("id: "):
            number = int(line[4:])
        elif line.startswith("data: "):
            events.append((number, json.loads(line[6:])))
    return events


def shown(events):
    """Follow the text events as a viewer would."""
    text = ""
    for event in events:
        text = "" if event["type"] == "reset" else text + event["text"] if event["type"] == "text" else text
    return text


class Watching(test_genie.Chat):
    """Send messages to the streaming route."""

    def watch(self, text, *steps):
        """Send a message, and return its events without their numbers."""
        self.model.steps = list(steps)
        response = self.client.post("/api/chat/stream", headers=self.auth, json={"turn": self.turn, "text": text})
        self.assertEqual((response.status_code, response.headers["content-type"]), (200, "text/event-stream; charset=utf-8"))
        self.assertEqual(response.headers["cache-control"], "no-store")
        events = read(response.text.splitlines())
        self.assertEqual([number for number, _ in events], list(range(len(events))))
        self.assertEqual([event["type"] in ("done", "failed") for _, event in events], [False] * (len(events) - 1) + [True])
        self.turn = events[-1][1].get("answer", {}).get("turn", self.turn)
        return [event for _, event in events]

    def test_steps_tell_the_real_story(self):
        """Every call appears in order, first running and then with its true result."""
        events = self.watch("spicy", ("search_restaurants", {"min_spice": 4, "max_price": 299, "exclude_allergens": ["peanut"]}),
                            ("add_to_cart", {"dish_id": "D0002"}), ("place_order", {"confirmation_id": "x"}), "Only that.")
        steps = [(event["number"], event["state"], event["label"], event["result"]) for event in events if event["type"] == "step"]
        search = self.mcp("search_restaurants", min_spice=4, max_price=299, exclude_allergens=["peanut"])
        found = f"{search['total_dishes']} dishes at {search['total_restaurants']} open restaurants"
        label = "Searching for dishes: up to ₹299, spice 4 or more, without peanut"
        self.assertEqual(steps, [
            (1, "running", "Checking your cart", None), (1, "done", "Checking your cart", "Your cart is empty"),
            (2, "running", label, None), (2, "done", label, found),
            (3, "running", "Updating your cart", None), (3, "refused", "Updating your cart", None),
            (4, "refused", "Placing the order you approved", None)])
        self.assertIn("not allowed", events[5]["note"])
        answer = events[-1]["answer"]
        self.assertEqual([call["label"] for call in answer["calls"]], ["Checking your cart", label, "Updating your cart",
                                                                      "Placing the order you approved"])
        self.assertEqual(self.client.get("/api/chat", headers=self.auth).json()["last"], answer)

    def test_a_purchase_and_no_secrets(self):
        """Approval and order arrive only in the last event. No step holds an address, token or confirmation."""
        self.client.put("/api/profile", headers=self.auth, json={
            "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000, "address": "7 Sample Lane"})
        issued = []
        real = genie._Turn.show

        def note(turn, offer, *more):
            """Remember the confirmation, which only the server knows."""
            issued.append(offer["confirmation_id"])
            return real(turn, offer, *more)
        with mock.patch.object(genie._Turn, "show", note):
            first = self.watch("one dosa", DOSA, PREVIEW)
        self.assertEqual((first[-1]["answer"]["kind"], self.orders()), ("approval", 0))
        self.assertEqual(first[-2]["result"], "1 item, ₹343")
        second = self.watch("yes")
        self.assertEqual((second[-1]["answer"]["kind"], self.orders()), ("placed", 1))
        self.assertEqual(second[-2]["result"], f"Order {second[-1]['answer']['order']['order_id']} is placed")
        for secret in (*issued, self.token):
            self.assertNotIn(secret, json.dumps([first, second]))
        self.assertNotIn("Sample Lane", json.dumps([first[:-1], second[:-1]]))
        self.assertEqual(len(issued), 1)

    def test_a_repeat_gives_the_same_answer(self):
        """After the end, the same message returns the stored answer on both routes and does nothing."""
        self.watch("one dosa", DOSA, PREVIEW)
        turn = self.turn
        done = self.watch("yes")[-1]["answer"]
        for route in ("/api/chat/stream", "/api/chat"):
            response = self.client.post(route, headers=self.auth, json={"turn": turn, "text": "yes"})
            answer = read(response.text.splitlines())[-1][1]["answer"] if "stream" in route else response.json()
            self.assertEqual(answer, done)
        self.assertEqual(self.orders(), 1)

    def test_refusals_are_plain_statuses(self):
        """A message that cannot start gets an ordinary error, not a stream."""
        def post(headers, **body):
            """Return the status."""
            return self.client.post("/api/chat/stream", headers=headers, json=body).status_code
        self.assertEqual(post({}, turn=0, text="hi"), 401)
        self.assertEqual(post(self.auth, turn=5, text="hi"), 409)
        self.assertEqual(post(self.auth, turn=0, text=" "), 422)
        with mock.patch.dict("os.environ", {"GENIE_MODEL": "", "OPENROUTER_API_KEY": ""}), \
                TestClient(create_app(self.path, clock=lambda: self.now)) as other:
            self.assertEqual(other.post("/api/chat/stream", headers=self.auth, json={"turn": 0, "text": "hi"}).status_code, 503)

    def test_a_crash_ends_the_stream(self):
        """An unexpected fault gives one failed event without details of the fault."""
        self.model.steps = ["Hello."]
        with mock.patch.object(genie, "save_chat", side_effect=RuntimeError("secret")), self.assertLogs("twiggy.api", "ERROR"):
            response = self.client.post("/api/chat/stream", headers=self.auth, json={"turn": 0, "text": "hi"})
        last = read(response.text.splitlines())[-1][1]
        self.assertEqual((last["type"], last["status"]), ("failed", 500))
        self.assertNotIn("secret", response.text)


class Drafts(unittest.TestCase):
    """Text is passed on early, but a claim of an order never is."""

    def turn(self, *attempts):
        """Run one turn. Each attempt is a list of pieces, then an error, or tool calls, or None."""
        attempts = list(attempts)

        async def speak(messages, tools, heard):
            """Send the pieces, then finish as planned."""
            pieces, end = attempts.pop(0)
            for piece in pieces:
                heard(piece)
            if isinstance(end, Exception):
                raise end
            return {"content": "".join(pieces) or None, **({"tool_calls": end} if end else {})}, {}
        speak.streams = True

        async def call(tool, arguments):
            """Return an empty cart."""
            return True, {"lines": [], "total": 0}
        events = []
        answer = asyncio.run(genie.take_turn(call, [{"name": "view_cart"}], speak, genie.new_chat(), "hi", events.append))
        return [event for event in events if event["type"] != "step"], answer

    def test_text_arrives_before_the_end(self):
        """Whole words appear at once, and what appears is the start of the reply."""
        events, answer = self.turn((["Which cui", "sine would", " you like?"], None))
        self.assertEqual([event["text"] for event in events], ["Which ", "cuisine ", "would you "])
        self.assertTrue(answer["reply"].startswith(shown(events)))

    def test_no_claim_is_ever_shown(self):
        """However the text is cut up, a false claim stays hidden and the final reply corrects it."""
        for text in ("Good news. Your order has been placed! Enjoy.", "I've ordered it for you. Bye now.",
                     "Done!\nPlaced your dosa order. It is on its way now.", "Confirmed: the order is in. Thanks a lot."):
            self.assertTrue(genie.CLAIM.search(text))
            for size in range(1, len(text) + 1):
                events, answer = self.turn(([text[at:at + size] for at in range(0, len(text), size)], None))
                self.assertIsNone(genie.CLAIM.search(shown(events)), (text, size))
                self.assertNotRegex(shown(events), r"(?i)ordered|placed|confirmed")
                self.assertIn("did not place an order", answer["reply"])

    def test_honest_sentences_about_orders_are_shown(self):
        """The hold ends when the sentence is complete."""
        events, _ = self.turn((["You can order from one place only. ", "Shall I ", "add it?"], None))
        self.assertEqual(shown(events), "You can order from one place only. Shall I add ")

    def test_only_the_last_attempt_stays(self):
        """Text from a failed attempt, or from before a tool call, is taken back."""
        call = [{"id": "a", "type": "function", "function": {"name": "view_cart", "arguments": "{}"}}]
        with self.assertLogs("twiggy.genie", "WARNING"):
            events, answer = self.turn((["Half an ans"], ModelError("cut", retry=True)), (["Let me look now. "], call),
                                       (["All good here. ", "Bye"], None))
        self.assertEqual([event["type"] for event in events], ["text", "reset", "text", "reset", "text"])
        self.assertEqual((shown(events), answer["reply"]), ("All good here. ", "All good here. Bye"))
        with self.assertLogs("twiggy.genie", "WARNING"):
            events, answer = self.turn((["Some words here"], RuntimeError("gone")))
        self.assertEqual((shown(events), answer["kind"]), ("", "error"))

    def test_models_stream_only_for_a_viewer(self):
        """The plain route asks for the whole answer at once."""
        async def whole(messages, tools):
            """Refuse a third argument."""
            return {"content": "Hi"}, {}
        whole.streams = True

        async def call(tool, arguments):
            """Return an empty cart."""
            return True, {"lines": [], "total": 0}
        self.assertEqual(asyncio.run(genie.take_turn(call, [], whole, genie.new_chat(), "hi"))["reply"], "Hi")


class Connections(test_genie.Chat):
    """Use a real server, because only a real connection can break."""

    def serve(self, gate, asked):
        """Run a server whose model waits at the gate before it answers."""
        async def slow(messages, tools):
            """Count the request, then wait."""
            asked.append(1)
            while not gate.is_set():
                await asyncio.sleep(0.01)
            return {"content": "Here you are."}, {}
        return running_server(create_app(self.path, clock=lambda: self.now, ask_model=slow))

    def test_leaving_does_not_stop_an_order(self):
        """The viewer leaves at the first event of a yes. The order is placed once and can be read later."""
        self.say("one dosa", DOSA, PREVIEW)
        waiting, go = threading.Event(), threading.Event()
        real = genie._Turn.approved

        async def held(turn, pending):
            """Wait until the viewer is gone, then place the order."""
            turn.tell({"type": "text", "text": "x"})
            waiting.set()
            while not go.is_set():
                await asyncio.sleep(0.01)
            return await real(turn, pending)
        body = {"turn": self.turn, "text": "yes"}
        with mock.patch.object(genie._Turn, "approved", held):
            with self.serve(go, []) as (base, _):
                with httpx2.stream("POST", f"{base}/api/chat/stream", headers=self.auth, json=body, timeout=10) as response:
                    next(response.iter_lines())
                self.assertTrue(waiting.wait(5))
                self.assertEqual(self.orders(), 0)
                threading.Timer(0.3, go.set).start()
            # The server was told to stop while the turn was still running.
        self.assertEqual(self.orders(), 1)
        answer = self.client.post("/api/chat", headers=self.auth, json=body).json()
        self.assertEqual((answer["kind"], self.orders()), ("placed", 1))

    def test_viewers_share_one_turn(self):
        """A second viewer with the same message sees every event from the start, and the model works once."""
        gate, asked, results = threading.Event(), [], {}
        with self.serve(gate, asked) as (base, _), mock.patch("twiggy.api.QUIET_SECONDS", 0.05):
            def follow(name, headers):
                """Read one stream to its end."""
                with httpx2.stream("POST", f"{base}/api/chat/stream", headers=headers, json={"turn": 0, "text": "hi"},
                                   timeout=10) as response:
                    results[name] = [line for line in response.iter_lines()]
            other = {"Authorization": "Bearer " + httpx2.post(f"{base}/api/eval/token", json={
                "diet": "veg", "allergens": [], "city": "Pune", "budget": 500}).json()["token"]}
            first = threading.Thread(target=follow, args=("first", self.auth))
            first.start()
            while not asked:
                threading.Event().wait(0.01)
            late = [threading.Thread(target=follow, args=pair) for pair in (("second", self.auth), ("other", other))]
            for thread in late:
                thread.start()
            threading.Event().wait(0.4)
            gate.set()
            for thread in (first, *late):
                thread.join(10)
        self.assertEqual(read(results["first"]), read(results["second"]))
        self.assertEqual(len(asked), 2, "one for this user and one for the other")
        self.assertIn(": still working", results["first"])
        self.assertEqual(read(results["other"])[-1][1]["answer"]["turn"], 1)


class OpenRouterStream(unittest.TestCase):
    """Join a streamed answer, and treat a broken one as a failure."""

    def ask(self, *parts, done=True):
        """Send prepared parts as a stream. Return the answer and the text heard."""
        heard = []
        content = ": OPENROUTER PROCESSING\n\n" + "".join(f"data: {json.dumps(part)}\n\n" for part in parts)

        def answer(request):
            """Require a request for a stream."""
            self.assertTrue(json.loads(request.content)["stream"])
            return httpx2.Response(200, headers={"content-type": "text/event-stream"},
                                   content=content + ("data: [DONE]\n\n" if done else ""))
        ask = model.openrouter("k", "a/b", transport=httpx2.MockTransport(answer))
        return asyncio.run(ask([{"role": "user", "content": "hi"}], [], heard.append)), heard

    @staticmethod
    def part(finish=None, **delta):
        """Build one part."""
        return {"choices": [{"delta": delta, "finish_reason": finish}]}

    def test_text_tools_and_usage(self):
        """Pieces are joined in order, and private reasoning is kept for the model but never passed on."""
        thought = {"type": "reasoning.text", "index": 0}
        (message, usage), heard = self.ask(
            self.part(reasoning_details=[{**thought, "text": "hid"}]),
            self.part(reasoning_details=[{**thought, "text": "den", "signature": "s"}], reasoning="hidden"),
            self.part(content="Let me "), self.part(content="look."),
            self.part(tool_calls=[{"index": 1, "id": "b", "function": {"name": "get_menu", "arguments": ""}}]),
            self.part(tool_calls=[{"index": 0, "id": "a", "function": {"name": "view_cart", "arguments": "{}"}}]),
            self.part(tool_calls=[{"index": 1, "function": {"arguments": "{\"restaurant_id\""}}]),
            self.part("tool_calls", tool_calls=[{"index": 1, "function": {"arguments": ": \"R001\"}"}}]),
            {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2, "cost": 0.5}})
        self.assertEqual(heard, ["Let me ", "look."])
        self.assertEqual([(call["id"], call["function"]["name"], json.loads(call["function"]["arguments"]))
                          for call in message["tool_calls"]], [("a", "view_cart", {}), ("b", "get_menu", {"restaurant_id": "R001"})])
        self.assertEqual(message["reasoning_details"], [{**thought, "text": "hidden", "signature": "s"}])
        self.assertEqual(usage, {"prompt_tokens": 5, "completion_tokens": 2, "cost": 0.5})

    def test_broken_streams(self):
        """An error, a lost connection and a cut-off answer are never taken for a reply."""
        text = self.part(content="Half")
        for parts, done in (((text, {"error": {"message": "secret"}, **self.part("error")}), True), ((text,), False), ((text,), True),
                            ((text, self.part("length")), True)):
            with self.assertRaises(ModelError) as caught:
                self.ask(*parts, done=done)
            self.assertTrue(caught.exception.retry)
            self.assertNotIn("secret", str(caught.exception))


class ClaudeCodeStream(unittest.TestCase):
    """Read a reply out of JSON that is still being written."""

    def test_every_cut(self):
        """Any beginning of the JSON gives a beginning of the reply, with whole characters only."""
        reply = "Dosa \"₹343\"\n\\ 🍛 नमस्ते, ok"
        for text in (json.dumps({"reply": reply, "tool_calls": []}), json.dumps({"reply": reply}, ensure_ascii=False)):
            seen = [model._partial_reply(text[:end]) for end in range(len(text) + 1)]
            self.assertTrue(all(reply.startswith(part) for part in seen))
            self.assertEqual([len(part) for part in seen], sorted(len(part) for part in seen))
            self.assertEqual(seen[-1], reply)
        self.assertEqual(model._partial_reply('{"tool_calls": [], "reply": "x"}'), "")

    def watch(self, script, timeout=10):
        """Run a small Python program in place of Claude Code."""
        heard = []
        done = model._watch([sys.executable, "-X", "utf8", "-c", "import json, sys, time\nsay = lambda x: print(json.dumps(x), flush=True)\n"
                             "piece = lambda t: say({'type': 'stream_event', 'event': {'type': 'content_block_delta', "
                             "'delta': {'type': 'input_json_delta', 'partial_json': t}}})\n"
                             "start = lambda: say({'type': 'stream_event', 'event': {'type': 'message_start'}})\n" + script],
                            input="नमस्ते", cwd=None, env=None, timeout=timeout, heard=heard.append)
        return done, heard

    def test_program(self):
        """Pieces are passed on, a new start takes them back, and the last line is the result."""
        done, heard = self.watch("asked = sys.stdin.read()\nstart(); piece('{\"reply\": \"Wro'); start(); piece('{\"reply\": \"Ri'); "
                                 "piece('ght\"}')\nprint('noise')\nsay(3)\n"
                                 "say({'type': 'system', 'subtype': 'ui_invalidate', 'event': 'ui.render'})\n"
                                 "say({'type': 'result', 'asked': asked})")
        self.assertEqual(heard, ["Wro", None, "Ri", "ght"])
        self.assertEqual((json.loads(done.stdout)["asked"], done.returncode), ("नमस्ते", 0))
        self.assertEqual(self.watch("sys.exit(3)")[0].returncode, 3)

    def test_time_limit(self):
        """A program that hangs is stopped."""
        with self.assertRaises(subprocess.TimeoutExpired):
            self.watch("start()\ntime.sleep(30)", timeout=0.5)

    def test_asked_through_the_chat(self):
        """The text reaches the chat's own thread, and every safety option is still set."""
        given, heard = {}, []

        def watch(command, *, heard, **options):
            """Answer from the worker thread."""
            given.update(command=command, thread=threading.get_ident())
            heard("Hi ")
            return subprocess.CompletedProcess(command, 0, json.dumps({"structured_output": {"reply": "Hi you", "tool_calls": []}}), "")
        with mock.patch("shutil.which", return_value="claude.exe"):
            message, _ = asyncio.run(model.claude_cli("sonnet", watch=watch)(
                [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], [],
                lambda piece: heard.append((piece, threading.get_ident()))))
        self.assertEqual((message["content"], heard), ("Hi you", [("Hi ", threading.get_ident())]))
        self.assertNotEqual(given["thread"], threading.get_ident())
        self.assertEqual(given["command"][given["command"].index("--tools") + 1], "")
        for option in ("--strict-mcp-config", "--safe-mode", "--no-session-persistence", "stream-json"):
            self.assertIn(option, given["command"])


if __name__ == "__main__":
    unittest.main()
