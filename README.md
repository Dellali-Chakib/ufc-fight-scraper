# UFC Fight Scraper

Collect UFC athlete profiles, fight histories, completed-event updates, and the upcoming card into data for the Fighter Explorer and its FastAPI service.

## Features

- UFC.com athlete statistics, measurements, records, portraits, and source warnings.
- Stable fighter identities and reviewed favorite aliases.
- Full-roster collection and targeted completed-event refreshes.
- Validated CSV/SQLite publication and a separate upcoming-event JSON feed.
- Offline regression tests for parsing, identity, API, and publication safeguards.

## Data and schema

The collectors use the official [UFC athlete directory](https://www.ufc.com/athletes/all), athlete profiles and history pages, and UFC event listings. The published files are `output.csv` and `ufc_fighters.db`; the upcoming card is published as `upcoming-event.json` on the `upcoming-feed` branch.

The CSV and SQLite share schema v2, defined in [scraper/contract.py](scraper/contract.py). Missing values are empty CSV cells, SQL NULL, or JSON null; numeric zero remains a measured value. See the [schema reference](docs/schema.md).

- [Published fighter CSV](https://raw.githubusercontent.com/Dellali-Chakib/ufc-fight-scraper/refs/heads/main/output.csv)
- [Published upcoming-event feed](https://raw.githubusercontent.com/Dellali-Chakib/ufc-fight-scraper/refs/heads/upcoming-feed/upcoming-event.json)

## Quick start

Use Python 3.11+ from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B -m unittest discover -v
python app.py
```

The API documentation is at `/docs`. To collect a local candidate, run `python run_scraper.py --dry-run`; collection writes to `candidates/` and does not publish automatically. See [collection](docs/collection.md) and [publication](docs/publication.md).

## Refresh schedule

- Completed UFC events: daily at 13:23 UTC, with manual review and publication controls.
- Full roster reconciliation: manual and unscheduled.
- Upcoming event: every six hours at 00:47, 06:47, 12:47, and 18:47 UTC, plus manual and relevant pull-request runs.

GitHub schedule runs may be delayed. Refresh and publication procedures are in [event refresh operations](docs/event-refresh.md).

## Testing

Tests use saved fixtures and temporary data; they do not scrape live sources:

```sh
python -B -m unittest discover -v
python -B -m unittest tests.test_upcoming -v
python validate_export.py output.csv ufc_fighters.db
```

The last command validates the checked-in dataset pair. Fixture details are in [tests/fixtures/README.md](tests/fixtures/README.md).

Educational project. UFC data and portraits belong to their respective rights holders.
