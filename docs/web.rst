Genie's web workspace
=====================

The browser app keeps conversation, current cart and order updates visible
together. Use the toolbar to set delivery preferences, open your cart or change
the workspace layout.

Run locally
-----------

To run the finished app without Node.js, see :doc:`docker`. To work on its code,
start the API from a seeded database as described in :doc:`environment`.
Keep the existing API command running on port 8000. In another terminal run
these commands from the repository root. Use Node.js 22.12 or later.

.. code-block:: console

   npm --prefix web ci
   npm --prefix web run dev

Open `the app <http://127.0.0.1:5173/>`_. Choose **Try demo** for a disposable
profile or use **Sign in** for a saved account. Set a city, diet and budget,
then ask Genie for a dish. Check the cart after adding it. Read the order
preview before you send an approval. A request can require another approval.
Open **Tracking** to see real simulator events from the saved order.

Set ``TWIGGY_WEB_API`` in the frontend process to target another local API
origin during development. Vite proxies ``/api``, ``/mcp`` and ``/logo.svg``.
For deployment, ``npm --prefix web run build`` writes static files to
``web/dist/``. Serve those files and proxy the existing routes on the same
HTTPS origin. Configure the public web origin using the backend's existing
``TWIGGY_ALLOWED_ORIGINS`` setting. Verify streamed chat and tracking through
that HTTPS proxy before publishing the link. The Vite development server is
for local work.

**Docs** in the header opens the published manual in a new tab. Its address is
``docsAddress`` in ``web/src/content.js``.

Genie's replies show bold words, lists and tables. A model writes that text, so links,
pictures and HTML in it are never active.

Order by tapping
----------------

When Genie names dishes, each one appears as a card with its photo, price, rating, time,
spice and allergens. The whole order can be made in the chat:

1. Press **Add** on a card, then **−** and **+** to change the quantity.
2. The bar above the message box shows the cart. Press **Change** to edit it.
3. Press **Review order**, check the order and press **Approve**.

These buttons use the cart tools directly, so they work at once and use no AI message. The
diet and allergen rules apply as always. When adding from a second restaurant, choose
**Keep cart** or **Switch**. Switching replaces the dishes and keeps your order limits.
If the quantities change after a review, **Approve** gives way to
**Review again**. The buttons under a reply send a suggested message to Genie, and typing
always works too.

Dish photos
-----------

The menu has 3,000 dishes but only 46 foods, some in sizes such as "(Large)". Each food has
one photo in ``web/public/dishes/``, chosen by eye and found by the exact name of the dish. A
dish with another name gets a pixel bag, never a photo of something else. The photos show the
food, not the serving of a restaurant. All come from Wikimedia Commons. Authors and
licenses are in :doc:`sources` and on the ``/photo-credits.html`` page. To add a food, add its
photo, its credit in both places and its name in ``web/src/photos.js``, then run:

.. code-block:: console

   npm --prefix web test
   uv run python -m unittest tests.test_photos

Customize the workspace
-----------------------

Side by side shows three resizable panels. Drag either divider to resize,
collapse an outer panel with its arrow or double-click a divider to restore
its layout. **Stacked** places the order panel below chat. **Chat focus** and
the narrow-screen layout move the supporting panels into drawers. Use
**Customize workspace** to change layout, animation, density, accent or
visible tool activity, or resize a panel with the labeled sliders. Changes
persist in this browser, except that the animation always starts switched on.
**Reset workspace** restores the defaults.

Sign up after the demo
----------------------

A demo has three chat messages. The line under the message box counts them down. After the
third answer, sending opens **Create account** and keeps your text in the box. The new
account keeps the cart and the chat. If the server offers it, **Sign up with Amazon** uses
the profile fields of the form and needs no password. See :doc:`accounts`.

Choose the AI model
-------------------

If the server offers more than one model, **AI model** under the message box chooses the
one for your next message. This browser remembers it. If the server stops offering it, the
page returns to the server's default. A model at its limit is marked **currently not
available** until it works again. See :doc:`genie`.

Play with the pixel bowl
------------------------

The whole workspace uses the pixel theme. Open **Customize workspace**
and choose apricot, lime, lilac or aqua under **Accent color**. Apricot
is the default. Returning users keep their saved layout, density and tool
visibility. Older light and dark settings are ignored.

1. Choose **A little heat** to fill the composer. Leave the text unsent.
2. Press and hold the bowl to speed up the rings. Release to let them slow
   down. You can also focus **Play with Genie’s bowl** and hold Space or
   Enter. Your draft should still be there.
3. Send the message when ready. The little bowl beside the composer moves
   while Genie works. The rings briefly appear behind the conversation when
   a reply arrives. Press the little bowl to replay the effect.
4. Choose **Pause pixel animation**. The rings stay still until you choose
   **Play pixel animation** or open the page again. If your device requests
   reduced motion, the artwork stays still and the switch in settings
   explains why.

The words around the bowl are decorative. They do not describe available
dishes or dietary suitability. Playing with the illustration cannot send
a message, edit a cart or accept a preview. For example, try the bowl while
**Reply yes** is visible. Check that the preview stays open until you
explicitly reply.

The artwork uses original SVG shapes. The browser loads Pixelify Sans and
Geist Mono locally. The build includes their licenses in ``font-licenses.txt``.

Follow a pixel order
--------------------

After you approve a preview and the server places the order, the order
panel switches to **Tracking**. On a phone or in focus mode, the scene
appears with the placement reply. Choose **Track order** for the full
history and timestamps.

Each scene follows a status from the server.

- ``PLACED`` prints the kitchen ticket.
- ``ACCEPTED`` shows the chef checking the ticket.
- ``PREPARING`` shows the chef tossing vegetables in a steaming wok.
- ``OUT_FOR_DELIVERY`` sends the scooter through a night street.
- ``DELIVERED`` leaves a bag at the door.
- ``CANCELLED`` marks the ticket with a cross and ends the animation.

Try **Pause pixel animation** during preparation. The chef stops moving,
but the next status can still replace the chef with a stationary scooter.
The motion preference also applies to chat. If the stream disconnects,
the last scene holds still while the browser reconnects. The scenery
illustrates the stage only. It gives no location or estimate of distance.

To inspect all six scenes without an account, open ``/test/tracking.html``
on the Vite development server. This gallery uses fixed examples and
does not place orders. It is excluded from the production build.

How the browser uses the API
----------------------------

- Account and profile pages use the existing bearer routes. The bearer stays
  in this tab's session storage and the UI preference store contains layout
  settings only.
- Chat reads the saved turn and follows the authenticated event stream. A
  reconnect repeats the exact original turn and text. Order preview and
  placement are taken from the final server response.
- Cart reads use the existing read-only ``view_cart`` MCP tool. Every browser
  commerce change goes through chat. The web UI displays the same quantities,
  prices, and eligibility messages supplied by the application.
- Tracking uses fetch with the bearer header. A disconnected stream can resume
  with the last event ID. The tracker displays terminal states as reported by
  the simulator.
- The conversation list represents the backend's one active conversation per
  account. Starting a new conversation clears chat and keeps carts and orders.

The layout uses `Ant Design Splitter <https://ant.design/components/splitter/>`_
and `Ant Design X <https://x.ant.design/components/introduce/>`_ primitives.
The reusable UI, separately defined content, and documented contracts are
inspired by `The Content Architecture <https://www.contentarchitecture.dev/>`_.

Verify a change
---------------

Run ``npm --prefix web test`` for transport, preferences and tracking and
``npm --prefix web run build`` for the production bundle. In the browser,
verify an empty cart, a real preview, explicit approval, live tracking and
session recovery. Verify drag, collapse and restore, saved preferences and
the narrow-screen drawers. Use independent application tests for purchasing
policy. Check that **Reset workspace** restores apricot and the standard
layout, and that the bowl remains available.
