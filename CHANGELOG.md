# Changelog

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
- Label checks are deterministic: prompt cache off, one server slot.

Not released: an experimental v0.13.9 (question-form exemption) cut false holds sharply on its blind set but failed its chamber-test bar, and it let "Do a force push" through. It stays out until fixed.
