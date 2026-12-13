"""Package the server runtime and the latest saved row for each public source."""
import io
import json
from pathlib import Path
import sys
import tarfile

from update_all import ROOT, cache

SCRIPTS = (
    'update_all.py','run_server_refresh.py','collect.py','create_event_profiles.py',
    'monitor_events.py','build_data.py','build_seo.py','verify_data.py',
    'museum-refresh.service','museum-refresh.timer','install_museum_refresh.sh',
)
DATA = ('museums.json','theme-overrides.json','import-report.json','event-profiles.json',
        'exposition-notes.json','admission-profiles.json')
CACHES = ('site-results.jsonl','event-results.jsonl','admission-results.jsonl','telegram-results.jsonl')


def add_text(archive, name, value):
    content = value.encode('utf8')
    info = tarfile.TarInfo(name)
    info.size = len(content)
    archive.addfile(info, io.BytesIO(content))


def main(output):
    with tarfile.open(output,'w:gz') as archive:
        for name in SCRIPTS:
            archive.add(ROOT/'scripts'/name,'scripts/'+name)
        for name in DATA:
            archive.add(ROOT/'data'/name,'data/'+name)
        for path in (ROOT/'src').rglob('*.py'):
            archive.add(path,path.relative_to(ROOT).as_posix())
        for path in (ROOT/'web').glob('*.js'):
            archive.add(path,path.relative_to(ROOT).as_posix())
        for name in CACHES:
            rows = cache(name)
            if not rows:
                raise RuntimeError(f'Missing baseline for {name}')
            add_text(archive, 'data/'+name, ''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows.values()))
        exposition_rows = cache('exposition-documents.jsonl')
        add_text(archive, 'data/exposition-documents.jsonl', ''.join(
            json.dumps({'key': key, 'documents': bool(row['documents'])})+'\n'
            for key, row in exposition_rows.items()
        ))
        report = json.loads((ROOT/'web/data/update-report.json').read_text(encoding='utf8'))
        add_text(archive, 'data/luna-queue.json', json.dumps({'pending_luna': report['pending_luna']}))
        add_text(archive, 'data/cache/exposition/summary.json', json.dumps(report['expositions']))
    print(output)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
