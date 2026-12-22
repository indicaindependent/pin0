# Add or replace a chamber

A chamber is two things: an entry in `harness/registry-v11.json` and a brief in `harness/briefs/`. The host reads both at start-up; restart the page after any change.

## 1. Write the brief
Copy an existing brief (`harness/briefs/05-v2.md` for an advise chamber, `01.md` for a create chamber) and edit:
```
---
slot: "07"
title: Your chamber title
answer_kind: advise          # advise = quote lines; create = write freely
risk: LOW
researched: 2027-01-05
fresh_until: 2027-04-05      # after this date the chamber stops answering
sources:
  S1: https://real.page/you/opened
commands:                    # advise only: every command a fact line may contain, with its source
  - "some-tool run: S1"
---
## Current facts
- One fact per line, short enough to quote alone, ending with its source tag. [S1]
```
Rules that keep it honest:
- Every fact line ends with `[S#]`, and every source is a page you actually opened.
- A procedure is ONE line ("1. ... 2. ... 3. ..."), because advise chambers print whole lines.
- No prices or version numbers you didn't read on the source page that day.

## 2. Register it
Add an object to `chambers` in the registry: `slot`, `status: "CONNECTED"`, `title`, `purpose` (one sentence, plus "Nearest not-this:" to steer routing away from look-alikes), `signals` (words that point here), `scope_in`, `scope_out` (words that point away), `risk`, `stale_policy`, `owner_class: "SELF"`, `endpoint: "host-dispatch"`, `fresh_until` (same as the brief), `sources`, `brief_path`, and `brief_sha256`:
```bash
sha256sum harness/briefs/07.md
```
The hash must match exactly, or the chamber refuses to answer ("brief mismatch"). Re-pin it after every edit.

## 3. Advise chambers: set answer_kind
Set `answer_kind` to `advise` in the chamber's registry entry and in its brief's front matter. Advise chambers print brief lines verbatim; `create` chambers write. An optional `caution` field adds a fixed closing line. (Before v1.2.0 this was a list of slot numbers in the host.)

Easier: write the chamber as a pack and use `scripts/assemble.py` ([CHAMBER-PACKS.md](CHAMBER-PACKS.md)).

## 4. Test before you trust it
- Run the regression set ([TESTING.md](TESTING.md)) before and after. Routing for the other chambers will move a little; check that no gate row lost its hold.
- Write 10-20 messages you expect to land in the new chamber and 5 that should not, run them, and keep them as your own test file.

## Keep briefs fresh
The example briefs were researched in December 2026, and four of them expire on 2027-01-17. When a brief expires, re-check every fact against its sources, update `researched` and `fresh_until`, and re-pin the hash.
