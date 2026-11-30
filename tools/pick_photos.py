#!/usr/bin/env python3
"""NASA 이미지 라이브러리에서 후보를 훑어보고, 고른 항목만 내려받는다.

  python3 tools/pick_photos.py search "venus magellan globe" 12
  python3 tools/pick_photos.py get PIA00104 ps-venus-1.jpg
"""
import json, os, sys, urllib.request, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, 'assets', 'space')


def api(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'byeolneoul-site/1.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def search(term, n=12):
    u = ('https://images-api.nasa.gov/search?q=%s&media_type=image&page_size=%d'
         % (urllib.parse.quote(term), n))
    d = api(u)
    for it in d['collection']['items']:
        md = it['data'][0]
        kw = ', '.join(md.get('keywords') or [])[:90]
        print('--- %-34s %s' % (md.get('nasa_id'), md.get('title')))
        print('    kw: %s' % kw)
        print('    %s' % (md.get('description') or '')[:230].replace('\n', ' '))


def pick_asset(nid):
    d = api('https://images-api.nasa.gov/asset/%s' % urllib.parse.quote(nid))
    hrefs = [it['href'] for it in d['collection']['items']]
    for want in ('~medium.jpg', '~large.jpg', '~small.jpg', '~orig.jpg'):
        for h in hrefs:
            if h.endswith(want):
                return h
    for h in hrefs:
        if h.lower().endswith(('.jpg', '.jpeg', '.png')):
            return h
    return None


def get(nid, name):
    md = api('https://images-api.nasa.gov/search?nasa_id=%s' % urllib.parse.quote(nid))
    d = md['collection']['items'][0]['data'][0]
    href = pick_asset(nid)
    if not href:
        print('! asset 없음', nid)
        return
    req = urllib.request.Request(href, headers={'User-Agent': 'byeolneoul-site/1.0'})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    path = os.path.join(DEST, name)
    open(path, 'wb').write(data)
    print('saved %s  %dKB' % (path, len(data) // 1024))
    print('  title:', d.get('title'))
    print('  center:', d.get('center'), '| creator:', d.get('secondary_creator'))
    print('  date:', (d.get('date_created') or '')[:10], '| nasa_id:', nid)
    print('  desc:', (d.get('description') or '')[:200].replace('\n', ' '))


if __name__ == '__main__':
    if sys.argv[1] == 'search':
        search(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 12)
    else:
        get(sys.argv[2], sys.argv[3])
