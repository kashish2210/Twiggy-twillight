Set up your settings
====================

One command creates the local ``.env`` file. It asks for each API key and fills in
every other setting.

.. code-block:: console

   uv sync
   uv run python -m twiggy.setup

What happens
------------

1. For each key, it says what the key is for and waits for you to paste it.
2. The pasted text stays hidden. You see only how many characters arrived.
3. It writes ``.env`` with your keys and the defaults, and prints the commands that
   load the menus and start the server.

Press Enter alone to skip a key. Everything except :doc:`Genie <genie>` works without
one. Run the command again to add it later.

If you already have a .env
--------------------------

Your values, comments and extra settings stay. The command asks only for empty keys
and adds settings that are missing. If nothing is missing, it changes nothing.

A denied example: pasting two words prints "OPENROUTER_API_KEY has a space or a
character that a key cannot have", and asks again. Ctrl+C stops without saving.

Settings
--------

.. list-table::
   :header-rows: 1
   :widths: 36 28 36

   * - Name
     - Default
     - Use
   * - ``OPENROUTER_API_KEY``
     - Asked
     - Genie's AI model. Give the key a low credit limit.
   * - ``GENIE_MODEL``
     - ``anthropic/claude-sonnet-5.6``
     - OpenRouter model ID.
   * - ``TWIGGY_DATABASE``
     - ``twiggy.db``
     - SQLite file.
   * - ``TWIGGY_STAGE_SECONDS``
     - ``30``
     - Seconds in each order stage.
   * - ``TWIGGY_ALLOWED_ORIGINS``
     - Empty
     - Extra browser origins for ``/mcp``, separated by commas.

To add a setting for everyone, add it to ``.env.example`` with a comment above it. An
empty setting whose name ends in ``_KEY``, ``_TOKEN``, ``_SECRET`` or ``_PASSWORD`` is
asked for automatically.

Keep keys safe
--------------

Git ignores ``.env``. Never commit it, paste a key in chat or put one on the command
line, where the shell history keeps it. The server reads the file only when it starts
with ``--env-file .env``.

Function reference
------------------

.. currentmodule:: twiggy.setup

.. autofunction:: missing_keys

.. autofunction:: build_env

.. autofunction:: write_private

.. autofunction:: main

Checks
------

.. code-block:: console

   uv run python -m unittest tests.test_setup -v
