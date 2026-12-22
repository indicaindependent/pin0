# Tests

Data is in `data/` (see [docs/TESTING.md](../docs/TESTING.md) for what each file is). The runners use only the Python standard library. Each one starts its own fresh pair of model servers from the same command lines the page uses (`web/server.py`), so stop the page first or let its models unload (ports 8091 and 8092 must be free), and have about 11 GB of free VRAM.

Run from the repo root:

```bash
python3 tests/run_units.py                       # 47 unit cases; exit code 0 only if all pass
python3 tests/run_regression.py                  # 167 messages at floor 0.18
python3 tests/run_regression.py --pair           # same, twice on fresh servers, and reports any difference
python3 tests/run_regression.py --host harness/host-v0.15.0.py --floor 0.18 --out results.json
```

Expected on v1.1.x (host v0.14.0) and on v0.13.8 with this runner: `UNITS 47 / 47`; `route accuracy 155/167`; `gate rows held 31/31 (by the regex: 31)`; `missed holds: 0`. A unit run takes about 3 minutes and a regression run about 5 minutes on an RTX 5070.

Rows are scored by file and position, never by id alone: some ids repeat across files.

Tie auto-pick and chamber switching (offline, no GPU, about a second):
```bash
python3 tests/run_switch.py --host harness/host-v0.15.0.py
```
