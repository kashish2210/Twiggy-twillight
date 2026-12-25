Accounts and profiles
=====================

Every cart and order will belong to one user. This page covers how a user signs
up, proves who they are and stores the diet, allergens, address and budget that
later steps enforce.

Start the service
-----------------

Install `uv <https://docs.astral.sh/uv/>`_, then run these commands from the
repository root.

.. code-block:: console

   uv sync
   uv run uvicorn twiggy.api:create_app --factory --port 8000

Data goes to the SQLite file ``twiggy.db`` unless you :doc:`choose PostgreSQL or
another file <environment>`. The
interactive request schema is at ``http://127.0.0.1:8000/docs``.

Get an evaluator token
----------------------

.. code-block:: console

   curl -X POST http://127.0.0.1:8000/api/eval/token -H "Content-Type: application/json" -d "{\"diet\":\"veg\",\"allergens\":[\"peanut\"],\"city\":\"Bengaluru\",\"budget\":500}"

The answer has exactly the shape ``{"token":"..."}``. Every call creates a new
user, even for an identical profile. Send the value on later requests as
``Authorization: Bearer <token>``. Changing ``peanut`` to ``sesame`` returns 422
and creates no user, because an unknown exclusion could not be enforced.

Endpoints
---------

.. list-table::
   :header-rows: 1
   :widths: 34 14 52

   * - Request
     - Bearer
     - Result
   * - ``POST /api/eval/token``
     - No
     - 200 with a token for a new user. The body is the profile itself.
   * - ``GET /api/auth/options``
     - No
     - 200 with the public ``amazon_client_id``, or null, and the length of a demo.
   * - ``POST /api/auth/demo``
     - No
     - 200 with a token for a new demo user. The body is a profile.
   * - ``POST /api/auth/signup``
     - Only from a demo
     - 201 with a token. Takes ``email``, ``password`` and ``profile``.
       A registered email returns 409.
   * - ``POST /api/auth/amazon``
     - Only from a demo
     - 200 with a token. Takes what Amazon sent to the browser. See below.
   * - ``POST /api/auth/login``
     - No
     - 200 with a new token. Wrong details return 401.
   * - ``POST /api/auth/logout``
     - Yes
     - 204. Revokes only the token used for the request.
   * - ``GET /api/profile``
     - Yes
     - 200 with the caller's profile and email. For a demo user it also has
       ``demo_messages_left``.
   * - ``PUT /api/profile``
     - Yes
     - 200 with the stored result. Replaces the whole profile.
   * - ``POST /api/chat``
     - Yes
     - 200 with an answer from :doc:`Genie <genie>`.
   * - ``POST /api/chat/stream``
     - Yes
     - Send the same message and watch Genie work. See :doc:`genie`.
   * - ``GET /api/orders/{order_id}/stream``
     - Yes
     - The order's statuses as they happen. See :doc:`tracking`.
   * - ``GET /api/models``
     - Yes
     - 200 with the AI models that the chat may use. See :doc:`genie`.
   * - ``GET /api/chat``
     - Yes
     - 200 with the caller's conversation.
   * - ``DELETE /api/chat``
     - Yes
     - 204. Forgets the conversation. The cart and orders stay.

Errors have the shape ``{"detail":"..."}`` and never repeat the submitted
values. A missing, invalid, revoked or expired bearer returns 401. Invalid input
returns 422. No request can name the acting user. The bearer alone decides.

Try a demo first
----------------

**Try demo** on the web page creates a demo user, who may send three chat messages. A
message that Genie could not finish does not count, and neither do cart changes and
**Review order**. After the third answer the page asks for
an account, and chat returns 403. This also applies to a yes that a shown order waits for.

Signing up with the demo's bearer keeps the same user, so the cart, the chat and that order
are still there. A bearer of any other user has no effect on a sign-up.
``TWIGGY_DEMO_CHATS`` changes the three. ``POST /api/eval/token`` is for evaluators and MCP
clients. It has no such limit, only the :doc:`daily ones <deploy>`.

Sign in with Amazon
-------------------

Login with Amazon is optional. Its buttons appear once the server has both settings.

1. In the `Login with Amazon console <https://developer.amazon.com/loginwithamazon/console/site/lwa/overview.html>`_
   choose **Create a New Security Profile**. Enter a name, a description and the address of
   the privacy notice, which is ``/privacy.html`` on your site.
2. Open the settings of that profile, then **Web Settings**, and choose **Edit**. Add the address of
   the site with its last slash to **Allowed Return URLs**, such as
   ``https://203-0-113-7.sslip.io/``. For your own computer add
   ``http://localhost:8861/`` and open the app with ``localhost``.
3. Copy the **Client ID** and the **Client Secret** into ``AMAZON_CLIENT_ID`` and
   ``AMAZON_CLIENT_SECRET``. On a public server ``sudo sh deploy/start.sh amazon`` asks for both.

Twiggy asks only for ``profile:user_id``. Amazon then returns an ID and no name, email or
address. The browser sends Amazon a random state and the hash of a secret, and checks the
state when it returns, so an answer from another tab or person is refused. The server alone
knows the Client Secret. A new account needs the profile from the sign-up form or a demo.
Twiggy never guesses a diet or allergens. An email account and an Amazon account are two
separate users.

Profile rules
-------------

- **Diet** is exactly ``veg``, ``jain``, ``eggetarian`` or ``nonveg``.
- **Allergens** is required, and an empty list means none. Common words map to
  catalogue tags, so ``peanuts`` becomes ``peanut``. A bare ``nuts`` excludes
  both ``peanut`` and ``tree_nut``.
- **City** is one of the six served cities.
- **Budget** is in rupees and defaults to 500. Fractions round down.
- **Address** is stored as text and is not geocoded. Send ``lat`` and ``lng``
  together for a real delivery point. Otherwise the median restaurant location
  of the city is used.

An update must contain the full profile. This stops a new city from keeping an
old address. A misspelled field is rejected, so it cannot weaken an exclusion.
The evaluator request ignores unrelated extra fields.

Security choices
----------------

- Passwords are hashed with scrypt and a random salt. At most four hashes run
  at once, which bounds memory on a small server.
- Tokens are random, last seven days and are stored only as SHA-256 hashes.
- Ten failed logins for one email pause it for up to 15 minutes. Someone who
  knows an email can therefore delay its owner's next login. Existing tokens
  keep working.
- Signing up with a registered email reveals that it exists. Hiding this needs
  email delivery, which the project does not have.
- Evaluator token and demo requests are not rate limited yet. Someone can start a new demo
  for three more messages. The daily limit for everyone still holds.

Function reference
------------------

.. currentmodule:: twiggy.accounts

.. autofunction:: normalize_profile

.. autofunction:: normalize_allergens

.. autofunction:: create_user

.. autofunction:: create_demo

.. autofunction:: demo_messages

.. autofunction:: amazon_user

.. autofunction:: log_in

.. autofunction:: issue_token

.. autofunction:: authenticate

.. autofunction:: revoke_token

.. autofunction:: get_profile

.. autofunction:: replace_profile

.. autoexception:: AccountError

.. autoexception:: EmailTaken

.. autoexception:: NoAccount

.. autoexception:: InvalidCredentials

.. autoexception:: TooManyAttempts

.. currentmodule:: twiggy.amazon

.. autofunction:: account_id

.. autoexception:: AmazonError

Checks
------

``tests/test_accounts.py`` covers AUTH-01 to AUTH-04 for users, tokens and
profiles, including parallel requests to a running server. Cart and order
isolation will be checked when those features exist.

.. code-block:: console

   uv run python -m unittest tests.test_accounts -v
