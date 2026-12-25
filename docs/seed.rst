Seed the catalogue
==================

The seed command turns the challenge files into Twiggy's database. It checks every record first. One bad record
rejects the whole import and leaves an existing database as it was.

Run it
------

`Download the v1 files <https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip>`_ and place them in ``dataset/``. See :doc:`sources`. Python
3.14 is enough. There is nothing to install. From the repository root run this
command.

.. code-block:: console

   python -m twiggy.seed --dataset dataset --database twiggy.db

With a ``.env`` file from the :doc:`setup command <environment>`, use this instead. It
fills the database you chose there, including PostgreSQL.

.. code-block:: console

   uv run --env-file .env python -m twiggy.seed --dataset dataset

The first run inserts 120 restaurants and 3,000 dishes. A second run reports
every row as unchanged. Git ignores the SQLite file.

What the import guarantees
--------------------------

- **Identity.** IDs stay exactly as supplied. Dishes that share a name remain
  separate, because each has its own price and preparation time.
- **Safety metadata.** A missing allergen list is an error. An empty list means
  only that the catalogue lists no tags. A tag outside the known vocabulary is
  rejected because no profile could exclude it.
- **Consistency.** A Jain-friendly dish must be vegetarian. An egg dish must
  carry the egg tag. A vegetarian dish cannot carry egg or shellfish.
- **Completeness.** The command requires exactly R001 to R120 and D0001 to
  D3000 with 25 dishes per restaurant. Spice zero is preserved.
- **One-line names.** A name with a line break, a control character or a mark that
  reverses text is rejected. See :doc:`untrusted`.
- **Atomic writes.** All rows are committed together or not at all. Reseeding
  restores changed values and never deletes a row.

Restaurant descriptions are stored verbatim. Some contain hostile instructions,
so error messages identify a record by position and never repeat its text.

Try a rejected record
---------------------

This fictional dish claims to be Jain-friendly while listed as non-vegetarian.

.. doctest::

   >>> from twiggy.seed import CatalogueError, validate_catalogue
   >>> venue = {"id": "R1", "name": "Demo", "city": "Pune", "cuisine": "Healthy",
   ...          "description": "", "lat": 18.5, "lng": 73.8, "rating": 4.0,
   ...          "open_hours": "10:00-23:00", "is_open": True, "price_band": 1}
   >>> dish = {"id": "D1", "restaurant_id": "R1", "name": "Keema", "veg_type": "nonveg",
   ...         "jain_friendly": True, "spice_level": 3, "allergens": [],
   ...         "price": 210, "prep_minutes": 15, "rating": 4.0}
   >>> try:
   ...     validate_catalogue([venue], [dish])
   ... except CatalogueError as error:
   ...     print(error.problems)
   ['dishes[0]: jain_friendly contradicts veg_type']

Function reference
------------------

.. currentmodule:: twiggy.seed

.. autofunction:: load_catalogue

.. autofunction:: validate_catalogue

.. autofunction:: seed_catalogue

.. autofunction:: main

.. autoexception:: CatalogueError

Checks
------

``tests/test_seed.py`` covers DATA-01 to DATA-04. It compares the stored rows
with the CSV files, which the importer never reads.

.. code-block:: console

   python -m unittest tests.test_seed -v

Tests that need the challenge files are reported as skipped when they are absent.
