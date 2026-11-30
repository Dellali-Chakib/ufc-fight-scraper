"""Collect a small upcoming-event feed independently of the fighter dataset."""
import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from scraper.events import LISTING, RESULTS, event_url, page
from scraper.fighter_stats import is_ufc_event
from scraper.runtime import atomic_bytes
from scraper.source import Client, SourceError, approved, profile_url
from scripts.upcoming_snapshot import UPCOMING_WINDOW, SnapshotError, validate_snapshot

# UFC doesn't normally announce an end time. Bound how long a started card
# can stay visible while the source catches up with results or rollover.
WINDOW = UPCOMING_WINDOW
SECTIONS = (
    ('main-card', 'Main Card', 'main-card'),
    ('prelims-card', 'Prelims', 'prelims-card'),
    ('early-prelims', 'Early Prelims', 'early-card'),
)
FINAL_RESULTS = {('win', 'loss'), ('loss', 'win'), ('draw', 'draw'), ('no contest', 'no contest')}
PLACEHOLDER = re.compile(r'^(?:tbd|tba|to be (?:announced|determined))(?: vs (?:tbd|tba))?$', re.I)


def clean(value):
    text = ' '.join((value or '').split())
    return text if text and not PLACEHOLDER.fullmatch(text) else None


def node_text(node):
    return clean(node.get_text(' ', strip=True)) if node else None


def timestamp(value):
    if value in (None, ''):
        return None
    try:
        instant = datetime.fromtimestamp(int(value), UTC)
        if not 2000 <= instant.year <= 2100:
            raise ValueError('Outside expected calendar range')
        return instant
    except (ValueError, OverflowError, OSError) as exc:
        raise SourceError(f'Invalid source timestamp: {value!r}') from exc


def iso(instant):
    return instant.isoformat() if instant else None


def parse_upcoming(html, url, now):
    view = page(html, url).select_one('#events-list-upcoming .view-display-id-upcoming')
    if view is None:
        raise SourceError('Missing official upcoming-event listing')
    entries = {}
    cards = view.select('article.c-card-event--result')
    total = node_text(view.select_one('.althelete-total'))
    if not cards and not view.select_one('.view-empty') and not re.fullmatch(r'0 Events?', total or '', re.I):
        raise SourceError('Unable to establish whether the listing is empty')
    for card in cards:
        status = card.get('data-status', '').strip().lower()
        if status in {'canceled', 'cancelled', 'postponed', 'complete', 'completed', 'final'}:
            continue
        link = card.select_one('.c-card-event--result__headline a[href]')
        dates = card.select_one('[data-main-card-timestamp]')
        if link is None or dates is None:
            raise SourceError('Unrecognized upcoming event card')
        identity = event_url(link['href'], url)
        if not is_ufc_event(urlsplit(identity).path):
            if re.match(r'/event/(?:road-(?:to-)?ufc-|dana-whites-contender-series-|dwcs-|ufc-bjj-|power-slap-)', urlsplit(identity).path, re.I):
                continue
            raise SourceError(f'Unrecognized event type: {identity}')
        times = {key: timestamp(dates.get(f'data-{field}-timestamp')) for key, _, field in SECTIONS}
        start = times['main-card']
        if start is None:
            if any(times.values()):
                raise SourceError(f'Prelim time without main card time: {identity}')
            continue
        if any(instant and instant > start for instant in times.values()):
            raise SourceError(f'Prelim time is later than main card time: {identity}')
        if now >= start + WINDOW:
            continue
        venue = node_text(card.select_one('.c-card-event--result__location .address'))
        item = {'url': identity, 'headline': node_text(link), 'venue': venue, 'times': times}
        if identity in entries and entries[identity] != item:
            raise SourceError(f'Conflicting listing entries: {identity}')
        entries[identity] = item
    return sorted(entries.values(), key=lambda item: (min(t for t in item['times'].values() if t), item['url']))


def participant(bout, corner, url):
    name_node = bout.select_one(f'.c-listing-fight__corner-name--{corner}')
    image_node = bout.select_one(f'.c-listing-fight__corner-image--{corner} img[src]')
    name = node_text(name_node) or clean(image_node.get('alt') if image_node else None)
    if not name:
        return None
    links = set()
    for block in (name_node, bout.select_one(f'.c-listing-fight__corner--{corner}')):
        if block:
            links.update(profile_url(link['href'], url) for link in block.select('a[href*="/athlete/"]'))
    if len(links) > 1:
        raise SourceError(f'Conflicting athlete identities: {name}')
    athlete = next(iter(links), None)
    image = None
    if image_node and athlete:
        path = approved(image_node['src'], url)
        if urlsplit(path).path.startswith('/images/') and '/placeholder' not in path.lower():
            image = path
    return {'name': name, 'url': athlete, 'imageUrl': image}


def parse_card(html, url, listing, now):
    dom = page(html, url)
    identities = {event_url(link['href'], url) for link in dom.select('link[rel~=canonical][href]')}
    title = node_text(dom.select_one('.c-hero h1'))
    if identities != {listing['url']} or event_url(url) != listing['url'] or not title:
        raise SourceError('Unexpected canonical event identity or missing title')
    hero = dom.select_one('.c-hero__headline-suffix[data-timestamp]')
    main_time = timestamp(hero.get('data-timestamp') if hero else None)
    if main_time and main_time != listing['times']['main-card']:
        raise SourceError('Listing and event page disagree on the main card time')
    if now >= listing['times']['main-card'] + WINDOW:
        return None
    if dom.select_one('.c-hero[data-status="cancelled"], .c-hero[data-status="canceled"], .c-hero[data-status="postponed"]'):
        return None

    seen = set()
    sections = []
    complete = []
    for key, name, _ in SECTIONS:
        section = dom.select_one(f'.fight-card #{key}')
        starts = listing['times'][key]
        if section:
            stamps = {timestamp(node['data-timestamp']) for node in section.select(
                '.c-event-fight-card-broadcaster__time[data-timestamp]')} - {None}
            if len(stamps) > 1 or (stamps and starts and starts not in stamps):
                raise SourceError(f'Listing and event page disagree on {name} time')
            starts = next(iter(stamps), starts)
        bouts = []
        for bout in section.select('.c-listing-fight[data-fmid]') if section else []:
            bid = bout['data-fmid']
            if not bid.isdigit() or bid in seen:
                raise SourceError(f'Invalid or repeated bout ID: {bid}')
            seen.add(bid)
            status = bout.get('data-status', '').strip().lower()
            if status in {'cancelled', 'canceled'} or bout.select_one('.c-listing-fight__cancelled,.c-listing-fight__canceled'):
                continue
            outcomes = tuple(next((RESULTS[label] for node in bout.select(
                f'.c-listing-fight__corner--{corner} [class*=c-listing-fight__outcome--]')
                if (label := (node_text(node) or '').lower()) in RESULTS), None) for corner in ('red', 'blue'))
            complete.append(status in {'completed', 'final'} or outcomes in FINAL_RESULTS)
            fighters = [participant(bout, corner, url) for corner in ('red', 'blue')]
            if fighters[0] and fighters[1] and fighters[0]['url'] and fighters[0]['url'] == fighters[1]['url']:
                raise SourceError(f'Duplicate athlete in bout {bid}')
            bouts.append({'id': bid, 'division': node_text(bout.select_one('.c-listing-fight__class-text')), 'fighters': fighters})
        if section or starts:
            sections.append({'id': key, 'name': name, 'startsAt': iso(starts), 'bouts': bouts})
    if dom.select('.c-listing-fight[data-fmid]') and len(seen) != len(dom.select('.c-listing-fight[data-fmid]')):
        raise SourceError('Bout found outside recognized card sections')
    if complete and all(complete):
        if listing['times']['main-card'] > now:
            raise SourceError('Future event has contradictory finalized results')
        return None
    if any(section['startsAt'] and section['startsAt'] > iso(listing['times']['main-card']) for section in sections):
        raise SourceError('A section is scheduled after the main card')

    headline = listing['headline']
    main = next((section for section in sections if section['id'] == 'main-card'), None)
    first = main['bouts'][0]['fighters'] if main and main['bouts'] else []
    if len(first) == 2 and all(first):
        headline = ' vs '.join(fighter['name'] for fighter in first)
    location = node_text(dom.select_one('.c-hero__text .field--name-venue'))
    if location in {None, 'The Venue'}:
        location = listing['venue']
    return {'name': title, 'headline': headline, 'venue': location, 'url': listing['url'],
            'sections': sections, 'endsBy': iso(listing['times']['main-card'] + WINDOW)}


def collect(client, now):
    html, url = client.get(LISTING)
    for entry in parse_upcoming(html, url, now):
        html, url = client.get(entry['url'])
        event = parse_card(html, url, entry, now)
        if event:
            return {'version': 1, 'fetchedAt': iso(now), 'event': event}
    return {'version': 1, 'fetchedAt': iso(now), 'event': None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    client = Client(budget=180)
    try:
        if args.evidence:
            args.evidence.mkdir(parents=True, exist_ok=True)
            client.evidence_dir = args.evidence
        payload = collect(client, datetime.now(UTC))
        validate_snapshot(payload)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        atomic_bytes(args.output, (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode())
        print(f"Saved {args.output}: {(payload['event'] or {}).get('name', 'no announced event')}")
    except (SourceError, SnapshotError, OSError) as exc:
        if args.evidence:
            client.save_failure(args.evidence)
        parser.exit(1, f'Upcoming event collection failed: {exc}\n')


if __name__ == '__main__':
    main()
