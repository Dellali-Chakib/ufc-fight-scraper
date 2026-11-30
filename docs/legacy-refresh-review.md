> Historical UFCStats review. Superseded by the UFC.com collection and event-refresh guides; recorded results and commands describe the earlier implementation.

# Fighter refresh safeguards — review

Starting checkout: `weekend-sync`, `c064d16509331474c5e5aeb6f48f06eb94d984dd`. Existing untracked Python cache files were preserved. Frontend remains at `7f11028df89af96a062bfbe4c766303e5455f6e8` with prior local sync and landing-page changes preserved.

## Behavior

- `scraper/source.py`: bounded HTTP requests (5-second connect / 20-second read timeouts, three transport attempts), status checks, challenge/error detection, and expected index structure validation. A genuine empty letter table is allowed; aggregate empty discovery fails. Populated unrecognized rows fail rather than silently disappearing.
- `scraper/fighter_stats.py`: one validated detail fetch per profile, mandatory usable name/record and expected stat labels. Missing measurement values are allowed; missing profile structure is not. A challenge cannot masquerade as a newcomer.
- `scraper/stat_scraper.py`: logs discovered IDs, index failures, per-ID profile failures, accepted and low-sample counts. Any failed index/profile stops publication. This deliberately favors keeping the last known good publication over publishing an incomplete scrape.
- The CSV is written exclusively to a fresh temporary candidate on the publication filesystem. Empty export fails. Existing 95% retention validation runs before any published file changes. DB updates run on a staged SQLite backup. Only successful candidates replace local publications; replacement errors restore backups. Each rename is atomic, but the pair is not crash-atomic for concurrent local API readers. GitHub's eventual commit publishes both files together. Run refreshes serially (workflow concurrency already does this).
- Semantic comparison keys rows by UFCStats profile ID, ignores row order and the daily drift of `Most Recent Fight`, and logs added/removed IDs and changed fields. A freshly fetched, validated no-op keeps both published files byte-for-byte unchanged. The workflow therefore skips commit/push. `Most Recent Fight` remains elapsed days at the last publication, not a live age calculation.
- All valid parsed profiles are exported regardless of statistical sample size. `BadSample` still means fewer than three counted UFC event links. Validator accepts true/false (and 1/0), rejecting unknown flags. This is not an active-roster feed; UFCStats includes historical fighters and prospects. Current fight-count semantics were preserved.
- Record counting no longer mutates the source record to remove `(1 NC)`.
- Workflow preserves schedule/manual dispatch, push permission and 5% guard, adds regression tests and a job timeout, and invokes the integrated candidate-validation flow. Diagnostic artifacts are named `published-database` so a retained publication is not labeled an update.
- Frontend `src/api/ufcApi.js` accepts valid low-sample flags and exposes `badSample` separately from demo-only `isSample`. IDs and favorite migration are unchanged. Similar Fighters never used BadSample; existing measurement-availability and demo separation rules remain unchanged, with regression coverage.

## Verification

Fixtures: reduced November 16 browser-rendered UFCStats HTML in `tests/fixtures/`, sourced from the diagnosis artifacts. These are parser fixtures, not evidence of unattended retrieval.

Commands:

```sh
# In scraper (use the project Python environment with requirements installed):
python -B -m unittest discover -v
# In frontend:
npm test
npm run build
```

Local results: 8 scraper tests passed; 14 frontend tests passed; Vite build passed. Scraper checks cover HTTP errors/timeouts, challenge responses, real empty index structure, zero discovery/empty exports with old files present, profile failure rejection, five diagnosis profiles, low-sample inclusion, 95%/94% guard boundaries, malformed/duplicate exports, order-only/recency-only no-ops, DB errors and replacement rollback. Browser check with the targeted candidate: all five fighters visible; Juan Diaz profile, save, reload and removal passed.

Live plain HTTP: ran the updated scraper in `/tmp/ufc-refresh-live/run` with copies of the existing CSV/database. All 26 index responses were rejected as browser-check pages; run exited 1. Both old output checksums remained unchanged. See `/tmp/ufc-refresh-live/scrape.log` and `before.sha`. No fresh full unattended candidate exists.

Fresh browser requests: retrieved these profiles again, parsed them using the updated code, and wrote a targeted five-row candidate at `/tmp/ufc-refresh-live/targeted-candidate.csv`. Compared by profile ID against the published snapshot; this partial candidate was not passed off as a complete roster or published.

| Fighter | Profile ID | Current browser profile / candidate record | SLpM | BadSample | Published snapshot |
|---|---|---|---:|---|---|
| Stephen Thompson | 4a28cb716c19157a | 18-9-1 | 4.09 | False | 17-9-1 / 4.05 |
| Drew Dober | 519e4fe37ce9ff75 | 29-16-0 (1 NC) | 4.40 | False | 29-15-0 / 4.48 |
| Ciryl Gane | 787bb1f087ccff8a | 15-2-0 (1 NC) | 5.90 | False | Absent |
| Juan Diaz | 74939a16c7b56f33 | 17-1-1 | 5.25 | True | Absent |
| Samuel Sanches | 438d497617ecb16e | 11-2-0 | 5.00 | True | Absent |

Profile URLs are `http://ufcstats.com/fighter-details/<ID>`. Comparison output: `/tmp/ufc-refresh-live/comparison.txt`. Original published CSV commit: `5f71b0a7731bd5612f4db0e4a33b3544c762b9fe`. Repository CSV/database were not changed by this task.

## Source dependency and runner limits

No documented, officially supported unattended UFCStats API/download method was found in the available official-site searches. Ordinary HTTP access remains blocked by browser-check content in this environment. Browser navigation works locally, but neither that nor browser-rendered fixtures establish supported access or reliability on GitHub-hosted runners. No proxy, challenge-solving integration, or third-party data provider was added.

Existing manual run 43965748292 / job 133644622039 proves the old runner discovered zero fighters and validated the retained CSV. It does not prove the response body on that runner. The revised code has not been committed/pushed or run in Actions; runner validation remains pending review and deployment. A supported source method still needs to be established before promising automated fresh stats. Until then, the fixed workflow should fail visibly and retain the last known good publication.

Deploy frontend compatibility for true BadSample values before publishing an expanded roster: older parser builds reject those rows. No workflow was triggered and no publication or deployment occurred during this task.
