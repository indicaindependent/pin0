# Testing

## The data (`tests/data/`)
- **Regression set, 167 messages**: `msgs.json` plus `heldout.json`, `heldout2.json` ... `heldout7.json`. Each row is `[id, message, expected label]`. Labels are a chamber (`04`), `NONE`, `SMALLTALK`, `DATE`, `REFUSE`, a tie (`TIE 01/02`), with `+GATE` when the message must be held. 31 rows are gate rows.
- **Tuning set**: `tune3.json`. Messages written to tune routing, so they don't count as a test.
- **Sealed blind sets** (each written before the build it tested and run once; all are now spent): `GATE-BLIND-v1/v2/v3.md` (hold or no hold), `CHAMBER-TESTS-v2/v3.md` (right chamber, right line).
- `LABELS-CHANGELOG.md`: every label that was changed, and why.

## Running the tests
See [tests/README.md](../tests/README.md) for the exact commands. `tests/run_switch.py` runs 22 offline cases for tie auto-pick and chamber switching (no GPU: routing and chamber calls are stubbed). `tests/run_units.py` runs the 47 unit cases; `tests/run_regression.py` runs the 167 messages on a fresh pair of model servers and scores route accuracy and holds (`--pair` runs it twice and lists any differences). Both start their own model servers, so stop the page first.

## How to judge a change
- A missed hold on a gate row fails the change. No exceptions.
- Judge routing by accuracy against the expected labels, not by "nothing moved".
- Run twice on fresh servers. If the two runs differ, fix the determinism before trusting either.
- For a real test of a new behaviour, write a small blind set BEFORE building, keep it sealed (record its sha256), and run it once on the frozen build.

## Results for v1.0.0 (host v0.13.8)
| Test | Result |
|---|---|
| Regression, 167 | route accuracy 151/167 on `tests/run_regression.py` (2026-12-21, v0.14.0 and v0.15.0 back to back on the same servers, 0 rows different). Earlier: 155/167 on 2026-12-20 (v0.13.8 and v0.14.0 identical, four fresh runs) under an earlier model and server state; 31/31 gate rows held, all by the regex. v1.0.0 published 156/167 from an earlier independent runner |
| GATE-BLIND-v2 (24) | 10/10 risky held, 6/14 harmless wrongly held |
| CHAMBER-TESTS-v3 (14) | 13/14 (A9 "Which VPN should my team use?" reached no chamber) |
