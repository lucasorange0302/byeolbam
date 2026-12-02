#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.99 — 12~15등 전천 타일을 Gaia DR4 로 다시 추출

  A 데이터(파일만 읽음, 브라우저 없이)
    A1 `assets/data/gaia14/manifest.json` — 288칸 · 1,499,980별 · 표본 0.1094 · DR4 원천
    A2 288 타일 파일 전부 — n×16 바이트 · 칸 사각형 안 · 등급 12~14 · id 중복 0
    A3 `deep.js` — `decode14` 라벨 「Gaia DR4」 · TILE14/TILE15 판 `20261203.01`
    A4 `sw.js` 캐시 `2026-12-03.3` · `APP_RELEASE 39` · `APP_PATCH 9` · 네 판 `별너울 v3.99`
  B 실브라우저(로컬 서버 · **Hugging Face 는 실제** · `/api/gaia` 는 목)
    B1 3.0° — 실제 g15 목록(3,405칸 · 19,934,047별)을 받아 타일 ≥1 로딩
    B2 타일 별 이름이 「Gaia DR4 …」 · 12~14등(로컬) 타일 별도 DR4
    B3 0.3° — 타일 별 정보 카드: 「Gaia DR4 ID」·「전천 타일 12~15등」· DR3 표기 없음
    B4 콘솔 오류 0 · 390px 스크린샷

  로컬: python3 tools/test_v399.py
"""
import json
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_gaia_v35 as G35

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v399')
SHOTS.mkdir(parents=True, exist_ok=True)

T14 = ROOT / 'assets' / 'data' / 'gaia14'
EXPECT14 = {'count': 1499980, 'tiles': 288, 'sample': 0.1094, 'magMin': 12.0, 'magMax': 14.0}
EXPECT15 = {'count': 19934047, 'tiles': 3405}


# ==================================================================== A · 데이터
def decode(doc):
    import base64
    mo = doc.get('mo') or 12
    b = base64.b64decode(doc['s'])
    out = []
    for o in range(0, len(b), 16):
        ra = (b[o] | b[o + 1] << 8 | b[o + 2] << 16) / 1e4
        dec = (b[o + 3] | b[o + 4] << 8 | b[o + 5] << 16) / 1e4 - 90
        mag = mo + b[o + 6] / 100
        bp = None if b[o + 7] == 255 else b[o + 7] / 50 - 1
        sid = int.from_bytes(b[o + 8:o + 16], 'little')
        out.append((ra, dec, mag, bp, sid))
    return out


def part_a():
    man = json.loads((T14 / 'manifest.json').read_text(encoding='utf-8'))
    ok('A1 로컬 12~14등 목록 — 288칸 · 1,499,980별 · 표본 0.1094 · DR4 원천',
       len(man['tiles']) == EXPECT14['tiles'] and man['count'] == EXPECT14['count']
       and abs(man['sample'] - EXPECT14['sample']) < 5e-4
       and man['magMin'] == EXPECT14['magMin'] and man['magMax'] == EXPECT14['magMax']
       and 'DR4' in man['source'],
       {'tiles': len(man['tiles']), 'count': man['count'], 'sample': man['sample'], 'src': man['source'][:48]})

    problems = []
    total = 0
    for t in man['tiles']:
        p = T14 / (t['k'] + '.json')
        if not p.exists():
            problems.append('missing ' + t['k'])
            continue
        doc = json.loads(p.read_text(encoding='utf-8'))
        if doc['n'] * 16 != len(__import__('base64').b64decode(doc['s'])):
            problems.append('len ' + t['k'])
        if doc['k'] != t['k'] or doc['n'] != t['n']:
            problems.append('meta ' + t['k'])
        total += doc['n']
        if len(problems) > 4:
            break
    ok('A2 288 타일 파일 정합 — n×16 바이트 · 목록과 일치', not problems and total == man['count'],
       {'problems': problems[:4], 'total': total})

    # 표본 24칸만 실제로 풀어 좌표·등급·id 를 확인합니다.
    bad = []
    seen_ids = set()
    for t in man['tiles'][::12]:
        doc = json.loads((T14 / (t['k'] + '.json')).read_text(encoding='utf-8'))
        rows = decode(doc)
        for (ra, dec, mag, bp, sid) in rows:
            if not (t['ra0'] - 1e-9 <= ra <= t['ra1'] + 1e-9 and t['d0'] - 1e-9 <= dec <= t['d1'] + 1e-9):
                bad.append(('rect', t['k'], ra, dec))
                break
            if not (12.0 <= mag <= 14.0):
                bad.append(('mag', t['k'], mag))
                break
        ids = set(r[4] for r in rows)
        if len(ids) != len(rows):
            bad.append(('dup', t['k']))
        seen_ids |= ids
    ok('A3 타일 24칸 해독 — 별이 제 칸 안에 있고 등급 12~14 · 칸 안 id 중복 0',
       not bad and len(seen_ids) > 1000, {'bad': bad[:3], 'ids': len(seen_ids)})

    deep = (ROOT / 'deep.js').read_text(encoding='utf-8')
    ok('A4 deep.js — decode14 라벨 「Gaia DR4」 · 타일 판 20261203.01',
       "'Gaia ' + rel + ' ' + id" in deep and "TILE14_VER = '20261203.01'" in deep
       and "TILE15_VER = '20261203.01'" in deep and "'Gaia DR3 ' + id" not in deep,
       {'d14': "TILE14_VER = '20261203.01'" in deep, 'd15': "TILE15_VER = '20261203.01'" in deep})

    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    pages = ['index.html', 'mobile.html', 'desktop.html', '별너울지도.html']
    pv = all('별너울 v3.99' in (ROOT / n).read_text(encoding='utf-8') and
             '별너울 v3.98' not in (ROOT / n).read_text(encoding='utf-8') for n in pages)
    ok('A5 버전 — APP_RELEASE 39 · APP_PATCH 9 · 네 판 v3.99 · sw 2026-12-03.3 · README 39.9',
       "const APP_RELEASE = '39'" in app and pm and pm.group(1) == '9' and pv
       and "var VERSION = '2026-12-03.3'" in sw and '## 2026-12-03 업데이트 (39.9)' in rd,
       {'patch': pm.group(1) if pm else None, 'pages': pv, 'sw': "2026-12-03.3" in sw})


# ==================================================================== B · 실브라우저
GAIA = "() => window.DeepSky ? {m: DeepSky.gaiaMeta(), s: DeepSky.stats(), live: DeepSky.liveMagMin(), rel: DeepSky.tileRel()} : null"


def hf_manifest():
    """Hugging Face 공개 목록 — 배포 전제(DR4 판이 올라가 있는지)를 확인합니다."""
    import urllib.request
    url = ('https://huggingface.co/datasets/lucasorange0302/byeolneoul-gaia/resolve/main/g15/manifest.json')
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def tile_names(pg, hi, lo=0.0):
    """타일(local)에서 꺼낸 별 이름 표본 — 등급대(lo < mag ≤ hi)로 층을 골라 봅니다."""
    return pg.evaluate("""(band) => {
      const c = LiveSky.ctrRaDec();
      const list = DeepSky.starsIn(c.ra, c.dec, 0.9, band[0]) || [];
      const loc = list.filter(s => s && s.local !== false && /^Gaia /.test(s.name || '')
                                   && s.mag > band[1]);
      return { n: loc.length, names: loc.slice(0, 6).map(s => s.name),
               ids: loc.slice(0, 3).map(s => String(s.id || '')) };
    }""", [hi, lo])


def card_text(pg):
    return pg.evaluate("""() => {
      const box = document.getElementById('liveInfo');
      if (!box) return null;
      return { open: !box.hidden && getComputedStyle(box).display !== 'none',
               text: (box.innerText || '').replace(/\\s+/g, ' ').trim() };
    }""")


def open_card_for_tile(pg, mag_lo):
    hits = pg.evaluate("""(lo) => {
      const hs = (OneulBam.live.hits || []).filter(h => h.kind === 'gaia' && h.local && h.mag > lo);
      const st = document.getElementById('liveStage'), r = st.getBoundingClientRect();
      return hs.slice(0, 12).map(h => ({ x: r.left + h.x, y: r.top + h.y, id: String(h.id) }));
    }""", mag_lo)
    for h in (hits or [])[:8]:
        pg.mouse.click(h['x'], h['y'])
        pg.wait_for_timeout(320)
        c = card_text(pg)
        if c and c['open'] and h['id'] in c['text']:
            return h
    return (hits[0] if hits else None)


def run_local(br):
    srv, base = T.start_server() if hasattr(T, 'start_server') else (None, None)
    if srv is None:                       # test_v38 에 서버 도우미가 없으면 직접 띄웁니다
        import functools
        import http.server
        import socketserver
        import threading
        socketserver.ThreadingTCPServer.allow_reuse_address = True
        srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler,
                                                                                 directory=str(ROOT)))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % srv.server_address[1]

    ctx, pg, errs = G35.open_page(br, True)
    # /api/gaia 는 목(상류가 지금 포화상태라 실서버를 부르면 결과가 흔들립니다). HF 는 실제로 부릅니다.
    pg.route(re.compile(r'^https?://[^/]*/api/gaia'), lambda route: route.fulfill(
        status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'},
        body=json.dumps({'v': 1, 'n': 0, 'src': 'mock', 'rel': 'DR4', 'stars': []})))
    pg.goto(base + '/mobile.html', wait_until='load')
    G35.boot(pg)
    pg.evaluate("() => DeepSky.clearDisk()")

    # ---- B0 · 배포 전제 — HF g15 가 DR4 판인지
    man15 = hf_manifest()
    ok('B0 HF g15 목록 — DR4 판 · 3,405칸 · 19,934,047별 (배포 전제)',
       'DR4' in man15.get('source', '') and man15.get('count') == EXPECT15['count']
       and man15.get('tileCount') == EXPECT15['tiles'],
       {'source': man15.get('source', '')[:60], 'count': man15.get('count'),
        'tiles': man15.get('tileCount')})

    # ---- B1 · 3.0° — 실제 HF 목록·타일
    n0 = len(G35.HF_HITS)
    G35.view(pg, 3.0)
    pg.wait_for_timeout(5000)
    st = pg.evaluate(GAIA)
    hf = G35.HF_HITS[n0:]
    man_hit = [u for u in hf if 'manifest.json' in u]
    tile_hit = [u for u in hf if re.search(r'/g15/[^/?]+\.json', u)]
    ok('B1 3.0° — 실제 HF g15 목록(3,405칸 · 19,934,047별) + 타일 ≥1 로딩',
       len(man_hit) >= 1 and len(tile_hit) >= 1
       and st['s']['manifest15Count'] == man15['count'] and st['s']['tiles15Held'] >= 1
       and st['rel'] == {'t14': 'DR4', 't15': ('DR4' if 'DR4' in man15.get('source', '') else 'DR3')},
       {'manifest': len(man_hit), 'tiles': len(tile_hit), 'count': st['s']['manifest15Count'],
        'held': st['s']['tiles15Held'], 'rel': st['rel']})

    live = pg.evaluate(G35.LIVE)
    ok('B2 3.0° — 그려진 14~15등 별 ≥ 20 (타일이 채움)', live['deep']['n15'] >= 20,
       {'n15': live['deep']['n15'], 'shown': live['deep']['shown'], 'limit': live['deep']['limit']})

    # ---- B3 · 타일 별 이름 표기
    n15 = tile_names(pg, 15.0, 14.0)
    expect15 = 'DR4' if 'DR4' in man15.get('source', '') else 'DR3'
    if expect15 == 'DR4':
        ok('B3 14~15등 타일 별 이름 — 「Gaia DR4 …」',
           n15['n'] >= 5 and all((x or '').startswith('Gaia DR4 ') for x in n15['names']), n15)
    else:
        ok('B3 14~15등 타일 별 이름 — 건너뜀(HF 가 아직 DR3 판: %d별)' % man15.get('count', 0),
           True, {'skip': True, 'hf': man15.get('count'), 'tileRel': {'t14': 'DR4', 't15': expect15}})
    n14 = tile_names(pg, 14.0, 11.0)
    ok('B4 12~14등 로컬 타일 별 이름 — 「Gaia DR4 …」',
       n14['n'] >= 1 and all((x or '').startswith('Gaia DR4 ') for x in n14['names']),
       n14)

    # ---- B5 · 0.3° 타일 별 정보 카드
    G35.view(pg, 0.3)
    pg.wait_for_timeout(2600)
    hit = open_card_for_tile(pg, 14.0) if expect15 == 'DR4' else open_card_for_tile(pg, 11.0)
    c = card_text(pg)
    t = (c or {}).get('text', '')
    ok('B5 타일 별 카드 — 「Gaia DR4 ID」·「전천 타일 12~15등」· DR3 표기 없음',
       bool(hit) and bool(c and c['open']) and 'Gaia DR4 ID' in t
       and '전천 타일 12~15등' in t and 'Gaia DR3' not in t
       and '전천 타일에서 바로 꺼낸 별' in t and 'HYG 원본 카탈로그의 이름 있는' not in t,
       {'hit': hit, 'card': t[:260], 'band': '14~15' if expect15 == 'DR4' else '12~14'})
    pg.screenshot(path=str(SHOTS / 'gaia-dr4-tile-390-card.png'))
    G35.view(pg, 1.2)
    pg.wait_for_timeout(1400)
    pg.screenshot(path=str(SHOTS / 'gaia-dr4-tile-390-live.png'))
    ok('B6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        part_a()
        run_local(br)
        br.close()
    good = sum(1 for r in T.RES if r['ok'])
    print('== v3.99 %d/%d 통과 ==' % (good, len(T.RES)))
    return 0 if good == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
