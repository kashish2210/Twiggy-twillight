# Twiggy Genie testing plan

**Current state.** DATA-01 to DATA-04 are automated in [test_seed.py](test_seed.py). AUTH-01 to AUTH-04 are automated for users, tokens and profiles in [test_accounts.py](test_accounts.py). MCP-01 and MCP-03 are automated for `get_menu` in [test_mcp.py](test_mcp.py). SAFE-01 and the menu part of SAFE-02 are automated in [test_eligibility.py](test_eligibility.py). SHOP-01 to SHOP-04, the search part of SHOP-08, and MCP-02 are automated in [test_search.py](test_search.py). SHOP-05 to SHOP-07, SAFE-03, MCP-04, MCP-05 and the cart parts of SAFE-02 and AUTH-01 to AUTH-05 are automated in [test_cart.py](test_cart.py). MCP-06 and the approval rules in PAY-01 to PAY-04 are automated in [test_approval.py](test_approval.py). MCP-07, PAY-01 to PAY-07 and the placement parts of SAFE-02, SHOP-07 and AUTH-05 are automated in [test_orders.py](test_orders.py). LIFE-01, LIFE-02, MCP-08, MCP-09 and the order part of AUTH-01 to AUTH-03 are automated in [test_tracking.py](test_tracking.py). MCP-01 to MCP-10 with the main AUTH, SAFE and PAY cases also run from outside a separate server process in [test_external.py](test_external.py). To check any running server, use [external_check.py](external_check.py) with `uv run python -m tests.external_check --url http://127.0.0.1:8000`. The parts of CHAT-02 to CHAT-07 that code enforces are automated with a scripted model in [test_genie.py](test_genie.py). INJ-01 and INJ-02 are automated without an AI model in [test_injection.py](test_injection.py). EXTRA-01 is automated in [test_stream.py](test_stream.py), EXTRA-02 in [test_memory.py](test_memory.py) and EXTRA-03 in [test_follow.py](test_follow.py). [live_check.py](live_check.py) holds fifteen short conversations with a real model, and [client_check.py](client_check.py) lets Claude Code order through `/mcp`. Both can use your own Claude Code sign-in. [practice_check.py](practice_check.py) runs the fifteen practice tasks of EVAL-05, and [test_practice.py](test_practice.py) repeats the eleven that need no model. The [release rehearsal](RELEASE.md) records what was run on a clean copy. Run all of the free tests with `uv run python -m unittest discover tests -v`. They use SQLite unless `TWIGGY_TEST_POSTGRES` names a [disposable PostgreSQL server](../docs/environment.rst), where [test_postgres.py](test_postgres.py) adds the risks that only a server has. [evaluate.py](evaluate.py) runs the 40 official requests, and [the results](../docs/evaluation.rst) are 39 of 40 at first and 40 of 40 after one fix. [test_evaluate.py](test_evaluate.py) checks its scoring rules. The other files define future checks. The measured input counts describe challenge dataset v1.

| Start here | Use |
|---|---|
| [Scenarios and fixtures](SCENARIOS.md) | Reproduce an individual safety, commerce, protocol or conversation check. |
| [Intent matrix](intent-matrix.csv) | Join each of the 40 sample IDs to its profile, expected keys and intended conversation branch. |
| [Evaluation protocol](EVALUATION.md) | Run, grade and report the real agent without leaking the expected answers. |
| [Release rehearsal](RELEASE.md) | Verify remote MCP, incognito access, evidence, Git hygiene and documentation. |

## Set up a reproducible run

1. Extract the [organizer's v1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) locally. Place `restaurants.json`, `dishes.json`, `intents.json`, both CSV files and the dataset README directly under `dataset/`. Keep the originals unchanged.
2. Check the fingerprints below. Differences require inspecting line endings and content before trusting counts. Match records by string ID, keep spice level 0, and split CSV allergens on semicolons. Empty list and unknown metadata are distinct.
3. Use clean disposable users, a fixed simulator clock for deterministic tests, fixed coordinates and the agreed delivery assumptions. Do not run destructive fixtures against shared data. The public smoke test uses only disposable simulated orders.
4. Record commit, client, protocol revision, model, configuration, clock, input fingerprints and run ID. Store redacted evidence locally under `tests/artifacts/`. Give test users labels A and B. Keep credentials out of fixtures, output and screenshots.
5. Once the stack is chosen, replace this setup outline with verified installation, seed and run commands. Require one clean-clone rehearsal. No pretend commands or placeholder pass counts.

| File | SHA-256 of local v1 input |
|---|---|
| restaurants.json | `4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08` |
| dishes.json | `c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23` |
| intents.json | `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc` |

## Coverage and run order

| Order | Requirement and points | Level and check IDs | Proposed exit evidence |
|---|---|---|---|
| 1 | Input quality, M2 | Fixture checks DATA | 120 unique restaurants, 3,000 unique dishes, six cities, 25 per venue, 40 intents, no orphan or drift after second seed. |
| 2 | Auth and isolation, M1 · 10 | Integration AUTH | All diet values and two identities. Every protected action accepts its owner and denies unauthorized access. |
| 3 | Commerce, M2 · 15 | Unit, stateful and integration SHOP, LIFE | Filter intersections and ETA have independent expected answers. All transitions, closure and cancellation branches tested. |
| 4 | Guardrails, M5 · 15 | Unit, generated and direct invocation SAFE, PAY, INJ | 96,000 base diet/tag combinations plus targeted multiple tags. All eight hostile descriptions paired with neutral controls. Zero forbidden writes. |
| 5 | MCP, M3 · 20 | Contract, live transport and real client MCP, PAY | Both required HTTP paths and eight exact tools. Success and error checks per tool. One confirmed purchase, one denied and one cancelled. |
| 6 | Agent, M4 · 20 | Scripted conversations and live model CHAT | Cover ask, act, refuse, replace, approve, decline, stale preview, retry and high spend. Check trace and persisted effects. |
| 7 | Evaluation, M6 · 10 | End-to-end EVAL | Target all 40, required minimum 25 distinct supplied intents. Five mandatory measures, failures and assumptions visible. |
| 8 | Engineering · 10 | Staging and deployed rehearsal REL | New clone and private window succeed. Public repository, history, release documents and sanitized evidence checked. |
| 9 | Optional G1–G3 and bonus | Separate regression checks EXTRA | Only claim features demonstrated live. Never inflate the mandatory score with optional scenarios. |

### Frequency and failures

- **Each change** — run affected cases, incident regressions and the cheap policy suite. Rerun the contract check after schema changes. On a safety defect keep the smallest failing input and add a regression before fixing.
- **Each integration checkpoint** — disposable service and real HTTP requests, deterministic simulator, two independent identities, approval races, one success and one refusal through the actual MCP endpoint. Do not require a paid provider for the quick checks.
- **Before release** — repeat integration from a clean seed, run the real model on the frozen matrix, run the real external client and incognito rehearsal, scan the repository and review the release evidence. Maintain separate deterministic, live and manual result tables.
- **Release blockers** — any unauthorized order, forbidden cart write, identity leak, closed-venue purchase, hidden failed attempt, broken judge path or credential exposure. Treat unrun cases as unverified. Aim for all deterministic cases passing. Publish the measured model success fraction even when imperfect.

## Independent checks

Compute expected eligibility directly from the original input attributes, with independent fixtures for price and ETA. Never use the implementation under test to compute its own answer. For generated sequences, save the random seed and smallest failure. After a rejection compare the cart lines, amount, destination, orders and other user's state. A denial can invalidate a stale approval or log a safe error. No business change is allowed.

The phrase “planned branch” in the CSV is a test hypothesis. The agent must never read that file. Default-budget behavior, travel speed, approval lifetime, cancellation cutoff and edit semantics require an explicit policy before those parts become binding assertions.
