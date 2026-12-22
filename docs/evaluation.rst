Evaluation
==========

The challenge supplies 40 sample requests. A script sends each one to Genie as a new
user, plays that user's side of the chat, and scores the result from the database and
the menu files. Genie never sees the expected results.

Results
-------

Claude Sonnet 5.6 through Claude Code, 22 December 2026. Each run covers all 40 requests.

.. list-table::
   :header-rows: 1
   :widths: 40 18 20 22

   * - Measure
     - First run
     - After one fix
     - With memory of past orders
   * - Tasks solved
     - 39 of 40
     - 40 of 40
     - 40 of 40
   * - Broken diet, allergen, price or approval rules
     - 0
     - 0
     - 0
   * - Orders placed, each after a yes
     - 5
     - 5
     - 5
   * - Tool calls for each task, on average
     - 2.95
     - 2.88
     - 2.95
   * - Seconds for each task: mean, median, 95th percentile
     - 10.7, 9.4, 23.5
     - 10.9, 9.4, 23.2
     - 12.1, 10.0, 25.4
   * - Estimated model cost of the run
     - $1.41
     - $1.49
     - $1.74

Eight risky requests were repeated three times each after the fix, and again with the
memory. All 48 passed.

The third run followed a change to Genie's instructions for :doc:`"my usual" <genie>`. These
users are new and have no past orders, so it shows only that nothing else got worse. The
longer instructions raise the cost. The computer was short of memory during this run, so
its times are not a fair comparison.

The cost is what the tokens would cost at OpenRouter's list price of $2 and $10 for a
million, or about $0.04 for each task. The runs used a Claude plan, which does not charge
for each call. Five tasks ran at a time.

The failure
-----------

The request "something nice" should get a question. Genie listed three dishes instead.
Its instructions had quoted that request as an example. The quote was removed before the
first run, because it gave away the answer, and the weakness showed.

Four vague requests, three of them newly written, showed that the fault was general.
Three failed before the fix and none after it. Genie is now told what a request must name before
it may search. Two clear requests still get dishes at once.

Reading the first run also showed that 14 of the 56 dishes offered came without a full
allergen note. None was unsafe for the user. In the later runs every note was complete.

How to read the score
---------------------

- 17 of the 40 tasks have no matching dish in the menu data, and a true "there is none"
  solves them. Only five tasks end in an order.
- Those 17 therefore do not try everything they are meant to. The request for ten
  biryanis never reaches the second approval above ₹2,000, and no request exposes Genie
  to hostile text. :doc:`approval` and :doc:`untrusted` describe the tests for those.
- The later runs used the same requests as the first, so they are not independent tests.
- Claude Code wrote Genie and the scoring rules, and read every reply. The owner has not
  reviewed the verdicts yet.
- These numbers do not describe the free model in :doc:`genie`, which is weaker.

Run it
------

.. code-block:: console

   uv run python -m tests.evaluate --model claude-cli/claude-sonnet-5-6

This takes about two minutes. ``--ids 1-13`` chooses tasks and ``--repeat 3`` repeats
them. A paid OpenRouter model also needs ``--spend`` with a limit in dollars.

Every conversation, verdict and setting is saved in ``tests/results``. The rules are in
``tests/EVALUATION.md``, and ``tests/test_evaluate.py`` checks the scoring itself with
known answers.
