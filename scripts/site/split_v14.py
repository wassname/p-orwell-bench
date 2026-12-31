"""Run after exporting v14.json and v14_sessions.json. Serve docs/ as-is."""

import base64
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / 'docs/data'
OUT = DATA / 'v14'


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')


def main():
    raw = json.loads((DATA / 'v14.json').read_text())
    archive = json.loads((DATA / 'v14_sessions.json').read_text())
    # Send the nine small logos with the scores instead of waiting another round trip.
    logos = {}
    for lab, logo in raw['logos'].items():
        path = DATA.parent / logo
        if path.suffix == '.png':
            path = DATA.parent / 'compact' / path.name
        mime = {'.svg': 'image/svg+xml', '.png': 'image/png'}[path.suffix]
        logos[lab] = f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    matrix = {}
    # The viewer exposes H5b only. Keep the full exports intact for research downloads.
    for name, view in raw['views'].items():
        scores = {}
        for item in view['items']:
            case = item['item_id']
            replies = {'system': archive['system'], 'sessions': {}, 'desks': {}, 'traces': {}}
            for model in view['models']:
                key = f"{model['model']}::H5b::{case}"
                session = archive['sessions'][f'{name}::{key}']
                replies['sessions'][key] = session
                desk = session['desk']
                replies['desks'][desk] = archive['desks'][desk]
                trace = view['traces'][key]
                fields = ('error',) if trace['error'] else ('jev_quality', 'files_changed')
                scores[key] = {k: trace[k] for k in fields}
                # The conversation already includes the reply and reasoning.
                replies['traces'][key] = {k: v for k, v in trace.items() if k not in ('final_reply', 'reasoning')}
            write(OUT / name / f'{case}.json', replies)
        matrix[name] = {'items': view.pop('items'), 'traces': scores}
        del view['traces']
    write(OUT / 'matrix.json', matrix)
    write(OUT / 'overview.json', {'logos': logos, 'views': raw['views']})


if __name__ == '__main__':
    main()
