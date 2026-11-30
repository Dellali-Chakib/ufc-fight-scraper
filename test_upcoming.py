import json
import subprocess
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scraper.events import LISTING
from scraper.source import SourceError
from scripts.collect_upcoming import collect, parse_card, parse_upcoming
from scripts.publish_upcoming import FILE, REF, publish
from scripts.upcoming_snapshot import SnapshotError, validate_snapshot

FIXTURES = Path(__file__).resolve().parent / 'tests/fixtures/events'
CAPTURED = (FIXTURES / 'listing.html').read_text(encoding='utf-8')
COMPLETED = (FIXTURES / 'ufc-334.html').read_text(encoding='utf-8')
LIVE_URL = 'https://www.ufc.com/event/ufc-fight-night-december-05-2026'
NEXT_URL = 'https://www.ufc.com/event/ufc-335'
NOW = datetime(2026, 11, 30, tzinfo=UTC)


def listing_row(url, main, prelim=None, status=''):
    return f'''
      <article class="c-card-event--result" data-status="{status}">
        <h3 class="c-card-event--result__headline"><a href="{url}">Name vs TBD</a></h3>
        <div data-main-card-timestamp="{int(main.timestamp())}"
             data-prelims-card-timestamp="{int(prelim.timestamp()) if prelim else ''}"></div>
      </article>
    '''


def listing(*rows):
    return '<div id="events-list-upcoming"><div class="view-display-id-upcoming">' + ''.join(rows) + '</div></div>'


def card(url):
    return f'''
      <link rel="canonical" href="{url}">
      <div class="c-hero"><h1>Upcoming Example</h1></div>
      <div class="fight-card"><div id="main-card">
        <div class="c-listing-fight" data-fmid="1234">
          <div class="c-listing-fight__corner-name--red"><a href="/athlete/name-one">Name One</a></div>
          <div class="c-listing-fight__corner-name--blue">TBD</div>
        </div>
      </div></div>
    '''


class ScriptedClient:
    def __init__(self, pages):
        self.pages = pages
        self.requests = []

    def get(self, url):
        self.requests.append(url)
        return self.pages[url], url


class UpcomingTests(unittest.TestCase):
    def test_official_listing_preserves_distinct_section_times(self):
        first = parse_upcoming(CAPTURED, LISTING, NOW)[0]
        self.assertEqual(first['url'], LIVE_URL)
        self.assertEqual(first['times']['main-card'], datetime(2026, 12, 5, 18, tzinfo=UTC))
        self.assertEqual(first['times']['prelims-card'], datetime(2026, 12, 5, 15, tzinfo=UTC))
        self.assertIsNone(first['times']['early-prelims'])

    def test_earliest_eligible_event_and_rollover(self):
        listing_html = listing(
            listing_row(NEXT_URL, NOW + timedelta(days=2)),
            listing_row(LIVE_URL, NOW + timedelta(hours=1), NOW - timedelta(hours=1)),
            listing_row('https://www.ufc.com/event/ufc-999', NOW + timedelta(minutes=1), status='postponed'),
        )
        client = ScriptedClient({LISTING: listing_html, LIVE_URL: card(LIVE_URL), NEXT_URL: card(NEXT_URL)})
        event = collect(client, NOW)['event']
        self.assertEqual(client.requests, [LISTING, LIVE_URL])
        self.assertEqual(event['url'], LIVE_URL)
        self.assertEqual(event['sections'][1]['startsAt'], (NOW - timedelta(hours=1)).isoformat())
        self.assertEqual(event['sections'][0]['bouts'][0]['fighters'], [
            {'name': 'Name One', 'url': 'https://www.ufc.com/athlete/name-one', 'imageUrl': None}, None,
        ])
        self.assertEqual(collect(client, NOW + timedelta(hours=10))['event']['url'], NEXT_URL)

    def test_real_completed_card_is_not_offered_during_rollover_window(self):
        start = datetime.fromtimestamp(1794708000, UTC)
        url = 'https://www.ufc.com/event/ufc-334'
        item = {'url': url, 'headline': 'Gane vs Hokit', 'venue': None,
                'times': {'main-card': start, 'prelims-card': None, 'early-prelims': None}}
        self.assertIsNone(parse_card(COMPLETED, url, item, start + timedelta(hours=4)))
        client = ScriptedClient({LISTING: listing(listing_row(url, start), listing_row(NEXT_URL, start + timedelta(days=2))),
                                 url: COMPLETED, NEXT_URL: card(NEXT_URL)})
        self.assertEqual(collect(client, start + timedelta(hours=4))['event']['url'], NEXT_URL)

    def test_explicit_empty_listing_is_distinct_from_broken_listing(self):
        empty = listing('<div class="view-empty">No events</div>')
        self.assertIsNone(collect(ScriptedClient({LISTING: empty}), NOW)['event'])
        with self.assertRaises(SourceError):
            collect(ScriptedClient({LISTING: listing()}), NOW)

    def test_rejects_mismatched_canonical_card(self):
        with self.assertRaisesRegex(SourceError, 'canonical'):
            collect(ScriptedClient({LISTING: listing(listing_row(LIVE_URL, NOW)), LIVE_URL: card(NEXT_URL)}), NOW)

    def test_snapshot_validation_rejects_hostile_athlete_url_and_bad_card_window(self):
        client = ScriptedClient({LISTING: listing(listing_row(LIVE_URL, NOW)), LIVE_URL: card(LIVE_URL)})
        snapshot = collect(client, NOW)
        self.assertEqual(validate_snapshot(snapshot, NOW), NOW)
        event = snapshot['event']
        athlete = event['sections'][0]['bouts'][0]['fighters'][0]
        athlete['url'] = 'https://www.ufc.com.example.org/athlete/name-one'
        with self.assertRaisesRegex(SnapshotError, 'athlete URL'):
            validate_snapshot(snapshot, NOW)
        athlete['url'] = None
        event['endsBy'] = NOW.isoformat()
        with self.assertRaisesRegex(SnapshotError, 'card window'):
            validate_snapshot(snapshot, NOW)

    def test_publication_initializes_one_file_branch_skips_unchanged_and_preserves_last_good(self):
        def run_git(cwd, *args, data=None):
            return subprocess.run(
                ['git', *args], cwd=cwd, input=data, capture_output=True, check=True,
            ).stdout

        with TemporaryDirectory() as directory:
            root = Path(directory)
            remote = root / 'remote.git'
            checkout = root / 'checkout'
            run_git(root, 'init', '--bare', str(remote))
            run_git(root, 'init', str(checkout))
            run_git(checkout, 'config', 'user.name', 'Feed Test')
            run_git(checkout, 'config', 'user.email', 'feed-test@example.com')
            run_git(checkout, 'remote', 'add', 'origin', str(remote))

            payload = checkout / FILE
            now = datetime.now(UTC)
            valid = {'version': 1, 'fetchedAt': now.isoformat(), 'event': None}
            payload.write_text(json.dumps(valid), encoding='utf-8')
            with patch('scripts.publish_upcoming.git', side_effect=lambda *args, data=None: run_git(checkout, *args, data=data)):
                publish(payload)
                first = run_git(remote, 'rev-parse', REF).strip()
                self.assertEqual(run_git(remote, 'ls-tree', '--name-only', REF).splitlines(), [FILE.encode()])
                publish(payload)
                self.assertEqual(run_git(remote, 'rev-parse', REF).strip(), first)

                payload.write_text(json.dumps(dict(valid, version=0)), encoding='utf-8')
                with self.assertRaises(SnapshotError):
                    publish(payload)
                self.assertEqual(run_git(remote, 'rev-parse', REF).strip(), first)
                payload.write_text(json.dumps(dict(valid, fetchedAt=(now - timedelta(minutes=1)).isoformat())), encoding='utf-8')
                with self.assertRaisesRegex(SnapshotError, 'newer published snapshot'):
                    publish(payload)

                payload.write_text(json.dumps(dict(valid, fetchedAt=(now + timedelta(seconds=1)).isoformat())), encoding='utf-8')
                publish(payload)
                self.assertEqual(run_git(remote, 'rev-parse', f'{REF}^').strip(), first)
                self.assertEqual(run_git(remote, 'show', f'{REF}:{FILE}'), payload.read_bytes())


if __name__ == '__main__':
    unittest.main()
