## Verification limits

The fixtures contain excerpts of genuine archived HTML with individual source and retrieval timestamps in [the fixture manifest](../tests/fixtures/README.md). Tests also modify copies to exercise future dates, draws, no contests, malformed markup and rollback faults. Archives are offline test inputs only.

On 2026-11-24 ordinary local HTTPS probes returned 403 for the live directory, eight athlete pages and three archived portrait URLs. No live roster or full migration count was established. Two archived directory captures contained 22 distinct profiles in total. Eight archived first-page athlete samples yielded four legacy identity matches and four new identities, six hero portraits, five headshots and zero explicit stances. Four samples still linked to another history page. GitHub-hosted runner access and full roster coverage require separate verification.

On 2026-11-25 native Windows Python 3.12.0 with Requests 2.32.4 and the
configured scraper User-Agent passed the live directory/profile diagnostic
(11 directory profiles; Kayla Harrison, source ID 136296). The optional portrait
probe reported HTTP 301. All 22 tests passed on Windows and WSL. A full dry-run
attempt at two-second pacing completed 296 directory pages with 3,241 unique
URLs, then stopped after 385 successful profiles: Brendon Marotte's HTTP-200
profile supplied the unsupported record `11-2- (W-L-D)`. Validation was retained;
no candidate CSV/database or final field-coverage report was produced, and no
publication or bootstrap occurred. Local evidence is saved under
`candidates/windows-verification/`. This Windows result does not establish
GitHub-hosted runner access.

