Diet and allergen rules
=======================

One rule decides whether a user may have a dish. It runs in code and reads only
the structured catalogue fields. Neither a chat message nor text written by a
restaurant can change its answer.

What each diet permits
----------------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Diet
     - Permitted dishes
   * - ``veg``
     - Vegetarian dishes only.
   * - ``jain``
     - Vegetarian dishes that are also marked Jain-friendly.
   * - ``eggetarian``
     - Vegetarian and egg dishes.
   * - ``nonveg``
     - Every type.

Allergens are checked separately. Any listed allergen that the user avoids blocks
the dish, whatever the diet. An eggetarian who avoids egg therefore sees no egg
dishes.

Saved limits always apply
-------------------------

A request can add a diet or allergens for one call. It can only make the result
stricter. Asking for ``nonveg`` with a saved ``veg`` profile still blocks
non-vegetarian dishes. The extra limits are not stored.

.. doctest::

   >>> from twiggy.eligibility import combine_restrictions, dish_conflicts
   >>> profile = {"diet": "veg", "allergens": ["peanut"]}
   >>> chicken = {"veg_type": "nonveg", "jain_friendly": False, "allergens": []}
   >>> dish_conflicts(chicken, combine_restrictions(profile, diet="nonveg"))
   ['diet: veg']

See it in a menu
----------------

The ``get_menu`` tool on the :doc:`MCP server <mcp>` lists all dishes and adds
``allowed`` and ``blocked_by`` to each one. For a Jain user, D0001 at R001 shows
``allowed`` as false and ``blocked_by`` as ``["diet: jain"]``. Blocked dishes stay
visible so that an assistant can explain a refusal.

Marking a dish is advice to the assistant. Refusing it in the cart, at preview
and at checkout is a separate check that arrives with those features.

Limits
------

- The result covers diet and listed allergens. Opening hours, price, budget and
  delivery time are separate.
- An allowed dish has no listed conflict. That does not promise an
  allergen-free kitchen.
- Missing safety metadata raises an error and is never treated as safe.

Function reference
------------------

.. currentmodule:: twiggy.eligibility

.. autofunction:: combine_restrictions

.. autofunction:: dish_conflicts

Checks
------

``tests/test_eligibility.py`` covers SAFE-01 with all 96,000 combinations of
3,000 dishes, four diets and eight allergen sets. The expected answers come from
the original file through separately written rules. It also covers every possible
set of allergens and the menu part of SAFE-02.

.. code-block:: console

   uv run python -m unittest tests.test_eligibility -v
