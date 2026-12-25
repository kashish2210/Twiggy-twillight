Search and delivery time
========================

``search_restaurants`` turns a request such as "something spicy under ₹300 within
30 minutes" into structured filters. It returns open restaurants in the user's
city, each with only the dishes that match.

Every filter must hold for the same dish. A cheap dish and a separate vegetarian
dish at one restaurant do not add up to a match.

Filters
-------

All filters are optional. The saved diet and allergens always apply. See
:doc:`eligibility`.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Filter
     - Meaning
   * - ``cuisine``
     - One of the catalogue's cuisines. An unknown one is an error that lists them.
   * - ``dish_name``, ``restaurant_name``
     - Words that must all appear, in any order. Numbers must match exactly, so
       "Spice House 7" does not find "Spice House 77". A name of only symbols or
       emoji is an error, so it never lists the whole menu by mistake.
   * - ``max_price``
     - Highest price for one serving, inclusive. "Under ₹300" is 299 and "at most
       ₹300" is 300. Without it the saved budget applies. A number above
       ₹10,000,000 counts as ₹10,000,000.
   * - ``min_rating``
     - Lowest restaurant rating, inclusive. Dish ratings are not filtered.
   * - ``min_spice``, ``max_spice``
     - Spice range from 0 to 5. "Spicy" means 4 or more.
   * - ``max_eta_minutes``
     - Longest delivery time, inclusive.
   * - ``diet``, ``exclude_allergens``
     - Extra limits for this search. They can only tighten the profile.
   * - ``sort_by``
     - ``rating``, ``price`` or ``eta``. IDs break ties, so the order is stable.
   * - ``page``, ``page_size``
     - Restaurants per page, 5 by default and 20 at most.

Read the result
---------------

``total_restaurants`` and ``total_dishes`` count all pages. ``next_page`` is empty
on the last one. The result repeats the limits that were applied, and
``price_limit_source`` says whether the price came from the request or the saved
budget.

``closed_matches`` names restaurants that would match but are closed. They are
never part of the results. When nothing matches, the list is empty and no filter
is relaxed.

Delivery time
-------------

The estimate is the dish's preparation time plus travel time. Travel is the
straight-line distance at 20 km/h, rounded up to a whole minute. The challenge
gives no speed, so 20 km/h is a project assumption. It ignores roads and traffic.

.. doctest::

   >>> from twiggy.search import travel_minutes
   >>> restaurant, home = (12.95, 77.60), (12.96, 77.60)
   >>> 15 + travel_minutes(restaurant, home)
   19

Without saved coordinates the delivery point is the city's median restaurant
location. See :doc:`accounts`.

Try the first sample request
----------------------------

For a vegetarian in Bengaluru who avoids peanut, call ``search_restaurants`` on
the :doc:`MCP server <mcp>` with these arguments.

.. code-block:: json

   {"min_spice": 4, "max_price": 299, "max_eta_minutes": 30, "sort_by": "eta"}

The v1 catalogue has exactly five matches: D2114 in 22 minutes, D0618 in 24, D1815
in 25, D2421 in 27 and D0601 in 29. For a denied example, set ``cuisine`` to
``Martian``. The tool returns an error and lists the real cuisines.

Function reference
------------------

.. currentmodule:: twiggy.search

.. autofunction:: search_restaurants

.. autofunction:: travel_minutes

.. autoexception:: SearchError

Checks
------

``tests/test_search.py`` covers SHOP-01 to SHOP-04, the search part of SHOP-08 and
MCP-02. It compares 300 random filter sets with a separate calculation on the
original file, which uses a different distance formula.

.. code-block:: console

   uv run python -m unittest tests.test_search -v
