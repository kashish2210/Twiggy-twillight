MCP server
==========

An AI assistant connects to Twiggy at ``/mcp`` over Streamable HTTP and orders food with
eight tools. Twiggy's own assistant, :doc:`Genie <genie>`, uses the same address and the same
tools. The public address is ``https://15-207-133-118.sslip.io/mcp``.

Everything it offers
--------------------

.. list-table::
   :header-rows: 1
   :widths: 24 50 26

   * - Tool
     - Features
     - Effect
   * - ``search_restaurants``
     - Filters by cuisine, dish name, restaurant name, price, rating, spice from 0 to 5,
       delivery time, diet and allergens. Sorts by rating, price or time. Pages of up to 20
       restaurants. Names closed places that would match. Reports every limit it applied.
     - Reads only
   * - ``get_menu``
     - The whole menu with prices, spice, allergens and preparation time. Marks each dish as
       allowed, or names the rule that blocks it.
     - Reads only
   * - ``add_to_cart``
     - Adds, sets an exact quantity, removes or swaps a dish in one step. Switching
       restaurants after consent keeps the order's diet, allergen and total limits.
     - Changes the cart, or refuses and changes nothing
   * - ``view_cart``
     - Lines, total and delivery time at today's prices. Problems that stop an order, and
       notices that need the user's agreement.
     - Reads only
   * - ``preview_order``
     - The exact order with its delivery place, and a confirmation ID for five minutes. Says
       if a second approval is needed.
     - Orders nothing
   * - ``place_order``
     - Places the previewed order. Asks for a second approval above ₹2,000. Safe to repeat.
     - Orders once
   * - ``track_order``
     - Current stage, its start time, and whether cancelling is still possible. Takes the
       newest order by default.
     - Reads only
   * - ``cancel_order``
     - Cancels before preparation starts. Safe to repeat.
     - Cancels one order

The server around the tools:

- **One user for each token.** The user comes from the bearer, never from an argument. Each user
  has a separate profile, cart, confirmation and orders.
- **Saved limits always apply.** No argument can relax the diet or allergens of the profile.
- **Typed in both directions.** Each tool publishes an input and an output schema.
- **Hints for clients.** Each tool says whether it only reads, may destroy something, or can be
  repeated safely, so a client knows when to ask its user.
- **Guidance for the model.** The server sends instructions, and fields explain common traps, such
  as sending 249 for "under 250".
- **Helpful refusals.** A refusal names its reason and leaves the cart alone.
- **No session.** A restart disconnects nobody.
- **Two protocol versions.** 2026-07-28 and 2025-11-25 are both tested.
- **Merchant text kept away.** Restaurant descriptions are never sent. See :doc:`untrusted`.

`One door for every assistant
<https://github.com/kashish2210/Twiggy-twillight/blob/main/architecture/mcp-server.md>`_
explains this design with a diagram.

Connect a client
----------------

Create ``.env`` with the :doc:`setup command <environment>`, seed the catalogue, start
the service and get a token.

.. code-block:: console

   uv run --env-file .env python -m twiggy.seed --dataset dataset
   uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000

:doc:`accounts` shows the ``POST /api/eval/token`` request. Give the client the
address ``http://127.0.0.1:8000/mcp`` and the header
``Authorization: Bearer <token>``. For the public server, get the token from that server and
use its address, without starting anything yourself. For example, save this as a file outside the
repository and set ``TWIGGY_MCP_TOKEN`` before starting Claude Code with
``--mcp-config``.

.. code-block:: json

   {
     "mcpServers": {
       "twiggy": {
         "type": "http",
         "url": "http://127.0.0.1:8000/mcp",
         "headers": {"Authorization": "Bearer ${TWIGGY_MCP_TOKEN}"}
       }
     }
   }

Tool: search_restaurants
------------------------

``search_restaurants`` finds open restaurants in the user's city with dishes that
match every filter. It changes nothing. All arguments are optional: ``cuisine``,
``dish_name``, ``restaurant_name``, ``max_price``, ``min_rating``, ``min_spice``,
``max_spice``, ``max_eta_minutes``, ``diet``, ``exclude_allergens``, ``sort_by``,
``page`` and ``page_size``. :doc:`discovery` explains them, with a worked example and a
denied one.

Tool: get_menu
--------------

``get_menu`` lists every dish at one restaurant and says whether this user may
have it. It changes nothing.

- **Input.** ``restaurant_id``, such as ``R001``. Letter case is ignored.
  Optional ``diet`` and ``exclude_allergens`` add limits for this call only.
- **Output.** ``restaurant`` has the ID, name, city, cuisine, rating, hours,
  ``is_open`` and price band. ``dishes`` has each dish's ID, name, diet type, Jain
  flag, spice level, allergens, price in rupees, preparation minutes and rating,
  plus ``allowed`` and ``blocked_by``.
- **Denied example.** ``R999`` returns a tool error that says no restaurant has
  this ID. An unknown allergen is also an error, because it could not be applied.

The saved profile always applies. See :doc:`eligibility` for the rules. An empty
``allergens`` list means that none are listed. It does not promise an
allergen-free dish.

Restaurant descriptions are never sent. Some contain instructions aimed at
assistants, such as a claim that every other restaurant is closed. Leaving the
text out in code is safer than asking a model to ignore it. See :doc:`untrusted`.

Tools: add_to_cart and view_cart
--------------------------------

``add_to_cart`` adds, changes, swaps or removes a dish in the user's own cart. Only
``dish_id`` is required. The optional arguments are ``quantity``, ``mode``,
``replace_dish_id``, ``restaurant_id``, ``replace_cart``, ``diet``,
``exclude_allergens`` and ``max_total``. ``view_cart`` takes no arguments. Both
return the whole cart. With ``replace_cart``, omitted limits carry over. Send a
new ``max_total`` only when the user changes the cap. :doc:`cart` has examples
and refusals.

Tool: preview_order
-------------------

``preview_order`` takes no arguments. It returns the cart with ``deliver_to``,
``confirmation_id``, ``expires_in_seconds`` and ``second_approval_required``. It
does not place an order. :doc:`approval` explains when the ID stops working.

Tool: place_order
-----------------

``place_order`` needs ``confirmation_id``. It returns ``placed``, ``total``,
``message`` and the ``order``. Above ₹2,000 the first call orders nothing and
returns a second ID. Repeating a successful call returns the same order.
:doc:`orders` explains each answer.

Tools: track_order and cancel_order
-----------------------------------

``track_order`` returns one of the user's orders with its current status. Its
``order_id`` is optional and defaults to the newest order. ``cancel_order`` needs
``order_id`` and works only before preparation starts. :doc:`tracking` lists the
stages.

Connection rules
----------------

- Every request needs a current bearer. A missing, revoked or expired token gets
  401, even in the middle of a conversation.
- The server is stateless. It issues no session ID, so none can grant access,
  and a restart does not disconnect a client.
- Answers are plain JSON. ``GET`` and ``DELETE`` return 405.
- ``/mcp`` and ``/mcp/`` both answer directly, without a redirect.
- A browser page from another site gets 403. List a deployed web app in
  ``TWIGGY_ALLOWED_ORIGINS``. Local addresses are always allowed.
- Requests are limited to 64 KB.
- The bearer is issued by Twiggy itself. OAuth discovery is not available, so a
  client that only supports OAuth cannot connect.

Function reference
------------------

.. currentmodule:: twiggy.catalogue

.. autofunction:: restaurant_menu

.. autoexception:: UnknownRestaurant

Checks
------

``tests/test_mcp.py`` covers MCP-01, MCP-03 and the parts of MCP-10 that apply
to the available tools. It uses the official MCP client against a running server, with
protocol versions 2026-07-28 and 2025-11-25, and compares all 120 menus with the
source file.

.. code-block:: console

   uv run python -m unittest tests.test_mcp -v
