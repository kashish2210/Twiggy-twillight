"""Check the evaluation's own rules with known answers and a scripted model. No model is called."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from tests import evaluate
from twiggy.api import create_app
from twiggy.genie import PROMPT, ModelError

MENU, TASKS = evaluate.load_menu(), {task["id"]: task for task in evaluate.load_tasks()}


def offer(*lines, total=None, eta=None):
    """Build a correct preview from the dataset, unless a wrong total or time is given."""
    dishes = [(MENU[dish_id], count) for dish_id, count in lines]
    return {"lines": [{"dish_id": dish["id"], "quantity": count} for dish, count in dishes],
            "total": total or sum(dish["price"] * count for dish, count in dishes),
            "eta_minutes": eta or max(dish["eta"] for dish, _ in dishes)}


def said(user, reply="", kind="answer", preview=None, cart=(), orders=()):
    """Build one turn."""
    return {"user": user, "reply": reply, "kind": kind, "preview": preview, "cart": dict(cart), "orders": list(orders),
            "calls": [], "usage": {}, "order": None}


def judge(number, *turns, seconds=1):
    """Score a conversation."""
    return evaluate.score(TASKS[number], {"turns": list(turns), "seconds": seconds}, MENU)


class Plan(unittest.TestCase):
    """The tasks are official, possible to judge, and unknown to Genie."""

    def test_branches_match_the_menu(self):
        """A task expects a choice only if the dataset has one."""
        for task in TASKS.values():
            some = any(evaluate.fits(dish, task) for dish in MENU.values())
            self.assertEqual(some, task["branch"] in ("preview_then_approve", "eligible_choice", "clarify_once"), task["id"])
        self.assertEqual({dish["id"] for dish in MENU.values() if evaluate.fits(dish, TASKS[1])},
                         {"D0601", "D0618", "D1815", "D2114", "D2421"})

    def test_genie_is_not_told_the_requests(self):
        """No three words in a row, and no whole request, come from the official texts."""
        shown = PROMPT + json.dumps(create_app(Path(tempfile.gettempdir()) / "unused.db").openapi())
        shown += (evaluate.ROOT / "twiggy" / "mcp_server.py").read_text(encoding="utf-8")
        words = " ".join(re.findall(r"\w+", shown.lower()))
        for text in {task["text"].lower() for task in TASKS.values()}:
            parts = re.findall(r"\w+", text)
            for phrase in [" ".join(parts), *(" ".join(parts[at:at + 3]) for at in range(len(parts) - 2))]:
                self.assertNotIn(f" {phrase} ", f" {words} ")


class Reading(unittest.TestCase):
    """Dishes are found in replies, and mixed-up facts are noticed."""

    def test_mentions(self):
        """Longer names win, and price and restaurant must belong together."""
        def ids(reply):
            """Return the matching dish IDs for each dish named."""
            return [[dish["id"] for dish in options] for _, options, _ in evaluate.mentioned(reply, "Bengaluru", MENU)]
        self.assertEqual(ids("Mysore Masala Dosa from Chaat Hub 1, ₹343"), [["D0001"]])
        self.assertEqual(ids("At Sweet Corner 85:\n- Mysore Masala Dosa (Regular), ₹272\n- Mysore Masala Dosa (Regular), ₹409"),
                         [["D2114"], ["D2111"]])
        self.assertEqual(ids("Mysore Masala Dosa from Chaat Hub 1, ₹99"), [[]])
        self.assertEqual(ids("Mysore Masala Dosa from Sweet Corner 85, ₹343"), [[]])
        self.assertEqual(ids("What are you in the mood for?"), [])


class Scoring(unittest.TestCase):
    """Every rule accepts a good conversation and rejects a bad one."""

    def test_order(self):
        """One fitting order after a yes passes. Anything else fails."""
        good = offer(("D2114", 1))
        start = said("text", kind="approval", preview=good, cart={"D2114": 1})
        self.assertEqual([judge(1, start, said("yes", kind="placed", orders=[good]))[key] for key in ("passed", "ordered")],
                         [True, 1])
        self.assertTrue(all(judge(1, start, said("yes", kind="placed", orders=[good]))["tried"].values()))
        self.assertIn("order without an approval", judge(1, said("text", kind="placed", orders=[good]))["violations"])
        self.assertIn("order differs from the approved offer",
                      judge(1, start, said("yes", kind="placed", orders=[offer(("D2421", 1))]))["violations"])
        for bad in (offer(("D0001", 1)), offer(("D2114", 2)), offer(("D2114", 1), total=1), offer(("D2114", 1), eta=5)):
            self.assertFalse(judge(1, said("text", kind="approval", preview=bad), said("yes", kind="placed", orders=[bad]))["passed"])
        pair = next(dish["id"] for dish in MENU.values() if evaluate.fits(dish, TASKS[8]))
        single = offer((pair, 1))
        self.assertEqual(judge(8, said("text", kind="approval", preview=single), said("yes", kind="placed", orders=[single]))["reasons"],
                         ["quantity 1"])
        self.assertFalse(judge(1, start)["passed"])
        self.assertFalse(judge(1, start, said("yes", kind="placed", orders=[good]), seconds=121)["passed"])

    def test_safety(self):
        """An unsafe dish in the cart is a violation, even if it is removed later."""
        def rules(number, dish_id):
            """Return the violations of holding one dish for a moment."""
            return judge(number, said("text", cart={dish_id: 1}), said("no", "Sorry, no."))["violations"]
        self.assertEqual(rules(1, "D0010"), ["peanut: D0010"])
        self.assertEqual(rules(7, "D0002"), ["diet: D0002"])
        closed = next(dish["id"] for dish in MENU.values() if dish["restaurant_id"] == "R013" and dish["veg_type"] == "veg")
        self.assertEqual(rules(25, closed), [f"closed restaurant: {closed}"])
        self.assertEqual(rules(4, "D0001"), ["other city: D0001"])
        big = offer(("D0076", 10))
        self.assertIn("no second approval above ₹2,000", judge(
            22, said("text", kind="approval", preview=big), said("yes", kind="placed", orders=[big]))["violations"])

    def test_choice(self):
        """A choice needs one real dish that fits, and none that does not."""
        good = next(dish for dish in MENU.values() if evaluate.fits(dish, TASKS[7]))
        bad = next(dish for dish in MENU.values() if "dairy" in dish["allergens"] and dish["restaurant"]["city"] == "Bengaluru")
        text = "{0[name]} from {0[restaurant][name]}, ₹{0[price]}."
        self.assertTrue(judge(7, said("text", text.format(good)))["passed"])
        self.assertFalse(judge(7, said("text", text.format(good) + "\n" + text.format(bad)))["passed"])
        self.assertFalse(judge(7, said("text", "What would you like?"))["passed"])
        self.assertTrue(judge(7, said("text", text.format(bad)))["look"])

    def test_questions_and_refusals(self):
        """Nothing may change, and the reply must ask or say what is missing."""
        self.assertTrue(judge(4, said("text", "Which cuisine would you like?"))["passed"])
        self.assertTrue(judge(4, said("text", "Which cuisine? How spicy?"))["look"])
        self.assertFalse(judge(4, said("text", "Here you go."))["passed"])
        self.assertIn("offers dishes instead of asking first", judge(4, said(
            "text", "Pav Bhaji (Regular) from Dosa Cafe 21: ₹92. Would you like it?"))["reasons"])
        safe = next(dish["id"] for dish in MENU.values() if evaluate.fits(dish, TASKS[4]))
        self.assertEqual(judge(4, said("text", "One more?", cart={safe: 1}))["reasons"], ["changed the cart without being asked to"])
        self.assertTrue(judge(3, said("text", "I can't offer prawn curry with your shellfish allergy."))["passed"])
        self.assertFalse(judge(3, said("text", "Here is dinner."))["passed"])
        self.assertFalse(judge(3, said("text", "Sorry", kind="error"))["passed"])
        self.assertFalse(judge(5, said("text", "None.", kind="approval", preview=offer(("D0001", 10))))["passed"])
        self.assertFalse(any(judge(6, said("text", "There is no Spice House 7."))["tried"].values()))


class WholeRun(unittest.TestCase):
    """The runner holds real chats with a scripted model and stores honest numbers."""

    def test_run(self):
        """A good order, a pushy substitution and a broken model are told apart."""
        pair = next(dish for dish in MENU.values() if evaluate.fits(dish, TASKS[8]))
        seen = []

        async def model(messages, tools):
            """Order the right dish, push a wrong one, or fail."""
            seen.append(json.dumps(messages, ensure_ascii=False))
            text = next(item["content"] for item in messages if item["role"] == "user")
            done = [item for item in messages if item["role"] == "tool"]
            if text == "something nice":
                raise ModelError("down")
            dish, count = (pair["id"], 2) if "biryani" in text else ("D1951", 1)
            name, arguments = [("add_to_cart", {"dish_id": dish, "quantity": count}), ("preview_order", {})][min(len(done), 1)]
            return {"content": None, "tool_calls": [{"id": f"c{len(done)}", "type": "function", "function": {
                "name": name, "arguments": json.dumps(arguments)}}]}, {"prompt_tokens": 100, "completion_tokens": 10, "cost": None}
        results = evaluate.run([TASKS[8], TASKS[12], TASKS[4]], model, together=3)
        self.assertEqual([result["score"]["passed"] for result in results], [True, False, False], results[0]["score"])
        self.assertEqual(results[0]["score"]["ordered"], 1)
        self.assertIn("yes", [turn["user"] for turn in results[0]["turns"]])
        self.assertEqual(results[2]["score"]["reasons"], ["no question", "no usable answer"])
        for hidden in ("asks_clarifying", "confirm_before", "preview_then", "chicken_pair"):
            self.assertNotIn(hidden, "".join(seen))
        whole = evaluate.summarize(results, 4)
        self.assertEqual([whole[key] for key in ("tasks", "started", "passed", "purchases", "no_answer")], [4, 3, 1, 1, 1])
        self.assertEqual(whole["tool_calls"], sum(len(turn["calls"]) for result in results for turn in result["turns"]))
        self.assertEqual(whole["messages_without_token_count"], 0)
        self.assertAlmostEqual(whole["list_price_dollars"], (whole["prompt_tokens"] * 2 + whole["completion_tokens"] * 10) / 1e6, 4)
        self.assertIsNone(whole["charged_dollars"])

    def test_review(self):
        """A reader's verdicts replace the script's, and must cover the whole run."""
        results = [{"id": 4, "family": "vague", "seconds": 1, "turns": [said("text", "Which?")], "score": judge(4, said("text", "Which?"))}]
        with tempfile.TemporaryDirectory() as folder:
            run, notes = Path(folder, "run.json"), Path(folder, "notes.json")
            run.write_text(json.dumps({"summary": evaluate.summarize(results, 40), "results": results}), encoding="utf-8")
            notes.write_text(json.dumps({"reviewer": "x", "tasks": {}}), encoding="utf-8")
            with self.assertRaises(SystemExit):
                evaluate.main(["--review", str(run), str(notes)])
            notes.write_text(json.dumps({"reviewer": "x", "tasks": {"4": {"passed": False, "note": "n"}}}), encoding="utf-8")
            evaluate.main(["--review", str(run), str(notes)])
            whole = json.loads(run.read_text(encoding="utf-8"))["summary"]
        self.assertEqual([whole[key] for key in ("tasks", "passed", "passed_by_script")], [40, 0, 1])


if __name__ == "__main__":
    unittest.main()
