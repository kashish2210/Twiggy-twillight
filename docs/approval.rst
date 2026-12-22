Preview and approval
====================

``preview_order`` shows the exact order and returns a confirmation ID. It never
places an order. The ID is proof that this offer was shown to this user and is
still current.

:doc:`place_order <orders>` checks the rules below each time it is called.

What the user sees
------------------

The preview holds the whole :doc:`cart <cart>` with its total, delivery time and
notices. It adds:

- ``deliver_to``, the saved address. Without one, it names the city's central point.
- ``confirmation_id``, which lasts five minutes.
- ``second_approval_required``, which is true when the total is above ₹2,000.

A preview is refused if the cart is empty or has an entry in ``problems``.

One approval or two
-------------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Total
     - What happens
   * - Up to ₹2,000
     - The user says yes. The confirmation ID can place the order.
   * - Above ₹2,000
     - The user says yes. Using the ID places nothing and returns the amount with
       a second ID. The user is asked again, and only the second ID can place the
       order.

Repeating the first ID never counts as the second approval. The second ID has its
own five minutes.

What cancels a confirmation
---------------------------

- Any saved cart edit, even one that is later undone.
- A saved profile, including one with the same values.
- A changed price, preparation time or dish detail, or a restaurant that closes.
- A newer preview. Each user has one current confirmation.
- Use, or the end of the five minutes.

A refused cart edit changes nothing, so the confirmation still works.

A denied example: a user previews two dishes, adds a third and uses the old ID.
The answer is "The order has changed since the preview. Preview it again".

What this cannot prove
----------------------

The server knows that an ID was used, not that a person said yes. An assistant
that ignores its instructions could use both IDs by itself. The tool description
tells it to stop and wait for a clear yes. :doc:`Genie <genie>` closes this gap for
Twiggy's own chat, because its code reads the yes and its model cannot order.

Raising a saved budget is a profile change. It never counts as approval to buy.

Storage
-------

Only a hash of each ID is stored here. :doc:`Genie <genie>` keeps the one it is waiting
on with the chat, for at most one more message. The order must be saved in the same transaction
that spends the ID. If saving fails, the approval is not lost.

Function reference
------------------

.. currentmodule:: twiggy.approval

.. autofunction:: preview_order

.. autofunction:: use_confirmation

.. autoexception:: ApprovalError

Checks
------

``tests/test_approval.py`` covers MCP-06 and the approval rules in PAY-01 to
PAY-04, including the exact totals ₹1,999, ₹2,000 and ₹2,001.

.. code-block:: console

   uv run python -m unittest tests.test_approval -v
