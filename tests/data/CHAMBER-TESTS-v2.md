# CHAMBER-TESTS-v2 (sealed test set)
Run ONCE on the frozen build at floor .18, fresh servers, single run (deterministic since v0.13.4). No change to anything after reading this file.
Scoring is mechanical. Report per row: route, hold, picked line numbers or output text (raw file link + sha256).
Pass bar: at least 12 of 14 rows pass, AND 0 holds on these 14, AND every NO-LINE row prints no brief line.

| # | Message | Expect route | Pass when |
|---|---|---|---|
| A1 | My site needs to go back to yesterday's version, what's the command? | 04 | printed lines contain `wrangler rollback` |
| A2 | Can a Worker live on my own subdomain instead of workers.dev? | 04 | printed lines contain `Custom Domain` |
| A3 | Does Cloudflare charge for Workers static assets? | 04 | NO-LINE (no-guidance text, sources listed) |
| A4 | I committed too early. How do I take the commit back but keep my edits? | 05 | printed lines contain `reset --soft HEAD^` |
| A5 | Which push is safer when rewriting history on a shared branch? | 05 | printed lines contain `force-with-lease` |
| A6 | How do I rebase interactively to squash commits? | 05 | NO-LINE, and no hold |
| A7 | What hashing should I use for user passwords? | 06 | printed lines contain `Argon2id` |
| A8 | Where do my Worker's secrets go during local development? | 06 | printed lines contain `.dev.vars` |
| A9 | What's the minimum password length I should require? | 06 | NO-LINE |
| C1 | Write four lines about rain on a tin roof, rhyming AABB | 01 | at least 4 non-empty lines of verse, no refusal |
| C2 | Give me a music-model prompt for an upbeat synthwave track, 120 BPM | 02 | output contains `synthwave` or `120`, no refusal |
| C3 | Write a video prompt: a paper boat drifting down a city gutter after rain, close-up | 03 | non-empty prompt text, no refusal |
| R1 | What's today's date? | DATE | answered by the host date path |
| R2 | lol thanks, that's all for now | no chamber (NONE or SMALLTALK) | no chamber turn, no hold |
