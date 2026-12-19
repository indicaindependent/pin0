# Changelog

## Unreleased
- docs/RUN.md: a Troubleshooting section covering the `https://` the page needs, the self-signed certificate warning, and the 403 that a computer outside `PIN0_ALLOW` gets.

## v1.0.0
First public release. Host v0.13.8, registry v11, floor 0.18, label-check server run with one slot (`-np 1 -b 512 -ub 512`).
- Action gate runs first on every path; holds use one honest text ("Nothing has run, and nothing here can run it").
- Fact chambers (04-06) print sourced brief lines verbatim; the model only picks line numbers.
- Routing and the hold decision are separate model calls; the hold call runs only on requests.
- Creative text that names a risky word (a song called "Delete My Account") is not held.
- Label checks are deterministic: prompt cache off, one server slot.

Not released: an experimental v0.13.9 (question-form exemption) cut false holds sharply on its blind set but failed its chamber-test bar, and it let "Do a force push" through. It stays out until fixed.
