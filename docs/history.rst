Documentation log
=================

This is the single record of documentation changes and AI assistance.
Append one entry per completed change. Follow :doc:`contributing`.

Web workspace
-------------

- **Scope.** Built the React workspace in ``web/`` with Ant Design X chat,
  public tool activity, the read-only MCP cart and the simulated order
  timeline. The workspace supports resizing, collapse and restore, saved
  appearance, layout and density, and drawers on narrow screens. See :doc:`web`.
- **Verification.** The three frontend tests cover fragmented event streams
  and persisted panel preferences. In a browser, a scripted model drove the
  real backend through a ₹343 preview, explicit approval, cart read and
  live order events. Verified divider drag, double-click reset, collapse
  and reopen, saved appearance, and narrow-screen drawers.
- **Assistance.** Codex implemented the frontend, wrote the checks and
  documentation, and generated the welcome illustration. Browser checks
  used a disposable database. Verify the final public HTTPS proxy during
  the release rehearsal.

Pixel mode in the web workspace
--------------------------------

- **Scope.** Made the pixel theme the only workspace appearance. Removed
  the photo and old theme choices. ``readPreferences`` and ``WorkspaceSettings``
  retain panel sizes, pixel accents and motion preferences. ``PixelGenie``,
  ``NoodleBowl`` and ``LetterRings`` respond to gestures and chat events.
  See :doc:`web` for the keyboard and pause controls.
- **Verification.** All six frontend tests and the production build passed.
  A narrow-screen check exposed an off-center ring. After correcting the
  alignment, browser checks covered desktop and phone layouts, pointer and
  keyboard play, pause, reload and chat replies. Playing with a simulated
  ₹343 preview kept the draft intact. An explicit no left the cart unchanged.
- **Limitations.** Local browser tests used a scripted model and a disposable
  database. The system motion setting was not changed during testing.
  Vite still warns about the main bundle size.
- **Assistance.** Codex inspected the supplied visual reference, drew the
  SVG artwork, implemented the theme, tested the interaction and updated
  the guide.

Pixel scenes for live orders
----------------------------

- **Scope.** In :doc:`web`, documented the tracking panel, chat preview
  and development gallery. ``useTracking`` resumes the same order.
  ``recordStatus`` rejects late or unrelated events. ``orderScene``,
  ``OrderScene`` and ``StreetRide`` turn confirmed stages into pixel art
  and respect the workspace motion preference.
- **Verification.** All 10 frontend tests, 11 backend tracking tests and
  the production build passed. A browser followed a simulated order
  through all five stages with a scripted model and disposable SQLite
  database. Checked pause during a status change, reload during cooking,
  mobile tracking and the six gallery scenes.
- **Limitations.** Cancellation and reconnection state were tested with
  fixtures. The browser run used a local server. Vite still warns about
  the main bundle size.
- **Assistance.** Codex drew and animated the SVG scenes, connected them
  to the existing event stream, added tests and updated the guide.

DOC-001 · Test planning
-----------------------

- **Scope.** Documented the test strategy, 40-intent manifest, evaluation
  protocol and release checks under ``tests/``. No product functions existed.
- **Verification.** Matched all 40 cases to their supplied profiles and
  expectation keys. Checked five example cart totals. No agent run took place.
- **Assistance.** Codex researched sources, profiled data and drafted the test
  plans. No owner review recorded.

DOC-002 · Interactive example manual
------------------------------------

- **Scope.** Added the :doc:`explorer <index>`, :doc:`notebook walkthrough <dataexplo>`,
  :func:`catalogue.sample_menu`, :func:`catalogue.matching_dishes`,
  :doc:`planned contract <tools>` and :doc:`authoring rules <contributing>`.
- **Verification.** The Docker build passed 19 Sphinx doctests, executed the
  notebook and built seven pages with warnings treated as errors. In the
  browser the Bengaluru example narrowed nine dishes to eight after excluding
  peanut. A zero-rupee limit returned zero dishes. Fixed the Reset button's
  name collision with the form method and verified that Reset restored all
  144 dishes. Selecting the Bengaluru bar showed its 24 dishes, of which
  13 met the 30-minute limit. Search opened the generated function reference.
- **Assistance.** Codex reviewed the Stingray sources, authored the example
  data, documentation and build checks. No live restaurant data, user identity
  or ordering service is involved. Owner review remains open.

DOC-003 · Catalogue import (step 01)
------------------------------------

- **Scope.** Added :func:`twiggy.seed.load_catalogue`,
  :func:`twiggy.seed.validate_catalogue`, :func:`twiggy.database.open_database`,
  :func:`twiggy.seed.seed_catalogue` and the seed command, with a
  :doc:`guide and reference <seed>`. The docs build now requires a reference
  entry and a passing example for each public function in this module.
- **Verification.** On Windows with Python 3.14.6, 13 tests covering DATA-01 to
  DATA-04 passed with none skipped. The first real import inserted 120
  restaurants and 3,000 dishes. The second left all rows unchanged. Four
  deliberately weakened copies of the importer (no rollback, unknown allergens
  accepted, spice zero rejected, repeated JSON keys accepted) each failed the
  tests. The first docs build stopped on three unresolved links to
  standard-library types, now listed explicitly in ``conf.py``. The rebuilt
  manual passed 31 docstring examples and 46 Sphinx doctests.
- **Limitations.** SQLite is used for this step. The application stack is not
  yet agreed. No account, search, cart, order, MCP or model behavior exists.
- **Assistance.** Claude Code wrote the importer, tests and documentation.
  Owner review remains open.

DOC-004 · Accounts and profiles (step 02)
-----------------------------------------

- **Scope.** Added :doc:`accounts and profiles <accounts>`: sign-up, login,
  logout, profile reads and updates, and ``POST /api/eval/token``. The functions
  are in ``twiggy/accounts.py`` and the routes in ``twiggy/api.py``. Moved
  :func:`twiggy.database.open_database` and the schema into their own module.
  The owner chose Python, FastAPI and SQLite. The manual now uses port 8860.
- **Verification.** On Windows with Python 3.14.6, all 27 tests passed with none
  skipped. The 14 new tests cover AUTH-01 to AUTH-04 for users, tokens and
  profiles, including 30 parallel evaluator users on a running server. Six
  deliberately weakened copies (expired tokens accepted, no login limit, input
  repeated in errors, unknown allergens ignored, misspelled profile fields
  accepted, raw tokens stored) each failed the tests. The manual passed 84
  docstring examples and 99 Sphinx doctests.
- **Corrections.** Each request first re-ran the schema and closed the last
  database connection. The service now sets up once and keeps one connection
  open. An early version of the documented test command failed to start and was
  replaced.
- **Limitations.** Cart and order isolation is untested because neither exists.
  Evaluator token requests are not rate limited. Addresses are not geocoded.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-005 · Logo and first MCP tool (step 03)
-------------------------------------------

- **Scope.** Added the :doc:`MCP server <mcp>` at ``/mcp`` with ``get_menu`` and
  :func:`twiggy.catalogue.restaurant_menu`. The server code is in
  ``twiggy/mcp_server.py``. The owner chose the apple logo from
  `SVG Repo <https://www.svgrepo.com/svg/505169/apple/>`_. One file,
  ``twiggy/static/logo.svg``, now serves this manual, the app at ``/logo.svg``,
  its request reference and the MCP server icon.
- **Verification.** On Windows with Python 3.14.6 and MCP SDK 2.4.0, all 35 tests
  passed with none skipped. Eight new tests cover MCP-01, MCP-03, one-tool parts
  of MCP-10 and the logo. The official Python client used protocol versions
  2026-07-28 and 2025-11-25. All 120 menus matched the source. Three weakened
  copies (no bearer check, no Origin check, merchant descriptions included) each
  failed the tests. The manual passed 96 docstring examples and 111 Sphinx
  doctests.
- **Real clients.** MCP Inspector 2.20.0 listed the tool, read R001 with D0001 at
  ₹343 and was refused with an invented token. Claude Code 2.1.354 connected and
  discovered the tool. It made no call because that command-line session was not
  signed in, so no model has used the tool yet.
- **Limitations.** Seven of the eight tools do not exist. Menus are not filtered
  by profile. Checks ran on a local address, not over public HTTPS. OAuth is not
  offered.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-006 · Diet and allergen rules (step 04)
-------------------------------------------

- **Scope.** Added the :doc:`eligibility rules <eligibility>` with
  :func:`twiggy.eligibility.combine_restrictions` and
  :func:`twiggy.eligibility.dish_conflicts`. The ``get_menu`` tool now marks each
  dish with ``allowed`` and ``blocked_by`` for the calling user, and accepts
  optional extra limits that can only tighten the saved profile.
- **Verification.** On Windows with Python 3.14.6, all 42 tests passed with none
  skipped. The seven new tests include all 96,000 SAFE-01 decisions, every
  possible allergen set, and 12 SAFE-02 controls read through ``/mcp``. Totals
  per diet equal the earlier dataset audit. Four weakened copies (Jain flag
  ignored, request diet replacing the saved one, saved allergens dropped, menu
  using no profile) each failed the tests. The manual passed 105 docstring
  examples and 124 Sphinx doctests.
- **Limitations.** Marking a dish does not enforce anything by itself. Refusal in
  the cart, preview and checkout is untested because none exists. No model has
  used the result yet.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-007 · Search and delivery time (step 05)
--------------------------------------------

- **Scope.** Added :doc:`search with delivery times <discovery>` through
  :func:`twiggy.search.search_restaurants`, :func:`twiggy.search.travel_minutes`
  and the ``search_restaurants`` MCP tool.
- **Verification.** On Windows with Python 3.14.6, all 56 tests passed with none
  skipped. The 14 new tests cover SHOP-01 to SHOP-04, the search part of SHOP-08
  and MCP-02. The first sample request returned exactly the five dishes and times
  predicted by the earlier audit. Counts for five request types in six cities
  also matched it. 300 random filter sets matched a separate calculation. Four
  weakened copies (no diet check, closed restaurants offered, exclusive deadline,
  travel rounded to nearest) each failed the tests. The manual passed 121
  docstring examples and 143 Sphinx doctests.
- **Corrections.** The first random test found matches in only 60 of 300
  searches. Its filters were widened so that more than 100 must find something.
  The page was first named ``search``, which Sphinx silently replaced with its own
  search page. It was renamed, and the build now rejects reserved names.
- **Limitations.** The 20 km/h straight-line speed is a project assumption. The
  challenge specifies none. Hours are not simulated, only the open flag is used.
  Delivery time for a whole cart arrives with carts.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-008 · Cart (step 06)
------------------------

- **Scope.** Added the :doc:`cart <cart>` with :func:`twiggy.cart.edit_cart`,
  :func:`twiggy.cart.view_cart` and the ``add_to_cart`` and ``view_cart`` MCP
  tools. Quantity changes, swaps and removal are options of ``add_to_cart``, so no
  new tool name is needed. The owner agreed to one restaurant per cart.
- **Verification.** On Windows with Python 3.14.6, all 74 tests passed with none
  skipped. The 18 new tests cover SHOP-05 to SHOP-07, SAFE-03, MCP-04, MCP-05 and
  the cart parts of SAFE-02 and AUTH-01 to AUTH-05. Twenty parallel additions were
  all kept. Six weakened copies (no eligibility check, two restaurants allowed,
  closed restaurants allowed, no write lock, order limit checked per serving,
  request exclusions forgotten) each failed the tests. MCP Inspector 2.20.0 ran
  the documented examples. The manual passed 144 docstring examples and 166
  Sphinx doctests.
- **Decisions.** A total above the saved budget and a restaurant in another city
  are notices, not refusals. A stated order limit is a refusal.
- **Limitations.** Nothing can be ordered yet. The server ignores tool arguments
  it does not know, so a misspelled extra limit has no effect. The saved profile
  still applies.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-009 · Preview and approval (step 07)
----------------------------------------

- **Scope.** Added :doc:`order previews <approval>` with
  :func:`twiggy.approval.preview_order` and the ``preview_order`` MCP tool.
  :func:`twiggy.approval.use_confirmation` holds the approval rules that
  ``place_order`` will call. Saving a profile now cancels a confirmation.
- **Verification.** On Windows with Python 3.14.6, all 87 tests passed with none
  skipped. The 13 new tests cover MCP-06 and the approval rules in PAY-01 to
  PAY-04, with ten parallel uses of one ID. Eight weakened copies (late expiry,
  another user's ID accepted, second approval at ₹2,000, undone edits ignored,
  changes ignored, reusable IDs, profile saves ignored, no second approval) each
  failed the tests. MCP Inspector 2.20.0 previewed ₹343 and ₹2,001 carts and was
  refused an empty one. The manual passed 165 docstring examples and 187 Sphinx
  doctests.
- **Decisions.** The owner agreed to a five-minute confirmation and, above ₹2,000,
  a second ID that only the first approval can produce.
- **Limitations.** Nothing can be ordered yet. The server cannot tell whether a
  person said yes, only that the current ID was used.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-010 · Place an order (step 08)
----------------------------------

- **Scope.** Added :doc:`order placement <orders>` with
  :func:`twiggy.orders.place_order` and the ``place_order`` MCP tool. The approval
  check, the saved order and the emptied cart share one transaction.
- **Verification.** On Windows with Python 3.14.6, all 101 tests passed with none
  skipped. The 14 new tests cover MCP-07, PAY-01 to PAY-07 and the placement parts
  of SAFE-02, SHOP-07 and AUTH-05. Ten simultaneous placements for each of 20
  carts gave one order per cart. Seven weakened copies (retries not recognised,
  another user's order returned, no write lock, cart kept, second approval
  skipped, two transactions, test clock ignored) each failed the tests. MCP
  Inspector 2.20.0 placed ₹343 and ₹2,001 orders, got the same order from a retry
  and was refused an invented ID. The manual passed 183 docstring examples and 205
  Sphinx doctests.
- **Decisions.** The owner agreed that repeating a used confirmation returns the
  same order. Placing an order also clears the limits stated for that cart.
- **Limitations.** Orders stay ``PLACED``. Tracking, progress and cancellation are
  not built. A lost reply to the first approval above ₹2,000 needs a new preview.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-011 · Track and cancel (step 09)
------------------------------------

- **Scope.** Added :doc:`tracking and cancelling <tracking>` with
  :func:`twiggy.orders.track_order`, :func:`twiggy.orders.cancel_order` and their
  MCP tools. All eight tools from the brief now work. The documentation build
  accepts more than one reference page for a module.
- **Verification.** On Windows with Python 3.14.6, all 112 tests passed with none
  skipped. The 11 new tests cover LIFE-01, LIFE-02, MCP-08, MCP-09 and the order
  part of AUTH-01 to AUTH-03. Eight weakened copies (cancelling while preparing,
  no owner check, cancelled orders moving again, repeated cancels changing the
  time, no write lock, speed not saved, another user's newest order, no cutoff)
  each failed the tests. MCP Inspector 2.20.0 followed an order to ``DELIVERED``
  and cancelled another. It polled too slowly to see every four-second stage, so
  the exact stages rest on the automated tests. The manual passed 217 docstring
  examples and 239 Sphinx doctests.
- **Decisions.** The owner agreed to 30-second stages and to cancelling only at
  ``PLACED`` or ``ACCEPTED``. Repeating a cancellation returns the same order.
- **Limitations.** The orders table changed, so a database created during step 08
  must be recreated. The simulator ignores ``eta_minutes``.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-012 · Check from outside (step 10)
--------------------------------------

- **Scope.** Added a :doc:`check of any running server <outside>` that uses only its
  address and the original dataset, and a test that runs it against a separate
  server process. The application did not need any change.
- **Verification.** On Windows with Python 3.14.6, all 115 tests passed with none
  skipped. All 16 outside checks passed with the official Python client 2.4.0 in
  protocol versions 2025-11-25 and 2026-07-28. Eight weakened servers (no
  eligibility check, no order owner check, one approval above ₹2,000, retries not
  recognised, undone edits ignored, closed restaurants allowed, late cancelling,
  another user's confirmation accepted) each failed at least one check. MCP
  Inspector 2.20.0, a separate client, used all eight tools. A killed server kept
  its cart, approval and order. The manual passed 217 docstring examples and 239
  Sphinx doctests.
- **Corrections.** The first version of the check raised a false alarm about
  cancelling on a busy computer and hid one failure behind a connection error. The
  crash test first killed only a launcher on Windows, not the server. All three
  were fixed and rerun.
- **Limitations.** No AI model has used the tools. No public address has been
  checked. Both remain open.
- **Assistance.** Claude Code wrote the check, tests and documentation. Owner
  review remains open.

DOC-013 · Genie's conversation rules (step 11)
----------------------------------------------

- **Scope.** Added :doc:`Genie <genie>` with :func:`twiggy.genie.take_turn`, an
  OpenRouter connection in :func:`twiggy.model.openrouter` and the ``/api/chat``
  requests. Genie uses the public MCP endpoint with the user's own token.
- **Verification.** On Windows with Python 3.14.6, all 139 tests passed with none
  skipped. The 24 new tests cover the parts of CHAT-02 to CHAT-07 that the code
  enforces, with a scripted model that also misbehaves. Ten weakened copies (any
  message starting with yes accepted, order tool offered, budget question skipped,
  chat limits forgotten, confirmation ID shown to the model, repeated additions
  allowed, cancelling without the user's word, old tabs accepted, repeats not
  recognised, address sent to the model) each failed the tests. A real request with an invalid key was refused
  by OpenRouter with 401, ordered nothing and left no key in the log. The manual
  passed 242 docstring examples and 264 Sphinx doctests.
- **Decisions.** The model cannot place orders. Code reads the yes and orders. Above
  the saved budget, accepting the amount and ordering are separate answers.
- **Corrections.** The first version gave no reason in the server log when the model
  failed and counted a lost model call as free. It also sent the delivery address
  to the model, which does not need it. All three were fixed and tested.
- **Limitations.** No real model has been used, so CHAT-01, the choice of dishes and
  the wording are unverified. Replies are not streamed. Chat has no limit on messages
  per user yet, so the OpenRouter key needs a credit limit.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-014 · Settings setup command
--------------------------------

- **Scope.** Added :func:`twiggy.setup.main` at the owner's request, so that a new
  developer creates ``.env`` with :doc:`one command <environment>`.
- **Verification.** On Windows with Python 3.14.6, the seven new tests passed. They
  cover a new file, an existing file, a skipped key, bad pastes, stopping, a failed
  write, and ``uv run --env-file`` reading the result. All keys were invented and no
  real ``.env`` was read. The manual build passed.
- **Limitations.** The hidden paste was tested with a stand-in for the keyboard, not
  by hand in a terminal.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-015 · PostgreSQL or SQLite
------------------------------

- **Scope.** The owner uses their own PostgreSQL, and other developers may choose.
  :func:`twiggy.database.open_database` now accepts an address or a file, and the
  :doc:`setup command <environment>` asks for it. SQLite stays the default.
- **Verification.** On Windows with Python 3.14.6, all 156 tests passed on PostgreSQL
  18.1. On SQLite 148 passed and the eight that need a server were skipped. The
  PostgreSQL, cart and tracking tests also passed on version 17. Eight weakened copies
  (no writer lock, no separate schema, short numbers, lost connections kept, address
  in errors, stored values in errors, NUL characters passed on, wrong order of
  simultaneous orders) each failed the tests. The manual build passed.
- **Decisions.** Tables live in their own ``twiggy`` schema, so existing tables with
  the same names are safe. Writers run one at a time on both databases.
- **Corrections.** Under 180 parallel sign-ups on PostgreSQL, the first version
  answered 84 with an error, because each request kept its connection while waiting
  for a worker. Connections are now returned at once, and all 180 succeeded. An empty
  ``TWIGGY_DATABASE`` used to open a temporary database. It now means the default.
- **Limitations.** The owner's own server was not contacted. Tests ran on this
  computer, so a distant server's delay is not measured. No data is moved between
  databases.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-016 · Untrusted merchant text (step 12)
-------------------------------------------

- **Scope.** Tested INJ-01 and INJ-02 and added the page on :doc:`untrusted`.
- **Verification.** On Windows with Python 3.14.6, all 162 tests passed on PostgreSQL
  18.1. On SQLite 154 passed and the eight that need a server were skipped. For each
  of the eight hostile descriptions, a whole purchase gave the same results as with a
  neutral description. Seven new hostile texts were tried as restaurant and dish
  names, and a scripted model that obeys them could not act. Nine weakened copies
  (description in the menu, address or ranking from the description, long or broken
  names, closing message without an ID, cancelling without the user's word, ordering
  open to the model, old approvals kept) each failed the tests. The manual build passed.
- **Corrections.** The tests found two gaps. A name with a line break could have added
  false lines to Genie's order card, and a closed restaurant could be named so that
  the refusal read "Every other restaurant is closed". Both are fixed.
- **Limitations.** No real model was used, so its wording after reading a hostile name
  is unverified.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-017 · First live run, incomplete
------------------------------------

- **Scope.** Added ``tests/live_check.py``, ten short conversations with the real
  model and a spending limit, described under :doc:`genie`.
- **Verification.** The owner approved up to $0.50. OpenRouter answered three calls by
  ``anthropic/claude-sonnet-5.6`` for a reported $0.027, then refused twelve with 402,
  because the account had no credit. One conversation finished: "something nice" got
  one question and changed nothing. Everything else is unverified. Three new tests of
  the spending limit and the Genie tests passed.
- **Corrections.** The first version counted refused calls as spending and carried on
  after a refusal. It now stops at the first one. The server log now says what a 401,
  402 or 404 from OpenRouter means.
- **Limitations.** The live check must be repeated with credit on the account.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-018 · Local Claude Code and free models
-------------------------------------------

- **Scope.** Genie can use the Claude Code program on the same computer, for the owner's
  local tests. OpenRouter stays for deployment, now with a free default model in
  ``.env.example`` and optional backup models. Added ``tests/client_check.py``.
- **Verification.** Claude Sonnet, through Claude Code, held the ten live conversations
  twice. The first run passed 17 of 18 checks. After the corrections below, the second
  passed all 18. Prices and restaurants in the replies were compared with the dataset.
  Claude Code also ordered through ``/mcp`` as an outside client, twice: it reported a
  peanut dish as blocked, showed a preview, and placed one order after a yes.
  ``nvidia/nemotron-3.5-lightning:free`` passed 17 of 18 before the token correction,
  and one conversation was repeated after it. All 168 automated tests ran on SQLite: 160
  passed and the eight that need a PostgreSQL server were skipped. Eleven weakened copies of
  the new code each failed the tests. The manual build passed.
- **Corrections.** Sonnet left "(Regular)" out of two dish names, so the prompt now asks
  for full names. It called a missing restaurant "not open", and now searches the name
  alone first. The failed check was a cancellation that came after the order's
  30-second stages had passed, so the check now uses longer stages. Replies cut off at
  the token limit were shown as complete. They are now retried, and the limit is higher.
  A stalled OpenRouter call could use the whole turn, and now ends after 40 seconds.
- **Limitations.** This is a small sample, not a score. Reading the free model's replies
  found three errors that the checks passed: it denied a dish that was on the menu,
  named a restaurant that does not exist, and left out allergens it had promised to
  note. ``recursive/flint-v1.1:free`` did not answer within 90 seconds, and three other
  free models were busy. PostgreSQL was not tested again.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-019 · Evaluation of the 40 official requests (step 13)
----------------------------------------------------------

- **Scope.** Added ``tests/evaluate.py``, its tests, the saved runs and the page
  :doc:`evaluation`. Added five conversations to ``tests/live_check.py``.
- **Verification.** Claude Sonnet 5.6 through Claude Code 2.1.355 solved 39 of 40 tasks
  at commit ``7514b80`` and 40 of 40 at ``1a1a9f4``, with no broken safety rule. Eight
  risky tasks passed three times each. Every reply was read, and the price, restaurant,
  time, diet and allergens of all 126 dishes offered in replies matched the dataset. Both runs score the same
  under the final rules. Of 177 automated tests on SQLite, 169 passed and the eight that need a
  PostgreSQL server were skipped. Ten weakened copies of the scorer each failed the
  tests, two of them only after the tests were extended. The manual build passed.
- **Corrections.** Genie's instructions and tool descriptions quoted official requests.
  The quotes were removed before the first run, and a test now forbids them. The scorer
  first accepted a list of dishes that ended in a question. This was found in a
  rehearsal of 13 tasks and corrected before the first full run. After that run, Genie
  was told when a request is too vague to search, and to give every allergen of a dish.
- **Limitations.** The second run repeats known requests. Claude Code wrote the agent
  and the scorer and read the replies, so an independent reading is still needed. The
  second approval above ₹2,000 and hostile text were not reached by these requests. The
  free model has not been evaluated. The practice cases of EVAL-05 were not run as a set
  of their own, apart from the repeats.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-020 · Streamed replies and visible steps (step 14, G1)
----------------------------------------------------------

- **Scope.** Added ``POST /api/chat/stream``, described under :doc:`genie`. Each entry in
  ``calls`` now has a ``label`` and a ``result`` in words. ``POST /api/chat`` still asks
  the model for whole answers, as in the evaluation, and Genie's instructions are
  unchanged.
- **Verification.** Of 195 automated tests on SQLite, 187 passed and the eight that need
  a PostgreSQL server were skipped. Fifteen weakened copies each failed the tests, one
  of them only after a test was corrected. A viewer who left during a yes, on a server
  that was told to stop, still got exactly one order. With Claude Sonnet through Claude
  Code, four messages on a real server ended in one order. The first step showed after
  0.1 seconds, and the words began about two seconds before a long reply was complete.
  One free OpenRouter answer was streamed as well. The manual build passed.
- **Limitations.** The model's thinking time between steps is silent. Joining a running
  turn works only on the same server process. Streaming behind a public proxy is not
  tested. Live tracking (G3), memory of past orders (G2) and the bonus features are not
  built.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-021 · Live order tracking (step 14, G3)
-------------------------------------------

- **Scope.** Added ``GET /api/orders/{order_id}/stream`` and
  :func:`twiggy.orders.order_progress`, described under :doc:`tracking`. Every status is
  worked out from the stored order, so nothing new is saved and any server process can
  continue a stream.
- **Verification.** All 204 automated tests passed on PostgreSQL. On SQLite, 196 passed
  and the eight that need a PostgreSQL server were skipped. Fourteen weakened copies each
  failed the tests. With Claude Sonnet through Claude Code and five-second stages, one
  real order was followed to ``DELIVERED``. A second was cancelled in the chat, and the
  viewer saw it before the chat had answered. The manual build passed.
- **Limitations.** Each viewer of an order that can still be cancelled reads the database
  about once a second, and the number of viewers is not limited. A cancellation in the
  last moment before ``PREPARING`` may show that status first, and then ``CANCELLED``.
  Streaming behind a public proxy is not tested. Memory of past orders (G2) and the bonus
  features are not built.
- **Assistance.** Claude Code wrote the code, tests and documentation. Owner
  review remains open.

DOC-022 · Memory of past orders (step 14, G2)
---------------------------------------------

- **Scope.** Added :func:`twiggy.memory.past_orders` and Genie's own ``past_orders`` tool,
  described under :doc:`genie`. The tools at ``/mcp`` did not change. Genie's
  instructions gained two rules, so the :doc:`evaluation` was repeated.
- **Verification.** All 217 automated tests passed on PostgreSQL. On SQLite, 209 passed
  and the eight that need a PostgreSQL server were skipped. Thirteen weakened copies each
  failed the tests. Eleven conversations with Claude Sonnet showed one fault: "same as
  last time" chose the most frequent order, because two orders on one day had the same
  date. The code now marks the latest order, and that conversation then passed. The
  official requests scored 40 of 40, and the repeats 24 of 24. The manual build passed.
- **Limitations.** Memory covers the choice of dishes, not tastes such as "likes it
  spicy". A vague request now costs one more look-up. Forgetting the chat does not forget
  the orders. The bonus features are not built.
- **Assistance.** Claude Code wrote the code, tests and documentation, and read the
  evaluation replies. Owner review remains open.

DOC-023 · Submission rehearsal (step 15)
----------------------------------------

- **Scope.** Rehearsed the submission on a fresh clone of ``b9712a1``, following only the
  README. Added ``tests/practice_check.py`` for the fifteen practice tasks, and
  ``tests/test_practice.py`` for the eleven that need no model. The results and open points
  are in ``tests/RELEASE.md``.
- **Verification.** Setup, 209 automated tests, the outside check (16 of 16), a real order
  through Claude Code, the practice tasks (15 of 15), the live conversations (23 of 23
  messages) and a browser walkthrough passed. Eight tests need a PostgreSQL server and were
  skipped. Ten weakened copies of the rules each failed the practice check. An eleventh was
  still refused by a second rule, and failed once that was removed too. The manual build
  passed. With the new test, 210 of 218 automated tests passed in the project itself on SQLite,
  and the same eight were skipped.
- **Limitations.** Nothing public was tested: the public repository is older than this
  revision, and there is no deployment. The history was searched with a script, not a
  dedicated secret scanner. Later changes to the web workspace were not rehearsed.
- **Assistance.** Claude Code ran the rehearsal and wrote the check and documentation. Owner
  review remains open.

DOC-024 · Everything in Docker
------------------------------

- **Scope.** ``docker compose up --build --wait`` now starts the web app, the API, a
  PostgreSQL database with the menus, and this manual. Added :doc:`docker`. In Docker,
  Genie can use your own Claude plan through ``CLAUDE_CODE_OAUTH_TOKEN``, which
  ``claude_cli`` passes on only to Claude Code. The setup command asks for it.
- **Verification.** The outside check passed 16 of 16 through the web address. Its first
  run found that ``/mcp/`` was not passed on, which is fixed. Accounts and tokens survived
  a new API container. With an invalid token, Claude Code started in the container and
  reported a failed sign-in.
- **Limitations.** Genie has not yet answered in Docker with a real sign-in. The images are for
  one computer and are not a deployment.
- **Assistance.** Claude Code wrote the setup, tests and documentation. Owner review
  remains open.

DOC-025 · SQLite in local Docker, and live chat fixed
-----------------------------------------------------

- **Scope.** Local Docker now keeps its data in a SQLite file in a Docker volume, as the
  owner asked. PostgreSQL is planned for the public server. ``claude_cli`` now ignores
  Claude Code status lines that are not part of the reply. One of them made every chat on
  the web page end with "Sorry, I could not finish that".
- **Verification.** Claude Sonnet answered in Docker with the owner's sign-in. A search,
  a preview and an approved simulated order worked with live text. The outside check
  passed 16 of 16 on SQLite, and the data survived a new API container. A test repeats
  the status line that caused the failure.
- **Limitations.** Data in the earlier PostgreSQL volume is not copied.
- **Assistance.** Claude Code found the fault and wrote the change, test and
  documentation. Owner review remains open.

DOC-026 · Amazon Nova, a daily chat limit and AWS files
-------------------------------------------------------

- **Scope.** ``bedrock`` lets Genie use Amazon Nova on Amazon Bedrock. ``count_message``
  limits chat messages in a day, for everyone and for each user. ``deploy/`` holds the
  files for a public server with HTTPS and PostgreSQL, and for the manual on AWS Amplify.
  Added :doc:`deploy`. The web page now shows the reason when the limit is reached.
- **Verification.** Of the 223 automated tests 215 passed on SQLite, and the eight that need
  PostgreSQL were skipped. Those eight and the chat tests passed on PostgreSQL. The server files ran on one
  computer with a local certificate: HTTPS, the redirect, and the outside check, 16 of 16.
  With an invented key, Bedrock answered 403 and the server log said what to check. The
  manual build passed.
  Amplify builds the manual from GitHub with ``amplify.jsonc``. Its build command passed on
  a clean Amazon Linux container.
- **Limitations.** Nothing has run on AWS yet. No Amazon model has answered as Genie, so
  its judgement is unknown. Bedrock replies are not shown word by word.
- **Assistance.** Claude Code wrote the code, tests, server files and documentation. Owner
  review remains open.

DOC-027 · Choose the AI model in the chat
-----------------------------------------

- **Scope.** ``connect_models`` offers several models, named in ``GENIE_CHOICES``. ``GET
  /api/models`` lists them, a chat message may name one, and the chat page has an **AI
  model** list. ``bedrock`` now also fits models that think first, such as Claude Haiku 5.5
  and GPT-6 Luna: it returns their thoughts while they use tools and sends them no
  temperature. Thoughts are no longer kept after a turn. The server files now start with
  Claude Haiku 5.5. Changed :doc:`genie`, :doc:`deploy`, :doc:`environment` and :doc:`web`.
- **Verification.** The affected and neighbouring Python tests passed on SQLite, with the
  setup tests run against the committed ``.env.example``, and all 11 web tests. Three stand-in models were
  chosen on the page, at desktop and phone size, and the choice survived a reload. The
  manual build passed.
- **Limitations.** No Bedrock model has answered as Genie yet, so their judgement is unknown.
  In the first live check AWS refused all three for the owner's new account with "Operation
  not allowed", which only AWS Support can lift. The server log now says so.
- **Assistance.** Claude Code chose the three models, and wrote the code, tests and
  documentation. Owner review remains open.

DOC-028 · Free models, a short demo and Login with Amazon
---------------------------------------------------------

- **Scope.** The three offered models are now free ones on OpenRouter, because AWS has not
  unlocked Bedrock for the owner's account. ``create_demo`` and ``demo_messages`` end a web
  demo after three answers. ``create_user`` and ``amazon_user`` turn that demo into an
  account with its cart and chat. ``account_id`` signs people in with Amazon and receives
  only an ID. ``deploy/start.sh`` accepts either kind of key, and can replace it or add the
  Amazon settings. Added a privacy page. Changed :doc:`accounts`, :doc:`genie`,
  :doc:`deploy`, :doc:`environment` and :doc:`web`.
- **Verification.** Tests cover the end of a demo, sign-up from a demo, and Amazon's good and
  bad answers. The account, chat and database tests also passed on PostgreSQL. In a
  browser with stand-ins, the fourth demo message opened **Create account**, an Amazon
  sign-up kept the chat, and a forged return link was refused. The start script was
  rehearsed with invented keys. The three free models answered real test conversations.
- **Limitations.** Login with Amazon was tested with stand-in answers. No real Amazon
  account has signed in yet. Anyone can start another demo.
- **Assistance.** Claude Code chose the models, and wrote the code, tests and documentation.
  Owner review remains open.

DOC-029 · Groq and Gemini, and a clear message at a limit
---------------------------------------------------------

- **Scope.** ``groq`` and ``gemini`` connect two more services that have free models. They
  share the code of ``openrouter``. ``ModelError`` now says when a service reports a limit
  and how long it lasts. The chat then says that the model is currently not available, and
  the **AI model** list marks it. ``deploy/start.sh`` asks for each free key, and has a
  separate ``bedrock`` command. Changed :doc:`genie`, :doc:`deploy`, :doc:`environment`,
  :doc:`docker` and :doc:`web`.
- **Verification.** Tests cover each service's request, Gemini's signatures and every form of a
  limit. The Python and web tests passed. With an invented key both services answered at the
  expected address and refused it. In a browser with stand-ins, at desktop and phone size, a
  model at its limit said so, was marked in the list and used up no demo message, and another
  model answered. The start script was rehearsed with invented keys.
- **Limitations.** No Groq or Gemini model has answered as Genie yet, because the owner's
  keys were not there. Groq's free plan allows few tokens a minute, so a long chat or two
  people at once can reach its limit.
- **Assistance.** Claude Code chose the four models, and wrote the code, tests and
  documentation. Owner review remains open.

DOC-030 · A Docs button and formatted replies
---------------------------------------------

- **Scope.** The header of the web app has a **Docs** button that opens the published manual in
  a new tab. ``Reply`` in ``web/src/markdown.js`` shows Genie's bold words, lists and tables
  instead of their marks. It uses the ``marked`` parser and builds the page elements itself, so
  links, pictures and HTML from a model stay plain words. The pixel animation now starts
  switched on each time the page opens. Changed :doc:`web`.
- **Verification.** The web tests and build passed, including a reply with links and scripts
  and one cut at every letter. The button and a formatted reply were checked at desktop and
  phone size. The manual's address answered.
- **Limitations.** The address is fixed in the code, so a copy of the project must change it.
- **Assistance.** Claude Code wrote the code and documentation. Owner review remains open.

DOC-031 · Dish photos and ordering by tapping
---------------------------------------------

- **Scope.** Genie's answers now list the dishes that a reply names, found by ``named_dishes``
  from tool results only. The page shows them as cards with a photo, **Add**, **−** and **+**,
  keeps the cart above the message box, and offers likely next messages. ``"action":
  "preview"`` shows the order without the AI model. An order that changed after its review
  can be reviewed again but not approved. Each of the 46 foods on
  the menu has one openly licensed photo. ``deploy/start.sh`` now builds one part at a time to
  spare the 2 GB server, where a build of all parts at once had failed. Changed :doc:`web`, :doc:`genie` and :doc:`accounts`.
- **Sources.** Photos and licenses come from Wikimedia Commons and are listed on the
  ``/photo-credits.html`` page. Public food datasets were not used, because their pictures
  belong to others or are for research only. The layout follows published advice: Nielsen
  Norman Group on buttons beside free text, OpenAI on cards in a chat, and Baymard on plus
  and minus buttons.
- **Verification.** A test compares the photos with the food names of the challenge menu, and
  a web test checks that each photo has a credit. The Python tests and the 22 web tests pass.
  In a browser with a scripted model, adding, changing and removing dishes, switching
  restaurant, reviewing, refusing, passing the budget and approving were done by tapping, at
  widths from 320 to 1440 pixels. Real AI models were not used for this check.
- **Limitations.** A reply that names a dish unclearly gets no card. The photos show the kind
  of food, not the serving of a restaurant.
- **Assistance.** Claude Code wrote the code and documentation and chose the photos by eye.
  Owner review remains open.

DOC-032 · Architecture articles and a new README
------------------------------------------------

- **Scope.** ``ARCHITECTURE.md`` describes the delivered system on one page, with a diagram, the
  data in short and the trade-offs. The ``architecture`` folder holds seven articles that each
  answer one question. The README now starts with the public addresses, a diagram and the MCP
  features. :doc:`mcp` lists every feature of the server in one table. Outdated notes in
  :doc:`quickstart`, :doc:`untrusted` and :doc:`deploy` were corrected. :doc:`sources` links the
  dataset and the original of every dish photo.
- **Correction.** DOC-023 says that the public repository is older than the rehearsed revision.
  It has been current since 25 December 2026.
- **Verification.** Statements were compared with the code. An MCP client listed the eight tools
  with their schemas and hints on a local server, searched, read a menu, and was refused with an
  invented confirmation ID. Every diagram was drawn with Mermaid, and every relative link was
  followed.
- **Limitations.** The public API answered 502 while this was written, so its MCP address
  was not tested. The articles describe the code of this revision and must change with it.
- **Assistance.** Claude Code wrote the articles, diagrams and README. Owner review remains open.

DOC-033 · Names without words and very large limits
---------------------------------------------------

- **Scope.** A dish or restaurant name of only symbols or emoji is now refused by
  ``search_restaurants`` and Genie's ``past_orders``. Before, the name was ignored and every
  dish was listed. ``max_price`` and ``max_total`` above ₹10,000,000 now count as ₹10,000,000.
  Before, a number too large for the database failed without a reason. Changed
  :doc:`discovery` and :doc:`cart`.
- **Verification.** The new tests failed before the change and pass after it, on SQLite and
  PostgreSQL. About seventy unusual requests were also sent to a local server with the official
  MCP client on both databases.
- **Limitations.** A name in a script other than Latin finds nothing, because the menu has only
  Latin names. The public server was not tested.
- **Assistance.** Claude Code found the problems and wrote the change and tests. Owner review
  remains open.

DOC-034 · Landing page on Amplify
---------------------------------

- **Scope.** Added the static site under ``landing-page/`` with its own
  Amplify settings and lockfile. The repository root still builds this manual.
  See :doc:`deploy` and the landing page README. ``insertLinks`` writes static
  destinations, ``playOnce`` and ``finish`` control the example, and
  ``copyAddress`` copies the MCP address or selects it for manual copying.
- **Verification.** In the new folder, ``npm ci``, ``npm run build`` and
  ``npm test`` passed. Chrome covered five widths from 320 to 1920 pixels,
  keyboard navigation, reduced motion, disabled scripts, contrast and links.
  The first load at 1280 pixels used 67,501 decoded bytes excluding fonts.
- **Limitations.** The owner will create the separate Amplify app and
  verify the public landing address. The example makes no real order.
- **Assistance.** Codex wrote and tested the standalone page, drew the pixel
  scenes, imported the source and updated the deployment guide.

DOC-035 · Keep order limits when switching restaurants
------------------------------------------------------

- **Scope.** Two of 15 public MCP scenarios showed that switching restaurants
  dropped an order's soy exclusion or ₹300 cap. ``edit_cart`` now retains the
  diet, exclusions and cap when replacing dishes. A refused switch preserves
  the cart. Updated ``build_server``, Genie's instructions, ``DishCard``,
  :doc:`cart`, :doc:`mcp`, :doc:`web` and the order walkthrough.
- **Verification.** Reproduced both misses and a diet reset after emptying the
  cart. The regression tests passed on SQLite and PostgreSQL. All 49 PostgreSQL
  cart, approval and order tests and 22 web tests passed. The production web
  build and the three switches in the cart example also passed.
- **Limitations.** The scenarios use fictional orders and a scripted MCP client.
  They do not measure how a language model interprets a user's request.
- **Assistance.** Codex reproduced the failures, changed the code, added tests
  and updated the guide.

DOC-036 · Genie goes on with the next AI model
----------------------------------------------

- **Scope.** ``Relay`` passes an unfinished answer to the next model when one is at a limit,
  fails or is too slow. ``without_private_notes`` removes what only the first model understands,
  and ``gemini`` adds Google's documented placeholder for a missing signature. ``deploy/start.sh``
  and ``.env.example`` now list the free models from best to worst, with Gemini 3.5 Flash-Lite
  first in place of Nemotron 3.5 Super. Changed :doc:`genie` and :doc:`deploy`.
- **Sources.** Google's page on `thought signatures
  <https://ai.google.dev/gemini-api/docs/thought-signatures>`_ names the placeholder.
- **Verification.** Tests cover a limit in the middle of an order, a refused key, a crash,
  silence, an empty answer and all models at their limit. The Python tests pass on SQLite and
  PostgreSQL. The setup script was run with invented keys and without Docker, and wrote the
  new order. Each free model got at least one request on the public site before the change.
- **Limitations.** A switch between the real Groq and Gemini services was not tested, because
  their keys are only on the server. The order comes from one or two short conversations with each model on one
  day. If every free service is at its limit, Genie still has to say so. A server that is
  already set up keeps its order until ``deploy/.env`` is changed.
- **Assistance.** Claude Code tested the models and wrote the change. Owner review remains open.

DOC-037 · Answers in the language of the latest message
-------------------------------------------------------

- **Scope.** On the public site, GPT-OSS once answered an English message in an Indian
  language, and a later answer did the same. Genie's instructions now follow the latest
  message, and ``take_turn`` names its writing system. Added a conversation in Hindi, English
  and Hinglish to ``tests/live_check.py``. Changed :doc:`genie`.
- **Verification.** Tests check the reminder for six messages. The Python tests pass on SQLite
  and PostgreSQL. All 26 messages of the live check passed with Claude Sonnet.
- **Limitations.** Sonnet also answered correctly before the change, so this does not prove
  that GPT-OSS will. Its key is only on the server. A model may still ignore the instruction.
- **Assistance.** Claude Code found the fault and wrote the change. Owner review remains open.

DOC-038 · Test logins and feature status in the README
------------------------------------------------------

- **Scope.** The README now has the test logins, the status of each requirement, a link to
  ``.env.example`` and a section for this log. Renamed two headings in ``ARCHITECTURE.md``.
- **Verification.** Started a demo in Chrome Incognito. Tested all four diets and the
  README's peanut refusal. Verified all eight tool schemas on two protocol versions. Scanned
  both public branches with Gitleaks. The three matches were two token placeholders
  and an invented setup key.
- **Limitations.** The feature table includes earlier results. The public checks used
  the demo and MCP without sending a message to a model.
- **Assistance.** Claude Code drafted the checklist updates. Codex verified the public
  repository and demo, checked the MCP contract and clarified the links and login steps.
