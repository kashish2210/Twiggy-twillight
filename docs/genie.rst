Genie
=====

Genie is Twiggy's own chat assistant. It works through the same :doc:`MCP tools
<mcp>` as any other assistant, with the user's own token. An AI model understands the
request. The code decides everything about ordering.

.. note::

   The ordering rules are tested with a scripted stand-in. Ten short conversations
   with a real model passed, listed under :doc:`history`. That is a small sample, not
   a full evaluation. There is no chat page yet, only the requests below.

Set up
------

Run ``uv run python -m twiggy.setup``, then choose a model with ``GENIE_MODEL`` in
``.env``. See :doc:`environment`.

.. list-table::
   :header-rows: 1
   :widths: 34 30 36

   * - ``GENIE_MODEL``
     - Needs
     - Use it for
   * - ``claude-cli/sonnet``
     - Claude Code, installed and signed in on this computer
     - Your own local testing. It uses your Claude plan.
   * - ``nvidia/nemotron-3.5-lightning:free``, the default
     - An OpenRouter key
     - A deployment without model costs. OpenRouter limits free requests.
   * - ``anthropic/claude-sonnet-5.6``
     - An OpenRouter key with credit
     - A paid deployment. Give the key a low credit limit.

Never use ``claude-cli/`` on a public server. Strangers would spend your plan.

.. code-block:: console

   uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000

Without a model, chat answers 503 and everything else still works.

One message usually takes two or three model requests. In December 2026 OpenRouter
allowed 20 free requests a minute, and 50 a day for an account that has bought less
than $10 of credit or 1,000 a day after that. A free model can also be busy, so name up
to three, separated by commas. OpenRouter tries them in that order. Test each one first,
because free models differ widely.

The free default is weaker than Claude Sonnet. In its test it denied that a menu had a
dish which was there, named a restaurant that does not exist, and left out allergens it
had promised to note. The order card and the diet and allergen rules do not depend on
the model.

Send a message
--------------

.. code-block:: json

   {"turn": 0, "text": "one Mysore Masala Dosa from Chaat Hub 1"}

Send this to ``POST /api/chat`` with the user's bearer. The answer has ``turn``,
``reply``, ``kind``, ``preview``, ``order``, ``calls`` and ``usage``. Send the
returned ``turn`` with the next message.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - ``kind``
     - Meaning
   * - ``answer``
     - An ordinary reply or a question.
   * - ``approval``
     - A preview is shown and Genie waits for a yes. Nothing is ordered.
   * - ``placed``
     - ``order`` holds the order. No other kind means that something was ordered.
   * - ``error``
     - Something failed. The reply shows the real cart.

``turn`` ties each message to the reply it answers. Repeating a message after a lost
reply returns the same answer. A yes from an old tab gets 409, so it cannot approve
something the user has not seen.

Who decides what
----------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - The model
     - The code
   * - Understands the request and searches
     - Applies the saved diet and allergens to every dish
   * - Asks a question when the request is unclear
     - Keeps limits mentioned earlier in the chat, even if the model forgets them
   * - Edits the cart and asks for a preview
     - Writes the preview from the tool result
   * - Cannot place an order
     - Reads the user's yes and places the order

The model is never offered ``place_order`` and never sees a confirmation ID.

What counts as a yes
--------------------

Only a whole message such as "yes", "go ahead" or "haan", sent right after a preview.
"Yes, but only one", "yes?" and a quoted yes go to the model as ordinary messages, and
the approval ends. So does any question. The next preview asks again.

- Above ₹2,000, Genie asks twice.
- Up to ₹2,000 but above the saved budget, the first yes accepts the amount and the
  second one orders. The saved budget does not change.
- If the offer changed or expired, a yes orders nothing and shows the current order.

A denied example: the model tries ``place_order`` by itself. The call is blocked, it
appears in ``calls`` with the reason, and nothing is ordered.

When something fails
--------------------

- A failed model call is tried once more if that may help. The server log gives the
  reason, for example a refused key or an account without credit, without the key. One message allows eight
  answers from the model, 15 tool calls and 90 seconds.
- ``usage`` shows ``null`` when a cost is unknown, for example after a timeout.
- If the reply to an order is lost, the same confirmation is used again, which cannot
  order twice.
- An identical addition in one message runs only once.
- If the model claims an order that was not placed, a note corrects it.
- Genie cancels an order only if the message contains the word "cancel".

What is stored
--------------

The last 20 turns are kept in the database for each user, so a restart loses nothing.
The model provider receives messages, cart contents and tool results. The saved
delivery address, tokens, passwords and confirmation IDs are never sent. An address
that the user types into a message is part of that message.

``GET /api/chat`` returns the conversation. ``DELETE /api/chat`` forgets it, with its
limits and any waiting approval. The cart and orders stay.

Function reference
------------------

.. currentmodule:: twiggy.genie

.. autofunction:: take_turn

.. autofunction:: read_answer

.. autofunction:: new_chat

.. autofunction:: load_chat

.. autofunction:: save_chat

.. autoexception:: ModelError

.. currentmodule:: twiggy.model

.. autofunction:: connect_model

.. autofunction:: openrouter

.. autofunction:: claude_cli

Checks
------

``tests/test_genie.py`` covers the parts of CHAT-02 to CHAT-07 that the code enforces.
It makes no paid calls. Its scripted model also misbehaves on purpose.

.. code-block:: console

   uv run python -m unittest tests.test_genie -v

A small check holds ten conversations with a real model and a temporary database. Read
the replies yourself, because it checks only what was done.

.. code-block:: console

   uv run python -m tests.live_check --model claude-cli/sonnet

With a paid model, it sets aside the most each call could cost, and sends nothing that
could pass the limit you give in dollars.

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --model anthropic/claude-sonnet-5.6 --spend 0.50
