# Release rehearsal

All boxes are pending. Run after implementation against the same revision intended for submission. Use fresh synthetic accounts. Keep all credentials and raw evidence private.

## REL-01 · repository and secrets

- [ ] Confirm the public GitHub repository was created after the brief unlocked. Record the real URL and creation timestamp. Check unauthenticated access in a clean browser. Verify the organizer's commit-history requirements against genuine work. Never fabricate commit dates.
- [ ] Before every commit review the exact staged files and diff. Keep credentials, raw dataset copies, local notes, recordings, traces and personal details out of Git and deployment bundles. Verify any example environment file contains placeholders only.
- [ ] Before public release run a current secret scanner against the working files, staged contents and all reachable Git refs with redacted output. For example, verify the installed Gitleaks version and run `gitleaks git --redact --log-opts="--all" .` for history. Review scan exclusions and findings. Inspect exported logs and screenshots separately. A clean scan cannot guarantee the absence of all secrets.
- [ ] If anything sensitive has been shared, stop publishing, revoke or rotate the affected value, clean affected history with appropriate authorization, verify all refs and scan again. Deleting the latest file alone leaves earlier copies.

## REL-02 · reproducible setup and public access

- [ ] Use a fresh clone with no local workspace notes or prior environment. Follow only the final README, fetch the dataset, seed twice, and run the documented test commands. Record OS, tool versions and elapsed time.
- [ ] From an incognito window without an existing session, load the actual submission URL after an idle period. No platform password wall or organization membership prerequisite. Test signup, login, logout and the documented disposable login flow. Ensure the deployed revision matches the report.
- [ ] Create a new eval user by the documented POST. Use the bearer to open Streamable HTTP at `/mcp` from a real client. Run MCP-01 through MCP-10 with only that client's documented setup. Verify remote access without cookies or local network dependencies.
- [ ] Complete a normal simulated order, decline a second preview, reject a forbidden add, exercise a high-value second approval, cancel an eligible separate order and observe a delivered order. Cross-check user B throughout. Retain redacted tool names, version, timestamps, state and outcomes.
- [ ] Verify slow initial requests, reconnect after a dropped response and session expiry do not create duplicate orders. Check deployment logs for redaction. Confirm eval-user capacity remains available for the judge without enabling privileged access.

## REL-03 · submission record and walkthrough

- [ ] Final README includes verified setup, dataset retrieval and seed, environment example, live link, disposable test login instructions, evaluator token request, real MCP client steps, feature status, limits, real evaluation command and results, plus an honest AI usage log. Never publish privileged or reusable personal credentials.
- [ ] Verify `.env.example` matches the configuration actually used. With no optional credentials provided, document degraded features. Keep model keys server-side.
- [ ] Last documentation pass only — `ARCHITECTURE.md` must describe the delivered system with diagram, data model and trade-offs. Validate it against the deployed revision.
- [ ] Demonstrate why the server rejects a stale confirmation, why a cold quantity change asks one question, and one real failed evaluation including the fix and rerun. Preserve any unresolved failure as such.
- [ ] Record the revision, real URL, time, browser, client and version, evidence location, expected vs observed result, skipped checks, owner review and open issues. Never turn this checklist into a pass claim without running it.
