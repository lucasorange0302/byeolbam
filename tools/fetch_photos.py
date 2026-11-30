#!/usr/bin/env python3
"""태양계 천체별 NASA 공개 사진 여러 장을 내려받아 assets/space/ps-*.jpg 로 저장하고
photo-sets.js 를 만듭니다. (NASA Image and Video Library, 퍼블릭 도메인/공동 촬영본)"""
import json, os, urllib.request, urllib.parse, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, 'assets', 'space')
os.makedirs(DEST, exist_ok=True)

BAD = ('artist', 'illustration', "artist's concept", 'concept', 'launch', 'prelaunch',
       'wheels', 'poster', 'logo', 'portrait of', 'team', 'clean room', 'assembly',
       'testing', 'arrives', 'arrival', 'briefing', 'media', 'exhibit', 'model')

SPEC = [
    ('목성', 'jupiter', ['PIA01370', 'PIA21376', 'PIA21772', 'PIA22964', 'PIA25031'], ['jupiter juno perijove', 'jupiter great red spot']),
    ('토성', 'saturn', [], ['saturn cassini rings', 'saturn cassini hexagon']),
    ('화성', 'mars', [], ['mars surface curiosity panorama', 'mars global surveyor']),
    ('금성', 'venus', [], ['venus magellan radar', 'venus mariner 10']),
    ('수성', 'mercury', [], ['mercury messenger craters', 'mercury mariner 10']),
    ('천왕성', 'uranus', ['PIA01391', 'PIA18182', 'PIA00346', 'PIA01280'], ['uranus voyager 2']),
    ('해왕성', 'neptune', ['PIA00046', 'PIA01285', 'PIA01491', 'PIA00050'], ['neptune voyager 2']),
    ('달', 'moon', ['PIA00224', 'PIA00231', 'PIA12927', 'PIA23209'], ['moon galileo spacecraft']),
    ('태양', 'sun', [], ['sun sdo solar flare', 'sun corona sdo']),
    ('명왕성', 'pluto', [], ['pluto new horizons heart', 'pluto new horizons surface']),
    ('이오', 'io', [], ['io juno volcano', 'io galileo volcano']),
    ('유로파', 'europa', [], ['europa galileo ice', 'europa juno']),
    ('가니메데', 'ganymede', [], ['ganymede juno', 'ganymede galileo']),
    ('칼리스토', 'callisto', [], ['callisto galileo craters']),
    ('타이탄', 'titan', [], ['titan cassini haze', 'titan cassini surface']),
    ('엔켈라두스', 'enceladus', [], ['enceladus cassini plumes', 'enceladus cassini']),
]

CENTERS = {
    'JPL': 'NASA/JPL-Caltech', 'GSFC': 'NASA/GSFC', 'MSFC': 'NASA/MSFC',
    'KSC': 'NASA/KSC', 'JSC': 'NASA/JSC', 'HQ': 'NASA', 'ARC': 'NASA/Ames',
    'LaRC': 'NASA/LaRC', 'GRC': 'NASA/GRC', 'NASA': 'NASA',
}


def api(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'byeolbam-site/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search(term, n=12):
    u = 'https://images-api.nasa.gov/search?q=%s&media_type=image&page_size=%d' % (urllib.parse.quote(term), n)
    try:
        d = api(u)
    except Exception as e:
        print('  ! search fail', term, e)
        return []
    out = []
    for it in d['collection']['items']:
        md = it['data'][0]
        title = (md.get('title') or '')
        low = title.lower()
        if any(b in low for b in BAD):
            continue
        out.append(md)
    return out


def assets(nid):
    try:
        d = api('https://images-api.nasa.gov/asset/%s' % urllib.parse.quote(nid))
    except Exception:
        return []
    return [it['href'] for it in d['collection']['items']]


def pick_asset(hrefs):
    for want in ('~medium.jpg', '~large.jpg', '~small.jpg', '~orig.jpg'):
        for h in hrefs:
            if h.endswith(want):
                return h
    for h in hrefs:
        if h.lower().endswith(('.jpg', '.jpeg', '.png')):
            return h
    return None


def download(url, path):
    req = urllib.request.Request(url, headers={'User-Agent': 'byeolbam-site/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if len(data) < 8000:
        return 0
    open(path, 'wb').write(data)
    return len(data)


out = {}
for name, slug, ids, terms in SPEC:
    picks = []
    seen = set()
    for nid in ids:
        picks.append(nid)
        seen.add(nid)
    for term in terms:
        if len(picks) >= (5 if slug == 'jupiter' else 4):
            break
        for md in search(term, 12):
            nid = md.get('nasa_id')
            if not nid or nid in seen:
                continue
            picks.append(nid)
            seen.add(nid)
            if len(picks) >= (5 if slug == 'jupiter' else 4):
                break
    items = []
    for i, nid in enumerate(picks[:5 if slug == 'jupiter' else 4]):
        try:
            md = api('https://images-api.nasa.gov/search?nasa_id=%s' % urllib.parse.quote(nid))
            d = md['collection']['items'][0]['data'][0]
        except Exception:
            d = {'title': nid, 'nasa_id': nid}
        href = pick_asset(assets(nid))
        if not href:
            continue
        fn = 'ps-%s-%d.jpg' % (slug, i + 1)
        path = os.path.join(DEST, fn)
        n = 0
        try:
            n = download(href, path)
        except Exception as e:
            print('  ! dl fail', nid, e)
        if not n:
            try: os.remove(path)
            except OSError: pass
            continue
        credit = CENTERS.get((d.get('center') or '').strip(), 'NASA')
        if d.get('secondary_creator'):
            credit += ' · ' + d['secondary_creator']
        items.append({
            'src': 'assets/space/' + fn,
            'title': (d.get('title') or nid).strip(),
            'credit': credit,
            'link': 'https://images.nasa.gov/details/' + nid,
            'date': (d.get('date_created') or '')[:10],
            'kb': round(n / 1024),
        })
        print('  %-8s %-26s %5dKB  %s' % (name, nid, n / 1024, items[-1]['title'][:48]))
    if items:
        out[name] = items

js = '/* photo-sets.js — 천체별 사진 여러 장(생성 파일) */\nwindow.PHOTO_SETS = ' + \
     json.dumps(out, ensure_ascii=False, indent=1) + ';\n'
open(os.path.join(ROOT, 'photo-sets.js'), 'w', encoding='utf-8').write(js)
print('\nobjects', len(out), 'images', sum(len(v) for v in out.values()),
      'bytes', sum(i['kb'] for v in out.values() for i in v), 'KB')
