Put it on AWS
=============

The manual and the app are two separate deployments. The manual is a set of finished
pages on AWS Amplify. The app runs on one small Amazon Lightsail server. Genie uses free
models through OpenRouter, Groq and Gemini, or paid ones through Amazon Bedrock.

.. list-table::
   :header-rows: 1
   :widths: 24 46 30

   * - Part
     - Where
     - Price, December 2026
   * - Manual
     - Amplify, Basic plan
     - Free
   * - App and database
     - Lightsail, Linux, 2 GB
     - $12 a month
   * - Genie's model
     - OpenRouter, Groq and Gemini, Gemini 3.5 Flash-Lite first
     - Free, up to the daily limit of each service
   * - Or a paid model
     - Bedrock, by default Claude Haiku 5.5
     - By use. See `Limit the cost`_.

.. note::

   Since 25 December 2026 the manual is at https://twiggy-docs.amplify.app/ and the app at
   https://15-207-133-118.sslip.io. No Bedrock model has answered as Genie yet.

Create the free keys
--------------------

One key is enough. More keys give visitors more models and more free messages. Create each
one for this server alone.

- **OpenRouter**, at `openrouter.ai <https://openrouter.ai/settings/keys>`_. Give it an
  expiry date and a low credit limit. A free account may make 50 model requests a day, and
  one message needs about two. After buying $10 of credit it may make 1,000.
- **Groq**, at `console.groq.com <https://console.groq.com/keys>`_. Stay on the free plan.
- **Gemini**, at `aistudio.google.com <https://aistudio.google.com/apikey>`_. Use a Google
  project without billing.

The start command asks for each one and offers the models from :doc:`genie` whose key it
has. When one reaches its limit, Genie goes on with the next, so more keys mean fewer pauses.
Nothing is charged.

Or create a Bedrock key
-----------------------

1. In the AWS console open **Amazon Bedrock**, then **Workbench**. Send "hello" to each
   model in the table below. This shows that the account may use it.
2. Open **API keys**, then **Long-term API keys**, and generate one that expires in 90 days
   or less. Copy it once and treat it like a password.

Start Twiggy with ``sudo sh deploy/start.sh bedrock`` and paste this key. It then offers
these three instead of the free ones, the first one as the default. If AWS
refuses one, remove it from ``GENIE_MODEL`` or ``GENIE_CHOICES`` in ``deploy/.env``.

.. list-table::
   :header-rows: 1
   :widths: 24 50 26

   * - Model
     - Name
     - Price for a million tokens, in and out
   * - Claude Haiku 5.5
     - ``bedrock/global.anthropic.claude-haiku-5-5``
     - $0.10 and $0.50
   * - GPT-6 Luna
     - ``bedrock/global.openai.gpt-6-luna``
     - $0.10 and $0.50
   * - Amazon Nova 2 Lite
     - ``bedrock/global.amazon.nova-2-lite-v1:0``
     - $0.35 and $2.95

These were the prices from Mumbai in December 2026. Only Nova is made by Amazon. The others
are sold through AWS Marketplace, so AWS may ask for a payment method.

Test the model on your computer before you deploy. Put the key in ``.env`` and
run the small conversation check. It spends AWS credit, and stops after the number of
model calls you give.

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --model bedrock/global.anthropic.claude-haiku-5-5 --bedrock-calls 100

Deploy the manual
-----------------

In the console open **AWS Amplify**, create an app, and connect this GitHub repository and
its ``main`` branch. Name it ``twiggy-docs``, keep the root directory ``./`` and choose the
framework **Other**. Do not add a database. If the build settings are not filled in from
``amplify.jsonc``, copy its install command, build command and output directory,
``docs/_build/html``.

Every push to ``main`` then checks the examples and publishes the manual again. A failed
check stops the new version, and the old one stays online.

Deploy the landing page
-----------------------

Create a separate Amplify app named ``twiggy-landing`` from the same GitHub
repository and ``main`` branch. Set **Root directory** to ``landing-page``.
Leave database and authentication off. The static site needs no credentials.

Check that Amplify detects ``landing-page/amplify.jsonc``. The install
command is ``npm ci``, the build command is ``npm run build`` and the
output directory is ``dist``. If the output says ``docs/_build/html``,
change the root directory before deploying.

To check the same build locally, run these commands from the repository root.
The test command uses Chrome and saves screenshots under
``landing-page/tests/artifacts/``.

.. code-block:: console

   cd landing-page
   npm ci
   npm run build
   npm test

Change the app and manual addresses in ``landing-page/src/links.js`` and
rebuild if either moves. Once you know the landing site's public HTTPS
origin, you can set ``SITE_ORIGIN`` to that origin and rebuild to give
social previews an absolute image URL.

Deploy the app
--------------

1. In **Lightsail** create an instance: Mumbai, Linux, **OS Only**, Ubuntu 24.04, the 2 GB
   plan. Paste ``deploy/server-setup.sh`` into **Launch script** first. It installs Docker
   and downloads this repository.
2. Under **Networking** attach a static IP, and add a firewall rule for **HTTPS** (443).
   Allow **SSH** only from your own address.
3. Copy the challenge files, which are not in Git, from your computer to the server. The
   key file comes from the Lightsail account page.

   .. code-block:: console

      scp -i KEY_FILE.pem -r dataset ubuntu@SERVER_IP:/home/ubuntu/twiggy/

4. Open the browser terminal of the instance and start Twiggy. The first run asks for the
   API keys and hides what you paste. Press Enter to skip a service.

   .. code-block:: console

      cd ~/twiggy && sudo sh deploy/start.sh

It prints the public address, such as ``https://203-0-113-7.sslip.io``. The free service
sslip.io turns that name into the address inside it, so HTTPS works without buying a
domain. To use your own domain, point it at the static IP and put it in ``SITE_ADDRESS``
in ``deploy/.env`` on the server.

Attach the static IP before the first start, because the name contains it.

To add **Login with Amazon**, create a security profile as described in :doc:`accounts`,
then run:

.. code-block:: console

   cd ~/twiggy && sudo sh deploy/start.sh amazon

Check it from outside
---------------------

From your own computer, run the :doc:`outside check <outside>`:

.. code-block:: console

   uv run python -m tests.external_check --url https://YOUR_ADDRESS

Limit the cost
--------------

Strangers can chat on a public site, so the server counts messages. ``deploy/.env`` allows
100 a day from everyone together and 20 from one user with free keys, or 150 and 40
with a Bedrock key. After that, chat answers 429 and everything else still works. These two
limits never refuse a yes or no to a shown order. A demo ends after three messages.

.. code-block:: text

   TWIGGY_DAILY_CHATS=100
   TWIGGY_DAILY_CHATS_EACH=20
   TWIGGY_DEMO_CHATS=3

A user is not a person, because anyone can sign up again. Only the first number protects
your credit. A day starts at midnight UTC. A failed message counts too.

Update, stop and remove
-----------------------

.. code-block:: console

   cd ~/twiggy && git pull && sudo sh deploy/start.sh

- **Add or replace a free key.** ``sudo sh deploy/start.sh key``. A skipped key stays as it
  was. For Bedrock use ``bedrock`` instead of ``key``. The models and daily limits follow.
  The address and the data stay.
- **Change the order of the models.** Edit ``GENIE_MODEL`` and ``GENIE_CHOICES`` in ``deploy/.env``.
  An update keeps the models that are there, so a new default in the script does not reach a
  server that is already set up.
- **Change a setting.** Edit ``deploy/.env`` with ``sudo nano`` and run the start command.
- **See what is wrong.** ``sudo docker compose -f deploy/compose.yaml logs api``. "Bedrock
  refused the request (403)" means the key is wrong, expired or may not use the model. "AWS
  does not let this account run models yet" is a restriction that AWS puts on some
  accounts. Only AWS Support can lift it.
- **Back up.** Take a snapshot of the instance in Lightsail. It holds the database and the
  secrets.
- **Stop paying.** A stopped instance still costs money. Delete the instance, its static IP
  and its snapshots.

An AWS account on the Free plan closes after six months or when its credit is used up,
whichever comes first. The site stops then.
