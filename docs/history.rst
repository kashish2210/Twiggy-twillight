Documentation log
=================

This is the single record of documentation changes and AI assistance.
Append one entry per completed change. Follow :doc:`contributing`.

DOC-001 · Test planning
-----------------------

- **Scope.** Documented the test strategy, 40-intent manifest, evaluation
  protocol and release checks under ``tests/``. No product functions existed.
- **Verification.** Matched all 40 cases to their supplied profiles and
  expectation keys. Checked five example cart totals. No agent run took place.
- **Assistance.** Codex researched sources, profiled data and drafted the test
  plans. No owner review recorded.

DOC-002 · Interactive example manual
------------------------------------

- **Scope.** Added the :doc:`explorer <index>`, :doc:`notebook walkthrough <dataexplo>`,
  :func:`catalogue.sample_menu`, :func:`catalogue.matching_dishes`,
  :doc:`planned contract <tools>` and :doc:`authoring rules <contributing>`.
- **Verification.** The Docker build passed 19 Sphinx doctests, executed the
  notebook and built seven pages with warnings treated as errors. In the
  browser the Bengaluru example narrowed nine dishes to eight after excluding
  peanut. A zero-rupee limit returned zero dishes. Fixed the Reset button's
  name collision with the form method and verified that Reset restored all
  144 dishes. Selecting the Bengaluru bar showed its 24 dishes, of which
  13 met the 30-minute limit. Search opened the generated function reference.
- **Assistance.** Codex reviewed the Stingray sources, authored the example
  data, documentation and build checks. No live restaurant data, user identity
  or ordering service is involved. Owner review remains open.
