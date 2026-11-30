"""Validate the version 1 feed contract consumed by Fighter Explorer."""
import re
import unicodedata
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote, urlsplit

UPCOMING_WINDOW = timedelta(hours=8)
SECTION_IDS = {'main-card', 'prelims-card', 'early-prelims'}
UTC_TIMESTAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)', re.ASCII)
EVENT_URL = re.compile(r'https://www\.ufc\.com/event/[\w-]+', re.ASCII)
IMAGE_URL = re.compile(r'https://(?:www\.)?ufc\.com/images/[^\s]+')


class SnapshotError(ValueError):
    pass


def require(condition, detail):
    if not condition:
        raise SnapshotError(f'Invalid upcoming-event snapshot: {detail}')


def timestamp(value):
    require(isinstance(value, str) and UTC_TIMESTAMP.fullmatch(value), 'expected a UTC timestamp')
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise SnapshotError(f'Invalid upcoming-event timestamp: {value}') from exc


def text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value.encode('utf-16-le')) <= 1000


def optional_text(value):
    return value is None or text(value)


def athlete_key(value):
    if not isinstance(value, str):
        return None
    try:
        url = urlsplit(value)
        if url.scheme != 'https' or url.netloc not in {'ufc.com', 'www.ufc.com'} or url.query or url.fragment:
            return None
        match = re.fullmatch(r'/athlete/([^/]+)/?', unquote(url.path, errors='strict'))
        slug = match[1] if match else ''
        if slug and slug not in {'.', '..'} and all(
            c in '_.-' or unicodedata.category(c)[0] in 'LN' for c in slug
        ):
            return slug
    except ValueError:
        pass
    return None


def validate_snapshot(snapshot, now=None):
    require(isinstance(snapshot, dict) and type(snapshot.get('version')) is int and snapshot['version'] == 1,
            'expected version 1')
    fetched = timestamp(snapshot.get('fetchedAt'))
    require(fetched <= (now or datetime.now(UTC)) + timedelta(minutes=5), 'collection time is in the future')
    event = snapshot.get('event', False)
    if event is None:
        return fetched
    require(isinstance(event, dict) and text(event.get('name')) and
            optional_text(event.get('headline')) and optional_text(event.get('venue')), 'invalid event description')
    url = event.get('url')
    require(isinstance(url, str) and EVENT_URL.fullmatch(url), 'invalid official event URL')
    ends_by = timestamp(event.get('endsBy'))
    sections = event.get('sections')
    require(isinstance(sections, list) and len(sections) <= 3, 'invalid sections')

    times = {}
    bout_ids = set()
    for section in sections:
        require(isinstance(section, dict) and text(section.get('name')), 'invalid section description')
        key = section.get('id')
        require(isinstance(key, str) and key in SECTION_IDS and key not in times, 'invalid or repeated section')
        times[key] = timestamp(section['startsAt']) if section.get('startsAt') is not None else None
        bouts = section.get('bouts')
        require(isinstance(bouts, list) and len(bouts) <= 30, 'invalid bout list')
        for bout in bouts:
            require(isinstance(bout, dict) and optional_text(bout.get('division')), 'invalid bout')
            bid = bout.get('id')
            require(isinstance(bid, str) and re.fullmatch(r'[0-9]+', bid) and bid not in bout_ids,
                    'invalid or repeated bout ID')
            bout_ids.add(bid)
            fighters = bout.get('fighters')
            require(isinstance(fighters, list) and len(fighters) == 2, 'expected two corners')
            keys = []
            for fighter in fighters:
                if fighter is None:
                    continue
                require(isinstance(fighter, dict) and text(fighter.get('name')), 'invalid athlete name')
                if fighter.get('url') is not None:
                    identity = athlete_key(fighter['url'])
                    require(identity and identity not in keys, 'invalid or repeated athlete URL')
                    keys.append(identity)
                image = fighter.get('imageUrl')
                require(image is None or isinstance(image, str) and IMAGE_URL.fullmatch(image), 'invalid athlete image')

    main = times.get('main-card')
    require(main and ends_by - main == UPCOMING_WINDOW and fetched < ends_by and
            all(starts is None or starts <= main for starts in times.values()), 'inconsistent card window')
    return fetched
