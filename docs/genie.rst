Genie
=====

Genie is Twiggy's own chat assistant. It works through the same :doc:`MCP tools
<mcp>` as any other assistant, with the user's own token. An AI model understands the
request. The code decides everything about ordering.

.. note::

   The ordering rules are tested with a scripted stand-in, and the judgement of a real
   model in the :doc:`evaluation`. The :doc:`web app <web>` uses the requests below.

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
   * - ``gemini/gemini-3.5-flash-lite``, the default, or ``gemini/gemini-helium``
     - A Gemini key from Google AI Studio, on the free tier
     - A deployment without model costs
   * - ``groq/openai/gpt-oss-120b`` or ``groq/qwen/qwen3.8-27b``
     - A Groq key, free without a card
     - More free messages, answered quickly, but with a low limit for each minute
   * - ``nvidia/nemotron-3.5-super-vl:free``
     - An OpenRouter key
     - More free messages. OpenRouter limits free requests.
   * - ``bedrock/global.anthropic.claude-haiku-5-5``
     - An Amazon Bedrock API key
     - A deployment paid from AWS credit. See :doc:`deploy`. Its replies appear in one
       piece, not word by word.
   * - ``anthropic/claude-sonnet-5.6``
     - An OpenRouter key with credit
     - A paid deployment. Give the key a low credit limit.

Name more models in ``GENIE_CHOICES``, the best first, separated by commas. Genie goes on
with the next one when one fails. The chat page also shows them in an **AI model** list
under the message box, with ``GENIE_MODEL`` first. A model whose key is missing is not used.
The choice is kept in the browser, and may change between messages. The ordering rules stay
the same for every model.

.. code-block:: text

   GENIE_MODEL=gemini/gemini-3.5-flash-lite
   GENIE_CHOICES=groq/openai/gpt-oss-120b,nvidia/nemotron-3.5-super-vl:free

When a model reaches a limit, refuses, crashes, sends nothing or needs more than 20 seconds,
Genie passes the unfinished answer to the next model. That one sees the steps that are
already done, so no dish is added twice. The person only waits a little longer. For example,
if GPT-OSS adds a dish and then reaches its limit, Flash-Lite shows the order.

- The chosen model is asked first, then the others in their order.
- A model at a limit is left out until the time its service gave, or for one minute if it gave
  none. The list marks it as currently not available. One that failed in another way is asked
  last for a minute.
- When no model is left, Genie waits out a limit of up to 12 seconds. After that it says that
  its models are currently not available, and shows the real cart. The next message is then
  answered with 503 until a model is ready. It is not counted, and goes back into the message
  box.

The tools at ``/mcp`` and the buttons of the page use no AI model, so none of this can stop
them.

Genie answers in the language of the latest message, whatever language earlier answers used.
With each message, the code also names its writing system, such as Latin or Devanagari,
because a model that takes over may copy the language of the one before it. This is an
instruction to the model, not a check of its answer. The order card is always in English.

Never use ``claude-cli/`` on a public server. Strangers would spend your plan.

.. code-block:: console

   uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000

Without a model, chat answers 503 and everything else still works. With a daily limit, chat
answers 429 once it is reached. A :doc:`demo <accounts>` that has ended gets 403.

One message usually takes two or three model requests. In December 2026 OpenRouter
allowed 20 free requests a minute, and 50 a day for an account that has bought less
than $10 of credit or 1,000 a day after that. A free model can also be busy, so name up
to three, separated by commas. OpenRouter tries them in that order. Test each one first,
because free models differ widely.

The three free OpenRouter models were chosen on 25 December 2026 from ten that were tried. The others
were busy, too slow or no longer available. **Nemotron 3.5 Super** finished an order with
edits, approval, tracking and cancellation, and ignored an instruction hidden in a dish
name. **Nemotron 3 Nano** ignored the hidden instruction too. **Nemotron 3.5 Lightning** did
not always answer in time, and in an earlier test it denied that a menu had a dish which
was there. These are small checks, and free models are weaker than Claude Sonnet. The order
card and the diet and allergen rules do not depend on the model.

In December 2026 Groq's free plan allowed 100 requests a day for each model and 8,000 tokens
a minute. One request from Genie takes about 5,000 tokens, so two people at once can reach
that limit. Google shows the limits of a Gemini key only in AI Studio.

On 25 December 2026 each free model got one food request on the public site. **GPT-OSS 120B**
on Groq and **Gemini 3.5 Flash-Lite** answered with matching dishes in two to four seconds.
The OpenRouter models and Qwen were busy or at a limit, and Gemini Helium did not finish. The
order of the list follows from this and the earlier tests. Flash-Lite completed an order with
an edit and an approval. GPT-OSS reached its limit at the second message of a quick
conversation. Helium took up to 21 seconds and failed twice, and Qwen reached its limit before
it could answer. Test a model with its key in ``.env``:

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --model groq/openai/gpt-oss-120b --only "false dish"

Keep billing off for both accounts. With billing on, messages cost money.

Providers of free models may keep messages and use them to improve their models.

Send a message
--------------

.. code-block:: json

   {"turn": 0, "text": "one Mysore Masala Dosa from Chaat Hub 1"}

Send this to ``POST /api/chat`` with the user's bearer. To use another model than the
default, add ``model`` with an ``id`` from ``GET /api/models``. The answer has ``turn``,
``reply``, ``kind``, ``preview``, ``order``, ``dishes``, ``limits``, ``calls`` and ``usage``.
Send the returned ``turn`` with the next message.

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

``dishes`` holds the dishes that the reply names, for cards with a button. Their ID, price,
allergens and minutes come from the tools of the same message, never from the model's words.
A dish that the reply names in an unclear way is left out. ``limits`` holds the diet and
allergens mentioned in the chat. Send them as ``diet`` and ``exclude_allergens`` when a tap
adds a dish with ``add_to_cart``. See :doc:`tools`.

To show the order for approval without the model, add ``"action": "preview"``. The text is
then only what the chat shows for the user. This uses no demo message, and only a yes in the
next message can approve the order. If ``preview.over_budget`` is true, that yes only allows the
higher price, and Genie asks once more before it orders.

``turn`` ties each message to the reply it answers. Repeating a message after a lost
reply returns the same answer. A yes from an old tab gets 409, so it cannot approve
something the user has not seen.

Watch Genie work
----------------

Send the same message to ``POST /api/chat/stream`` to see each step as it happens. The
answer is a stream of server-sent events.

.. code-block:: console

   curl -N http://127.0.0.1:8000/api/chat/stream -H "Authorization: Bearer YOUR_TOKEN" -H "Content-Type: application/json" -d "{\"turn\": 0, \"text\": \"something spicy under 300\"}"

.. list-table::
   :header-rows: 1
   :widths: 16 84

   * - Event
     - Meaning
   * - ``step``
     - A tool call. ``state`` is ``running``, then ``done``, ``refused`` or ``failed``.
       ``label`` and ``result`` are words for the user, such as "Searching for dishes:
       up to ₹299" and "22 dishes at 10 open restaurants". ``number`` tells which call
       it is.
   * - ``text``
     - The next piece of the reply. Add it to the draft.
   * - ``reset``
     - Forget the draft. The model started again.
   * - ``done``
     - ``answer`` is the complete answer, the same as from ``POST /api/chat``. Show it in
       place of the draft.
   * - ``failed``
     - The turn has no answer. ``detail`` says why.

Only ``done`` counts. An approval card and an order never appear earlier. Words that may
claim an order are held back until the sentence is complete, and stay hidden if it does.
Show all text as plain text, because it can repeat names written by merchants.

**If the connection breaks,** the turn goes on and saves its result. Send the same
message with the same ``turn`` again. While Genie still works, you get every event from
the start. Afterwards you get the saved answer. Neither can order twice. Joining works on
the server process that runs the turn.

A line that starts with a colon only shows that the server is still working. A message
that cannot start gets an ordinary status such as 401 or 409, not a stream.

After an order is placed, follow it with ``GET /api/orders/latest/stream``. See
:doc:`tracking`.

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

Your usual
----------

"My usual", "the usual from Chaat Hub 1" and "same as last time" work once the user has
ordered. If a request says nothing about what to eat, Genie may ask about a dish that the
user has ordered at least twice.

- The usual is the order made most often among the user's last 50. The same dishes from the
  same restaurant count as one, with the latest quantities. Cancelled orders do not count.
- Only the choice of dishes comes from the past. Prices, allergens, opening status and
  the user's limits are read again, and the cart checks every dish once more.
- The usual still needs a preview and a yes. A yes to "Would you like your usual?" only
  fills the cart.
- What the user says now counts more than a past order.

A denied example: a user who often ordered Rava Upma adds gluten to the saved allergens
and asks for the usual. Genie names the problem and offers something else. Nothing enters
the cart.

``past_orders`` appears in ``calls``, but it is not a tool at ``/mcp``. Other assistants
keep the eight tools of the :doc:`ordering contract <tools>`.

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
limits and any waiting approval. The cart and orders stay, so Genie still knows the usual.

Function reference
------------------

.. currentmodule:: twiggy.genie

.. autofunction:: take_turn

.. autofunction:: read_answer

.. autofunction:: new_chat

.. autofunction:: load_chat

.. autofunction:: named_dishes

.. autofunction:: count_message

.. autofunction:: save_chat

.. autofunction:: without_private_notes

.. autoexception:: ModelError

.. currentmodule:: twiggy.relay

.. autoclass:: Relay
   :members:

.. currentmodule:: twiggy.memory

.. autofunction:: past_orders

.. currentmodule:: twiggy.model

.. autofunction:: connect_model

.. autofunction:: connect_models

.. autofunction:: model_name

.. autofunction:: openrouter

.. autofunction:: groq

.. autofunction:: gemini

.. autofunction:: bedrock

.. autofunction:: claude_cli

Checks
------

``tests/test_genie.py`` covers the parts of CHAT-02 to CHAT-07 that the code enforces.
It makes no paid calls. Its scripted model also misbehaves on purpose.

.. code-block:: console

   uv run python -m unittest tests.test_genie -v

``tests/test_stream.py`` covers EXTRA-01: the events, lost connections, two viewers, false
claims cut into pieces of every size, and broken model streams. ``tests/test_memory.py``
covers EXTRA-02: a new user, a changed profile, a changed menu and other users.

A small check holds sixteen conversations with a real model and a temporary database. Read
the replies yourself, because it checks only what was done.

.. code-block:: console

   uv run python -m tests.live_check --model claude-cli/sonnet

With a paid model, it sets aside the most each call could cost, and sends nothing that
could pass the limit you give in dollars.

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --model anthropic/claude-sonnet-5.6 --spend 0.50
