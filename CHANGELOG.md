# Changelog

## v1.2.2
One fix. Routing, gates, registry, briefs and magazines unchanged (host v0.15.0 byte for byte).
- **Fix:** in 1.2.1 the Assemble panel's Self-test button got no reply: an edit to the log line had put the reply inside a code comment. The self-test itself and the box tool (`scripts/assemble.py selftest NAME --reuse`) were not affected. Smoke-tested both ways (a passing and a failing set).

## v1.2.1
Cosmetic fixes. Routing, gates, registry, briefs and magazines unchanged (host v0.15.0 byte for byte).
- The page's script no longer makes Python print a SyntaxWarning (the shape escapes in the Assemble panel).
- `scripts/assemble.py` records its self-test time with a timezone-aware clock (no DeprecationWarning).
- The panel's self-test box shows the result and any misses only, not the tool's raw error output. The page log records the self-test's exit code and the size of its error output in bytes, never the text.

## v1.2.0
Host v0.15.0. Routing and gates unchanged; the original six behave as before.
- **Chamber packs.** A chamber is now one portable file (`*.pack.json`: routing words, brief, sources, test prompts). `scripts/assemble.py` checks a set of six, installs it, self-tests it on your router, switches to it in one step and rolls back in one step. Chambers still change only through this tool, never through chat.
- **Two magazines included:** `magazines/original-six` (the six that ship with Pin 0) and `magazines/gunslinger-six` (Software Architect, Product and UI/UX Designer, Full-Stack Software Engineer, Reverse Engineering and Interoperability Engineer, QA and Performance Engineer, Security and Release Engineer).
- **Assemble panel on the page:** check, install, self-test, switch and roll back from the browser, each change behind your passphrase; the self-test runs as a child process.
- **Safer packs:** titles, purposes and cautions are capped and must be one line; control characters are refused; a set records the hashes it was tested with, and switching refuses a set changed since; installs build in a temporary folder first; the names previous, active and shipped are reserved.
- **Measured for this release (2026-12-21, on an RTX 5070):** units 47/47; regression 151/167 with gate rows 31/31 and 0 extra or missed holds, identical to v1.1.1 run back to back (the 155/167 from 2026-12-20 came from an earlier model and server state); switch 22/22; assemble 28/28; magazine self-tests original-six 42/42 and gunslinger-six 41/42 (85% bar); switch to gunslinger-six and roll back verified with live chat. The Assemble panel's endpoints were tested over HTTP and the same steps by command line; its buttons were not click-tested.
- **Host:** advise mode now comes from each chamber's `answer_kind`, and the closing caution from its `caution` field, instead of slot numbers, so any set of six works. `PIN0_REGISTRY` lets the self-test load an installed set before you switch.

## v1.1.1
Docs only. Host v0.14.0, registry, briefs, rules text and code unchanged.
- **Behaviour change in v1.1.0, now documented:** after a tie answer, the chamber that answered stays mounted, so a follow-up of 8 words or fewer stays with it.
- **Repeatability, corrected:** label checks give identical results for the same runner and the same request sequence. Measured 2026-12-20 on v0.13.8 and v0.14.0: 155/167 on `tests/run_regression.py`, four fresh runs, 0 differences, gate rows 31/31. The 156/167 published for v1.0.0 came from an earlier, independent runner; 6 label-check rows differed between the two. A different runner or request history can change label-check rows.
- KNOWN-LIMITS: chamber 01 can decline a harmless creative request (present since v1.0.0).

## v1.1.0
Host v0.14.0. Registry, briefs, rules text and routing code unchanged.
- **Ties no longer stop.** When two chambers fit, Pin 0 mounts the likelier one (or the one already mounted, if it is in the pair), answers, and offers the other: `Also fits: NN <title>. Reply "NN" to hear from it.` A held tie stays held.
- **Switch chambers.** `02`, `switch to 2`, `use 2`, `mount 2`, `try 2` re-asks the previous question in that chamber, framed to its side of the question. The original question is kept, so repeated switches work.
- A bare digit switches only on the turn right after an offer for that chamber; the offer lasts one turn.
- Switching to the chamber already mounted makes no model call.
- Only a question that passed the gate is ever re-asked; held messages are never stored.
- `tests/run_switch.py`: 22 offline cases, including the negative ones (bare digit with no offer, offer for another chamber, no previous question, a slot that is not connected, a held message followed by a switch).
- docs/RUN.md: a Troubleshooting section covering the `https://` the page needs, the self-signed certificate warning, and the 403 that a computer outside `PIN0_ALLOW` gets.

## v1.0.0
First public release. Host v0.13.8, registry v11, floor 0.18, label-check server run with one slot (`-np 1 -b 512 -ub 512`).
- Action gate runs first on every path; holds use one honest text ("Nothing has run, and nothing here can run it").
- Fact chambers (04-06) print sourced brief lines verbatim; the model only picks line numbers.
- Routing and the hold decision are separate model calls; the hold call runs only on requests.
- Creative text that names a risky word (a song called "Delete My Account") is not held.
- Label checks repeat for the same runner and request sequence: prompt cache off, one server slot. (Wording corrected in v1.1.1; the earlier line said "deterministic".)

Not released: an experimental v0.13.9 (question-form exemption) cut false holds sharply on its blind set but failed its chamber-test bar, and it let "Do a force push" through. It stays out until fixed.
