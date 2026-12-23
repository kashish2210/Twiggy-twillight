Put it on AWS
=============

The manual and the app are two separate deployments. The manual is a set of finished
pages on AWS Amplify. The app runs on one small Amazon Lightsail server, with Genie using
an Amazon Nova model through Amazon Bedrock.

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
     - Bedrock, for example Nova 2 Lite
     - By use. See `Limit the cost`_.

.. note::

   The server files were rehearsed on one computer with a local certificate. They have not
   yet run on AWS, and no Amazon model has answered as Genie yet.

Create a Bedrock key
--------------------

1. In the AWS console open **Amazon Bedrock**, then a chat playground. Choose Amazon
   **Nova 2 Lite** and send "hello". This shows that the account may use the model.
2. Open **API keys**, then **Long-term API keys**, and generate one that expires in 90 days
   or less. Copy it once and treat it like a password.

If an AWS project refuses Nova 2 Lite, try another model. The name goes after ``bedrock/``
in ``GENIE_MODEL``.

.. list-table::
   :header-rows: 1
   :widths: 24 50 26

   * - Model
     - ``GENIE_MODEL``
     - ``BEDROCK_REGION``
   * - Nova 2 Lite
     - ``bedrock/global.amazon.nova-2-lite-v1:0``
     - ``ap-south-1``
   * - Nova Pro
     - ``bedrock/apac.amazon.nova-pro-v1:0``
     - ``ap-south-1``
   * - Nova Lite
     - ``bedrock/amazon.nova-lite-v1:0``
     - ``us-east-1``

Test the model on your computer before you deploy. Put the three settings in ``.env`` and
run the small conversation check. It spends AWS credit, and stops after the number of
model calls you give.

.. code-block:: console

   uv run --env-file .env python -m tests.live_check --model bedrock/global.amazon.nova-2-lite-v1:0 --bedrock-calls 100

Deploy the manual
-----------------

Build the pages and put them in one file. Run this in PowerShell from the repository root.

.. code-block:: console

   docker compose up --build --wait docs
   docker compose cp docs:/site/. deploy/docs/public
   tar.exe -a -cf deploy/docs-site.zip -C deploy/docs amplify.jsonc public

In the console open **AWS Amplify**, create an app, choose to upload code, and give it
``deploy/docs-site.zip``. The install and build commands only print a line. The output
directory is ``public``. Amplify shows the public address when it is done.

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
   Bedrock key and hides what you paste.

   .. code-block:: console

      cd ~/twiggy && sudo sh deploy/start.sh

It prints the public address, such as ``https://203-0-113-7.sslip.io``. The free service
sslip.io turns that name into the address inside it, so HTTPS works without buying a
domain. To use your own domain, point it at the static IP and put it in ``SITE_ADDRESS``
in ``deploy/.env`` on the server.

Attach the static IP before the first start, because the name contains it.

Check it from outside
---------------------

From your own computer, run the :doc:`outside check <outside>`:

.. code-block:: console

   uv run python -m tests.external_check --url https://YOUR_ADDRESS

Limit the cost
--------------

Strangers can chat on a public site, so the server counts messages. ``deploy/.env`` allows
150 a day from everyone together and 40 from one user. After that, chat answers 429 and
everything else still works. A yes or no to a shown order is never refused.

.. code-block:: text

   TWIGGY_DAILY_CHATS=150
   TWIGGY_DAILY_CHATS_EACH=40

A user is not a person, because anyone can sign up again. Only the first number protects
your credit. A day starts at midnight UTC. A failed message counts too.

Update, stop and remove
-----------------------

.. code-block:: console

   cd ~/twiggy && git pull && sudo sh deploy/start.sh

- **Change a setting.** Edit ``deploy/.env`` with ``sudo nano`` and run the start command.
- **See what is wrong.** ``sudo docker compose -f deploy/compose.yaml logs api``. "Bedrock
  refused the request (403)" means the key is wrong, expired or may not use the model.
- **Back up.** Take a snapshot of the instance in Lightsail. It holds the database and the
  secrets.
- **Stop paying.** A stopped instance still costs money. Delete the instance, its static IP
  and its snapshots.

An AWS account on the Free plan closes after six months or when its credit is used up,
whichever comes first. The site stops then.
