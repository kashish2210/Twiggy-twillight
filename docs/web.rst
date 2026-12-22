Genie's web workspace
=====================

The browser app keeps conversation, current cart and order updates visible
together. Use the toolbar to set delivery preferences, open your cart or change
the workspace layout.

Run locally
-----------

Start the API from a seeded database as described in :doc:`environment`.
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

Customize the workspace
-----------------------

Side by side shows three resizable panels. Drag either divider to resize,
collapse an outer panel with its arrow or double-click a divider to restore
its layout. **Stacked** places the order panel below chat. **Chat focus** and
the narrow-screen layout move the supporting panels into drawers. Use
**Customize workspace** to change layout, appearance, density, accent or
visible tool activity, or resize a panel with the labeled sliders. Changes
persist in this browser. **Reset workspace** restores the defaults.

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

Run ``npm --prefix web test`` for the transport and preference checks and
``npm --prefix web run build`` for the production bundle. In the browser,
verify an empty cart, a real preview, explicit approval, live tracking and
session recovery. Verify drag, collapse and restore, saved preferences and
the narrow-screen drawers. Use independent application tests for purchasing
policy. The welcome photograph is an illustration of paneer tikka.
