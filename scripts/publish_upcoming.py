"""Publish only a validated upcoming feed to its own Git branch."""
import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from scripts.upcoming_snapshot import SnapshotError, validate_snapshot

FILE = 'upcoming-event.json'
REF = 'refs/heads/upcoming-feed'


def git(*arguments, data=None):
    return subprocess.run(['git', *arguments], input=data, capture_output=True, check=True).stdout


def publish(path, remote='origin'):
    data = path.read_bytes()
    now = datetime.now(UTC)
    fetched = validate_snapshot(json.loads(data), now)
    parent = None
    try:
        git('ls-remote', '--exit-code', remote, REF)
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 2:
            raise
    else:
        git('fetch', '--no-tags', remote, REF)
        parent = git('rev-parse', 'FETCH_HEAD').decode().strip()
        if git('ls-tree', '--name-only', parent).splitlines() != [FILE.encode()]:
            raise SnapshotError(f'The dedicated branch contains files other than {FILE}')
        previous = git('show', f'{parent}:{FILE}')
        if fetched < validate_snapshot(json.loads(previous), now):
            raise SnapshotError('Refusing to replace a newer published snapshot')
        if previous == data:
            print('The validated snapshot is already published.')
            return

    blob = git('hash-object', '-w', '--stdin', data=data).decode().strip()
    tree = git('mktree', data=f'100644 blob {blob}\t{FILE}\n'.encode()).decode().strip()
    parents = ['-p', parent] if parent else []
    commit = git('commit-tree', tree, *parents, '-m', 'Refresh upcoming UFC event').decode().strip()
    git('push', remote, f'{commit}:{REF}')
    print(f'Published {FILE} to {REF} at {commit}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    args = parser.parse_args()
    try:
        publish(args.snapshot)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f'Upcoming publication failed: {exc.stderr.decode(errors="replace").strip()}\n')
    except (ValueError, OSError) as exc:
        parser.exit(1, f'Upcoming publication failed: {exc}\n')


if __name__ == '__main__':
    main()
