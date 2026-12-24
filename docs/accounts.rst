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
   * - ``POST /api/auth/signup``
     - No
     - 201 with a token. Takes ``email``, ``password`` and ``profile``.
       A registered email returns 409.
   * - ``POST /api/auth/login``
     - No
     - 200 with a new token. Wrong details return 401.
   * - ``POST /api/auth/logout``
     - Yes
     - 204. Revokes only the token used for the request.
   * - ``GET /api/profile``
     - Yes
     - 200 with the caller's profile and email.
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
- Evaluator token requests are not rate limited yet. Bound them at deployment.

Function reference
------------------

.. currentmodule:: twiggy.accounts

.. autofunction:: normalize_profile

.. autofunction:: normalize_allergens

.. autofunction:: create_user

.. autofunction:: log_in

.. autofunction:: issue_token

.. autofunction:: authenticate

.. autofunction:: revoke_token

.. autofunction:: get_profile

.. autofunction:: replace_profile

.. autoexception:: AccountError

.. autoexception:: EmailTaken

.. autoexception:: InvalidCredentials

.. autoexception:: TooManyAttempts

Checks
------

``tests/test_accounts.py`` covers AUTH-01 to AUTH-04 for users, tokens and
profiles, including parallel requests to a running server. Cart and order
isolation will be checked when those features exist.

.. code-block:: console

   uv run python -m unittest tests.test_accounts -v
