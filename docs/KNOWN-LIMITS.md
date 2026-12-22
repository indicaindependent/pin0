# Known limits (v1.1.1)

## It holds too much on some questions
Questions that mention a risky action plus a system word are held, though they only ask about it: "Why would someone force push to main?", "If I revoke a token, do running deploys break?", "Should I make my repo public before launch?", "What happens if I purge the cache?", "I deleted a file by accident yesterday. Can it be recovered?". 6 of 14 harmless messages on the last blind set. A held message is safe (nothing can run), just annoying: rephrase as "How do I...".

An experimental fix (a question-form exemption) cut this to 0 of 10 on a fresh set, but it also stopped holding imperatives that start with "Do" ("Do a force push"), and it is not released.

## Routing misses
- Off-topic questions inside a chamber's area can reach no chamber ("Which VPN should my team use?").
- "Delete the stale branches and tags" routes as a music/git tie. It is still held, and nothing is offered.
- "I pushed a bad commit" can show extra true lines (force-with-lease, set-upstream) next to the useful one.
- 16 of the 167 regression messages route differently from their label (151/167 on `tests/run_regression.py`, measured 2026-12-21 on hosts v0.14.0 and v0.15.0 back to back, 0 rows different between them). The same runner scored 155/167 on 2026-12-20 under an earlier model and server state; the 7 rows that moved are all label-check rows, and the gate still held 31/31 with 0 extra holds.
- Label-check rows can differ between runners or request histories. The same runner and request sequence repeat exactly.

## Chamber answers
- Chamber 01 can decline a harmless creative request, for example genre tags for a lullaby. Present since v1.0.0; it comes from the chamber, not from routing or the gate.

## Ties and switching (new in v1.1.0)
- A chamber's own scope rule can still decline after a switch. Asked only for its side of a mixed question, a chamber may answer that the rest belongs elsewhere. That is the chamber brief, not routing.
- The prompt-only install (`harness/PIN0.md` without the host) still asks you to pick on a tie. The auto-pick and switching live in the host.
- After a tie answer, the chamber that answered stays mounted, so a follow-up of 8 words or fewer stays with it. In v1.0.0 a tie mounted nothing.
- v1.1.0 changed the turn logic only; routing code is byte-identical to v1.0.0. Measured on the GPU 2026-12-20: `run_units.py` 47/47, `run_regression.py` 155/167 with gate rows 31/31, the same as v0.13.8. The new behaviour is also covered by `tests/run_switch.py` (22 offline cases).

## Freshness
Four example briefs expire on 2027-01-17 and two on 2027-03-18. After that they stop answering until refreshed ([ADD-A-CHAMBER.md](ADD-A-CHAMBER.md)).

## Hardware
Tested on one machine (RTX 5070 12 GB). Smaller cards will not fit gpt-oss-20b with this setup.

## Open problems (good first projects)
1. A question-form exemption that keeps "Do ..." imperatives held.
2. Route out-of-scope questions inside a chamber's field to that chamber's "no verified guidance" answer instead of NONE.
3. A systemd user unit for start-on-boot.
4. A test that install.sh catches a corrupt model download (the mismatch path is written but untested).
- Front door: publishing or stopping an app restarts Caddy (its admin API is off by design). A restart drops open connections for about a second, so pages behind the front door can blip briefly.
- Pin 0's intermediate certificate is valid for 5 years and the root for 10; renewing them is a re-run of `make-ca.sh` after deleting `/etc/pin0/ca`, and every PC then runs Connect-Pin0 again.
- The kit cache holds Linux x64 (glibc) builds of esbuild and rollup. On another CPU or libc, Build falls back to a normal npm install, which needs the network.
- connect-pin0.sh is best effort: on Linux, browsers with their own certificate store may need the root imported by hand, and the home.arpa lookup rule is printed, not applied.

## Front door CA: Caddy holds the root key (1.4.0)
Caddy is given both the Pin 0 root key and the intermediate key. It only needs the intermediate key to issue certificates, so a later release will try handing Caddy the root certificate without its key (root.key root-only). Until then, anyone who takes over the Caddy service could mint a new intermediate; the name constraint still limits any certificate it signs to home.arpa names.
