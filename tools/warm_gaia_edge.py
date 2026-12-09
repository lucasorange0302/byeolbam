#!/usr/bin/env python3
"""Vercel Edge CDN 의 /api/gaia 캐시를 인기 천체 구역으로 미리 채웁니다.

  python3 tools/warm_gaia_edge.py [https://parallax-kr.vercel.app]

· 클라이언트 선로딩과 **같은 규칙**으로 좌표를 0.05° 격자로 맞추고,
  r=0.75(선로딩) · r=0.70(1.2° 시야 상한) 두 원뿔을 요청합니다.
· 캐시 미스(2~3초) → 히트(0.05~0.2초)를 실측해 표로 남깁니다.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
GRID = 0.05

# 이름 · 적경(도) · 적위(도) — J2000
TARGETS = [
    ('M42 오리온 대성운', 83.8221, -5.3911),
    ('M45 플레이아데스', 56.7500, 24.1167),
    ('M31 안드로메다은하', 10.6847, 41.2691),
    ('M33 삼각형자리은하', 23.4621, 30.6599),
    ('북극성', 37.9546, 89.2641),
    ('북천극', 0.0, 89.9000),
    ('시리우스', 101.2872, -16.7161),
    ('베가', 279.2347, 38.7837),
    ('데네브', 310.3580, 45.2803),
    ('알타이르', 297.6958, 8.8683),
    ('카시오페이아 (α Cas)', 10.1268, 56.5373),
    ('베텔게우스', 88.7929, 7.4071),
    ('리겔', 78.6345, -8.2016),
    ('알데바란', 68.9802, 16.5093),
    ('오리온의 허리 (Alnilam)', 84.0534, -1.2019),
    ('아크투루스', 213.9153, 19.1824),
    ('안타레스', 247.3519, -26.4320),
    ('카펠라', 79.1723, 45.9980),
    ('M13 헤르쿨레스 구상성단', 250.4235, 36.4613),
    ('M51 소용돌이은하', 202.4696, 47.1952),
    ('M8 석호성운', 270.9042, -24.3867),
    ('M7 프톨레마이오스성단', 268.4625, -34.7933),
    ('M44 벌집성단', 130.1000, 19.6667),
    ('M104 솜브레로은하', 189.9976, -11.6231),
    ('M57 고리성운', 283.3960, 33.0290),
    ('M27 아령성운', 299.9016, 22.7211),
    ('M15 페가수스 구상성단', 322.4931, 12.1670),
    ('M22 궁수자리 구상성단', 279.0998, -23.9048),
    ('은하 중심 (Sgr A*)', 266.4168, -29.0078),
    ('오리온자리 남쪽 (σ Ori 부근)', 84.6860, -2.6000),
]

RADII = [0.75, 0.70]
MAX_N = 400
GAP = float(__import__('os').environ.get('WARM_GAP', '1.2'))   # 요청 사이 쉼(상류 rate limit 회피)
TRIES = int(__import__('os').environ.get('WARM_TRIES', '3'))


def snap(v):
    return round(round(v / GRID) * GRID, 4)


def call(ra, dec, r, tries=TRIES):
    last = None
    for k in range(tries):
        got = call1(ra, dec, r)
        if got['ok']:
            return got
        last = got
        time.sleep(2.0 + k * 2.0)          # 상류가 붐빌 때 — 잠깐 쉬고 다시
    return last


def call1(ra, dec, r):
    q = urllib.parse.urlencode({'ra': '%.4f' % ra, 'dec': '%.4f' % dec, 'r': '%.3f' % r,
                                'max': 400, 'lo': '14.0', 'hi': '20.8'})
    url = BASE + '/api/gaia?' + q
    t = time.time()
    req = urllib.request.Request(url, headers={'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=45) as res:
            body = res.read()
            hdr = {k.lower(): v for k, v in res.headers.items()}
            doc = json.loads(body) if body[:1] in (b'{',) else {}
            return {'ok': True, 'sec': round(time.time() - t, 3), 'n': doc.get('n'),
                    'src': doc.get('src'), 'cache': hdr.get('x-vercel-cache'), 'url': url}
    except Exception as e:
        return {'ok': False, 'sec': round(time.time() - t, 3), 'err': str(e)[:80], 'url': url}


def main():
    import os
    lo = int(os.environ.get('WARM_FROM', '0'))
    hi = int(os.environ.get('WARM_TO', str(len(TARGETS))))
    rows = []
    for name, ra, dec in TARGETS[lo:hi]:
        ra_s, dec_s = snap(ra), snap(dec)
        for r in RADII:
            got = call(ra_s, dec_s, r)
            rows.append({'name': name, 'ra': ra_s, 'dec': dec_s, 'r': r, **got})
            time.sleep(GAP)
            print('%-28s ra%8.2f dec%7.2f r%.2f  %s  %5.2fs  n=%-4s %-6s %s' %
                  (name, ra_s, dec_s, r, 'OK ' if got['ok'] else 'ERR', got['sec'],
                   got.get('n'), got.get('cache'), got.get('src') or got.get('err', '')))
    # 2차 — 캐시 히트 확인(같은 주소를 한 번 더)
    time.sleep(1.0)
    hits = []
    for row in rows[:12]:
        got2 = call(row['ra'], row['dec'], row['r'])
        hits.append(got2.get('cache'))
        print('  ↻ %-24s r%.2f  %5.2fs  %s' % (row['name'], row['r'], got2['sec'], got2.get('cache')))
    okn = sum(1 for r in rows if r['ok'])
    print('\n워밍 %d/%d 성공 · 2차 확인 HIT %d/%d' %
          (okn, len(rows), sum(1 for h in hits if h == 'HIT'), len(hits)))
    json.dump({'base': BASE, 'rows': rows}, open('/workspace/screenshots/sweep34/warm-gaia.json', 'w'),
              ensure_ascii=False, indent=1)
    return 0 if okn == len(rows) else 1


if __name__ == '__main__':
    sys.exit(main())
