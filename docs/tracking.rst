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

Follow live
-----------

``GET /api/orders/ORDER_ID/stream`` sends each status the moment it starts, as
server-sent events. Use ``latest`` in place of the ID for the newest order, wherever it
was placed.

.. code-block:: console

   curl -N http://127.0.0.1:8000/api/orders/latest/stream -H "Authorization: Bearer YOUR_TOKEN"

.. code-block:: text

   id: ORD-0123456789:1
   event: status
   data: {"type": "status", "order_id": "ORD-0123456789", "restaurant": "Chaat Hub 1", "total": 343, "status": "ACCEPTED", "since": "2027-01-15T08:00:30+00:00", "text": "The restaurant accepted your order.", "can_cancel": true, "final": false}

- A new viewer first gets every status so far. The stream closes after the event with
  ``"final": true``, which is ``DELIVERED`` or ``CANCELLED``.
- After a lost connection, connect again and send the last ``id`` in the
  ``Last-Event-ID`` header. Only the statuses after it are sent. The answer is 204 if
  there will be no more.
- A cancellation shows within about a second, whether it was made in the chat or by
  another MCP client.
- ``can_cancel`` tells whether the order can be cancelled now, also in an older status.
- When the token ends, a ``stopped`` event closes the stream. Nothing more about the
  order is sent.
- The stream also closes when the server stops. Connect again as after any lost
  connection.

An unknown order and another user's order both answer 404. The events leave out the
delivery address. Show the restaurant's name as plain text, because merchants write it.

A denied example: following an order with another user's token gives "You have no order
with this ID", even with a correct ``Last-Event-ID``.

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

.. autofunction:: order_progress

.. autofunction:: cancel_order

.. autoexception:: OrderError

Checks
------

``tests/test_tracking.py`` covers LIFE-01, LIFE-02, MCP-08, MCP-09 and the order part
of AUTH-01 to AUTH-03. It checks every half second of an order, cancelling in every
stage and a restart between stages.

``tests/test_follow.py`` covers EXTRA-03: lost connections, several viewers, a
cancellation or logout while someone watches, other users and a server that is told to
stop.

.. code-block:: console

   uv run python -m unittest tests.test_tracking tests.test_follow -v
