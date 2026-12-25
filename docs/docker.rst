Run everything in Docker
========================

One command starts the web app, the API, a database with the menus, and this manual.
You need Docker with Compose, and the challenge files in ``dataset/``.

.. code-block:: console

   docker compose up --build --wait

.. list-table::
   :header-rows: 1
   :widths: 30 40 30

   * - What
     - Address
     - To change the port
   * - Web app
     - http://127.0.0.1:8861
     - ``WEB_PORT``
   * - Manual
     - http://127.0.0.1:8860
     - ``DOCS_PORT``
   * - MCP server
     - http://127.0.0.1:8861/mcp
     - ``WEB_PORT``

Only this computer can open them. Run the same command again after changing code or
``.env``.

Give Genie an AI model
----------------------

Everything except the chat works without a key. For the chat, choose one of these and
put it in ``.env``. The command ``uv run python -m twiggy.setup`` asks for the keys.
See :doc:`environment`.

**Your own Claude plan.** Docker cannot see the sign-in on your computer, so it needs a
token. Run ``claude setup-token`` in a terminal, approve it in the browser, and paste
the result:

.. code-block:: text

   GENIE_MODEL=claude-cli/sonnet
   CLAUDE_CODE_OAUTH_TOKEN=paste-the-token-here

The token lasts one year and spends your plan, so treat it like a password. It is only
for your own computer. See :doc:`genie`.

**OpenRouter.** Set ``OPENROUTER_API_KEY``, and an OpenRouter model as ``GENIE_MODEL``.

**Groq or Gemini.** Set ``GROQ_API_KEY`` or ``GEMINI_API_KEY``, and a ``groq/`` or
``gemini/`` model as ``GENIE_MODEL`` or in ``GENIE_CHOICES``.

**Amazon Bedrock.** Set ``BEDROCK_API_KEY``, and a ``bedrock/`` model as ``GENIE_MODEL``.
See :doc:`deploy`.

Without a model the chat answers "Genie has no AI model". If the token is missing or
expired, Genie says it could not finish, and ``docker compose logs api`` shows
"Claude Code refused the request (401)".

What runs
---------

.. list-table::
   :header-rows: 1
   :widths: 14 86

   * - Service
     - Purpose
   * - ``web``
     - Caddy serves the built app and passes ``/api``, ``/mcp`` and ``/logo.svg`` on.
   * - ``api``
     - Runs Twiggy and Genie in one process, which a running chat turn needs.
   * - ``seed``
     - Loads the menus and stops. "Exited (0)" is correct. Repeating it is safe.
   * - ``docs``
     - This manual. ``docker compose up --build --wait docs`` starts only this.

The data is one SQLite file, ``/data/twiggy.db``, in the Docker volume ``data``. Docker
does not use the database in ``.env``. That one is for running without Docker.

Accounts, chats and orders stay when you stop and start:

.. code-block:: console

   docker compose stop

``docker compose down`` also keeps them. Adding ``-v`` deletes the database.

If something fails
------------------

- **The seed stops with "Seed failed".** The challenge files are missing from
  ``dataset/``. They are not in Git.
- **A port is taken.** Set ``WEB_PORT`` or ``DOCS_PORT`` in ``.env``.
- **A "db" container is left from an earlier version.** Run the start command once with
  ``--remove-orphans``. The old PostgreSQL volume stays until you delete it, and its data
  is not copied.
- **Genie gives the same reply to everything.** Check the address. A development page
  on another port can be connected to a scripted test server. Use port 8861.

This setup is for one computer. The ``local`` image contains Claude Code, so
do not deploy it. For a public server see :doc:`deploy`.
