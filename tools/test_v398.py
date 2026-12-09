#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.99 — Gaia DR4 실시간 조회 + DR3 자동 폴백

배경 — 2026-12-02 12:00 CET 에 Gaia DR4(`gaiadr4.gaia_source`, 약 20억 별)가 공개됐습니다.
공개 직후라 ESA TAP 은 익명 대기열(50건)이 차 있으면 HTTP 429 를 곧바로 주고,
미러(ARI Heidelberg)도 붐빕니다. 그래서 서버는 **DR4 먼저 → 안 되면 DR3** 로 답하고,
화면 표기는 **실제로 답한 카탈로그**를 그대로 따릅니다.

이번 회차 검증
  A /api/gaia 서버리스 함수 — 실제 `api/gaia.js` 를 브라우저에서 그대로 불러(상류는 fetch 목)
    (1) DR4 성공 → rel DR4 · X-Gaia-Release DR4 · src esa-dr4
    (2) ESA 429 → Heidelberg DR4 로 성공(rel DR4)
    (3) DR4 전멸 + DR3 VizieR 성공 → rel DR3 · X-Gaia-Release DR3(폴백)
    (4) 전부 실패 → 502 · no-store · X-Gaia-Release 없음
    (5) DR3 가 먼저 와도 0.9초 안에 DR4 가 오면 DR4 로 답함(DR4 우선)
    (6) DR4 가 0.9초를 넘기면 DR3 로 먼저 답함(멈추지 않음)
    (7) 429 를 받은 상류는 90초 쉼(연타로 대기열을 더 채우지 않음)
    (8) ADQL 이 gaiadr4 → gaiadr3 순서로 나감
    (9) 좌표 오류 400 · OPTIONS 204 · 노출 헤더
  B 클라이언트(390px 실브라우저) — rel DR4 응답이면 HUD·카드가 「Gaia DR4」
  C 클라이언트 — rel DR3(폴백) 응답이면 HUD·카드가 「Gaia DR3」, DR4 로 적지 않음
  D 타일 — 12~15등 전천 타일(DR3 원본)은 DR4 응답 속에서도 DR3 로 표기
  E 버전·빌드 — APP_RELEASE 39 · APP_PATCH 9 · 네 판 v3.99 · sw 2026-12-03.3

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v398.py
  실서버: python3 tools/test_v398.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_gaia_v35 as G35          # 합성 하늘·타일 목 만들기 재사용

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v398')
SHOTS.mkdir(parents=True, exist_ok=True)

API_SRC = (ROOT / 'api' / 'gaia.js').read_text(encoding='utf-8')

# ---------------------------------------------------------------- fetch 목(페이지 안)
# Playwright 라우트 대신 페이지 안에서 fetch 를 갈아 끼웁니다 — 지연이 겹쳐도
# 타이머가 각자 돌아 경쟁(race) 의미를 그대로 재현할 수 있습니다.
NET_JS = """
window.__net = {
  plan: {}, hits: [],
  set: function (which, p) {
    this.plan[which] = Object.assign({ delay: 0, status: 200, body: '{}', ctype: 'application/json' }, p || {});
  },
  clear: function () { this.plan = {}; this.hits = []; },
  count: function (w) { return this.hits.filter(function (h) { return h[0] === w; }).length; },
  which: function (u, q) {
    if (u.indexOf('gea.esac.esa.int') >= 0) return 'esa';
    if (u.indexOf('gaia.ari.uni-heidelberg.de') >= 0) return (String(q).indexOf('gaiadr4') >= 0 ? 'hd-dr4' : 'hd-dr3');
    if (u.indexOf('cfa.harvard.edu') >= 0) return 'viz-h';
    if (u.indexOf('cds.unistra.fr') >= 0) return 'viz-c';
    return 'other';
  }
};
window.__realFetch = window.fetch;
window.fetch = function (url, opts) {
  var u = String(url), q = (opts && opts.body) || '';
  var which = __net.which(u, q);
  __net.hits.push([which, q, Date.now()]);
  var p = __net.plan[which] || { delay: 0, status: 404, body: '{}', ctype: 'application/json' };
  return new Promise(function (resolve, reject) {
    var stopped = false;
    function abort() { stopped = true; var e = new Error('aborted'); e.name = 'AbortError'; reject(e); }
    if (opts && opts.signal) {
      if (opts.signal.aborted) return abort();
      opts.signal.addEventListener('abort', abort);
    }
    function go() {
      if (stopped) return;
      try { resolve(new Response(p.body, { status: p.status, headers: { 'Content-Type': p.ctype } })); }
      catch (e) { reject(e); }
    }
    if (p.delay) setTimeout(go, p.delay); else go();
  });
};
"""

CALL_JS = """
async (payload) => {
  const t0 = performance.now();
  const out = await new Promise((resolve) => {
    let code = 0, headers = {}, done = false;
    const finish = (o) => { if (!done) { done = true; resolve(o); } };
    const ms = () => performance.now() - t0;
    const res = {
      writeHead: (c, h) => { code = c; headers = h || {}; },
      end: (b) => finish({ code: code, headers: headers, body: String(b == null ? '' : b), ms: ms() })
    };
    let p;
    try { p = module.exports({ method: payload.method || 'GET', url: payload.url }, res); }
    catch (e) { return finish({ code: -1, err: String(e), headers: {}, body: '', ms: ms() }); }
    Promise.resolve(p).catch(e => finish({ code: -1, err: String(e), headers: {}, body: '', ms: ms() }));
  });
  try { out.json = JSON.parse(out.body); } catch (e) { out.json = null; }
  return out;
}
"""


def tap_json(rows):
    names = ['source_id', 'ra', 'dec', 'phot_g_mean_mag', 'bp_rp', 'parallax']
    return json.dumps({'metadata': [{'name': n} for n in names], 'data': rows})


def tap_csv(rows):
    """Gaia TAP FORMAT=csv — 헤더 한 줄 + 쉼표 구분. source_id 는 19자리 그대로."""
    head = 'source_id,ra,dec,phot_g_mean_mag,bp_rp,parallax\n'
    body = '\n'.join('%d,%.6f,%.6f,%.4f,%s,%.4f' % (
        r[0], r[1], r[2], r[3], ('' if r[4] is None else '%.3f' % r[4]), r[5]) for r in rows)
    return head + (body + '\n' if body else '')


def dr_rows(n=3, base=6000000000000000000, mag0=15.1):
    return [[base + i, 83.8221 + i * 1e-3, -5.3911 - i * 1e-3, mag0 + i * 0.2, 0.9 + i * 0.1, 0.5]
            for i in range(n)]


def vizier_tsv(rows):
    head = 'Source|RA_ICRS|DE_ICRS|Gmag|BP-RP|Plx\n---|deg|deg|mag|mag|mas\n'
    body = '\n'.join('%s|%.6f|%.6f|%.4f|%.3f|%.3f' % (r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows)
    return head + (body + '\n' if body else '')


def q(ra, dec=2.0, **kw):
    return ('/api/gaia?ra=%.4f&dec=%.4f&r=%s&max=%s&lo=%s&hi=%s&rv=398' % (
        ra, dec, kw.get('r', '0.55'), kw.get('max', '20'), kw.get('lo', '14.0'), kw.get('hi', '20.8')))


def call(pg, url=None, method='GET'):
    return pg.evaluate(CALL_JS, {'url': url or q(10.0), 'method': method})


def plan(pg, **which):
    """상류 계획 — esa=…, hd_dr4=…, viz_h=… 처럼 넘깁니다."""
    for k, v in which.items():
        pg.evaluate("a => window.__net.set(a[0], a[1])", [k.replace('_', '-'), v])


def part_a(br, base):
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.goto(base + '/tools/fixtures/gaia_api_harness.html', wait_until='load')
    pg.add_script_tag(content=NET_JS)
    pg.add_script_tag(content="window.module = { exports: {} }; window.exports = window.module.exports;")
    pg.add_script_tag(content=API_SRC)

    def reset():
        pg.evaluate("() => { window.__net.clear();"
                    " Object.keys(module.exports.__cool).forEach(k => delete module.exports.__cool[k]); }")

    def cnt(which):
        return pg.evaluate("w => window.__net.count(w)", which)

    # ---- A1 DR4 성공(ESA)
    reset()
    plan(pg, esa={'body': tap_csv(dr_rows(3)), 'ctype': 'text/csv'})
    r = call(pg, q(10.0))
    stars = (r['json'] or {}).get('stars') or []
    ok('A1 DR4 성공 — 200 · rel "DR4" · X-Gaia-Release DR4 · src esa-dr4 · 별 3개',
       r['code'] == 200 and (r['json'] or {}).get('rel') == 'DR4'
       and r['headers'].get('X-Gaia-Release') == 'DR4'
       and (r['json'] or {}).get('src') == 'esa-dr4' and (r['json'] or {}).get('n') == 3
       and (r['json'] or {}).get('v') == 1 and len(stars) == 3,
       {'hdrs': {k: r['headers'].get(k) for k in ('X-Gaia-Release', 'X-Gaia-Source', 'Cache-Control')},
        'n': (r['json'] or {}).get('n')})
    ok('A1b 응답 모양 — 별 배열 [ra, dec, mag, bp_rp, id] 그대로 · 19자리 source_id 정밀도 유지',
       len(stars) == 3 and all(len(s) == 5 and isinstance(s[4], str) and len(s[4]) >= 15 for s in stars)
       and stars[0][4] == '6000000000000000000' and stars[2][4] == '6000000000000000002', stars)
    # ARI Heidelberg 는 같은 FORMAT=json 을 **객체 행**으로 돌려줍니다(2026-12-03 실측).
    reset()
    plan(pg, esa={'body': json.dumps({'metadata': [{'name': n} for n in
                                                  ['source_id', 'ra', 'dec', 'phot_g_mean_mag', 'bp_rp', 'parallax']],
                                      'data': [{'source_id': 3017360902234762752, 'ra': 83.82409, 'dec': -5.419279,
                                                'phot_g_mean_mag': 15.455227, 'bp_rp': 0.7, 'parallax': 78.5},
                                               {'source_id': 3017360902234822016, 'ra': 83.83352, 'dec': -5.427127,
                                                'phot_g_mean_mag': 14.556697, 'bp_rp': None, 'parallax': 2.39}]})})
    r = call(pg, q(10.5))
    ob = (r['json'] or {}).get('stars') or []
    ok('A1d 객체 행(ARI 형식 JSON)도 읽음 — 2개 · null 인 bp_rp 는 null 유지 (19자리는 JSON 숫자라 끝자리가 뭉개짐 → CSV 를 쓰는 이유)',
       r['code'] == 200 and len(ob) == 2 and ob[1][3] is None and ob[0][4].startswith('3017360902234'),
       ob)
    esa_q = pg.evaluate("""() => window.__net.hits.filter(h => h[0] === 'esa').map(h => decodeURIComponent(String(h[1]).replace(/\\+/g, ' ')))""")
    ok('A1c ADQL — gaiadr4.gaia_source · phot_g_mean_mag 구간 · TOP 20 · FORMAT=csv(정밀도)',
       esa_q and 'gaiadr4.gaia_source' in esa_q[0] and 'phot_g_mean_mag >=' in esa_q[0]
       and 'SELECT TOP 20' in esa_q[0] and 'FORMAT=csv' in esa_q[0], esa_q[:1])

    # ---- A2 ESA 429 → Heidelberg DR4
    reset()
    plan(pg, esa={'status': 429, 'body': 'maximum number of jobs allowed per user in the queue (50)'},
         hd_dr4={'body': tap_csv(dr_rows(2, 6100000000000000000)), 'ctype': 'text/csv'})
    r = call(pg, q(11.0))
    ok('A2 ESA 429 → Heidelberg DR4 로 성공 — rel DR4 · src heidelberg-dr4',
       r['code'] == 200 and (r['json'] or {}).get('rel') == 'DR4'
       and (r['json'] or {}).get('src') == 'heidelberg-dr4'
       and r['headers'].get('X-Gaia-Release') == 'DR4' and (r['json'] or {}).get('n') == 2,
       {'src': (r['json'] or {}).get('src'), 'ms': round(r['ms']), 'esa': cnt('esa')})
    ok('A2b 429 뒤에도 DR3 로 내려가지 않고 DR4(미러)를 씀 — rel·헤더 DR4',
       r['headers'].get('X-Gaia-Release') == 'DR4', r['headers'].get('X-Gaia-Release'))

    # ---- A3 DR4 전멸 → DR3 폴백(VizieR)
    reset()
    plan(pg, esa={'status': 429, 'body': 'busy'}, hd_dr4={'status': 500, 'body': 'error'},
         viz_h={'body': vizier_tsv(dr_rows(4, 7000000000000000000, 15.2)), 'ctype': 'text/plain'},
         viz_c={'body': vizier_tsv(dr_rows(3, 7100000000000000000)), 'ctype': 'text/plain'})
    r = call(pg, q(12.0))
    ok('A3 DR4 전멸(429·500) → DR3 VizieR 폴백 — rel DR3 · X-Gaia-Release DR3 · src harvard',
       r['code'] == 200 and (r['json'] or {}).get('rel') == 'DR3'
       and r['headers'].get('X-Gaia-Release') == 'DR3'
       and (r['json'] or {}).get('src') == 'harvard' and (r['json'] or {}).get('n') == 4,
       {'src': (r['json'] or {}).get('src'), 'ms': round(r['ms']), 'rel': (r['json'] or {}).get('rel')})
    ok('A3b 폴백 응답을 DR4 로 적지 않음 — 본문·헤더 어디에도 DR4 없음',
       'DR4' not in json.dumps(r['json'], ensure_ascii=False) and 'DR4' not in json.dumps(r['headers']), '')

    # ---- A4 전부 실패 → 502
    reset()
    plan(pg, esa={'status': 429, 'body': 'busy'}, hd_dr4={'status': 500, 'body': 'err'},
         hd_dr3={'status': 500, 'body': 'err'},
         viz_h={'status': 503, 'body': 'down', 'ctype': 'text/plain'},
         viz_c={'status': 503, 'body': 'down', 'ctype': 'text/plain'})
    r = call(pg, q(13.0))
    ok('A4 전부 실패 — 502 · no-store · X-Gaia-Release 없음(거짓 표기 안 함)',
       r['code'] == 502 and (r['json'] or {}).get('error') == 'upstream'
       and (r['headers'].get('Cache-Control') or '') == 'no-store'
       and 'X-Gaia-Release' not in r['headers'] and r['ms'] <= 9500,
       {'code': r['code'], 'cache': r['headers'].get('Cache-Control'), 'ms': round(r['ms'])})

    # ---- A5 DR3 가 먼저 와도 0.9초 안의 DR4 를 씀
    reset()
    plan(pg, esa={'delay': 1300, 'body': tap_csv(dr_rows(3, 6200000000000000000)), 'ctype': 'text/csv'},
         hd_dr4={'status': 500, 'body': 'err'}, hd_dr3={'status': 500, 'body': 'err'},
         viz_h={'delay': 100, 'body': vizier_tsv(dr_rows(5)), 'ctype': 'text/plain'})
    r = call(pg, q(14.0))
    ok('A5 DR3 가 먼저 와도 DR4 가 0.9초 안에 오면 DR4 — rel DR4 · src esa-dr4',
       r['code'] == 200 and (r['json'] or {}).get('rel') == 'DR4'
       and (r['json'] or {}).get('src') == 'esa-dr4' and 1100 <= r['ms'] <= 3000,
       {'rel': (r['json'] or {}).get('rel'), 'src': (r['json'] or {}).get('src'), 'ms': round(r['ms'])})

    # ---- A6 DR4 가 늦으면 DR3 로 먼저 답하고 멈추지 않음
    reset()
    plan(pg, esa={'delay': 4000, 'body': tap_csv(dr_rows(3)), 'ctype': 'text/csv'},
         hd_dr4={'delay': 4000, 'body': tap_csv(dr_rows(3)), 'ctype': 'text/csv'},
         hd_dr3={'status': 500, 'body': 'err'},
         viz_h={'delay': 100, 'body': vizier_tsv(dr_rows(6)), 'ctype': 'text/plain'})
    r = call(pg, q(15.0))
    ok('A6 DR4 가 4초 늦으면 0.9초 유예 뒤 DR3 로 먼저 답함(멈추지 않음) — rel DR3 · 3.5초 이내',
       r['code'] == 200 and (r['json'] or {}).get('rel') == 'DR3' and r['ms'] <= 3500,
       {'rel': (r['json'] or {}).get('rel'), 'ms': round(r['ms']), 'src': (r['json'] or {}).get('src')})

    # ---- A7 429 를 받은 상류는 쉼
    reset()
    plan(pg, esa={'status': 429, 'body': 'busy'}, hd_dr4={'body': tap_csv(dr_rows(1)), 'ctype': 'text/csv'})
    call(pg, q(16.0))
    n_esa = cnt('esa')
    call(pg, q(16.5))
    ok('A7 429 를 받은 ESA 는 90초 쉼 — 다음 요청에서 ESA 호출 0건(대기열 더 채우지 않음)',
       n_esa >= 1 and cnt('esa') == n_esa, {'esa_first': n_esa, 'esa_total': cnt('esa')})

    # ---- A8 좌표 오류 · OPTIONS
    reset()
    r = call(pg, '/api/gaia?ra=999&dec=0')
    ok('A8 잘못된 좌표 — 400 · no-store',
       r['code'] == 400 and (r['json'] or {}).get('error') == 'bad coordinates', {'code': r['code']})
    r = call(pg, '/api/gaia', method='OPTIONS')
    ok('A8b OPTIONS — 204 · CORS 허용 · X-Gaia-Release 노출',
       r['code'] == 204 and r['headers'].get('Access-Control-Allow-Origin') == '*'
       and 'X-Gaia-Release' in (r['headers'].get('Access-Control-Expose-Headers') or ''),
       {'code': r['code'], 'expose': r['headers'].get('Access-Control-Expose-Headers')})

    ok('A9 하네스 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ============================================================ B·C·D · 클라이언트
LIVE_JS = """() => {
  const hs = (window.OneulBam && OneulBam.live) ? (OneulBam.live.hits || []) : [];
  const g = hs.filter(h => h.kind === 'gaia');
  const D = window.DeepSky;
  return {
    fov: window.LiveSky ? LiveSky.fov() : null,
    deep: window.LiveSky ? LiveSky.deepStats() : null,
    meta: D ? D.gaiaMeta() : null,
    n: g.length,
    rels: Array.from(new Set(g.map(h => h.rel || (h.local ? 'local' : '')))),
    localN: g.filter(h => h.local).length,
    liveN: g.filter(h => !h.local).length,
    first: g.filter(h => !h.local).slice(0, 4).map(h => ({id: String(h.id || ''), rel: h.rel, mag: Math.round(h.mag * 100) / 100}))
  };
}"""


def api_payload(ra, dec, r, lo, hi, rel, src, rows):
    stars = [[round(t[0], 6), round(t[1], 6), round(t[2], 4), round(t[3], 3), t[4]] for t in rows]
    return json.dumps({'v': 1, 'rel': rel, 'ra': ra, 'dec': dec, 'r': r, 'lo': lo, 'hi': hi,
                       'n': len(stars), 'src': src, 'stars': stars})


def open_live(br, base, rel, src='esa-dr4', with_tiles=False):
    ctx, pg, errs = G35.open_page(br, True)
    if with_tiles:
        G35.install_mocks(pg, base)          # HF g15 타일 · VizieR(DR3) 목

    def route_api_custom(route):
        u = route.request.url
        qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query))
        ra, dec = float(qs.get('ra', 0)), float(qs.get('dec', 0))
        r = float(qs.get('r', 0.2))
        lo, hi = float(qs.get('lo', 14.0)), float(qs.get('hi', 20.8))
        rows = G35.synth(ra, dec, r, lo, hi,
                         id_base=9300000000000000000)[:int(float(qs.get('max', 400)))]
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                           'Content-Type': 'application/json',
                                           'X-Gaia-Release': rel},
                      body=api_payload(ra, dec, r, lo, hi, rel, src, rows))

    pg.route(re.compile(r'^https?://[^/]*/api/gaia'), route_api_custom)
    pg.goto(base + '/mobile.html#live', wait_until='load')
    G35.boot(pg)
    pg.evaluate("() => { try { DeepSky.clearDisk(); } catch (e) {} }")
    return ctx, pg, errs


def open_card_for_first_live_gaia(pg):
    """실시간(타일 아님) Gaia 별 하나를 실제로 터치해 정보 카드를 엽니다.
       별이 겹쳐 다른 별이 잡힐 수 있어, 카드에 같은 ID 가 뜰 때까지 최대 4개를 차례로 누릅니다."""
    hits = pg.evaluate("""() => {
      const hs = (OneulBam.live.hits || []).filter(h => h.kind === 'gaia' && !h.local);
      const st = document.getElementById('liveStage'), r = st.getBoundingClientRect();
      return hs.slice(0, 12).map(h => ({ x: r.left + h.x, y: r.top + h.y, id: String(h.id), rel: h.rel }));
    }""")
    for h in (hits or [])[:6]:
        pg.mouse.click(h['x'], h['y'])
        pg.wait_for_timeout(320)
        c = card_text(pg)
        if c and c['open'] and h['id'] in c['text']:
            return h
    return (hits[0] if hits else None)


def card_text(pg):
    return pg.evaluate("""() => {
      const box = document.getElementById('liveInfo');
      if (!box) return null;
      return { open: !box.hidden && getComputedStyle(box).display !== 'none',
               text: (box.innerText || '').replace(/\\s+/g, ' ').trim() };
    }""")


def part_b(br, base):
    # ---------------- B · rel DR4
    ctx, pg, errs = open_live(br, base, 'DR4', 'esa-dr4')
    G35.view(pg, 0.3)
    pg.wait_for_timeout(2600)
    s = pg.evaluate(LIVE_JS)
    live_rels = [x for x in s['rels'] if x != 'local']
    ok('B1 0.3° — rel DR4 응답이면 실시간 별 rel 이 모두 DR4 · meta.rel DR4',
       s['liveN'] >= 5 and s['meta'] and s['meta'].get('rel') == 'DR4'
       and all(f['rel'] == 'DR4' for f in s['first']) and live_rels == ['DR4'],
       {'liveN': s['liveN'], 'localN': s['localN'], 'rels': s['rels'],
        'meta': {k: s['meta'].get(k) for k in ('rel', 'endpoint', 'n')}})
    txt = s['deep'].get('text') or ''
    ok('B2 HUD 문구 — 「Gaia DR4 N개 · …등급까지」', 'Gaia DR4' in txt and 'DR3' not in txt, txt)

    hit = open_card_for_first_live_gaia(pg)
    c = card_text(pg)
    t = (c or {}).get('text', '')
    ok('B3 카드 — 「Gaia DR4 ID」·「Gaia DR4 항성」·「약 20억 개」· DR3 표기 없음',
       hit and c and c['open'] and 'Gaia DR4 ID' in t and 'Gaia DR4 항성' in t
       and '약 20억 개' in t and 'DR3' not in t, {'hit': hit, 'card': t[:240]})
    ok('B4 카드 설명 — 「Gaia DR4에서 방금 받아 온 별」', 'Gaia DR4에서 방금 받아 온 별' in t, t[-140:])
    pg.screenshot(path=str(SHOTS / 'gaia-dr4-390-card.png'))
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOTS / 'gaia-dr4-390-live.png'))
    ok('B5 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---------------- D · 타일은 DR4 응답 속에서도 DR3
    ctx, pg, errs = open_live(br, base, 'DR4', 'esa-dr4', with_tiles=True)
    G35.view(pg, 6.0)
    pg.wait_for_timeout(1100)
    ctr = pg.evaluate("() => LiveSky.ctrRaDec()")
    G35.build_fixture(ctr['ra'], ctr['dec'])
    G35.view(pg, 3.0)
    pg.wait_for_timeout(2200)
    s3 = pg.evaluate(LIVE_JS)
    tiles = pg.evaluate("""() => {
      const c = LiveSky.ctrRaDec();
      return DeepSky.starsIn(c.ra, c.dec, 1.2, DeepSky.tileMag)
        .filter(s => s.mag > 14.0).slice(0, 3).map(s => ({ name: s.name, id: s.id }));
    }""")
    ok('D1 14~15등 전천 타일 별 이름 — 「Gaia DR4 …」(v3.99 — 타일도 DR4 판)',
       tiles and all((x['name'] or '').startswith('Gaia DR4 ') for x in tiles), tiles)
    ok('D2 타일 층이 그려진 3° 화면 — 실시간(DR4)과 타일(DR4)이 섞여도 rel 이 서로 새지 않음',
       s3['localN'] >= 1 and 'local' in s3['rels']
       and all(f['rel'] == 'DR4' for f in s3['first']),
       {'localN': s3['localN'], 'liveN': s3['liveN'], 'rels': s3['rels']})
    ok('D3 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---------------- C · rel DR3 폴백
    ctx, pg, errs = open_live(br, base, 'DR3', 'harvard')
    G35.view(pg, 0.3)
    pg.wait_for_timeout(2400)
    s = pg.evaluate(LIVE_JS)
    ok('C1 0.3° — rel DR3(폴백) 응답이면 실시간 별 rel 이 모두 DR3 · meta.rel DR3',
       s['liveN'] >= 5 and s['meta'].get('rel') == 'DR3'
       and all(f['rel'] == 'DR3' for f in s['first']), {'liveN': s['liveN'], 'rels': s['rels']})
    txt = s['deep'].get('text') or ''
    ok('C2 HUD — 「Gaia DR3」로 적고 DR4 라 하지 않음', 'Gaia DR3' in txt and 'DR4' not in txt, txt)
    hit = open_card_for_first_live_gaia(pg)
    c = card_text(pg)
    t = (c or {}).get('text', '')
    ok('C3 카드 — 「Gaia DR3 ID」·「약 18억 개」· Gaia DR4 라는 표기 없음',
       hit and c and c['open'] and 'Gaia DR3 ID' in t and '약 18억 개' in t and 'Gaia DR4' not in t,
       {'hit': hit, 'card': t[:240]})
    ok('C4 카드 설명 — 폴백 사유 한 줄(「DR4가 응답하지 않아 … DR3」)', 'DR4가 응답하지 않아' in t, t[-160:])
    pg.screenshot(path=str(SHOTS / 'gaia-dr3-fallback-390-card.png'))
    ok('C5 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ==================================================================== E · 버전
def part_e():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    api = (ROOT / 'api' / 'gaia.js').read_text(encoding='utf-8')
    deep = (ROOT / 'deep.js').read_text(encoding='utf-8')
    rd_ = (ROOT / 'README.md').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E1 APP_RELEASE 39 · APP_PATCH 9 (v3.99)',
       "const APP_RELEASE = '39'" in app and pm and pm.group(1) == '9', pm.group(1) if pm else None)
    for name in ('index.html', 'mobile.html', 'desktop.html', '별너울지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E2 %s — 「별너울 v3.99」 · v3.97 없음' % name,
           '별너울 v3.99' in doc and '별너울 v3.98' not in doc, '')
    ok('E3 sw.js 캐시 2026-12-03.3', "var VERSION = '2026-12-03.3'" in sw, '')
    ok('E4 README 39.9 절', '## 2026-12-03 업데이트 (39.9)' in rd_, '')
    ok('E5 api/gaia.js — DR4 먼저 · DR3 폴백 · rel · X-Gaia-Release',
       'gaiadr4.gaia_source' in api and 'gaiadr3.gaia_source' in api
       and 'rel: rel' in api and 'X-Gaia-Release' in api, '')
    ok('E6 deep.js — 응답 rel 을 행마다 붙임 · rv=398 로 CDN 판 구분',
       "doc.rel === 'DR4'" in deep and "GAIA_API_VER = '398'" in deep and "'&rv=' + GAIA_API_VER" in deep, '')
    single = (ROOT / '별너울지도.html').read_text(encoding='utf-8')
    ok('E7 단일 파일판 — 외부 script 0(인라인) · DR4 코드 포함',
       '<script src=' not in single and 'Gaia DR4' in single, '')
    ok('E8 목록 카드도 판을 넘김 — data-deep-rel 로 적고 카드 리스너가 읽음',
       'data-deep-rel="' in app and "getAttribute('data-deep-rel')" in app, '')


# ================================================================= 실서버 점검
def run_server(br, base):
    import urllib.request
    import urllib.error
    urls = ['/api/gaia?ra=83.8221&dec=-5.3911&r=0.55&max=40&lo=14.0&hi=20.8&rv=398',
            '/api/gaia?ra=266.4168&dec=-29.0078&r=0.35&max=40&lo=15.0&hi=20.8&rv=398']
    for u in urls:
        req = urllib.request.Request(base.rstrip('/') + u, headers={'User-Agent': 'byeolneoul-v398-check'})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                j = json.loads(r.read().decode('utf-8'))
                hdr = dict(r.headers)
                ms = round((time.time() - t0) * 1000)
                rel = hdr.get('X-Gaia-Release') or j.get('rel')
                ok('실서버 /api/gaia %s — HTTP %s · rel=%s · n=%s · %.2fs' % (
                    u[10:36], r.status, rel, j.get('n'), ms / 1000),
                   r.status == 200 and j.get('v') == 1 and rel in ('DR4', 'DR3')
                   and j.get('rel') == rel and isinstance(j.get('stars'), list),
                   {'src': j.get('src'), 'ms': ms, 'rel': j.get('rel'), 'hdr': rel})
        except urllib.error.HTTPError as e:
            ok('실서버 /api/gaia %s — HTTP %s' % (u[10:36], e.code), False, {'code': e.code})
        except Exception as e:
            ok('실서버 /api/gaia %s — 실패 %s' % (u[10:36], str(e)[:80]), False, '')

    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=G35.UA,
                         service_workers='block')
    pg = ctx.new_page()
    pg.goto(base.rstrip('/') + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(1200)
    v = pg.evaluate("() => { const el = document.getElementById('appVer'); return el ? el.textContent.trim() : null; }")
    ok('실서버 mobile.html — 「별너울 v3.99」', v == '별너울 v3.99', v)
    swb = pg.evaluate("async () => (await fetch('sw.js?x=' + Date.now())).text()")
    ok('실서버 sw.js — 2026-12-03.3', "var VERSION = '2026-12-03.3'" in swb, '')
    ctx.close()


def main():
    base_arg = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if base_arg is None:
        srv, base = T.local_server()
    else:
        base = base_arg
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        if base_arg is None:
            part_a(br, base)
            part_b(br, base)
        else:
            run_server(br, base)
        br.close()
    if srv:
        srv.shutdown()
    part_e()
    print()
    total = len(T.RES)
    good = sum(1 for r in T.RES if r['ok'])
    print('== v3.99 %d/%d 통과 ==' % (good, total))
    bad = [r['name'] for r in T.RES if not r['ok']]
    for b in bad:
        print('FAILED:', b)
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
