#!/usr/bin/env python3
"""PARALLAX — 별자리 그림(실루엣) 88종 가져오기 (v3.121)

출처: Stellarium 「modern」 skyculture 의 별자리 그림 — hongming/starplot-art 저장소가
      PNG 로 배포하는 것을 그대로 받아 크기만 줄입니다.
      그림 라이선스: Free Art License 1.3 (Stellarium), 출처 표기는 앱과 README 에 넣습니다.

출력:
  assets/data/conart/{abbr}.png    512→320px, 회색조 + 알파 (한 장 10~40KB, 화면에 보일 때만 받음)
  assets/data/conart/index.json    별자리별 그림 크기와 기준점(픽셀 ↔ HIP) — 하늘에 정확히 얹기 위한 것

기준점(anchors): JSON 의 image.anchors = [{pos:[px,py], hip:...}] 3개.
  별의 적경·적위(HIP)를 같은 별자리 *-stars.json 에서 찾아 함께 담습니다. 앱은 이 세 점으로
  픽셀→하늘 아핀 변환을 풀어 그림 네 모서리를 하늘에 투영합니다.
"""
import json
import pathlib
import re
import urllib.request
from PIL import Image

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = BASE / 'assets' / 'data' / 'conart'
VERSION = '2026-12-10.1'
RAW = 'https://raw.githubusercontent.com/hongming/starplot-art/main/src/starplot_art/data/'
NAMES = [
    'andromeda', 'antlia', 'apus', 'aquarius', 'aquila', 'ara', 'aries', 'auriga', 'bootes', 'caelum',
    'camelopardalis', 'cancer', 'canes-venatici', 'canis-major', 'canis-minor', 'capricornus', 'carina',
    'cassiopeia', 'centaurus', 'cepheus', 'cetus', 'chamaeleon', 'circinus', 'columba', 'coma-berenices', 'argonavis',
    'corona-australis', 'corona-borealis', 'corvus', 'crater', 'crux', 'cygnus', 'delphinus', 'dorado',
    'draco', 'equuleus', 'eridanus', 'fornax', 'gemini', 'grus', 'hercules', 'horlogium', 'hydra',
    'hydrus', 'indus', 'lacerta', 'leo', 'leo-minor', 'lepus', 'libra', 'lupus', 'lynx', 'lyra', 'mensa',
    'microscopium', 'monoceros', 'musca', 'norma', 'octans', 'ophiuchus', 'orion', 'pavo', 'pegasus',
    'perseus', 'phoenix', 'pictor', 'pisces', 'piscis-austrinus', 'puppis', 'pyxis', 'reticulum', 'sagitta',
    'sagittarius', 'scorpius', 'sculptor', 'scutum', 'serpens', 'sextans', 'taurus', 'telescopium',
    'triangulum', 'triangulum-australe', 'tucana', 'ursa-major', 'ursa-minor', 'vela', 'virgo', 'volans',
    'vulpecula',
]


def fetch(url, path, binary=True):
    if path.exists() and path.stat().st_size > 0:
        return
    req = urllib.request.Request(url, headers={'User-Agent': 'parallax-build/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    path.write_bytes(data)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / '_raw'
    cache.mkdir(exist_ok=True)
    items = {}
    missing = []
    for name in NAMES:
        try:
            jp = cache / (name + '.json')
            sp = cache / (name + '-stars.json')
            pp = cache / (name + '.png')
            fetch(RAW + name + '.json', jp)
            fetch(RAW + name + '-stars.json', sp)
            fetch(RAW + name + '.png', pp)
            doc = json.loads(jp.read_text(encoding='utf-8'))
            stars = json.loads(sp.read_text(encoding='utf-8')).get('stars', [])
            abbr = doc.get('iau') or ''
            if not re.match(r'^[A-Z][A-Za-z]{2}$', abbr or ''):
                missing.append((name, 'no iau'))
                continue
            pos = {int(s['hip']): (float(s['ra']), float(s['dec'])) for s in stars if s.get('hip')}
            anchors = []
            for a in (doc.get('image') or {}).get('anchors', []):
                hip = int(a['hip'])
                if hip not in pos:
                    continue
                anchors.append([float(a['pos'][0]), float(a['pos'][1]), round(pos[hip][0], 4), round(pos[hip][1], 4)])
            if len(anchors) < 3:
                missing.append((name, 'anchors %d' % len(anchors)))
                continue
            src = Image.open(pp).convert('RGBA')
            # Stellarium 그림은 회색 그림 + 검은 바탕(알파 255)입니다 — 바탕을 투명하게 바꿔
            # 하늘 위에 겹쳐 그릴 수 있게 합니다. 밝기 = 알파, 색은 흰색(앱에서 색을 입힙니다).
            g = src.convert('L')
            hi = max(1, g.getextrema()[1])
            alpha = g.point(lambda v: min(255, int(v * 255 / hi)))
            im = Image.new('RGBA', src.size, (255, 255, 255, 0))
            im.putalpha(alpha)
            w, h = im.size
            # 320px 로 줄이고 알파는 살립니다 — 선이 가늘어도 2x 화면에서 충분합니다.
            target = 320
            scale = min(1.0, target / max(w, h))
            if scale < 1.0:
                im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
            anchors = [[round(x * scale, 1), round(y * scale, 1), ra, dec] for x, y, ra, dec in anchors]
            out = OUT / (abbr + '.png')
            im.save(out, optimize=True)
            items[abbr] = {'w': im.size[0], 'h': im.size[1], 'a': anchors,
                           'nm': (doc.get('common_name') or {}).get('english', '')}
        except Exception as e:  # noqa: BLE001 — 한 별자리 실패가 전체를 막지 않게
            missing.append((name, str(e)[:60]))
    doc = {
        'v': VERSION,
        'count': len(items),
        'source': 'Stellarium modern skyculture artwork (Free Art License 1.3) · via hongming/starplot-art',
        'items': items,
        'missing': missing,
    }
    (OUT / 'index.json').write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    total = sum((OUT / (a + '.png')).stat().st_size for a in items)
    print('art', len(items), 'files', round(total / 1024), 'KB', 'missing', missing)
    print('index', (OUT / 'index.json').stat().st_size)


if __name__ == '__main__':
    main()
