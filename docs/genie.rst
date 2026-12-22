Genie
=====

Genie is Twiggy's own chat assistant. It works through the same :doc:`MCP tools
<mcp>` as any other assistant, with the user's own token. An AI model understands the
request. The code decides everything about ordering.

.. note::

   The conversation rules are tested with a scripted stand-in, not a real AI model.
   How well a real model asks questions and picks dishes is not measured yet. There
   is no chat page yet, only the requests below.

Set up
------

Run ``uv run python -m twiggy.setup`` and paste an OpenRouter key when it asks. Every
message may cost money, so give the key a low credit limit. See :doc:`environment`.

.. code-block:: console

   uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000

``GENIE_MODEL`` changes the model. Without a key, chat answers 503 and everything
else still works.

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

.. autofunction:: openrouter

Checks
------

``tests/test_genie.py`` covers the parts of CHAT-02 to CHAT-07 that the code enforces.
It makes no paid calls. Its scripted model also misbehaves on purpose.

.. code-block:: console

   uv run python -m unittest tests.test_genie -v

A small check with the real model costs money. It uses a temporary database, sets aside
the most each call could cost, and sends nothing that could pass the limit you give in
dollars. Read the replies yourself, because it checks only what was done.

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --spend 0.50
