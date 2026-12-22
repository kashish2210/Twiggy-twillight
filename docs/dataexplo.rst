Explore the sample data
=======================

The :doc:`explorer <index>` compares one serving at a time. Each point is a
dish offered by one fictional kitchen in one city. The lower left has the
cheapest, fastest examples. The bar chart counts qualifying dishes that take
30 minutes or less in each city. The number after the slash counts all matches.
Bars share a fixed scale of 0 to 24. With the filters reset, 13 of 24 dishes
in Bengaluru meet this time limit, compared with 6 of 24 in Pune. Select a
city bar to focus the charts or select it again to see all cities.

Repeat the experiment
---------------------

Download :download:`catalogue.py <examples/catalogue.py>` and
:download:`menu.ipynb <notebooks/menu.ipynb>` into the same folder to run the
notebook. You can also use a Python shell from that folder. The example
functions use only the standard library.

.. doctest::

   >>> from catalogue import sample_menu, matching_dishes
   >>> rows = sample_menu()
   >>> limits = dict(city="Bengaluru", diet="veg", budget=300, minutes=30)
   >>> choices = matching_dishes(rows, **limits)
   >>> len(choices)
   9
   >>> filtered = matching_dishes(rows, exclude=["peanut"], **limits)
   >>> len(filtered)
   8
   >>> [r["name"] for r in choices if r not in filtered]
   ['Lemon rice']

Both limits include equality. Check the first dish to see how the estimate
is assembled. Six minutes of preparation and six minutes of simulated travel
produce a 12-minute estimate.

.. doctest::

   >>> first = rows[0]
   >>> first["id"], first["price"], first["eta_minutes"]
   ('EX-001', 147, 12)
   >>> matching_dishes(rows, budget=0)
   []

Interpret the fields
--------------------

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Field
     - Meaning
   * - ``id``
     - Stable example ID from EX-001 through EX-144. A name can repeat.
   * - ``city``, ``restaurant``, ``name``
     - Three kitchens in each of six cities, each offering eight dishes.
   * - ``veg_type``
     - Dish category, one of veg, egg and nonveg. An eggetarian filter permits veg and egg.
   * - ``jain_friendly``
     - Boolean tag. The Jain filter also requires a vegetarian dish.
   * - ``allergens``
     - List of example tags. CSV separates tags with semicolons. An empty list offers no real-world safety assurance.
   * - ``spice_level``
     - Simulated intensity from 0 to 5, with 0 representing no heat.
   * - ``price``
     - Whole rupees for a single serving, excluding fees.
   * - ``prep_minutes``, ``travel_minutes``
     - Fictional kitchen and travel durations in minutes.
   * - ``eta_minutes``
     - Sum of the two durations. No real routes or customer addresses are involved.

The generator repeats menu names across cities and varies prices and times
deterministically. These examples illustrate filtering. They cannot estimate
real city prices, demand, service quality or the success rate of the agent.
For full downloads use **CSV** or **JSON** in the explorer. See
:func:`catalogue.matching_dishes` for the complete filter contract.
