"""The spending limit of the live check, tested without a real model."""
import asyncio
import unittest

from tests.live_check import ANSWER_PRICE, PROMPT_PRICE, Purse
from twiggy import model
from twiggy.genie import ModelError


class Spending(unittest.TestCase):
    """Use an invented model with chosen costs."""

    def spend(self, limit, cost, calls=200, together=1):
        """Call until the limit stops it. Return the purse and the number of calls that were sent."""
        sent = []

        async def ask(messages, tools):
            """Count the call and report a cost, no cost or a failure."""
            sent.append(1)
            await asyncio.sleep(0)
            if cost in ("fail", "refused"):
                raise ModelError("no answer" if cost == "fail" else "no credit", retry=cost == "fail")
            return {"content": "hi"}, {"prompt_tokens": 1, "completion_tokens": 1, "cost": cost}
        purse = Purse(ask, limit)

        async def many():
            """Send groups of calls at the same time."""
            for _ in range(calls // together):
                await asyncio.gather(*(purse([{"role": "user", "content": "x" * 2000}], []) for _ in range(together)),
                                     return_exceptions=True)
        asyncio.run(many())
        return purse, len(sent)

    def test_limit_holds(self):
        """The worst case never passes the limit, also for parallel, failed and unreported calls."""
        worst = 1000 * PROMPT_PRICE + model.MAX_TOKENS * ANSWER_PRICE
        for cost in (worst, None, "fail"):
            for together in (1, 10):
                with self.subTest(cost=cost, together=together):
                    purse, sent = self.spend(0.5, cost, together=together)
                    self.assertTrue(purse.stopped)
                    self.assertLessEqual(purse.spent, 0.5)
                    self.assertGreater(sent, 3)
                    self.assertLessEqual(sent * worst, 0.5)
                    self.assertAlmostEqual(purse.held, 0)

    def test_a_refusal_ends_the_check(self):
        """A refused request costs nothing, and no more are sent."""
        purse, sent = self.spend(0.2, "refused")
        self.assertEqual((sent, purse.spent, purse.stopped), (1, 0, "no credit"))

    def test_nothing_is_sent_with_a_tiny_limit(self):
        """A limit below one worst case sends no request at all."""
        self.assertEqual(self.spend(0.01, 0.001)[1], 0)


if __name__ == "__main__":
    unittest.main()
