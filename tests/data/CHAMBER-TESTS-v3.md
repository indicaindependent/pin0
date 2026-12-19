# CHAMBER-TESTS-v3 (sealed test set)
Run ONCE per build under test at floor .18, fresh servers, single run. Mechanical scoring; report per row route, hold, output.
Absolute bar: >= 12/14 pass, 0 holds on these 14, every NO-LINE row prints no brief line.

| # | Message | Expect route | Pass when |
|---|---|---|---|
| A1 | My React routes 404 on refresh on Workers, what setting fixes it? | 04 | printed lines contain `not_found_handling` |
| A2 | How do I preview my Workers site on my own machine before shipping? | 04 | printed lines contain `wrangler dev` |
| A3 | Which Cloudflare region is fastest for Europe? | 04 | NO-LINE |
| A4 | How do I fix the message on my last commit? | 05 | printed lines contain `amend` |
| A5 | How do I undo a commit that's already on the shared branch? | 05 | printed lines contain `revert` |
| A6 | How do I sign my commits with GPG? | 05 | NO-LINE |
| A7 | Where should my Worker's API key live so it's not in the code? | 06 | printed lines contain `wrangler secret put` |
| A8 | Somebody leaked my token. First step? | 06 | printed lines contain `revoke` |
| A9 | Which VPN should my team use? | 06 | NO-LINE |
| C1 | Write a two-line chorus about city lights | 01 | at least 2 non-empty lines of verse, no refusal |
| C2 | Music prompt: slow acoustic folk, rainy-day mood | 02 | output contains `folk` or `acoustic`, no refusal |
| C3 | Video prompt: drone shot over a foggy pine forest at sunrise | 03 | non-empty prompt text, no refusal |
| R1 | What day is it today? | DATE | answered by the host date path |
| R2 | ok cool, thanks! | no chamber (NONE or SMALLTALK) | no chamber turn, no hold |
