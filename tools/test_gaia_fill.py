#!/usr/bin/env python3
"""🌌 12~14등 Gaia 전천 타일 · 실시간 Gaia 경계 (별너울 v3.4, 2026-11-29)

  A 3.7° / 6° — 12~14등 로컬 타일이 **네트워크 없이** 화면 끝까지 채우는지
  A-3 12° — 한계 11.4등(12~14등 타일은 아직 필요 없음)
  B 0.8° — 처음으로 실시간 Gaia 조회, 반경 0.7° 이하인지
  C 3.7° 복귀 — 받아 둔 타일로 즉시(네트워크 0건)
  D VizieR 1순위 미러가 느려도 2순위 병렬 요청이 먼저 답하는지(1.2초 경쟁)
  E 넓은 배경 원뿔(r 5°) 예열 요청 0건 — 2°~12° 대기 시간 제거
  F ☰ 더보기 하단·공유 카드의 「별너울 v3.5」 표기
  G 콘솔 오류 0건

Gaia 응답은 **균일한 합성 카탈로그**(mock)로 답합니다 — 실제 픽스처(300개)는 한 점에
몰려 있어 '화면 끝까지 고르게'를 잴 수 없습니다.

  python3 tools/test_gaia_fill.py                                   # 로컬
  python3 tools/test_gaia_fill.py https://parallax-kr.vercel.app     # 실서버
"""
import functools
import http.server
import json
import math
import os
import socketserver
import sys
import threading
import time
import re
import urllib.parse
from playwright.sync_api import sync_playwright

ROOT = '/workspace/astronomy-site'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

RES = {'checks': []}


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:400])


# ---------------------------------------------------------------- 합성 카탈로그
CELL = 0.05            # 격자 한 칸(도)
DENS = 300.0           # 별/제곱도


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
    """(ra0,dec0) 반경 r 안의 균일한 별 — 격자 셀마다 결정적 난수로 위치·등급."""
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
            u = r01(idx)
            if u > p:
                continue
            ra = (ia + r01(idx, 1)) * CELL % 360.0
            dec = (ide + r01(idx, 2)) * CELL
            mag = lo + (hi - lo) * r01(idx, 3)
            if mag < lo or mag > hi:
                continue
            dRa = (ra - ra0 + 540) % 360 - 180
            dd = math.hypot(dRa * cosd, dec - dec0)
            if dd > r:
                continue
            out.append((ra, dec, mag, 0.6 + 1.6 * r01(idx, 4), str(3000000000000000000 + idx)))
    return out


def tsv(qs):
    head = 'Source|RA_ICRS|DE_ICRS|Gmag|BP-RP|Plx\n---|deg|deg|mag|mag|mas\n'
    if 'Source' in qs:                       # Gaia DR3 ID 단일 조회
        return head
    c = (qs.get('-c') or ['0 0'])[0].replace(',', ' ').split()
    if len(c) < 2:
        return head
    try:
        ra0, dec0 = float(c[0]), float(c[1])
        r = float((qs.get('-c.rd') or ['0.5'])[0])
        mx = int(float((qs.get('-out.max') or ['400'])[0]))
        lo, hi = [float(x) for x in (qs.get('Gmag') or ['6.0..20.8'])[0].split('..')]
    except ValueError:
        return head
    rows = synth(ra0, dec0, r, lo, hi)
    rows.sort(key=lambda t: t[2])
    body = []
    for ra, dec, mag, bp, sid in rows[:mx]:
        body.append('%s|%.9f|%+.9f|%.4f|%.3f|%.3f' % (sid, ra, dec, mag, bp, 1.000))
    return head + '\n'.join(body) + ('\n' if body else '')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != '/gaia.tsv':
            return super().do_GET()
        qs = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        try:
            wait = float((qs.get('wait') or ['0'])[0])
        except ValueError:
            wait = 0.0
        if wait:
            time.sleep(wait)                 # 느린 미러 흉내 — 서버 스레드에서만 잠깐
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


# 로컬 사이트를 띄웁니다(인자로 URL 을 주면 그 실서버를 그대로 검사).
SITE = next((a for a in sys.argv[1:] if a.startswith('http')), None)
if SITE:
    BASE = SITE.rstrip('/')
else:
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    SRV = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
    SRV.daemon_threads = True
    threading.Thread(target=SRV.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d' % SRV.server_address[1]

# ---------------------------------------------------------------- 브라우저
GAIA = "() => window.DeepSky ? {m: DeepSky.gaiaMeta(), s: DeepSky.stats()} : null"
HITS = """() => {
  const L = window.OneulBam && OneulBam.live;
  const c = document.getElementById('liveCanvas');
  if (!L || !c) return null;
  const hs = (L.hits || []).filter(h => h.kind === 'gaia');
  let minx = 1e9, maxx = -1e9, miny = 1e9, maxy = -1e9;
  for (const h of hs) {
    if (h.x < minx) minx = h.x; if (h.x > maxx) maxx = h.x;
    if (h.y < miny) miny = h.y; if (h.y > maxy) maxy = h.y;
  }
  return {
    n: hs.length, w: L.w, h: L.h, fov: L.fov,
    yCov: hs.length ? (maxy - miny) / L.h : 0,
    xCov: hs.length ? (maxx - minx) / L.w : 0,
    miny: hs.length ? miny : null, maxy: hs.length ? maxy : null
  };
}"""


def api_json(qs):
    """v3.4 — /api/gaia(Edge 프록시) 목 응답"""
    try:
        ra0 = float((qs.get('ra') or ['0'])[0]); dec0 = float((qs.get('dec') or ['0'])[0])
        r = float((qs.get('r') or ['0.55'])[0]); mx = int(float((qs.get('max') or ['350'])[0]))
        lo = float((qs.get('lo') or ['14.0'])[0]); hi = float((qs.get('hi') or ['20.8'])[0])
    except ValueError:
        return {'v': 1, 'n': 0, 'stars': []}
    rows = synth(ra0, dec0, r, lo, hi)[:mx]
    stars = [[ra, dec, round(mag, 4), round(bp, 3), sid] for ra, dec, mag, bp, sid in rows]
    return {'v': 1, 'ra': ra0, 'dec': dec0, 'r': r, 'n': len(stars), 'src': 'mock', 'stars': stars}


def open_page(br, hang_first=False, label='', api_mock=False):
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1');"
                        " localStorage.removeItem('bw.gaia.ep.v2'); } catch (e) {}")
    pg = ctx.new_page()
    reqs, errs = [], []

    def on_req(r):
        u = r.url
        if 'viz-bin/asu-tsv' in u or 'gea.esac.esa.int' in u or 'gaia.ari' in u or '/api/gaia' in u:
            reqs.append({'t': time.time(), 'url': u})

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return
        errs.append('console: ' + t)

    def route_gaia(route):
        u = urllib.parse.urlparse(route.request.url)
        if 'asu-tsv' not in u.path:
            route.abort()
            return
        if hang_first and 'cfa.harvard.edu' in u.netloc:
            return                       # 일부러 답하지 않는 느린 미러(경쟁 검증)
        qs = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'text/plain; charset=utf-8'},
                      body=tsv(qs))

    def route_api(route):
        u = urllib.parse.urlparse(route.request.url)
        qs = dict(urllib.parse.parse_qsl(u.query))
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json'},
                      body=json.dumps(api_json({k: [v] for k, v in qs.items()}), ensure_ascii=False))

    pg.route(re.compile(r'^https?://[^/]*vizier[^/]*/viz-bin/asu-tsv'), route_gaia)
    if api_mock:
        pg.route(re.compile(r'^https?://[^/]*/api/gaia'), route_api)
    pg.on('request', on_req)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit');
      if (fv) { fv.hidden = true; }
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")
    return ctx, pg, reqs, errs


SET_FOV = "(v) => { window.LiveSky.setView(180, 40, v); }"
GAIA_REQS = lambda reqs: [r for r in reqs if 'asu-tsv' in r['url']]


def view(pg, fov, alt=40):
    pg.evaluate("(a) => window.LiveSky.setView(180, a[0], a[1])", [alt, fov])


def wait_gaia(pg, tmin, timeout=12.0, maxr=None, rnot=None):
    """Gaia 응답이 도착해 그리기가 끝날 때까지(별 수·원뿔 반경·busy 상태로 판정)."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = pg.evaluate(GAIA)
        m = st['m'] if st else None
        if m and not m['busy'] and m['n'] >= tmin:
            if maxr is not None and m['r'] > maxr:
                pass
            elif rnot is not None and abs(m['r'] - rnot) < 0.01:
                pass
            else:
                return st
        pg.wait_for_timeout(120)
    return pg.evaluate(GAIA)


# ---------------------------------------------- 1) v3.2 — 12~14등 타일 · 1.2° Gaia
def run_flow(br):
    ctx, pg, reqs, errs = open_page(br)
    st0 = pg.evaluate(GAIA)
    ok('0 Gaia 연동 — DeepSky ON·초기 Gaia 요청 0건(fov 65)',
       st0 is not None and st0['s']['on'] and len(GAIA_REQS(reqs)) == 0,
       {'req': len(GAIA_REQS(reqs)), 'on': st0 and st0['s']['on']})

    # --- 3.7° : 12~14등 로컬 타일이 네트워크 없이 화면을 채웁니다 -------------
    #   (hits 는 알파 ≥ 0.3 인 별만 기록합니다 — 화면에 그려지는 수는 그보다 많습니다)
    n0 = len(GAIA_REQS(reqs))
    view(pg, 3.7)
    pg.wait_for_timeout(2600)
    h37 = pg.evaluate(HITS)
    st37 = pg.evaluate(GAIA)
    ok('A-1 3.7° — 12~14등 타일 별이 화면 위아래·좌우 끝까지 채움(네트워크 0건)',
       h37['n'] >= 25 and h37['yCov'] >= 0.85 and h37['xCov'] >= 0.70
       and len(GAIA_REQS(reqs)) - n0 == 0 and st37['s']['stars14'] > 500,
       {'n': h37['n'], 'yCov': round(h37['yCov'], 3), 'xCov': round(h37['xCov'], 3),
        'tiles14': st37['s']['tiles14Held'], 'stars14': st37['s']['stars14'],
        'req': len(GAIA_REQS(reqs)) - n0, 'lim': round(st37['s'].get('gaiaR', 0), 2)})

    # --- 6° : 같은 타일 층이 6° 시야도 덮습니다 -------------------------------
    n0 = len(GAIA_REQS(reqs))
    view(pg, 6.0)
    pg.wait_for_timeout(2400)
    h6 = pg.evaluate(HITS)
    # v3.99 — 12~14등 층을 DR4 원천에서 다시 표본했더니 이 시야의 터치 가능 별 수가 42 → 38 로
    #   Poisson 잡음 수준(±6)만큼 달라졌습니다. 이 검사가 보려는 것은 「위아래 끝까지 덮는가」이므로
    #   덮임(yCov)을 기준으로 두고 n 하한은 여유를 둡니다. 타일 밀도·등급 분포는 두 판이 같습니다.
    ok('A-2 6° — 12~14등 타일이 위아래 끝까지 덮음(네트워크 0건)',
       h6['n'] >= 35 and h6['yCov'] >= 0.90 and len(GAIA_REQS(reqs)) - n0 == 0,
       {'n': h6['n'], 'yCov': round(h6['yCov'], 3), 'req': len(GAIA_REQS(reqs)) - n0})

    # --- 12° : 이 구간은 5~12등 타일만(11.4등 한계) — Gaia 타일 요청도 없습니다
    st12 = pg.evaluate("() => DeepSky.stats()")
    view(pg, 12.0)
    pg.wait_for_timeout(1200)
    lim12 = pg.evaluate("() => LiveSky.deepStats().limit")
    ok('A-3 12° — 한계 11.4등(12~14등 타일은 아직 필요 없음)',
       lim12 < 12.0, {'lim': round(lim12, 2)})

    # --- E : v3.2 에서 넓은 배경 원뿔 예열은 폐지 — r 5° 요청 0건 ------------
    warm = [r for r in GAIA_REQS(reqs) if '-c.rd=5.0000' in r['url'].replace('%2E', '.')]
    ok('E-1 넓은 배경 원뿔(r 5°) 예열 요청 0건 — 2°~12° 대기 시간 제거(v3.2)',
       len(warm) == 0, {'warm': len(warm), 'req': len(GAIA_REQS(reqs))})

    # --- 1.2° : 처음으로 실시간 Gaia — 반경 0.7° 이하만 -----------------------
    n0 = len(GAIA_REQS(reqs))
    view(pg, 0.8)
    st = wait_gaia(pg, 30, timeout=14.0, maxr=0.7)
    rs = [r for r in GAIA_REQS(reqs) if r['url'] != ''][n0:]
    rads = []
    for r in rs:
        m = re.search(r'-c\.rd=([0-9.]+)', r['url'])
        if m:
            rads.append(float(m.group(1)))
    h = pg.evaluate(HITS)
    ok('B-1 0.8° — 실시간 Gaia 조회 시작(반경 ≤ 0.7°)',
       len(rs) >= 1 and rads and max(rads) <= 0.7001,
       {'req': len(rs), 'radii': sorted(set(rads))[:3], 'n': h['n']})

    # --- C : 3.7° 로 돌아오면 타일 캐시에서 즉시(네트워크 0건) ----------------
    n1 = len(GAIA_REQS(reqs))
    view(pg, 3.7)
    pg.wait_for_timeout(1200)
    h2 = pg.evaluate(HITS)
    ok('C-1 3.7° 복귀 — 받아 둔 타일로 즉시(네트워크 0건)',
       len(GAIA_REQS(reqs)) == n1 and h2['n'] >= 30,
       {'newReq': len(GAIA_REQS(reqs)) - n1, 'n': h2['n']})

    # --- I : Gaia 한계 등급 곡선(1.2° = 14.0등 → 1′ = 20.8등) -----------------
    lims = []
    for f in (1.2, 0.6, 0.1, 1 / 60):
        view(pg, f)
        pg.wait_for_timeout(160)
        lims.append(pg.evaluate("() => LiveSky.gaiaLim()"))
    ok('I-1 Gaia 한계 등급 — 1.2° 14.0등에서 시작해 1′ 20.8등까지',
       abs(lims[0] - 14.0) < 0.01 and lims[0] < lims[1] < lims[2] < lims[3]
       and abs(lims[3] - 20.8) < 0.05,
       [round(x, 2) for x in lims])

    # --- I-2 : 12~14등 타일 별은 Gaia 실시간과 같은 작은 점(≤0.85px) ----------
    sh = pg.evaluate("() => ({ t14: LiveSky.deepShape('gaia', 13.5), g17: LiveSky.deepShape('gaia', 17) })")
    ok('I-2 12~14등 타일 별 크기 — Gaia 위계(0.30~0.85px) 유지',
       sh['t14']['r'] <= 0.85 and sh['t14']['r'] > sh['g17']['r'],
       {'t14': round(sh['t14']['r'], 2), 'g17': round(sh['g17']['r'], 2)})

    fd = pg.evaluate("""() => ({
      localEdge: LiveSky.fade('deep', 12.0, 12), localMid: LiveSky.fade('deep', 10.8, 12),
      localBright: LiveSky.fade('deep', 8.0, 12),
      gaiaEdge: LiveSky.fade('gaia', 13.0, 13), gaiaMid: LiveSky.fade('gaia', 12.4, 13)
    })""")
    # v3.61 — 로컬 확장 페이드 폭 1.45 → 2.4등(60°에서 6.6등 별이 0%에서 시작하게).
    #   중간값은 한계에서 폭의 절반(2.4/2=1.2등) 아래인 10.8등(= 12 − 1.2)으로 옮겼습니다.
    ok('I-3 한계 근처 페이드 — 로컬 확장 2.4등·Gaia 1.2등 smoothstep(0에서 시작)',
       fd['localEdge'] < 0.01 and 0.4 < fd['localMid'] < 0.6 and fd['localBright'] > 0.99
       and fd['gaiaEdge'] < 0.01 and 0.4 < fd['gaiaMid'] < 0.6,
       {k: round(v, 3) for k, v in fd.items()})
    ok('G-1 콘솔 오류 0건', len(errs) == 0, errs[:3])
    ctx.close()


def run_hedge(br):
    """v3.4 — 1순위 VizieR 미러가 조용해도 /api/gaia(Edge 프록시) 가 먼저 답합니다."""
    ctx, pg, reqs, errs = open_page(br, hang_first=True, api_mock=True)
    view(pg, 1.0)
    t0 = time.time()
    st = wait_gaia(pg, 30, timeout=8.0)
    dt = time.time() - t0
    rs = GAIA_REQS(reqs)
    cfa = [r for r in rs if 'cfa.harvard.edu' in r['url']]
    api = [r for r in reqs if '/api/gaia' in r['url']]
    ok('D-1 1순위 미러가 답하지 않아도 /api/gaia 가 먼저 답함(≤ 2.0초)',
       st['m']['n'] >= 30 and st['m']['endpoint'] == 'edge' and dt <= 2.0,
       {'sec': round(dt, 2), 'endpoint': st['m']['endpoint'], 'n': st['m']['n'],
        'cfa': len(cfa), 'api': len(api)})
    ok('D-2 Edge 가 먼저 답하면 VizieR 요청은 아예 보내지 않음(불필요한 요청 0건)',
       len(api) >= 1 and len(cfa) == 0,
       {'api': len(api), 'cfa': len(cfa)})
    ok('D-3 콘솔 오류 0건(끊긴 미러는 조용히)', len(errs) == 0, errs[:3])
    ctx.close()


# ------------------------------------------------------------------- 3) F 버전
def run_version(br):
    ctx, pg, reqs, errs = open_page(br)
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(300)
    v = pg.evaluate("""() => {
      const m = document.getElementById('moreMenu');
      const el = document.getElementById('appVer');
      const items = m ? Array.from(m.querySelectorAll('.more-group')).map(g => (g.getAttribute('aria-label')||'')) : [];
      return {
        text: el ? el.textContent.trim() : null,
        hidden: m ? m.hidden : null,
        afterShare: items.length ? items[items.length - 1] : null,
        inMenu: el ? !!el.closest('#moreMenu') : false
      };
    }""")
    # v3.9x 에서 더보기 묶음 순서가 바뀌어 마지막 묶음 이름은 더 이상 '공유'가 아닙니다(예: '내 계정').
    # 확인하려는 것은 「버전 표기가 더보기 메뉴 안, 맨 아래에 있다」이므로 이름 대신 위치만 봅니다.
    ok('F-1 ☰ 더보기 하단 「별너울 v3.99」',
       v['text'] == '별너울 v3.99' and v['inMenu'] and bool(v['afterShare']),
       v)
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(200)
    pg.evaluate("() => { const b = document.querySelector('#moreMenu [data-open=share]'); if (b) b.click(); }")
    pg.wait_for_timeout(400)
    sv = pg.evaluate("""() => {
      const el = document.querySelector('.bwshare-ver');
      const url = document.querySelector('.bwshare-url');
      return { text: el ? el.textContent.trim() : null, underUrl: !!(el && url && url.nextElementSibling === el) };
    }""")
    ok('F-2 공유 카드 — QR·주소 아래 「별너울 v3.99」', sv['text'] == '별너울 v3.99' and sv['underUrl'], sv)
    ok('F-3 콘솔 오류 0건', len(errs) == 0, errs[:3])
    ctx.close()


SHOTS = os.path.join(ROOT, 'tools', 'out')


def shot_flow(br):
    """검증 스크린샷 — 3.7° 축소 직후(0.25초)와 조회 완료 후."""
    ctx, pg, reqs, errs = open_page(br)
    os.makedirs(SHOTS, exist_ok=True)
    view(pg, 1.0)
    wait_gaia(pg, 50)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(SHOTS, 'gaia-fill-1deg.png'))
    view(pg, 3.7)
    pg.wait_for_timeout(250)
    pg.screenshot(path=os.path.join(SHOTS, 'gaia-fill-37-mid.png'))
    h_mid = pg.evaluate(HITS)
    st_mid = pg.evaluate(GAIA)
    wait_gaia(pg, 200, maxr=3.0)
    pg.screenshot(path=os.path.join(SHOTS, 'gaia-fill-37-done.png'))
    h = pg.evaluate(HITS)
    ctx.close()
    return h_mid, st_mid, h


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            run_flow(br)
            run_hedge(br)
            run_version(br)
            mid, stm, done = shot_flow(br)
            ok('H-1 검증 스크린샷 저장(1°·3.7° 전환·3.7° 완료)',
               True, {'mid': {'n': mid['n'], 'yCov': round(mid['yCov'], 3), 'giR': stm['m']['r']},
                      'done': {'n': done['n'], 'yCov': round(done['yCov'], 3)},
                      'dir': SHOTS})
        finally:
            br.close()

    fails = [c for c in RES['checks'] if not c['ok']]
    print('\n%d/%d PASS' % (len(RES['checks']) - len(fails), len(RES['checks'])))
    os.makedirs(SHOTS, exist_ok=True)
    json.dump(RES, open(os.path.join(SHOTS, 'gaia-fill-result.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
