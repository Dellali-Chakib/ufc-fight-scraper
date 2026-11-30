# UFC Fight Scraper

Collect UFC athlete profiles and fight histories into matched CSV and SQLite snapshots for the Fighter Explorer and its FastAPI service. A separate collector produces the upcoming-event JSON feed.

## Features

- Athlete statistics, measurements, records, portraits, and source warnings.
- Stable fighter identities and reviewed legacy favorite aliases.
- Full-roster collection and targeted completed-event refreshes.
- Candidate validation, resumable response archives, and guarded publication.
- Offline regression tests for parsing, identity, API, and publication safeguards.

## Data and schema

Collectors read the official [UFC athlete directory](https://www.ufc.com/athletes/all), profiles, history pages, and event cards. Checked-in data may still use the legacy UFCStats format until an explicitly reviewed UFC.com bootstrap.

Published paths remain `output.csv` and `ufc_fighters.db`. Schema v2 covers identity, physical measurements, striking and grappling rates, records, history completeness, and portraits. Missing values are empty CSV cells, SQL NULL, or JSON null; zero remains a measured value. See the [schema reference](docs/schema.md) and [shared contract](scraper/contract.py).

Public endpoints (availability and freshness depend on publication):

- [Fighter CSV](https://raw.githubusercontent.com/Dellali-Chakib/ufc-fight-scraper/refs/heads/main/output.csv) — `main` branch.
- [Upcoming event JSON](https://raw.githubusercontent.com/Dellali-Chakib/ufc-fight-scraper/refs/heads/upcoming-feed/upcoming-event.json) — dedicated `upcoming-feed` branch.

## Quick start

Use Python 3.11+ from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B -m unittest discover -v
python app.py
```

The API exposes interactive documentation at `/docs`. Query the local database with `python query_fighters.py Harrison`.

To collect a candidate, run `python run_scraper.py --dry-run`. This makes live requests and writes under `candidates/`; publication requires separate validation and review. See [collection and Windows setup](docs/collection.md) and [publication and identity](docs/publication.md).

## Refresh schedule

- Completed events: daily at **13:23 UTC**, with manual review/publication controls; requires an established UFC.com baseline.
- Full roster reconciliation: manual, unscheduled.
- Upcoming card: **00:47, 06:47, 12:47, 18:47 UTC**, plus manual and relevant pull-request runs. Publication requires `PUBLISH_UPCOMING_FEED=true` and uses `upcoming-feed`.

GitHub schedules can be delayed. Source access and validation failures can prevent refreshes. See [event refresh operations](docs/event-refresh.md) for setup, follow-ups, recovery, and feed configuration.

## Testing

Tests use saved fixtures and temporary datasets; no live scrape is required:

```sh
python -B -m unittest discover -v
python -B -m unittest tests.test_upcoming -v
python validate_export.py output.csv ufc_fighters.db
```

The last command validates the local published pair. [Fixture provenance](tests/fixtures/README.md) and [historical verification notes](docs/verification-history.md) describe evidence limits. The [legacy review](docs/legacy-refresh-review.md) is historical, not current operating guidance.

Educational project. UFC data and portraits belong to their respective rights holders.
