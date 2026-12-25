Landing page deployment
=======================

The landing page branch
-----------------------

- **Scope.** Published the static site from the
  ``landing-page/`` folder of main at revision ``0d3c7b2`` as a separate
  branch. The README explains how to use the root Amplify configuration.
  See the original site entry, DOC-034, in the
  `main project log <https://github.com/kashish2210/Twiggy-twillight/blob/main/docs/history.rst>`_.
- **Verification.** The extracted tree matched the source before the
  branch documentation changed. At the branch root, ``npm ci``,
  ``npm run build`` and ``npm test`` passed. Chrome checked five widths,
  link destinations, contrast, keyboard use, reduced motion and disabled
  scripting. The output directory is ``dist``.
- **Limits.** The owner will connect the branch in Amplify and deploy.
- **Assistance.** Codex prepared the branch, tested it and updated this guide.
