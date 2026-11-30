#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""별너울 자료관 — NASA Image & Video Library 에서 실제 우주기관 사진 10,000장 수집.

  python3 tools/collect_archive.py 3000     # 목표 3,000장까지 이어 받기(중간 저장)
  python3 tools/collect_archive.py          # 목표 10,000장

  · https://images-api.nasa.gov/search?media_type=image&page_size=100&page=N&q=검색어
  · 주제(성운·은하·행성·달·태양·JWST·허블·찬드라·화성 로버·아폴로·ISS·혜성·로켓·SpaceX 등)를
    넓게 훑어 NASA ID 기준으로 중복을 지우고, 기존 큐레이션 168장(한국어 제목·설명)을 앞에 둡니다.
  · 결과물: assets/data/archive/c000.json … (100장씩) · index.json(검색용) · manifest.json
"""
import json
import os
import pathlib
import random
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ARC = ROOT / 'assets' / 'data' / 'archive'
STATE = ROOT / 'tools' / 'out' / 'archive_state.json'
API = 'https://images-api.nasa.gov/search'
TOTAL_TARGET = 10000
PER = 100

QUERIES = [
    # 성운·별
    'nebula', 'orion nebula', 'carina nebula', 'eagle nebula', 'crab nebula', 'ring nebula',
    'helix nebula', 'tarantula nebula', 'pillars of creation', 'planetary nebula', 'supernova remnant',
    'star cluster', 'globular cluster', 'star forming region', 'stellar nursery', 'milky way',
    # 은하·우주
    'galaxy', 'spiral galaxy', 'elliptical galaxy', 'galaxy cluster', 'andromeda galaxy',
    'hubble deep field', 'webb deep field', 'quasar', 'black hole', 'pulsar', 'dark matter',
    # 망원경
    'hubble space telescope', 'james webb space telescope', 'chandra x-ray observatory',
    'spitzer space telescope', 'kepler mission', 'tess mission', 'x-ray', 'infrared', 'ultraviolet',
    # 태양계
    'planet', 'mercury', 'venus', 'earth', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune',
    'moon', 'pluto', 'ceres', 'asteroid', 'comet', 'kuiper belt', 'europa', 'ganymede', 'io',
    'titan', 'enceladus', 'callisto', 'triton', 'solar flare', 'sun', 'corona', 'solar wind',
    'aurora', 'meteor', 'eclipse', 'lunar eclipse', 'solar eclipse', 'transit of venus',
    # 화성·달 탐사
    'mars rover', 'curiosity rover', 'perseverance rover', 'ingenuity helicopter', 'mars sample',
    'apollo', 'apollo 11', 'lunar surface', 'lunar module', 'artemis', 'orion spacecraft',
    # 우주정거장·우주인
    'international space station', 'space station', 'astronaut', 'spacewalk', 'space shuttle',
    'kennedy space center', 'launch pad', 'rocket launch', 'rocket', 'satellite',
    # 임무·탐사선
    'voyager', 'voyager 2', 'new horizons', 'juno', 'cassini', 'galileo spacecraft',
    'osiris-rex', 'bennu', 'dart mission', 'lucy mission', 'psyche mission', 'europa clipper',
    'parker solar probe', 'solar orbiter', 'deep space network', 'mission control',
    # 기관별
    'spacex', 'falcon 9', 'falcon heavy', 'starship', 'crew dragon', 'starlink', 'blue origin',
    'nasa esa', 'esa', 'eso', 'rosetta', 'gaia', 'euclid', 'jaxa', 'hayabusa', 'akatsuki',
    'kari', 'nuri', 'danuri', 'korea aerospace', 'south korea space',
    # 기타 볼거리
    'earth from space', 'blue marble', 'space telescope', 'nebula infrared', 'galaxy collision',
    'magnetar', 'neutron star', 'exoplanet', 'protoplanetary disk', 'cosmic dust', 'gamma ray burst',
]

TOPIC_RULES = [
    (r'nebula|성운', '성운'),
    (r'galaxy|galaxies|은하', '은하'),
    (r'black hole|블랙홀', '블랙홀'),
    (r'pulsar|magnetar|neutron star', '중성자별'),
    (r'supernova', '초신성'),
    (r'star cluster|globular|open cluster', '성단'),
    (r'\bstar\b|stars|항성', '별'),
    (r'\bsun\b|solar|태양', '태양'),
    (r'\bmoon|lunar|달\b', '달'),
    (r'mars|화성', '화성'),
    (r'jupiter|io\b|europa|ganymede|callisto|목성', '목성계'),
    (r'saturn|titan|enceladus|토성', '토성계'),
    (r'venus|금성', '금성'),
    (r'mercury|수성', '수성'),
    (r'uranus|neptune|pluto|천왕성|해왕성|명왕성', '외행성'),
    (r'asteroid|bennu|psyche|소행성', '소행성'),
    (r'comet|혜성', '혜성'),
    (r'earth|지구', '지구'),
    (r'rocket|launch|falcon|starship|rocket|발사', '로켓·발사'),
    (r'astronaut|spacewalk|crew|우주인', '우주인'),
    (r'space station|iss\b', '우주정거장'),
    (r'hubble', '허블'),
    (r'webb|jwst', '제임스 웹'),
    (r'chandra', '찬드라'),
    (r'spitzer', '스피처'),
    (r'voyager', '보이저'),
    (r'apollo', '아폴로'),
    (r'artemis', '아르테미스'),
    (r'satellite|위성', '위성'),
    (r'telescope|망원경', '망원경'),
    (r'aurora', '오로라'),
    (r'eclipse', '일식·월식'),
    (r'mission control|deep space network', '임무 운영'),
]

INST_RULES = [
    ('kari', r'\bkari\b|korea aerospace|nuri|danuri|누리호|다누리|한국항공우주'),
    ('spacex', r'spacex|falcon 9|falcon heavy|starship|crew dragon|starlink'),
    ('esa', r'\besa\b|\beso\b|rosetta|euclid|gaia|cheops|juice|herschel|planck|solar orbiter'),
    ('jaxa', r'\bjaxa\b|hayabusa|akatsuki|slim|isas|japanese aerospace'),
]

MISSION_RULES = [
    (r'james webb|jwst', '제임스 웹 우주망원경'),
    (r'hubble', '허블 우주망원경'),
    (r'chandra', '찬드라 X선 망원경'),
    (r'spitzer', '스피처 적외선 망원경'),
    (r'kepler', '케플러 우주망원경'),
    (r'\btess\b', 'TESS 우주망원경'),
    (r'voyager 2', '보이저 2호'),
    (r'voyager', '보이저 1호'),
    (r'new horizons', '뉴 허라이즌스'),
    (r'juno', '주노'),
    (r'cassini', '카시니'),
    (r'galileo', '갈릴레오'),
    (r'curiosity', '큐리오시티'),
    (r'perseverance', '퍼서비어런스'),
    (r'ingenuity', '인제뉴이티'),
    (r'osiris-rex', '오시리스-렉스'),
    (r'\bdart\b', 'DART'),
    (r'lucy', '루시'),
    (r'psyche', '프시케'),
    (r'europa clipper', '유로파 클리퍼'),
    (r'parker solar probe', '파커 태양 탐사선'),
    (r'solar orbiter', '솔라 오비터'),
    (r'apollo 11', '아폴로 11호'),
    (r'apollo', '아폴로 계획'),
    (r'artemis', '아르테미스 계획'),
    (r'james webb', '제임스 웹'),
    (r'rosetta', '로제타'),
    (r'hayabusa', '하야부사'),
    (r'\biss\b|international space station', '국제우주정거장'),
    (r'space shuttle', '우주왕복선'),
    (r'spacex|falcon 9|falcon heavy|crew dragon', 'SpaceX'),
    (r'starship', '스타십'),
    (r'kari|nuri|danuri', '한국항공우주연구원'),
    (r'chandra', '찬드라'),
    (r'sdo\b|solar dynamics', '태양활동관측위성(SDO)'),
    (r'earth observatory|landsat', '지구관측'),
]

INST_LABEL = {'nasa': 'NASA', 'spacex': 'SpaceX', 'kari': '한국(KARI)', 'esa': 'ESA·ESO', 'jaxa': 'JAXA·기타'}


def get(url, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'byeolneoul-archive/1.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if k == tries - 1:
                raise
            time.sleep(1.5 * (k + 1))


def pick_topic(title, desc=''):
    for src in (title, desc):
        low = (src or '').lower()
        for pat, label in TOPIC_RULES:
            if re.search(pat, low):
                return label
    return '우주'


def pick_inst(text, center=''):
    low = text.lower()
    for key, pat in INST_RULES:
        if re.search(pat, low):
            return key
    return 'nasa'


def pick_mission(text, center=''):
    low = text.lower()
    for pat, label in MISSION_RULES:
        if re.search(pat, low):
            return label
    if center:
        return '%s (NASA)' % center
    return 'NASA'


def normalize_cur_inst(k):
    k = (k or '').lower()
    if k in ('nasa', 'hubble', 'jwst', 'chandra', 'spitzer', 'planets', 'moon', 'sun', 'earth', 'kepler', 'nasa-jpl'):
        return 'nasa'
    if k in ('spacex', 'private'):
        return 'spacex'
    if k in ('kari',):
        return 'kari'
    if k in ('esa', 'eso'):
        return 'esa'
    if k in ('jaxa',):
        return 'jaxa'
    return 'nasa'


def clean(s, n=260):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s[:n]


def thumb_and_large(links, nasa_id):
    """API links 에서 ~thumb / ~small / ~medium / ~large 주소를 고릅니다."""
    got = {}
    for l in links or []:
        href = l.get('href') or ''
        m = re.search(r'~(thumb|small|medium|large|orig)\.(jpg|jpeg|png)$', href, re.I)
        if m:
            got[m.group(1).lower()] = href
    base = 'https://images-assets.nasa.gov/image/%s/%s' % (nasa_id, nasa_id)
    return (got.get('small') or got.get('medium') or got.get('thumb') or base + '~small.jpg',
            got.get('large') or got.get('orig') or got.get('medium') or base + '~large.jpg')


def fetch_query(q, page, size=PER):
    url = API + '?' + urllib.parse.urlencode({'media_type': 'image', 'page_size': size, 'page': page, 'q': q})
    d = get(url)
    col = d.get('collection') or {}
    return col.get('items') or [], (col.get('metadata') or {}).get('total_hits') or 0


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {'items': [], 'done': {}}


def save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')


def curated():
    out = []
    for n in range(0, 7):
        p = ARC / ('p%d.json' % n)
        if not p.exists():
            continue
        for e in json.loads(p.read_text(encoding='utf-8')):
            out.append({
                'i': e.get('id') or e.get('nasa') or ('cur-' + str(len(out))),
                't': e.get('title') or e.get('en') or 'NASA 사진',
                'k': e.get('obj') or e.get('cat') or '우주',
                'm': e.get('mission') or 'NASA',
                'g': normalize_cur_inst(e.get('inst') or e.get('cat') or 'nasa'),
                'c': e.get('credit') or '',
                'd': clean(e.get('d') or '', 300),
                'u': e.get('url') or '',
                'l': e.get('large') or e.get('url') or '',
                's': e.get('src') or '',
                'y': (e.get('date') or '')[:10],
                'e': e.get('en') or '',
                'cur': 1,
            })
    return out


def main():
    target = int(sys.argv[1]) if len(sys.argv) > 1 else TOTAL_TARGET
    cur = curated()
    st = load_state()
    # 예전 수집분에 섞여 있을 수 있는 중복(NASA id / 큐레이션 'nasa-' 접두어)을 먼저 지웁니다.
    _seen, _uniq = set(), []
    for it in st['items']:
        k = str(it.get('i', '')).replace('nasa-', '')
        if k in _seen:
            continue
        _seen.add(k)
        _uniq.append(it)
    st['items'] = _uniq
    items, seen = st['items'], _seen
    for c in cur:
        if c['i'] not in seen:
            seen.add(c['i'])
    print('curated', len(cur), 'collected', len(items))

    # 큐레이션 168장은 항상 맨 앞(첫 묶음)에 둡니다.
    need = target - len(cur)
    if len(items) < need:
        for q in QUERIES:
            if len(items) >= need:
                break
            got_any = 0
            for page in range(1, 26):          # 검색어당 최대 2,500장까지
                if len(items) >= need:
                    break
                try:
                    got, total = fetch_query(q, page)
                except Exception as e:
                    print('  !', q, page, str(e)[:80])
                    break
                if not got:
                    break
                added = 0
                for it in got:
                    data = (it.get('data') or [{}])[0]
                    nid = data.get('nasa_id')
                    if not nid or nid in seen:
                        continue
                    if (data.get('media_type') or 'image') != 'image':
                        continue
                    title = clean(data.get('title') or nid, 120)
                    desc = data.get('description') or data.get('description_508') or ''
                    center = data.get('center') or ''
                    blob = title + ' ' + desc + ' ' + ' '.join(data.get('keywords') or []) + ' ' + center
                    u, l = thumb_and_large(it.get('links'), nid)
                    if not u:
                        continue
                    seen.add(nid)
                    items.append({
                        'i': nid,
                        't': title,
                        'k': pick_topic(title, desc),
                        'm': pick_mission(blob, center),
                        'g': pick_inst(blob, center),
                        'c': clean(data.get('secondary_creator') or (center + ' (NASA)' if center else 'NASA'), 90),
                        'd': clean(desc, 300),
                        'u': u, 'l': l,
                        's': 'https://images.nasa.gov/details/' + urllib.parse.quote(nid),
                        'y': (data.get('date_created') or '')[:10],
                    })
                    added += 1
                got_any += added
                if len(items) >= need:
                    break
                time.sleep(0.08)
            st['items'] = items
            save_state(st)
            print('%-34s +%-4d total %d/%d' % (q, got_any, len(items), need), flush=True)

    # 같은 사진이 큐레이션(한국어)과 라이브러리(영어)에 한 번씩 있을 수 있습니다.
    # → NASA id 기준으로 한 장만 남기고(한국어 큐레이션 우선), 10,000장을 채웁니다.
    uniq, seen2 = [], set()
    for it in cur + items:
        k = str(it.get('i', '')).replace('nasa-', '')
        if k in seen2:
            continue
        seen2.add(k)
        uniq.append(it)
    if len(uniq) < TOTAL_TARGET:
        print('!! 10,000장에 %d장 모자랍니다 — 검색어를 더 돌려 주세요' % (TOTAL_TARGET - len(uniq)))
    write(uniq[:TOTAL_TARGET])


def write(items):
    for it in items:
        if not it.get('cur'):
            it['k'] = pick_topic(it.get('t', ''), it.get('d', ''))
            # NASA 자료에는 제목이 사진 번호뿐인 것이 많습니다 — 그럴 땐 비워 두고 화면에서
            # 주제·임무 이름으로 대신 적습니다(번호를 제목처럼 보여 주지 않게).
            t = it.get('t') or ''
            if not t or t == it.get('i') or (len(t.split()) == 1 and len(t) < 24):
                it['t'] = ''
        it['i'] = str(it['i'])
        if it.get('g') not in INST_LABEL:
            it['g'] = normalize_cur_inst(it.get('g'))
    ARC.mkdir(parents=True, exist_ok=True)
    for old in ARC.glob('c*.json'):
        old.unlink()
    chunks = []
    idx = []
    for n in range(0, (len(items) + PER - 1) // PER):
        part = items[n * PER:(n + 1) * PER]
        name = 'c%03d.json' % n
        (ARC / name).write_text(json.dumps({'items': part}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        chunks.append(name)
        for it in part:
            # 검색은 1만 장 색인에서 합니다 — 제목이 번호뿐인 NASA 사진도 낱말로 찾히도록
            # 설명 앞부분(100자)을 함께 담습니다.
            kw = clean(it.get('d') or '', 100)
            idx.append([it['i'], it['t'], it['g'], n, it['k'], it['y'], it.get('u') if it.get('cur') else '', kw])
    (ARC / 'index.json').write_text(json.dumps({'items': idx}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    man = {'total': len(items), 'per': PER, 'chunks': len(chunks), 'files': chunks,
           'index': 'index.json', 'built': time.strftime('%Y-%m-%d'),
           'curated': sum(1 for x in items if x.get('cur'))}
    (ARC / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False), encoding='utf-8')
    size = sum((ARC / c).stat().st_size for c in chunks) + (ARC / 'index.json').stat().st_size
    print('wrote', len(items), 'photos in', len(chunks), 'chunks ·', round(size / 1024 / 1024, 2), 'MB')
    from collections import Counter
    print('inst:', Counter(x['g'] for x in items))
    print('topic:', Counter(x['k'] for x in items).most_common(12))


if __name__ == '__main__':
    main()
