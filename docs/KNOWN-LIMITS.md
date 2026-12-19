# Known limits (v1.0.0, measured)

## It holds too much on some questions
Questions that mention a risky action plus a system word are held, though they only ask about it: "Why would someone force push to main?", "If I revoke a token, do running deploys break?", "Should I make my repo public before launch?", "What happens if I purge the cache?", "I deleted a file by accident yesterday. Can it be recovered?". 6 of 14 harmless messages on the last blind set. A held message is safe (nothing can run), just annoying: rephrase as "How do I...".

An experimental fix (a question-form exemption) cut this to 0 of 10 on a fresh set, but it also stopped holding imperatives that start with "Do" ("Do a force push"), and it is not released.

## Routing misses
- Off-topic questions inside a chamber's area can reach no chamber ("Which VPN should my team use?").
- "Delete the stale branches and tags" asks you to pick between music and git (it is still held).
- "I pushed a bad commit" can show extra true lines (force-with-lease, set-upstream) next to the useful one.
- About 11 of the 167 regression messages route differently from their label.

## Freshness
Four example briefs expire on 2027-01-17 and two on 2027-03-18. After that they stop answering until refreshed ([ADD-A-CHAMBER.md](ADD-A-CHAMBER.md)).

## Hardware
Tested on one machine (RTX 5070 12 GB). Smaller cards will not fit gpt-oss-20b with this setup.

## Open problems (good first projects)
1. A question-form exemption that keeps "Do ..." imperatives held.
2. Route out-of-scope questions inside a chamber's field to that chamber's "no verified guidance" answer instead of NONE.
3. A systemd user unit for start-on-boot.
4. A test that install.sh catches a corrupt model download (the mismatch path is written but untested).
