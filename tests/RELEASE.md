# Release rehearsal

**Rehearsed locally on 22 December 2026 at `b9712a1`.** The results are at the end. Every box stays open, because each one also needs the public repository, the deployed revision or the owner. Run them again against the same revision intended for submission. Use fresh synthetic accounts. Keep all credentials and raw evidence private.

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

## Local rehearsal · 22 December 2026

A fresh clone of `b9712a1` on Windows 11 with Python 3.14.6, set up from the README alone, with SQLite and a temporary server.

| Part | Result |
|---|---|
| Setup | `uv sync` took 11 seconds. The setup command wrote `.env`. Seeding twice gave 120 restaurants and 3,000 dishes, then no change. The clone stayed clean. |
| Automated tests | 217 ran. 209 passed, and 8 were skipped because they need a PostgreSQL server. |
| Outside check | 16 of 16. An earlier run missed one short order stage while an installation was slowing the disk. |
| Real client | Claude Code refused the peanut dish, previewed without ordering, and placed one order after a yes. |
| Practice tasks | 15 of 15, the last four with Claude Sonnet. |
| Live conversations | 23 of 23 messages in 15 conversations with Claude Sonnet. |
| Web workspace | `npm ci`, the build and 3 tests passed. In a browser: demo sign-in, visible steps, cart, approval, live tracking, reload, "my usual", a double click on yes that made one order, cancellation, account creation, a wrong password, sign-in, sign-out, HTML shown as text, and a phone-sized screen. |
| History scan | A pattern search of all 387 file versions found no real key, token or password and no private file. All database addresses in it are invented. Author and commit dates agree to within an hour on every commit. |

**Open**

- The public `main` is 11 commits older than the rehearsed revision, so nobody else can reproduce this result yet.
- There is no deployment. HTTPS, a visit without an account, the wait after an idle period, and streaming through a proxy are unverified.
- The history scan was a script written for this rehearsal, not a dedicated scanner such as Gitleaks.
- `npm audit` reports 3 low-severity advisories below `@ant-design/x`. The only fix offered is an older major version of that package.
- The free model planned for the deployment has not been evaluated.
- Changes to the web workspace after `b9712a1` need their own walkthrough.
- The archive was not downloaded again. Its link answers, and the local files match the published fingerprints.
- Owner review is not recorded.
