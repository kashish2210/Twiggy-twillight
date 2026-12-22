Document a change
=================

Write documentation while writing the function. Review the code, tests,
example and :doc:`history` together before moving to the next work item.

1. Describe the decision
------------------------

Identify who calls the function, the question it answers and the observable
result. Put the stable contract beside the implementation. Give private
helpers a concise purpose and document non-obvious invariants. For public
functions cover all arguments, defaults, units, return shape, errors, side
effects and safety boundaries that apply. A change to a default, denial or
side effect requires a documentation update too.

2. Give the reader a runnable example
-------------------------------------

For Python, use a NumPy-style docstring. Here is an illustrative template
for a pure calculation. Replace the values with the new function's actual
behavior. Use synthetic data, including one negative or boundary case.

.. code-block:: python

   def line_total(price, quantity=1):
       """Compute the pre-fee amount for one item.

       Parameters
       ----------
       price : int
           Unit price in whole rupees. Must be non-negative.
       quantity : int, optional
           Number of servings, at least one. Defaults to one.

       Returns
       -------
       int
           Pre-fee amount in rupees. No cart is changed.

       Raises
       ------
       ValueError
           If the price is negative or quantity is below one.

       Examples
       --------
       >>> line_total(125, 2)
       250
       >>> line_total(125, 0)
       Traceback (most recent call last):
           ...
       ValueError: Invalid line
       """
       if price < 0 or quantity < 1:
           raise ValueError("Invalid line")
       return price * quantity

For another language, keep the same information in its native function
documentation. Generate a reference from that source or its exported schema
when supported. For browser code, document event inputs, derived values,
keyboard behavior and empty results. Keep product-specific code out of the
example generator.

3. Connect the reference to a task
----------------------------------

Add each public Python example function to ``api.rst`` using
``.. autofunction::``. For an application module add a page like :doc:`seed` and
list the module in ``REFERENCES`` in ``build_docs.py``. The build then fails when
a public function lacks a reference entry or example.
Only import modules safe to load offline. Cross-link the function from a
worked tutorial. Register new pages in ``index.rst`` and the navigation.

For each new endpoint or MCP tool, replace its planned entry in ``tools.rst``
with the verified name, auth scope, input and output schema, side effects,
error behavior, safe success and denial examples, and corresponding test IDs.
Preserve the external spellings. Keep unfinished behavior visibly marked.

4. Check and record the result
------------------------------

Run ``docker compose up --build --wait docs`` from the repository root.
Follow links, try the worked example, check an empty result and compare the
downloaded data with the chart. For product behavior run the relevant product
checks separately. Never report an unrun verification as passed.

Update **only** ``docs/history.rst`` as the documentation and AI-use log.
Add one entry for the completed change with the work identifier, affected
functions, links to the explanation and reference, verification and limitations.
Mention actual AI assistance and human review when applicable. Correct a
previous claim with a linked follow-up if needed. Never include credentials,
personal addresses, private notes or raw traces.

Why this format
---------------

The guide follows `Stingray's docs tree <https://github.com/StingraySoftware/stingray/tree/main/docs>`_
and `function reference <https://docs.stingray.science/en/stable/api.html>`_.
`Diátaxis <https://diataxis.fr/>`_ informs the separation of walkthroughs,
reference and explanations.
`Sphinx autodoc <https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html>`_
and `Napoleon <https://www.sphinx-doc.org/en/master/usage/extensions/napoleon.html>`_
render the `NumPy format <https://numpydoc.readthedocs.io/en/latest/format.html>`_.
`Sphinx doctest <https://www.sphinx-doc.org/en/master/usage/extensions/doctest.html>`_
checks the written examples. The chart includes a table following
`W3C guidance on complex graphics <https://www.w3.org/WAI/tutorials/images/complex/>`_.
See `Docker Compose up <https://docs.docker.com/reference/cli/docker/compose/up/>`_
for the build and service options.
