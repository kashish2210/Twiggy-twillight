Check from outside
==================

This check uses a running server the way a judge's client would. It knows only the
address and the original dataset, and it never imports the application. It creates
disposable users and simulated orders, so it is safe to repeat.

Run it
------

Create ``.env`` with the :doc:`setup command <environment>`, then start a server in one
terminal. Shorter stages make the tracking check faster.
Keep them at two seconds or more, because cancelling must happen in the first two.

.. code-block:: console

   uv run --env-file .env python -m twiggy.seed --dataset dataset
   uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000

Then run the check in another.

.. code-block:: console

   uv run python -m tests.external_check --url http://127.0.0.1:8000

It prints one line for each check and ends with an error code if any failed. With
the normal 30-second stages it takes a little over two minutes. A server on another
computer needs an ``https`` address, so that tokens are never sent unencrypted.

What it proves
--------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Area
     - Checks
   * - Connection
     - Eight typed tools in two protocol versions, both ``/mcp`` paths, no cookies,
       and safe answers to bad requests.
   * - Users
     - Separate carts, previews and orders. Signing up, changing a profile and
       signing out. Bad or signed-out tokens get 401.
   * - Dishes
     - Search and menus equal answers worked out from the dataset. Dishes that break
       a diet or allergen limit never enter a cart.
   * - Approval
     - No order without the user's current confirmation. One approval at ₹2,000 and
       two at ₹2,001. Undone edits still cancel an approval.
   * - Failures
     - Ten placements at once, or a connection lost while ordering, give one order.
   * - Orders
     - All five stages in order, cancelling, and no access for another user.

After every refusal, it compares the user's cart with the cart before it.

Evidence
--------

The result is saved in ``tests/artifacts/external.json``, which Git ignores. It holds
the commit, client version, each check and each call. Tokens, passwords and
confirmation IDs are replaced by labels. If one is still present, nothing is saved.

What it does not prove
----------------------

- That an AI model uses the tools well. No model takes part. For that,
  ``uv run python -m tests.client_check`` lets your own Claude Code order through
  ``/mcp`` on a temporary server.
- That Genie or the web workspace behaves. ``uv run python -m tests.practice_check`` runs
  fifteen practice tasks on a temporary server. Eleven call the tools directly. With
  ``--model claude-cli/sonnet``, four more talk to Genie.
- That a public address works, until the check is run against one.
- Expired confirmations and restaurants that close after a preview. The automated
  tests cover these with a controlled clock and database.

``tests/test_external.py`` runs the same check against a separate server process. It
also compares the database with what the client was told, and kills the server to
confirm that the cart, approval and order survive.
