# Changelog


## Pin 0 Connect for Windows (with 1.5.3)
- New Windows client installer, `Pin0-Connect-1.5.3.1.msi`: connects a Windows 10/11 PC to Pin 0 in one step from the Start menu. It fetches and checks the install's root (it must be a name-constrained Pin 0 root), asks for 16 characters of the fingerprint shown on the Pin 0 machine, trusts it, adds the home.arpa lookup rule and sets Firefox. A Disconnect entry undoes it. Built on Linux with wixl (`windows/build-msi.py`); tests in `windows/test_client.py`.
- README and docs: banner, how-it-fits diagram, three-steps diagram (dark and light), and docs/WINDOWS-CLIENT.md.
## v1.5.3
- **My Apps opens your apps.** Each app's name, its address and an **Open in new tab** button all open the app in a new tab. A published app was wrongly shown as "not published" because the list looked for the wrong field; it now reads Build's real published state. An app that is not running says so and points to Build to start it.
- **Build's Open button shows again.** The same wrong field hid the Open button for published apps on the Build page (served by the page, so no Dogans reinstall is needed).

## v1.5.2 "My Apps"
- **My Apps in the top bar.** A My Apps tab on every page lists every app you have built, with a LIVE badge, an Open button and the full address of each published app, so the address no longer only flashes in the result box. Apps that are not published link back to Build. The list refreshes every 10 seconds, so a new publish or change shows up on its own.

## v1.5.1 "Top bar"
- **One top bar on every page.** Chat and Build an app share a bar with Back and Forward, links to Chat and Build, a model light (off, loading, ready, card busy), **Mount model** and **Sign out**.
- **Mount model.** Loads Pin 0's model from any page with one click, so you never have to send a "hi" in chat first. The light follows it until it is ready.
- **Check status and reset.** When the GPU looks busy, the page checks what is really on the graphics card and tells you which case it is: a leftover copy of Pin 0's own model (press **Reset**, then it mounts the model), another program such as ComfyUI (wait the time shown and it checks again by itself), or free (press Mount model). It runs on its own when a "GPU busy" message appears. Reset only ever stops Pin 0's own model processes (same account, `llama-server` on ports 8091/8092 that this page did not start), never another program.
- **No leftover model after a switch.** When the page starts it stops any leftover copy of Pin 0's model from an earlier page, so a switch never leaves the card full.

## v1.5.0 "Real apps"
- **Build makes the actual app you describe.** Pin 0 Dogans 0.4.0: a full builder brief for Pin 0's model, a pinned offline library shelf (Phaser, three.js, Matter.js, Chart.js, d3, Howler, marked, DOMPurify, confetti, ws), saved data and live WebSockets for apps with a server, one confirm to build and publish, one automatic fix when a build fails, and a **Change it** box on every app to keep improving it by chat.
- **Build wakes the model itself.** Pin 0 loads its model only for chats and unloads it when idle, so the first Draft used to fail. The page now loads the model before Draft and Change it (same GPU check as a chat; a plain message if the GPU is busy), starts loading it when you confirm a build, and keeps it from unloading while Build is working.
- New kit cache `pin0-kit-cache-1.5.0.tgz` (release asset, checked against `KIT-CACHE.sha256`). Upgrading from 1.4.0: re-run `scripts/frontdoor/install.sh` with your flags and the new cache, then `switch.sh calla <0.4.0 venv>`; nothing changes on your PC.
- New offline test suite `tests/run_appbuilder.py` (18 checks).

## v1.4.0 "One Touch"
- **No hosts file, ever.** An answer-only DNS (`pin0-dns`, dnsmasq) answers home.arpa and every name under it with this machine's address and refuses everything else (no recursion, allowed PCs only). Windows sends only `*.home.arpa` lookups to it through one NRPT rule.
- **Pin 0's own CA, limited to home.arpa.** `make-ca.sh` makes an ECDSA root and intermediate with a critical name constraint (home.arpa only, no IP addresses); Caddy signs with it instead of its unconstrained default. Trusting it cannot vouch for any other site.
- **Connect this PC, once.** `Connect-Pin0.ps1` (made for this install: root embedded, fingerprint checked) trusts the root, adds the NRPT rule, sets Firefox to use the Windows store, and opens Pin 0. Safe to re-run; `-Remove` undoes it. First contact is `http://<this machine>/` (allowed PCs only). `connect-pin0.sh` for macOS and Linux, best effort. The page says when a PC is connected.
- **Build in three steps, one kit.** No template choice: one built-in kit (Vite + a tiny Node server). Describe it, build it (one confirm: offline install from a pinned, hash-checked npm cache, build, smoke check), publish to `https://<name>.apps.home.arpa`. Pin 0 Dogans 0.3.0.

## v1.3.0
Pin 0 with the Build add-on folded in, plus an optional front door. Chambers, gates, registry, briefs and magazines are unchanged; routing gains one check before the chambers.
- **Build an app:** the Dogans add-on (Calla) ships in `addons/dogans/` and opens from the Pin 0 page with your one Pin 0 sign-in ([docs/BUILD.md](docs/BUILD.md)). Installs, builds, publishing, deletes and model drafts still ask for your passphrase again, checked by the page.
- **Build requests go to Build (host v0.16.0):** "build me a simple pong style game app" used to land in a chamber and get refused. A request to make an app, game, site or tool now hands off to Build with your words filled in, or says Build is not set up. Video and music prompts still go to the chambers. The action gate still applies. Regression gains 6 rows (4 build requests, 2 media prompts).
- **Front door (optional):** `scripts/frontdoor/` installs Caddy with its own local certificate authority on one LAN address, allowing only the computers you name; Pin 0, Build and your apps get names under `home.arpa`. One-line undo. Your PC's one-time steps: [docs/FRONT-DOOR.md](docs/FRONT-DOOR.md).
- **Node.js install fixed in Build:** the Node.js download ships relative links (`bin/npm -> ../lib/...`), which an extra check refused, so Install Node.js could never finish. Extraction now relies on Python's `data` filter, which refuses absolute paths and links that leave the folder, and refuses outright on a Python without it.
- Carries 1.2.1 and 1.2.2: the Assemble panel's Self-test result and reply, no SyntaxWarning, timezone-aware self-test time.
- The page can run plain HTTP only on loopback behind the front door (`PIN0_PLAIN=1`); it refuses that on any other address.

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
