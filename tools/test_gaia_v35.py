#!/usr/bin/env python3
"""🌌 별너울 v3.5 — 14~15등 Gaia DR3 타일(Hugging Face) 연결 검증

  P1 6° — 확장 ON 이어도 HF(g15) 요청 0건 (반경 3° 초과 → 필요할 때만)
  P2 3.0° — g15 목록 1건 + 타일 요청 ≥1 · 14~15등 별이 화면에 그려짐
  P3 0.8° — 12~14등(로컬) → 14~15등(HF)이 끊김 없이 채워짐 · 실시간 14등 요청 없음
  P4 0.3° — 실시간 /api/gaia 요청 하한 lo=15.0 (타일이 15등까지 맡음)
  P5 source_id 중복 0 — 타일과 실시간이 같은 별을 두 번 그리지 않음
  P6 확장 OFF — 0.8° 로 확대해도 HF·/api 요청 0건
  P7 ☰ 더보기 하단 「별너울 v3.72」 · 콘솔 오류 0건

  로컬(목)  : python3 tools/test_gaia_v35.py
  실서버    : python3 tools/test_gaia_v35.py https://parallax-kr.vercel.app/
              (실서버는 HF·/api 를 실제로 부르고, 모바일/데스크톱 0.8°·3° 스크린샷을 남깁니다)
"""
import base64
import functools
import http.server
import json
import math
import os
import re
import socketserver
import sys
import threading
import time
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tools', 'out')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = {'checks': []}

API_HITS = []      # /api/gaia 요청
HF_HITS = []       # huggingface.co(g15) 요청


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:460])


# ---------------------------------------------------------------- 합성 하늘
CELL = 0.02
DENS = 420.0          # 14~15등 별밀도(deg^-2) — 실제 Gaia 값(약 485)에 가깝게


def h32(i):
    x = (i * 2654435761) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 2246822519) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 3266489917) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def r01(i, salt=0):
    return h32((i + salt * 7919) & 0xFFFFFFFF) / 4294967296.0


DUP_IDS = [str(9000000000000000000 + i) for i in range(6)]   # 타일과 실시간 양쪽에 넣을 별


def synth(ra0, dec0, r, lo, hi, extra=(), id_base=9100000000000000000):
    """원뿔 안의 별 — 등급은 lo..hi, source_id 는 결정적으로."""
    out = list(extra)
    cosd = max(0.15, math.cos(math.radians(max(-80.0, min(80.0, dec0)))))
    span = r / cosd + CELL
    a0 = int(math.floor((ra0 - span) / CELL))
    a1 = int(math.ceil((ra0 + span) / CELL))
    d0 = int(math.floor(max(-89.0, dec0 - r - CELL) / CELL))
    d1 = int(math.ceil(min(89.0, dec0 + r + CELL) / CELL))
    p = DENS * CELL * CELL
    for ia in range(a0, a1 + 1):
        for ide in range(d0, d1 + 1):
            idx = (ia * 100003 + ide * 31 + 7) & 0x7FFFFFFF
            if r01(idx) > p:
                continue
            ra = (ia + r01(idx, 1)) * CELL % 360.0
            dec = (ide + r01(idx, 2)) * CELL
            mag = lo + (hi - lo) * r01(idx, 3)
            dRa = (ra - ra0 + 540) % 360 - 180
            if math.hypot(dRa * cosd, dec - dec0) > r:
                continue
            out.append((ra, dec, mag, 0.4 + 1.8 * r01(idx, 4), str(id_base + idx)))
    out.sort(key=lambda t: t[2])
    return out


def tile_bytes(rows):
    buf = bytearray()
    for ra, dec, mag, bp, sid in rows:
        ra_i = int(round(ra * 1e4)) % 3600000
        dec_i = int(round((dec + 90) * 1e4))
        mag_i = max(0, min(255, int(round((mag - 14.0) * 100))))
        bp_i = 255 if bp is None else max(0, min(254, int(round((bp + 1) * 50))))
        buf += ra_i.to_bytes(3, 'little')
        buf += dec_i.to_bytes(3, 'little')
        buf.append(mag_i)
        buf.append(bp_i)
        buf += int(sid).to_bytes(8, 'little')
    return base64.b64encode(bytes(buf)).decode('ascii')


FIX = {'manifest': None, 'tiles': {}}


def build_fixture(ra, dec, half=2.2):
    """시선 중심을 덮는 14~15등 타일 1칸 + 목록 — 타일과 실시간에 같은 id 6개를 넣습니다."""
    rows = synth(ra, dec, half * 1.05, 14.0, 15.0)
    # 중복 검사용 — 타일 안에서 15.00등으로 넣고, 실시간 응답에도 같은 id 를 넣습니다.
    for i, sid in enumerate(DUP_IDS):
        ang = i * 1.1
        rows.append(((ra + 0.02 * math.cos(ang)) % 360, dec + 0.02 * math.sin(ang), 15.0, 0.9, sid))
    rows.sort(key=lambda t: t[2])
    body = tile_bytes(rows)
    key = 'hT-000-000'
    tile = {'k': key, 'lv': 1, 'ra0': (ra - half) % 360, 'ra1': (ra - half) % 360 + 2 * half,
            'd0': dec - half, 'd1': dec + half, 'n': len(rows), 'mo': 14, 'enc': 'b16', 's': body}
    FIX['tiles'][key] = tile
    FIX['manifest'] = {
        'v': 'test', 'dataset': 'lucasorange0302/byeolneoul-gaia', 'magMin': 14.0, 'magMax': 15.0,
        'enc': 'b16', 'recBytes': 16, 'mo': 14, 'count': len(rows), 'tileCount': 1,
        'tiles': [{k: tile[k] for k in ('k', 'lv', 'ra0', 'ra1', 'd0', 'd1', 'n')} | {'b': len(body)}]
    }
    FIX['tiles'][key]['b'] = len(body)
    return len(rows)


# ---------------------------------------------------------------- 목 서버
def api_json(qs):
    ra0 = float(qs.get('ra', ['0'])[0])
    dec0 = float(qs.get('dec', ['0'])[0])
    r = float(qs.get('r', ['0.2'])[0])
    mx = int(float(qs.get('max', ['400'])[0]))
    lo = float(qs.get('lo', ['14.0'])[0])
    hi = float(qs.get('hi', ['20.8'])[0])
    extra = []
    if lo <= 15.0 <= hi:
        for i, sid in enumerate(DUP_IDS):
            ang = i * 1.1
            extra.append(((ra0 + 0.02 * math.cos(ang)) % 360, dec0 + 0.02 * math.sin(ang), 15.0, 0.9, sid))
    rows = synth(ra0, dec0, r, max(lo, 15.0), hi, extra=extra, id_base=9200000000000000000)[:mx]
    stars = [[round(t[0], 6), round(t[1], 6), round(t[2], 4), round(t[3], 3), t[4]] for t in rows]
    return {'v': 1, 'ra': ra0, 'dec': dec0, 'r': r, 'lo': lo, 'hi': hi,
            'n': len(stars), 'src': 'mock', 'stars': stars}


def tsv(qs):
    head = 'Source|RA_ICRS|DE_ICRS|Gmag|BP-RP|Plx\n---|deg|deg|mag|mag|mas\n'
    try:
        c = (qs.get('-c') or ['0 0'])[0].replace(',', ' ').split()
        ra0, dec0 = float(c[0]), float(c[1])
        r = float((qs.get('-c.rd') or ['0.5'])[0])
        mx = int(float((qs.get('-out.max') or ['400'])[0]))
        lo, hi = [float(x) for x in (qs.get('Gmag') or ['14.0..20.8'])[0].split('..')]
    except (ValueError, IndexError):
        return head
    body = ['%s|%.9f|%+.9f|%.4f|%.3f|%.3f' % (sid, ra, dec, mag, bp, 1.0)
            for ra, dec, mag, bp, sid in synth(ra0, dec0, r, lo, hi)[:mx]]
    return head + '\n'.join(body) + ('\n' if body else '')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == '/gaia.tsv':
            qs = urllib.parse.parse_qs(u.query, keep_blank_values=True)
            body = tsv(qs).encode('utf-8')
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        return super().do_GET()


# ---------------------------------------------------------------- 페이지 준비
GAIA = "() => window.DeepSky ? {m: DeepSky.gaiaMeta(), s: DeepSky.stats(), d: DeepSky.disk(), a: DeepSky.api(), live: DeepSky.liveMagMin(), tiles: DeepSky.tiles15().length} : null"
LIVE = """() => {
  const L = window.LiveSky;
  const hs = window.OneulBam && OneulBam.live ? (OneulBam.live.hits || []) : [];
  const g = hs.filter(h => h.kind === 'gaia');
  return {
    fov: L ? L.fov() : null,
    deep: L ? L.deepStats() : null,
    n: g.length,
    ids: g.map(h => String(h.id || '')),
    dupIds: g.filter(h => h.id != null && h.local).length,
    live15: g.filter(h => !h.local && h.mag > 15.0).length,
    tile15: g.filter(h => h.local && h.mag > 14.0).length,
    mags: g.slice(0, 8).map(h => Math.round(h.mag * 100) / 100)
  };
}"""


def open_page(br, deep_on=True, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','%s');"
                        " localStorage.removeItem('bw.gaia.ep.v2'); } catch (e) {}" % ('1' if deep_on else '0'))
    pg = ctx.new_page()
    errs = []

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return
        errs.append('console: ' + t)

    def on_req(r):
        u = r.url
        if 'huggingface.co/' in u:
            HF_HITS.append(u)
        elif '/api/gaia' in u:
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query))
            if not API_HITS or API_HITS[-1] is not qs:
                API_HITS.append(qs)

    pg.on('request', on_req)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs


def install_mocks(pg, base):
    """HF(g15) 목록·타일과 /api/gaia 목을 붙입니다(로컬 검증용)."""
    def route_hf(route):
        u = route.request.url
        if '/g15/manifest.json' in u:
            if not FIX['manifest']:
                route.fulfill(status=503, headers={'Access-Control-Allow-Origin': '*'}, body='no fixture')
                return
            route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                              'Content-Type': 'application/json'},
                          body=json.dumps(FIX['manifest']))
            return
        m = re.search(r'/g15/([^/?]+)\.json', u)
        doc = FIX['tiles'].get(m.group(1)) if m else None
        if not doc:
            route.fulfill(status=404, headers={'Access-Control-Allow-Origin': '*'}, body='no tile')
            return
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                          'Content-Type': 'application/json'},
                      body=json.dumps(doc))

    def route_api(route):
        qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(route.request.url).query))
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                          'Content-Type': 'application/json'},
                      body=json.dumps(api_json({k: [v] for k, v in qs.items()})))

    def route_viz(route):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(route.request.url).query, keep_blank_values=True)
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'text/plain'},
                      body=tsv(qs))

    pg.route(re.compile(r'^https://huggingface\.co/.*'), route_hf)
    pg.route(re.compile(r'^https?://[^/]*/api/gaia'), route_api)
    pg.route(re.compile(r'^https?://[^/]*vizier[^/]*/viz-bin/asu-tsv'), route_viz)


def boot(pg):
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")


def view(pg, fov, alt=40, az=180):
    pg.evaluate("(a) => window.LiveSky.setView(a[0], a[1], a[2])", [az, alt, fov])


# ---------------------------------------------------------------- 검증
def run_local(br):
    srv_handler = functools.partial(Q, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), srv_handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d' % srv.server_address[1]

    ctx, pg, errs = open_page(br, True)
    install_mocks(pg, base)
    pg.goto(base + '/mobile.html', wait_until='load')
    boot(pg)
    pg.evaluate("() => DeepSky.clearDisk()")

    # ---- P1 · 넓은 시야(6°)에서는 HF 요청 0건 — 그 사이 시선 중심을 읽어 목 타일을 만듭니다
    n0 = len(HF_HITS)
    view(pg, 6.0)
    pg.wait_for_timeout(1600)
    st = pg.evaluate(GAIA)
    ctr = pg.evaluate("() => LiveSky.ctrRaDec()")
    n_stars = build_fixture(ctr['ra'], ctr['dec'])
    ok('P1 6° — 확장 ON 이어도 14~15등 타일·목록 요청 0건(반경 3.6° 초과)',
       len(HF_HITS) == n0 and st['s']['tiles15Held'] == 0 and st['s']['manifest15Count'] == 0,
       {'hf': len(HF_HITS) - n0, 'tiles15': st['s']['tiles15Held'], 'm15': st['s']['manifest15Count'],
        'urls': [u[-60:] for u in HF_HITS[n0:]], 'ctr': ctr})

    # ---- P2 · 3.0° — 목록 1건 + 타일 로딩 + 14~15등 별 표시
    n1 = len(HF_HITS)
    view(pg, 3.0)
    pg.wait_for_timeout(2600)
    h3 = pg.evaluate(LIVE)
    st3 = pg.evaluate(GAIA)
    hf = HF_HITS[n1:]
    ok('P2 3.0° — g15 목록 1건 + 타일 ≥1 + 14~15등 별이 그려짐',
       len([u for u in hf if 'manifest.json' in u]) == 1
       and len([u for u in hf if re.search(r'/g15/[^/?]+\.json', u)]) >= 1
       and st3['s']['manifest15Count'] == n_stars and st3['s']['tiles15Held'] >= 1
       and h3['tile15'] >= 5 and h3['deep']['n15'] >= 5,
       {'manifest': len([u for u in hf if 'manifest.json' in u]), 'tiles': st3['s']['tiles15Held'],
        'count': st3['s']['manifest15Count'], 'fixture': n_stars, 'tile15Hits': h3['tile15'],
        'drawn15': h3['deep']['n15'], 'shown': h3['deep']['shown'], 'limit': h3['deep']['limit']})

    # ---- P3 · 0.8° — 타일이 14~15등을 채우고, 실시간 14등 요청은 없음
    n2 = len(API_HITS)
    view(pg, 0.8)
    pg.wait_for_timeout(1500)
    h8 = pg.evaluate(LIVE)
    st8 = pg.evaluate(GAIA)
    api = API_HITS[n2:]
    ok('P3 0.8° — 14~15등 타일이 시야를 채움 · 실시간 lo=14 요청 0건(하한 15.0)',
       h8['deep']['n15'] >= 20 and st8['live'] == 15.0
       and not [q for q in api if q.get('lo') == '14.0'],
       {'drawn15': h8['deep']['n15'], 'shown': h8['deep']['shown'], 'liveMin': st8['live'],
        'api': [{k: q.get(k) for k in ('lo', 'hi')} for q in api][:3]})

    # ---- P4 · 0.3° — 실시간 조회 하한 lo=15.0 · P5 중복 0
    n3 = len(API_HITS)
    view(pg, 0.3)
    pg.wait_for_timeout(2200)
    h03 = pg.evaluate(LIVE)
    st03 = pg.evaluate(GAIA)
    api = API_HITS[n3:]
    lo15 = [q for q in api if q.get('lo') == '15.0']
    ok('P4 0.3° — 실시간 /api/gaia 요청 하한 lo=15.0 · 15등 이상 별 표시',
       len(lo15) >= 1 and h03['live15'] >= 5 and h03['deep']['dup'] >= len(DUP_IDS),
       {'api': [{k: q.get(k) for k in ('lo', 'hi', 'max')} for q in api][:3],
        'live15': h03['live15'], 'dup': h03['deep']['dup'], 'drawn15': h03['deep']['n15']})

    ids = h03['ids']
    dupd = len(ids) - len(set(ids))
    ok('P5 source_id 중복 0 — 타일과 실시간이 같은 별을 두 번 그리지 않음',
       dupd == 0 and len(ids) > 0 and h03['deep']['dup'] >= len(DUP_IDS),
       {'hits': len(ids), 'dup': dupd, 'filtered': h03['deep']['dup'], 'mags': h03['mags']})

    # ---- P7 · 버전 표기
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(350)
    v = pg.evaluate("() => { const el = document.getElementById('appVer'); return el ? el.textContent.trim() : null; }")
    ok('P7 ☰ 더보기 하단 「별너울 v3.99」', v == '별너울 v3.99', {'text': v})
    # 더보기 창을 닫고 라이브 화면으로 되돌립니다(스크린샷용)
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click();"
                " const m = document.querySelector('.more-sheet, #moreSheet, #morePanel'); if (m) m.hidden = true; }")
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    # ---- P6 · 확장 OFF — 0.8° 에서도 HF·/api 요청 0건 (ON 판은 먼저 닫아 섭임 방지)
    os.makedirs(OUT, exist_ok=True)
    for fov in (0.8, 3.0):
        view(pg, fov)
        pg.wait_for_timeout(900)
        pg.screenshot(path=os.path.join(OUT, 'gaia-v35-local-%.1f.png' % fov))
    ctx.close()
    ctx2, pg2, errs2 = open_page(br, False)
    install_mocks(pg2, base)
    off0 = (len(HF_HITS), len(API_HITS))
    pg2.goto(base + '/mobile.html', wait_until='load')
    boot(pg2)
    view(pg2, 0.8)
    pg2.wait_for_timeout(1800)
    view(pg2, 0.3)
    pg2.wait_for_timeout(1200)
    st6 = pg2.evaluate(GAIA)
    ok('P6 확장 OFF — 0.8°·0.3° 로 확대해도 HF·/api 요청 0건',
       len(HF_HITS) == off0[0] and len(API_HITS) == off0[1]
       and st6['s']['tiles15Held'] == 0 and st6['s']['manifest15Count'] == 0,
       {'hf': len(HF_HITS) - off0[0], 'api': len(API_HITS) - off0[1],
        'tiles15': st6['s']['tiles15Held'], 'm15': st6['s']['manifest15Count']})

    ok('P8 콘솔 오류 0건(ON·OFF 모두)', len(errs) == 0 and len(errs2) == 0, (errs + errs2)[:3])
    ctx2.close()
    srv.shutdown()


def run_server(br, base):
    """실서버 — 실 HF 타일·실 /api 로 확인하고 모바일/데스크톱 스크린샷을 남깁니다."""
    errs_all = []
    host = urllib.parse.urlparse(base).netloc.split('.')[0].replace('lucasorange0302', 'pages')
    for label, vp, mobile in (('모바일', (390, 844), True), ('데스크톱', (1280, 800), False)):
        ctx, pg, errs = open_page(br, True, vp, mobile)
        pg.goto(base.rstrip('/') + '/mobile.html' if mobile else base.rstrip('/') + '/desktop.html',
                wait_until='load')
        boot(pg)
        pg.evaluate("() => { try { DeepSky.clearDisk(); } catch (e) {} }")
        view(pg, 6.0)
        pg.wait_for_timeout(1200)
        n0 = len(HF_HITS)
        view(pg, 3.0)
        pg.wait_for_timeout(8000)          # HF 첫 타일(중간값 109KB)·목록(318KB)
        h3 = pg.evaluate(LIVE)
        st3 = pg.evaluate(GAIA)
        n_api0 = len(API_HITS)
        perf = pg.evaluate("() => { const c = LiveSky.ctrRaDec(); const t = performance.now();"
                            " for (let i = 0; i < 20; i++) DeepSky.starsIn(c.ra, c.dec, 1.8, 15);"
                            " return Math.round((performance.now() - t) / 20 * 100) / 100; }")
        print('  starsIn(반경 1.8°, 3,405칸 목록) 평균 %.2f ms' % perf)
        ok('%s 3.0° 실서버 — HF g15 목록·타일 로딩 · 14~15등 별 표시' % label,
           st3['s']['manifest15Count'] == 20060005 and st3['s']['tiles15Held'] >= 1
           and h3['deep']['n15'] >= 10 and len(HF_HITS) > n0,
           {'m15': st3['s']['manifest15Count'], 'tiles15': st3['s']['tiles15Held'],
            'hf': len(HF_HITS) - n0, 'n15': h3['deep']['n15'], 'shown': h3['deep']['shown'],
            'starsIn_ms': perf, 'lastErr': st3['s']['lastErr']})
        view(pg, 0.8)
        pg.wait_for_timeout(2500)
        h8 = pg.evaluate(LIVE)
        ok('%s 0.8° 실서버 — 타일이 14~15등을 채움(그려진 별 %d개)' % (label, h8['deep']['n15']),
           h8['deep']['n15'] >= 10 and not [q for q in API_HITS[n_api0:] if q.get('lo') == '14.0'],
           {'n15': h8['deep']['n15'], 'shown': h8['deep']['shown'],
            'apiLo': [q.get('lo') for q in API_HITS[n_api0:]][:4]})
        for fov in (0.8, 3.0):
            view(pg, fov)
            pg.wait_for_timeout(1200)
            p = os.path.join(OUT, 'gaia-v35-%s-%s-%.1f.png' % (host, 'mob' if mobile else 'desk', fov))
            pg.screenshot(path=p)
            print('  shot', p)
        ok('%s 실서버 — 콘솔 오류 0건' % label, len(errs) == 0, errs[:3])
        errs_all += errs
        ctx.close()
    return errs_all


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        if target:
            run_server(br, target)
        else:
            run_local(br)
        br.close()

    os.makedirs(OUT, exist_ok=True)
    fails = [c for c in RES['checks'] if not c['ok']]
    print('\n통과 %d · 실패 %d' % (len(RES['checks']) - len(fails), len(fails)))
    json.dump(RES, open(os.path.join(OUT, 'gaia_v35_result.json'), 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
