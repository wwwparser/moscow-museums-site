"""Build a curated pilot of crawlable museum pages from the public catalog."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://museum.optegra.ru'
GROUPS = {
    'literatura': ('Литературные музеи Москвы', ('12a88db0ad84','3ace40095f68','475011cdb3b8','bc21b06bd7cd','4ff070c9031e')),
    'istoriya': ('Исторические музеи Москвы', ('2ee467c3c451','954ab2036984','95d00a2d5700','b3cfb6e7ff01')),
    'nauka': ('Музеи науки и космонавтики в Москве', ('b6e8250069d7','a075f2c6e0fb','8710f9c7dc46')),
}


def page(path, title, description, body, schema):
    destination = ROOT/'web'/path.strip('/')/'index.html'
    destination.parent.mkdir(parents=True, exist_ok=True)
    assets = '../'*len(path.strip('/').split('/'))
    markup = json.dumps({'@context':'https://schema.org','@graph':schema}, ensure_ascii=False).replace('<',r'\u003c')
    trail = f'<a href="{assets}">Главная</a>'
    if path != '/guide/':
        trail += f' · <a href="{assets}guide/">Подборки музеев</a>'
    trail += f' · <span aria-current="page">{escape(title)}</span>'
    destination.write_text(f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | Музейный маршрут</title><meta name="description" content="{escape(description, quote=True)}">
<link rel="canonical" href="{BASE}{path}"><link rel="stylesheet" href="{assets}style.css"><link rel="stylesheet" href="{assets}redesign.css">
<script type="application/ld+json">{markup}</script></head><body data-view="guide">
<header class="site-header"><a class="brand" href="{assets}">Музейный маршрут</a></header>
<main><nav aria-label="Раздел справочника">{trail}</nav>
<h1>{escape(title)}</h1>{body}</main></body></html>''', encoding='utf8')


def breadcrumbs(path, title):
    return {'@type':'BreadcrumbList','itemListElement':[
        {'@type':'ListItem','position':1,'name':'Главная','item':BASE+'/'},
        {'@type':'ListItem','position':2,'name':'Подборки музеев','item':BASE+'/guide/'},
        {'@type':'ListItem','position':3,'name':title,'item':BASE+path},
    ]}


def main():
    catalog = json.loads((ROOT/'web/data/catalog.json').read_text(encoding='utf8'))
    museums = {m['id']:m for m in catalog['museums']}
    paths = ['/', '/guide/']
    group_links = []
    for slug, (title, ids) in GROUPS.items():
        path = f'/guide/{slug}/'
        entries = []
        links = []
        for mid in ids:
            museum = museums[mid]
            name, address = museum['name'], museum['address']
            note = museum['exposition']
            summary = museum['exposition_summary']
            museum_path = f'/guide/museum/{mid}/'
            paths.append(museum_path)
            source_links = ''.join(
                f'<li><a href="{escape(source,quote=True)}">{escape(urlparse(source).hostname or source)} · {index}</a></li>'
                for index,source in enumerate(museum['exposition_sources'],1)
            )
            status = '<p>Описание сохранено по прежним источникам. Условия посещения уточняйте перед визитом.</p>' if note['status']=='stale' else ''
            checked_at = note['checked_at'][:10]
            year, month, day = checked_at.split('-')
            place = {'@type':'Museum','name':name,'description':summary,'url':BASE+museum_path,
                     'address':{'@type':'PostalAddress','streetAddress':address}}
            if museum['lat'] is not None and museum['lon'] is not None:
                place['geo']={'@type':'GeoCoordinates','latitude':museum['lat'],'longitude':museum['lon']}
            page(museum_path,name,summary[:155],f'<p>{escape(address)}</p><h2>Что посмотреть</h2><p>{escape(summary)}</p>{status}<p>Сведения проверены <time datetime="{checked_at}">{day}.{month}.{year}</time>.</p><h2>Источники</h2><ul>{source_links}</ul><p><a href="../../{slug}/">{escape(title)}</a> · <a href="../../../#catalog">Весь каталог</a></p>',[place,breadcrumbs(museum_path,name)])
            links.append(f'<li><a href="../museum/{mid}/">{escape(name)}</a> · {escape(address)}</li>')
            entries.append({'@type':'ListItem','position':len(entries)+1,'name':name,'url':BASE+museum_path})
        paths.append(path)
        group_links.append(f'<li><a href="{slug}/">{escape(title)}</a></li>')
        description = f'{title}. Адреса, описания экспозиций и ссылки на источники.'
        page(path,title,description,f'<p>Адреса, описания экспозиций и ссылки на источники.</p><ul>{"".join(links)}</ul>',[{'@type':'ItemList','itemListElement':entries},breadcrumbs(path,title)])
    page('/guide/','Подборки музеев Москвы','Московские музеи по темам и экспозициям.',f'<ul>{"".join(group_links)}</ul>',[])
    sitemap = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in paths:
        ET.SubElement(ET.SubElement(sitemap,'url'),'loc').text = BASE+path
    ET.ElementTree(sitemap).write(ROOT/'web/sitemap.xml',encoding='utf-8',xml_declaration=True)
    (ROOT/'web/robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n',encoding='utf8')
    print(f'SEO: {len(paths)} sitemap URLs')


if __name__ == '__main__':
    main()
