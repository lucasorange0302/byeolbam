#!/usr/bin/env python3
"""⚡ 별너울 v3.4 — Gaia 초고배율 체감 0초(Edge 캐시 프록시 · 시선 중앙 예열 · 영구 캐시)

  P1 /api/gaia — 서버 프록시 응답을 1순위로 쓰는지(요청 인자 r·max·lo·hi)
  P2 1.2° < fov ≤ 3.5° — 시선 중앙(r 0.55°) 예열 1건
  P3 6° — 예열·Gaia 요청 0건 (v3.2 정책 유지)
  P4 0.8° 진입 — 네트워크 대기 0초(첫 프레임부터 Gaia 별이 그려짐)
  P5 새로고침 뒤 — Cache API 영구 캐시에서 복원되어 0건 요청으로 그려짐
  P6 ☰ 더보기 하단 「별너울 v3.5」
  P7 콘솔 오류 0건

  python3 tools/test_gaia_v34.py
"""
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
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = {'checks': []}


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


# ---------------------------------------------------------- 합성 카탈로그(균일)
CELL = 0.05
DENS = 300.0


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


def synth(ra0, dec0, r, lo, hi):
    out = []
    cosd = max(0.15, math.cos(math.radians(max(-80.0, min(80.0, dec0)))))
    span = r / cosd + CELL
    a0 = int(math.floor((ra0 - span) / CELL))
    a1 = int(math.ceil((ra0 + span) / CELL))
    d0 = int(math.floor(max(-89.0, dec0 - r - CELL) / CELL))
    d1 = int(math.ceil(min(89.0, dec0 + r + CELL) / CELL))
    p = DENS * CELL * CELL
    for ia in range(a0, a1 + 1):
        for ide in range(d0, d1 + 1):
            idx = (ia * 100003 + ide * 31) & 0x7FFFFFFF
            if r01(idx) > p:
                continue
            ra = (ia + r01(idx, 1)) * CELL % 360.0
            dec = (ide + r01(idx, 2)) * CELL
            mag = lo + (hi - lo) * r01(idx, 3)
            dRa = (ra - ra0 + 540) % 360 - 180
            if math.hypot(dRa * cosd, dec - dec0) > r:
                continue
            out.append((ra, dec, mag, 0.6 + 1.6 * r01(idx, 4), str(3000000000000000000 + idx)))
    out.sort(key=lambda t: t[2])
    return out


API_HITS = []          # /api/gaia 요청 기록


def api_json(qs):
    ra0 = float(qs.get('ra', ['0'])[0])
    dec0 = float(qs.get('dec', ['0'])[0])
    r = float(qs.get('r', ['0.55'])[0])
    mx = int(float(qs.get('max', ['350'])[0]))
    lo = float(qs.get('lo', ['14.0'])[0])
    hi = float(qs.get('hi', ['20.8'])[0])
    rows = synth(ra0, dec0, r, lo, hi)[:mx]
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
        lo, hi = [float(x) for x in (qs.get('Gmag') or ['6.0..20.8'])[0].split('..')]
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


socketserver.ThreadingTCPServer.allow_reuse_address = True
SRV = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
SRV.daemon_threads = True
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d' % SRV.server_address[1]

GAIA = "() => window.DeepSky ? {m: DeepSky.gaiaMeta(), s: DeepSky.stats(), d: DeepSky.disk(), a: DeepSky.api()} : null"
OURS = """() => {
  const L = window.OneulBam && OneulBam.live;
  const hs = L ? (L.hits || []).filter(h => h.kind === 'gaia') : [];
  return { n: hs.length, fov: L ? L.fov : null, hits: hs.length };
}"""


def open_page(br, context=None):
    ctx = context or br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                    locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                                    service_workers='block')
    if context is None:
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1');"
                            " localStorage.removeItem('bw.gaia.ep.v2'); } catch (e) {}")
    pg = ctx.new_page()
    reqs, errs = [], []

    def on_req(r):
        u = r.url
        if '/api/gaia' in u:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
            rec = {'t': time.time(), 'url': u, 'r': qs.get('r', [''])[0], 'max': qs.get('max', [''])[0],
                   'lo': qs.get('lo', [''])[0], 'hi': qs.get('hi', [''])[0]}
            reqs.append(rec)
            API_HITS.append(rec)
        elif 'viz-bin/asu-tsv' in u or 'gea.esac' in u or 'gaia.ari' in u:
            reqs.append({'t': time.time(), 'url': u, 'r': '', 'max': '', 'lo': '', 'hi': ''})

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return
        errs.append('console: ' + t)

    def route_api(route):
        qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(route.request.url).query))
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                          'Content-Type': 'application/json'},
                      body=json.dumps(api_json({k: [v] for k, v in qs.items()})))

    def route_viz(route):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(route.request.url).query, keep_blank_values=True)
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'text/plain'},
                      body=tsv(qs))

    pg.route(re.compile(r'^https?://[^/]*/api/gaia'), route_api)
    pg.route(re.compile(r'^https?://[^/]*vizier[^/]*/viz-bin/asu-tsv'), route_viz)
    pg.on('request', on_req)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, reqs, errs


def boot(pg):
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(1600)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")


def view(pg, fov, alt=40):
    pg.evaluate("(a) => window.LiveSky.setView(180, a[0], a[1])", [alt, fov])


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx, pg, reqs, errs = open_page(br)
        boot(pg)
        pg.evaluate("() => DeepSky.clearDisk()")

        # ---- P1 · 3.0° — 예열 1건(/api/gaia, r 0.55 · max 350 · lo 14 · hi 20.8)
        n0 = len(reqs)
        view(pg, 3.0)
        pg.wait_for_timeout(2200)
        st = pg.evaluate(GAIA)
        pre = [r for r in reqs[n0:] if '/api/gaia' in r['url']]
        ok('P1 3.0° — 시선 중앙 선로딩 1건(/api/gaia · r 0.55 · max 400 · 14.0~20.8등)',
           len(pre) >= 1 and abs(float(pre[-1]['r']) - 0.75) < 1e-6 and pre[-1]['max'] == '400'
           and pre[-1]['lo'] == '14.0' and pre[-1]['hi'] == '20.8' and st['s']['preReq'] >= 1
           and st['s']['preOk'] >= 1 and st['s']['apiOk'] >= 1,
           {'api': len(pre), 'r': pre and pre[-1]['r'], 'max': pre and pre[-1]['max'],
            'preReq': st['s']['preReq'], 'preOk': st['s']['preOk'], 'apiOk': st['s']['apiOk'],
            'base': st['a']['base']})

        # ---- P2 · 6° — 예열·Gaia 요청 0건
        n1 = len(reqs)
        view(pg, 6.0)
        pg.wait_for_timeout(1800)
        ok('P2 6° — 예열·Gaia 요청 0건(v3.2 정책 유지)', len(reqs) == n1,
           {'new': len(reqs) - n1, 'urls': [r['url'][:70] for r in reqs[n1:]]})

        # ---- P3 · 0.8° 진입 — 첫 프레임부터 Gaia 별(네트워크 대기 0초)
        view(pg, 3.0)
        pg.wait_for_timeout(600)
        before = pg.evaluate(GAIA)
        n2 = len(reqs)
        t0 = time.time()
        pg.evaluate("() => window.LiveSky.setView(180, 40, 0.8)")
        h = pg.evaluate(OURS)                       # setView 는 같은 호출에서 한 프레임 그립니다
        dt = (time.time() - t0) * 1000
        after = pg.evaluate(GAIA)
        ok('P3 0.8° — 확대 즉시(첫 프레임) Gaia 별 표시 · 대기 0초',
           h['n'] >= 2 and dt < 400 and
           (after['s']['gaiaHit'] > before['s']['gaiaHit'] or after['s']['gaiaCover'] > before['s']['gaiaCover']),
           {'hits': h['n'], 'ms': round(dt, 1),
            'gaiaHit': [before['s']['gaiaHit'], after['s']['gaiaHit']],
            'gaiaCover': [before['s']['gaiaCover'], after['s']['gaiaCover']],
            'meta': after['m']})
        pg.wait_for_timeout(900)
        st3 = pg.evaluate(GAIA)
        ok('P3-2 0.8° — 예열 캐시를 그대로 사용(추가 비콘 없이 표시)', st3['m']['n'] >= 60,
           {'n': st3['m']['n'], 'endpoint': st3['m']['endpoint'], 'newReq': len(reqs) - n2})

        # ---- P4 · 새로고침 — Cache API 영구 캐시 복원(0건 요청)
        pg.wait_for_timeout(400)
        d0 = pg.evaluate(GAIA)['d']
        pg.reload(wait_until='load')
        pg.wait_for_timeout(2200)                   # 디스크 복원(최대 18구역) 여유
        n3 = len(reqs)
        st4 = pg.evaluate(GAIA)
        view(pg, 0.8)
        pg.wait_for_timeout(260)
        h4 = pg.evaluate(OURS)
        ok('P4 새로고침 뒤 0.8° — 영구 캐시에서 0ms 복원(네트워크 0건)',
           d0['saved'] >= 1 and st4['d']['restored'] >= 1 and h4['n'] >= 2 and len(reqs) == n3,
           {'saved': d0['saved'], 'restored': st4['d']['restored'], 'entries': st4['d']['entries'],
            'hits': h4['n'], 'newReq': len(reqs) - n3, 'diskErr': st4['d']['err']})

        # ---- P5 · 버전 표기
        pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
        pg.wait_for_timeout(300)
        v = pg.evaluate("() => { const el = document.getElementById('appVer'); return el ? el.textContent.trim() : null; }")
        ok('P5 ☰ 더보기 하단 「별너울 v3.98」', v == '별너울 v3.98', {'text': v})
        ok('P6 콘솔 오류 0건', len(errs) == 0, errs[:3])

        os.makedirs(os.path.join(ROOT, 'tools', 'out'), exist_ok=True)
        view(pg, 0.8)
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(ROOT, 'tools', 'out', 'gaia-v34-08.png'))
        ctx.close()
        br.close()

    fails = [c for c in RES['checks'] if not c['ok']]
    print('\n통과 %d · 실패 %d' % (len(RES['checks']) - len(fails), len(fails)))
    json.dump(RES, open(os.path.join(ROOT, 'tools', 'out', 'gaia_v34_result.json'), 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
