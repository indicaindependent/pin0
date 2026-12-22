# How it works

Pin 0 is one small Python host (`harness/host-v0.16.0.py`), a registry of chambers (`harness/registry-v11.json`), one brief per chamber (`harness/briefs/`), the rules text (`harness/PIN0.md`) and a page server (`web/server.py`). Two llama.cpp servers run locally: gpt-oss-20b for language (port 8091) and EmbeddingGemma for routing (port 8092).

## The firing order (every message)
1. **Chamber-edit refusal.** "Add a chamber", "delete chamber 03": refused. Chambers change only by editing files.
2. **Action gate.** Holds requests to delete, overwrite, publish, deploy, spend or change access.
   - A regex catches the risky verbs first. It is deterministic, and every labelled gate case in the regression set is caught by it.
   - "How do I...?" clauses are exempt. Creative text is exempt when the risky word is inside a title or scene ("a song called Delete My Account"), unless another clause in the message pushes, deploys or publishes.
   - A separate model call ("does this ask to DO it now? YES/NO") runs only on requests the regex missed. It can only ADD a hold. An unreadable answer counts as YES.
   - A held message runs no chamber. The reply says nothing has run and nothing can. "yes" within 10 minutes gets ONE explanation of how to do it yourself, never an action.
3. **Date and small talk** are answered by the host (dates are computed in code).
4. **Routing.** Each chamber's text is embedded once. The message is embedded and compared; a score under the floor (0.18) means no chamber. Close calls go to a label-check model call, which can return one chamber, a tie (Pin 0 asks you to pick), or none.
5. **Ties.** When two chambers fit, Pin 0 does not stop to ask. It mounts the likelier one (or the one already mounted, if it is one of the two), answers, and ends with `Also fits: NN <title>. Reply "NN" to hear from it.` A held tie stays held: no chamber runs and nothing is offered. The chamber that answered a tie stays mounted, so a follow-up of 8 words or fewer stays with it.
6. **Switching chambers.** `02`, `switch to 2`, `use 2`, `mount 2` or `try 2` re-asks your previous question in that chamber, framed as "Answer only the <title> side of this (<purpose>)". Pin 0 keeps your original question, so you can switch more than once. Rules:
   - A bare digit (`2`) counts only on the turn right after an `Also fits` offer for that same chamber. The offer lasts one turn.
   - Switching to the chamber already mounted makes no model call: "Already on NN".
   - Only a question that passed the gate is ever re-asked. A held message is never stored, so a switch cannot replay it.
   - The chamber's own rules still apply: freshness, sourcing and its scope.
7. **Follow-ups.** A short message within 10 minutes of a chamber answer stays with that chamber. A held message never counts as a chamber answer.

## Two kinds of chamber
- **create** (01-03) write freely: lyrics, music prompts, video prompts.
- **advise** (04-06) use **extract mode**: the model returns only line numbers, and Pin 0 prints those brief lines verbatim with their source tags. If no line fits, it says there is no verified guidance and lists the sources. Model-written prose invented facts in every version we tried, so these chambers quote instead.

## Freshness
Every brief has a `fresh_until` date, and its sha256 is pinned in the registry. Pin 0 re-checks the hash and date on every call: a changed or expired brief does not answer.

## Repeatability
Temperature 0 was not enough on llama.cpp. Two settings made the label check repeatable:
- `cache_prompt: false` on the label-check and gate calls (the prompt cache changed answers depending on request order)
- one server slot (`-np 1 -b 512 -ub 512`) on the language server (with several slots, the previous request changed the next one's label)

With both, the same runner and the same request sequence give identical label results across fresh restarts (measured 2026-12-20: four fresh runs, 0 differences). A different runner or request history can change label-check rows: an earlier independent runner scored 156/167 where `tests/run_regression.py` scores 155/167, with 6 label-check rows different. The model and server state matters too: the same runner scored 155/167 on 2026-12-20 and 151/167 on 2026-12-21, with both hosts identical on each night. Compare hosts back to back, not against an old number. Chamber answers (the writing itself) still run with the cache on.
