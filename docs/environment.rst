Set up your settings
====================

One command creates the local ``.env`` file. It asks for your database and each API
key, and fills in every other setting.

.. code-block:: console

   uv sync
   uv run python -m twiggy.setup

What happens
------------

1. **Database.** Paste a PostgreSQL address, or press Enter to use a local SQLite file.
2. **API keys.** For each key, it says what the key is for. Press Enter alone to skip.
3. It writes ``.env`` and prints the commands that start Twiggy, with or without Docker.

What you paste stays hidden, because it can hold a password. You see only how many
characters arrived. Everything except :doc:`Genie <genie>` works without a key.

If you already have a .env
--------------------------

Your values, comments and extra settings stay. The command asks only for empty keys,
and for the database while it is still the SQLite default. To change an answer later,
edit ``.env``.

A denied example: ``mysql://…`` prints "TWIGGY_DATABASE must look like
postgresql://user:password@host:5432/name, or be a file name that ends in .db", and
asks again. Ctrl+C stops without saving.

Use PostgreSQL
--------------

Create an empty database, or use one you already have. Twiggy keeps its tables in its
own schema, named ``twiggy``, and never touches your other tables. The first start or
menu import creates it, so the user needs the right to create a schema.

.. code-block:: text

   postgresql://user:password@host:5432/name?sslmode=require

- Keep ``sslmode=require`` for a server on another computer. Without it the
  connection may be unencrypted.
- Write special characters in the password as percent codes, for example ``%23`` for
  ``#`` and ``%40`` for ``@``.
- If your provider offers a transaction pooler, use the direct or session address.
- Data is not copied from one database to the other. Import the menus again.

Both databases follow the same rules, and changes are saved one writer at a time. A
running server shares up to ten PostgreSQL connections.

Settings
--------

.. list-table::
   :header-rows: 1
   :widths: 36 28 36

   * - Name
     - Default
     - Use
   * - ``TWIGGY_DATABASE``
     - Asked, else ``twiggy.db``
     - PostgreSQL address or SQLite file.
   * - ``OPENROUTER_API_KEY``
     - Asked
     - Genie's AI model through OpenRouter. Give the key a low credit limit.
   * - ``GROQ_API_KEY``
     - Asked
     - Genie's ``groq/`` models. The free plan is enough.
   * - ``GEMINI_API_KEY``
     - Asked
     - Genie's ``gemini/`` models. The free tier is enough.
   * - ``BEDROCK_API_KEY``
     - Asked
     - Genie's AI model through Amazon Bedrock. Use a key that expires.
   * - ``BEDROCK_REGION``
     - ``ap-south-1``
     - AWS Region that receives Bedrock requests.
   * - ``CLAUDE_CODE_OAUTH_TOKEN``
     - Asked
     - Your Claude Code sign-in for ``claude-cli/sonnet`` in :doc:`Docker <docker>`.
       Leave it empty otherwise.
   * - ``GENIE_MODEL``
     - A free model. If empty, ``anthropic/claude-sonnet-5.6``, which is paid
     - ``claude-cli/sonnet`` for local use, a ``groq/``, ``gemini/`` or ``bedrock/``
       model, or up to three OpenRouter model IDs. See :doc:`genie`.
   * - ``GENIE_CHOICES``
     - Six more free models, each shown once its key is set
     - More models that people may choose in the chat, separated by commas.
   * - ``TWIGGY_STAGE_SECONDS``
     - ``30``
     - Seconds in each order stage.
   * - ``TWIGGY_DAILY_CHATS``
     - ``0``, no limit
     - Most chat messages in one day from everyone together. See :doc:`deploy`.
   * - ``TWIGGY_DAILY_CHATS_EACH``
     - ``0``, no limit
     - Most chat messages in one day from one user.
   * - ``TWIGGY_DEMO_CHATS``
     - ``3``
     - Chat messages in a demo before it asks for an account. See :doc:`accounts`.
   * - ``AMAZON_CLIENT_ID``, ``AMAZON_CLIENT_SECRET``
     - Empty, and not asked for
     - Both turn on Login with Amazon. See :doc:`accounts`.
   * - ``TWIGGY_ALLOWED_ORIGINS``
     - Empty
     - Extra browser origins for ``/mcp``, separated by commas.

To add a setting for everyone, add it to ``.env.example`` with a comment above it. An
empty setting whose name ends in ``_KEY``, ``_TOKEN``, ``_SECRET`` or ``_PASSWORD`` is
asked for automatically, except the Amazon secret.

Keep secrets safe
-----------------

Git ignores ``.env``. Never commit it, paste a key or database address in chat, or put
one on the command line, where the shell history keeps it. The server and the menu
import read the file only when they start with ``--env-file .env``. Connection errors
name the likely cause and never repeat the address.

Function reference
------------------

.. currentmodule:: twiggy.setup

.. autofunction:: questions

.. autofunction:: build_env

.. autofunction:: write_private

.. autofunction:: main

.. currentmodule:: twiggy.database

.. autofunction:: open_database

.. autofunction:: transaction

.. autofunction:: serve_database

Checks
------

Without PostgreSQL, the tests use SQLite and skip the eight that need a server.

.. code-block:: console

   uv run python -m unittest tests.test_setup -v

To repeat every test on PostgreSQL, start the disposable server. It keeps everything
in memory. Never point the tests at a server that holds real data.

.. code-block:: console

   docker compose --profile test up --wait test-db

Set ``TWIGGY_TEST_POSTGRES`` to
``postgresql://postgres:twiggy-test@127.0.0.1:55432`` and run the tests as usual.
