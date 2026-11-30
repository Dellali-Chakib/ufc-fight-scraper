## Review and publish

Set `stage` to the successful directory printed by the collector. Inspect its report, especially discovery completeness, ambiguous matches, roster changes, field coverage and history warnings. Make any reviewed identity exceptions before rerunning collection. The first UFC.com directory supplies a new roster baseline. The 1,247 legacy CSV rows and 1,849 legacy database rows are migration evidence. An unexpectedly small first candidate or collapsed field coverage warrants investigation before bootstrap.

```sh
stage=candidates/REPLACE_WITH_REVIEWED_DIRECTORY
python validate_export.py "$stage/output.csv" "$stage/ufc_fighters.db"
python -m json.tool "$stage/report.json" | less
python run_scraper.py --publish-candidate "$stage" --bootstrap
```

Bootstrap requires a separate explicit publication of a validated candidate, including on a fresh install. Review the compatible frontend before moving any public feed. For subsequent local refreshes use `python run_scraper.py --publish` or publish an already reviewed candidate with `--publish-candidate "$stage"`. A changed baseline, alias file or candidate checksum invalidates a pending candidate. The ongoing gate requires at least 95% of prior app IDs, limits roster growth to 25%, and requires each measured field's coverage fraction to retain at least 75% of its prior value. Warning incidence is exempt from the field-coverage floor. Large changes need investigation and an explicit code/policy review. Bootstrap only applies at the source transition.

The collector stages a fresh database. Its fighters table must match the CSV by identity and every exported value. A separate identities table reserves application IDs and numeric route IDs across absences. Legacy database-only fighters do not enter the new roster unless collected.

Local candidate, publication, API refresh and recovery commands share a nonblocking file lock (`flock` on POSIX, a fixed byte-range lock on Windows), released on exit or process termination. Run writers on one operating system against a local filesystem; these locks do not establish exclusion between Windows and WSL writers on a shared path. Individual file replacements use same-filesystem renames, with write-through moves on Windows and directory fsync on POSIX. Readers opening CSV and SQLite between replacements can see different generations. A synced undo directory covers CSV, SQLite, success metadata, event state and source timestamps, including which files were initially absent. Replacement errors restore the previous generation. An interrupted publisher leaves recovery state for the next publisher or `python run_scraper.py --recover`. Dry runs stop when recovery is pending. Use the scraper as the sole local writer. Existing SQLite sidecar files require closing writers and checkpointing before replacement. Windows also requires closing all SQLite readers before replacement or recovery; a sharing failure retains the undo journal until recovery succeeds. Keep backups for rollback after a successful publication.

The last successful report is `collection-success.json`. It includes schema and parser versions, UTC collection times, directory and profile counts, history page evidence, migration decisions, additions/removals, field changes, missing counts, coverage and raw warnings. A collection with no meaningful changes advances this report while preserving the prior data files and their as-of date. Candidate hashes and published hashes are identified separately. The failure report records the most recent failure and can predate a later success.


## Identity

The first migration reads the previous CSV and SQLite locally. A unique normalized full name and explicit matching DOB can preserve a legacy app key and numeric database ID. Normalization case-folds, removes combining marks and collapses whitespace. The displayed name governs matching. The misleading URL ending in tenk-ebbott belongs to Scott Adams in the saved source.

The registry preserves existing source IDs. New athletes receive `ufc-<node number>` or, without an explicit node number, a namespaced UUID derived from their first canonical URL. Subsequent refreshes consult the registry, supporting an ordinary URL change through the node ID or corroborated identity. An athlete with no stable source ID and insufficient corroboration after a URL change needs review. Ambiguous name matches receive distinct identities and appear in the report. To confirm an exception, edit `identity-aliases.json` with a source node number (as a string) or canonical URL as key and the prior FighterID as value. Conflicting mappings and duplicate identities stop publication. Numeric IDs of absent fighters stay reserved.


## API, frontend and automation

```sh
python app.py
python query_fighters.py Harrison
```

FastAPI provides `/docs`, `GET /fighters` (optional limit and weight_class), `GET /fighters/{numeric_id}`, `GET /fighters/search/{name}` and `GET /stats/summary`. Each request opens the current SQLite file read-only and closes it on completion. On POSIX, in-flight requests can finish against the generation they opened; on Windows they must finish before replacement. The API can serve the original schema through bootstrap. `POST /update` queues the standard guarded refresh. Its response acknowledges queuing. Check success or failure metadata for the outcome.

The companion frontend must accept UFC.com athlete URLs, use the explicit FighterID and read blank BadSample with unknown/incomplete history. Older published clients may reject the entire CSV. The local frontend changes read FavoriteAliases, distinguish missing and zero, and try an override, the UFC hero/headshot, a mapped portrait and finally a silhouette. A null override suppresses all images. The displayed image determines the credit. A failed image has no bearing on a fighter's stats.

The read-only diagnostic workflow is manually dispatched. The event refresh workflow runs daily at 13:23 UTC with manual dry-run/publication controls and the shared publisher concurrency group. Full reconciliation is manual and unscheduled. Scheduled/API publication requires an established UFC.com baseline. The workflow's remote commit/push steps run only when that workflow is invoked and validation succeeds.

