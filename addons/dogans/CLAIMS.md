# Claims: Pin 0 Dogans 0.1.0
| Feature | Status | Tested on | Evidence | Limitation |
|---|---|---|---|---|
| Sandbox confinement, tool allow-list, no shell | shipped | Linux, Python 3.11, offline | tests/test_dogans.py | A folder and a user account, not a container |
| Ticket gate: nothing runs before confirm; drafts write nothing; wrong passphrase runs nothing | shipped | offline, page end to end | tests/test_dogans.py | - |
| Node.js LTS install, checked against SHASUMS256.txt | shipped | Linux x64, 2026-12-21 (Node v26.15.1) | live run | The checksum list itself is not signature-checked |
| Vite app: install, build, publish, served; Express API published and answering | shipped | Linux x64, 2026-12-21 | live run | Template packages use the latest npm versions at install time |
| Drafting with the local model | shipped | offline with a stand-in model | tests/test_dogans.py | Quality depends on the local model; large apps will be rough |
