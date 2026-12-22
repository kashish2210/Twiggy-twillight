Ordering contract
=================

.. note::

   The evaluator token request and all eight tools work today. See
   :doc:`accounts` and :doc:`mcp`. Orders are simulated.
   The documentation server serves static pages only.

Evaluator identity
------------------

``POST /api/eval/token`` creates an independent user for every valid request.
Two identical profiles also have separate carts and orders.

.. code-block:: json

   {"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}

The specified result has the shape ``{"token":"..."}``. The returned
value is the bearer credential for Streamable HTTP at ``/mcp``. The diet
vocabulary is ``veg``, ``jain``, ``eggetarian`` and ``nonveg``.
Never paste a real bearer or confirmation value into documentation.

MCP tools
---------

.. list-table::
   :header-rows: 1
   :widths: 30 48 22

   * - Exact name
     - Expected behavior
     - Test
   * - ``search_restaurants``
     - Match city and requested filters on eligible choices.
       :doc:`Available now <discovery>`.
     - MCP-02
   * - ``get_menu``
     - Return dishes belonging to the chosen restaurant. :doc:`Available now <mcp>`.
     - MCP-03
   * - ``add_to_cart``
     - Add an allowed dish for the authenticated user. Reject diet or allergen conflicts.
       :doc:`Available now <cart>`.
     - MCP-04
   * - ``view_cart``
     - Show only the current user's items, quantities and amounts.
       :doc:`Available now <cart>`.
     - MCP-05
   * - ``preview_order``
     - Show current terms and issue a confirmation ID without creating an order.
       :doc:`Available now <approval>`.
     - MCP-06
   * - ``place_order``
     - Require a valid, unexpired confirmation ID for this user and current offer.
       :doc:`Available now <orders>`.
     - MCP-07
   * - ``track_order``
     - Return the owner's current simulated order state.
       :doc:`Available now <tracking>`.
     - MCP-08
   * - ``cancel_order``
     - Cancel an eligible order belonging to the caller.
       :doc:`Available now <tracking>`.
     - MCP-09

A valid preview identifies an offer. Genie must also show it and wait for
explicit user consent. A total above ₹2,000 requires a further approval.
The test catalogue in ``tests/SCENARIOS.md`` covers the boundary and stale
approvals. No eligibility or approval can come from merchant prose.
