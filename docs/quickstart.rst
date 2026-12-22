Start here
==========

Twiggy Genie is a food-ordering project for AI assistants. This manual lets you
explore how a request narrows a menu before a service is connected.
The examples run locally with fictional dishes. They cannot place orders.

Build and open the manual
-------------------------

Install Docker with Compose and start the Linux engine. From the repository
root run this command.

.. code-block:: console

   docker compose up --build --wait docs

To start the app and the manual together, see :doc:`docker`.

Visit `the local documentation <http://127.0.0.1:8860/>`_.
Run the same command after editing the sources. Docker caches the dependency
layer. The build checks the example functions, runs the notebook, tests the
tutorial and rejects Sphinx warnings before serving the site.

If port 8860 is taken, set ``DOCS_PORT`` to a free port before running the command.

To stop just this service, run ``docker compose stop docs``. If the address
is unavailable, check ``docker compose ps docs`` and ``docker compose logs docs``.
A build failure appears in the build command's output. A previously running
site can still show the older version.

Try a first question
--------------------

Which vegetarian dishes in Bengaluru cost at most ₹300 and arrive within
30 minutes? In the :doc:`explorer <index>`, choose **Try example**. Nine dishes
remain. Exclude **Peanut**. Eight remain because the lemon rice is removed.
Click a point to see the preparation and travel estimates. **Reset** brings
back all 144 dishes.

Next, :doc:`repeat the experiment in Python <dataexplo>` or check the
:doc:`planned ordering contract <tools>`.

What is available
-----------------

The explorer, downloadable data and two :doc:`example functions <api>` work
without accounts or API keys. The :doc:`catalogue importer <seed>`,
:doc:`accounts and profiles <accounts>`, the :doc:`MCP server <mcp>`
with eight tools, the
:doc:`diet and allergen rules <eligibility>`, :doc:`search with delivery times
<discovery>`, the :doc:`cart <cart>`, :doc:`order previews <approval>`,
:doc:`placing orders <orders>` and :doc:`tracking and cancelling <tracking>` are
implemented. :doc:`Genie <genie>`, the chat assistant, works with a scripted model and
awaits its first test with a real one. The chat page is planned. A working documentation build tests only this manual.
