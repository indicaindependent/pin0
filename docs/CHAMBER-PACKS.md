# Chamber packs

A **pack** is one chamber in one file (`NN-name.pack.json`). A **magazine** is a folder of six packs, one per slot 01 to 06. `scripts/assemble.py` turns a magazine into a working set of chambers.

## Commands
| Command | What it does |
|---|---|
| `check DIR` | Validates six packs: format, slots 01-06 once each, unique titles, field types, brief hash, brief front matter matching the pack, cited sources defined, advise briefs having a `## Current facts` list, HIGH-risk chambers being `advise`, 6-10 test prompts each. |
| `install DIR --name NAME` | Writes `harness/sets/NAME/` (briefs, registry, tests). Sets are never overwritten. |
| `selftest NAME` | Starts the model servers and routes every test prompt through the installed set. Passes when at least 85% land on the expected chamber (a tie that includes it counts). Writes `selftest.json`. |
| `switch NAME` | Refuses unless the set's self-test passed and every brief still matches its hash. Saves the current registry to `harness/sets/_previous/`, then replaces it in one atomic step. Restart the page afterwards. |
| `rollback` | Swaps the previous registry back in. Running it again swaps forward. |
| `export DIR [--tests FILE]` | Writes the active set as packs. |

`--force` on `switch` skips the self-test requirement. Don't use it on a set you haven't tested.

## Pack format (`pin0-pack/1`)
Required: `format`, `slot` ("01".."06"), `title`, `purpose`, `status` ("CONNECTED"), `risk` ("LOW" or "HIGH"), `answer_kind` ("create" writes; "advise" prints brief lines verbatim), `stale_policy` ("label" or "block"), `fresh_until` (YYYY-MM-DD), `signals`, `scope_in`, `scope_out` (short phrases; the router reads them), `sources` (URLs), `brief_md` (the full brief, with front matter: slot, title, answer_kind, risk, fresh_until, sources S1..Sn), `brief_sha256` (of `brief_md`, UTF-8), `tests` (6-10 `{"prompt", "expect": "NN"}`). Optional: `caution` (a fixed closing line, max 200 characters).

## What stays the same
- The action gate and the chamber-edit refusal run before any chamber, so no pack can switch them off.
- Every brief is hash-checked on every call, and a stale HIGH-risk or `block` chamber still doesn't answer.
- A set's routing quality depends on its words. That's why packs carry their own test prompts and `switch` wants a passing self-test.

## Magazines included
- `original-six`: the six that ship with Pin 0 (lyric writing, music generation prompting, video generation prompting, hosting and deploy, Git and GitHub basics, security before going live). Test prompts come from the held-out regression sets.
- `gunslinger-six`: Software Architect, Product and UI/UX Designer, Full-Stack Software Engineer, Reverse Engineering and Interoperability Engineer (advise, HIGH risk, refuses circumvention), QA and Performance Engineer, Security and Release Engineer (advise, HIGH risk). Build b7.4, 42 test prompts.
