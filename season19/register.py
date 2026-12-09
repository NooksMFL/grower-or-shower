"""Register organiser-submitted entries without ever replacing starting values."""
import json
import os
from pathlib import Path
import grower19 as g


def register(state, entries, fetch=g.fetch_player):
    result=g.validate(state)
    for entry in entries:
        pid=g.player_id(entry['player_id'])
        existing=result['players'].get(str(pid))
        if existing:
            if existing['entrant'].casefold()!=entry['entrant'].strip().casefold():
                raise ValueError('Player already registered to a different entrant; no changes saved.')
            continue
        result=g.add_entry(result,entry['entrant'],pid,fetch(pid))
    return result


def main():
    entries=json.loads(Path(__file__).with_name('entries.json').read_text())
    repo=g.Repository(os.environ['GITHUB_TOKEN'])
    state,rev=repo.read_for_edit()
    updated=register(state,entries)
    if updated!=state:
        repo.save(updated,rev)
        print('New Season 19 entries saved with fixed starting attributes.')
    else:print('Submitted entries are already registered; starting attributes unchanged.')

if __name__=='__main__':main()
