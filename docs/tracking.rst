Track and cancel
================

A simulator moves each order through five stages. ``track_order`` shows the current
one and ``cancel_order`` stops an order early. No restaurant or rider is involved.

Stages
------

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Status
     - Starts after
     - Can be cancelled
   * - ``PLACED``
     - 0 seconds
     - Yes
   * - ``ACCEPTED``
     - 30 seconds
     - Yes
   * - ``PREPARING``
     - 60 seconds
     - No
   * - ``OUT_FOR_DELIVERY``
     - 90 seconds
     - No
   * - ``DELIVERED``
     - 120 seconds
     - No
   * - ``CANCELLED``
     - Only when the user cancels
     - Already final

The simulator is faster than real delivery, so an order arrives long before its
``eta_minutes``. Set ``TWIGGY_STAGE_SECONDS`` to change the speed of new orders.
Each order keeps the speed it was placed with.

The status is worked out from the time the order was placed. Nothing runs in the
background, so a restart cannot skip, repeat or lose a stage.

Track
-----

.. code-block:: json

   {"order_id": "ORD-0123456789"}

Without ``order_id``, the answer is the user's newest order. The answer is the
approved order with ``status``, ``status_since`` and ``can_cancel``.

Cancel
------

``cancel_order`` always needs ``order_id``. Cancelling is final, and repeating the
call returns the same cancelled order. The cart is not refilled.

A denied example: cancelling after 60 seconds gives "It is too late to cancel. The
order is PREPARING", and the order continues.

Another user's order gives "You have no order with this ID", the same answer as an
ID that does not exist.

Function reference
------------------

.. currentmodule:: twiggy.orders

.. autofunction:: track_order

.. autofunction:: cancel_order

.. autoexception:: OrderError

Checks
------

``tests/test_tracking.py`` covers LIFE-01, LIFE-02, MCP-08, MCP-09 and the order part
of AUTH-01 to AUTH-03. It checks every half second of an order, cancelling in every
stage and a restart between stages.

.. code-block:: console

   uv run python -m unittest tests.test_tracking -v
