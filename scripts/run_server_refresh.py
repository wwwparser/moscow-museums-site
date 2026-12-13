"""Run the two-day feed refresh and atomically switch Apache to the validated release."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4
from zoneinfo import ZoneInfo

from update_all import ROOT


def publish(site, work):
    current = site/'current'
    previous = current.resolve(strict=True)
    catalog = json.loads((work/'web/data/catalog.json').read_text(encoding='utf8'))
    report = json.loads((work/'web/data/update-report.json').read_text(encoding='utf8'))
    if not catalog['events'] or not any(c['posts'] for c in catalog['channels']):
        raise RuntimeError('Empty feed: retaining the last public version')
    if any(not report[k]['checked_this_run'] for k in ('events','telegram')):
        raise RuntimeError('Refresh did not check both feeds')
    if all(report[k]['checked_this_run'] <= report[k]['with_errors'] for k in ('events','telegram')):
        raise RuntimeError('All feed sources returned errors')
    token = uuid4().hex
    target = site/'releases'/('auto-'+token)
    # Keep currently deployed pages/assets and replace only generated feeds/data.
    shutil.copytree(previous, target)
    shutil.copytree(work/'web/data', target/'data', dirs_exist_ok=True)
    shutil.copytree(work/'web/guide', target/'guide', dirs_exist_ok=True)
    for name in ('robots.txt', 'sitemap.xml'):
        shutil.copy2(work/'web'/name, target/name)
    temporary = site/('.current-'+token)
    temporary.symlink_to(target, target_is_directory=True)
    os.replace(temporary, current)
    try:
        response = subprocess.run(['curl','-fsS','--max-time','15','--resolve','museum.optegra.ru:443:127.0.0.1',
                                   'https://museum.optegra.ru/data/update-report.json'],check=True,capture_output=True)
        if json.loads(response.stdout)['finished_at'] != report['finished_at']:
            raise RuntimeError('Apache returned a different release')
    except Exception:
        temporary.symlink_to(previous, target_is_directory=True)
        os.replace(temporary,current)
        raise
    print(f'Published {target.name}: {catalog["meta"]["posts"]} posts, {catalog["meta"]["events"]} events',flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--site-root',default='/var/www/moscow-museums',type=Path)
    parser.add_argument('--force',action='store_true')
    args = parser.parse_args()
    stamp = ROOT/'data/cache/server-refresh-success'
    today = datetime.now(ZoneInfo('Europe/Moscow')).date()
    if not args.force and stamp.exists():
        last = datetime.fromisoformat(stamp.read_text().strip()).date()
        if (today-last).days < 2:
            print(f'Next refresh due after {last.isoformat()} + 2 days')
            return
    subprocess.run([sys.executable,'scripts/update_all.py','--mode','feeds'],cwd=ROOT,check=True)
    publish(args.site_root, ROOT)
    stamp.parent.mkdir(parents=True,exist_ok=True)
    pending = stamp.with_suffix('.tmp')
    pending.write_text(today.isoformat()+'\n')
    pending.replace(stamp)


if __name__ == '__main__':
    main()
