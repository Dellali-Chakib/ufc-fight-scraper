## Run locally

Use Python 3.11+ on Linux, macOS or Windows from the scraper repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m scraper.diagnostic
python run_scraper.py
```

For native Windows, keep both the working copy (including SQLite and candidates)
and a separate virtual environment on the Windows filesystem. Do not reuse a WSL
`.venv`. In PowerShell, from that Windows working copy:

```powershell
py -3.12 -m venv "$env:USERPROFILE\venvs\ufc-fight-scraper"
$python = "$env:USERPROFILE\venvs\ufc-fight-scraper\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -m unittest discover -v
& $python -m scraper.diagnostic
& $python -u run_scraper.py --dry-run --pace 2 --budget 21600
```

Environment activation is optional. Use an unused environment path at setup.
Each directory page and athlete prints progress. Windows access must pass the
diagnostic using the same Requests client; WSL and hosted runners can have
different access results. Avoid SQLite through `\\wsl.localhost\...`: Windows
read-only queries against that share have returned `database is locked`.

The default command (also available as `--dry-run`) collects a full candidate in a new local directory under `candidates/` and prints its path. A successful directory contains `report.json`, `output.csv` and `ufc_fighters.db`. A failed attempt records its reason and progress in `collection-failure.json` and the stage's `failure-report.json`. Partial files have no validated manifest. The diagnostic requests one directory page, Kayla Harrison's profile and, when available, her portrait headers. It follows at most five image redirects, checking each destination against the approved HTTPS UFC hosts, and requires final HTTP 200 with an image Content-Type. Image failure does not fail profile collection.

Collection retains compressed response bodies and retrieval metadata under the
stage's `responses/` directory. `collected-profiles.json` is diagnostic evidence,
not a validated export. Reports distinguish collected URLs from distinct node
identities (with canonical-URL fallback when no node ID is supplied), list
duplicate identities and conflicting fields, and report shared name/DOB groups
for review. Duplicate identities are not automatically merged or skipped; the
existing identity and publication gates still apply. `collected_field_coverage`
describes the collected subset, while `coverage` requires a validated candidate.

Resume explicitly with `--resume PRIOR_CANDIDATE` (or its `responses` directory).
Each cached entry must have a matching approved URL, HTTP 200, HTML MIME type,
intact SHA-256 body, recognizable structure and a timezone-aware source-fetch
timestamp within `--cache-age HOURS` (default 24). Raw HTML goes through the
current parser; saved rows and progress counts never establish completeness.
Directory discovery follows the entire pager chain, including its terminal page.

```powershell
$python = "$env:USERPROFILE\venvs\ufc-fight-scraper\Scripts\python.exe"
& $python -u run_scraper.py --dry-run --resume 'candidates\PRIOR_CANDIDATE' --workers 4 --pace 1 --cache-age 24 --budget 21600
& $python -u run_scraper.py --dry-run --refresh-cache --workers 4 --pace 1 --budget 21600
& $python -u run_scraper.py --dry-run --resume 'candidates\PRIOR_CANDIDATE' --refresh-url 'https://www.ufc.com/athlete/kayla-harrison' --pace 1
```

Every invocation creates a new candidate. `resume-sources.json` retains the prior
archive paths across repeated resumes. `--refresh-cache` ignores prior entries
without deleting evidence. Repeatable `--refresh-url` refreshes one resource path
and all its pagination; it also accepts the directory URL. New response versions
have separate checksum filenames. Cached reads retain original fetch dates in
`source_fetch_range` and per-URL provenance. A cached refresh is not a fresh live
observation of every athlete. Expired entries require live requests.

Four profile workers are the default. Each owns a Requests session and follows
one athlete's history sequentially. Workers bound queued tasks and in-flight
requests; `--pace` is a single shared request-start interval across workers,
redirects and retries. Four workers at `--pace 1` still start at most one live
request per second. Retry-After/backoff coordinates all workers. Access denials
and three 429s in a minute stop new activity. Workers never write exports or
publication files. The coordinator sorts profiles before identity assignment.

A refreshed first page never reuses older continuation pages. A cached/resumed
history with a gap over five minutes between adjacent source fetches stays
incomplete, with counts unknown, until a coherent athlete refresh. The same
interrupted-cohort condition prevents directory completeness and requires an
explicit directory refresh. All required pages are still collected; these
checks prevent stale pagination offsets from silently establishing counts.

Progress reports completed/total profiles, cache hits, live requests, failures,
elapsed time and an ETA from the last 40 profile-completion intervals. ETA can change when cached work
gives way to uncached fighters. Create the exact cancel file printed by the
running command (or configure `--cancel-file PATH`) to stop reliably on Windows:

```powershell
New-Item -ItemType File 'candidates\CURRENT_CANDIDATE\cancel.request'
```

Cancellation stops new work, drains bounded in-flight work, preserves archives
and checkpoints, and exits 130. Ctrl-C runs the same cleanup when delivered by
the console. Publication locking and recovery gates remain in force. Metrics
separate cache reads, parsing, network latency, aggregate worker pacing/backoff
waits, response writes and report writes; concurrent sums can exceed wall time.
Few-minute cached or selective refreshes depend on parsing cost and how many
pages remain fresh. A cold full historical build has a request-rate lower bound
and is not promised to take a few minutes.

Worker-local Requests sessions use the user agent `CS571-FighterExplorer/2.0 (+https://github.com/Dellali-Chakib/ufc-fight-scraper)`. The default shared request-start interval is half a second. Use `--pace SECONDS`, `--budget SECONDS` (full reconciliation default 18000; daily event workflow 5400) and `--directory-limit PAGES` (default 1000). An athlete history has a 100-page safety limit. The client uses 5-second connect and 20-second read timeouts, bounded retries for transient errors and coordinated Retry-After delays within its remaining budget. It follows up to five redirects on approved HTTPS UFC hosts. Permanent denials stop collection. Both page types require recognizable source structure.

