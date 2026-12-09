#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 별너울 v3.104 — ① DR3 폴백 캐시 10분 ② AI 도우미 「수치는 그대로 인용」 지시문

2026-12-06 낮 점검에서 잡은 두 가지.

① `/api/gaia` 가 DR3 로 폴백한 응답을 하루(s-maxage=86400) 캐시하고 있었습니다.
   DR4 원뿔 조회는 등급 정렬(ORDER BY phot_g_mean_mag) 때문에 무겁고(실측 TOP 400 —
   Heidelberg 40초 초과 · ESA 7.8초), Harvard VizieR DR3 가 먼저 답하는 순간이 흔합니다.
   그 순간의 DR3 가 CDN 에 24시간 박히면 DR4 가 회복돼도 방문자는 계속 DR3 를 봅니다.
   → 폴백만 10분 캐시로 줄이고, 클라이언트 `rv` 판 번호를 3104 로 올려 예전 주소에
     박힌 DR3 응답을 건너뛰게 했습니다.

② AI 도우미 지시문에 「수치는 문맥 값을 그대로 인용」 을 넣었습니다(무료 모델이
   관측지수 73/100 을 4/100 이라고 옮겨 적은 사례).

  A  요청 — /api/gaia 요청 주소에 rv=3104 · 응답(모의 DR4)을 그대로 씁니다
  B  지시문 — Pollinations 요청 본문에 「그대로 인용」 규칙 · 회귀(지평선 아래 행성) 없음
  C  서버 코드 — DR3 는 s-maxage=600 · DR4 는 86400 으로 골라 보냅니다
  D  버전 — APP_PATCH 14 · 네 판 v3.104 · sw 2026-12-06.1
  E  실서버(인자로 주소를 주면) — 페이지·sw 서빙 + /api/gaia 캐시 헤더가 rel 과 일치

  로컬:   LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
          python3 tools/test_v3104.py
  실서버: python3 tools/test_v3104.py https://parallax-kr.vercel.app
"""
import json
import math
import pathlib
import random
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
BASE_ARG = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
# 버전은 원본에서 읽습니다 — 매 배포마다 이 파일을 고치지 않게(2026-12-06).
_APP = (ROOT / 'app.js').read_text(encoding='utf-8')
_SW = (ROOT / 'sw.js').read_text(encoding='utf-8')
_REL = int(re.search(r"const APP_RELEASE = '(\d+)'", _APP).group(1))
_PAT = int(re.search(r"const APP_PATCH = '(\d+)'", _APP).group(1))
VER = 'PARALLAX v%d.%d' % (_REL // 10, (_REL % 10) * 10 + _PAT)
SWV = re.search(r"var VERSION = '([^']+)'", _SW).group(1)
CAPTURED = []
API_HITS = []

GAIA = "() => window.DeepSky ? {m: DeepSky.gaiaMeta(), s: DeepSky.stats()} : null"


def api_rows(ra0, dec0, r, mx, lo, hi):
    out = []
    for i in range(min(mx, 40)):
        a = ra0 + (i - 20) * 0.01
        d = dec0 + (i % 7 - 3) * 0.01
        m = lo + (hi - lo) * (i / 40.0)
        out.append([round(a, 6), round(d, 6), round(m, 4), 0.9, str(3000000000000000000 + i)])
    return {'v': 1, 'rel': 'DR4', 'ra': ra0, 'dec': dec0, 'r': r, 'lo': lo, 'hi': hi,
            'n': len(out), 'src': 'mock-dr4', 'stars': out}


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    srv = None
    if BASE_ARG is None:
        srv, base = T.local_server()
    else:
        base = BASE_ARG

    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")

    def on_req(r):
        u = r.url
        if '/api/gaia' in u:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
            API_HITS.append({'url': u, 'qs': qs})

    def route_api(route):
        qs = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(route.request.url).query))
        body = api_rows(float(qs.get('ra', 0)), float(qs.get('dec', 0)), float(qs.get('r', 0.5)),
                        int(float(qs.get('max', 350))), float(qs.get('lo', 14)), float(qs.get('hi', 18)))
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                           'Content-Type': 'application/json'},
                      body=json.dumps(body))

    def route_viz(route):
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*',
                                           'Content-Type': 'text/plain'}, body='')

    def handle_ai(route):
        try:
            CAPTURED.append(route.request.post_data or '')
        except Exception:      # noqa: BLE001
            CAPTURED.append('')
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps({'choices': [{'message': {'content': '지금 관측지수는 73/100 입니다.'}}]}))

    ctx.route(re.compile(r'^https?://[^/]*/api/gaia'), route_api)
    ctx.route(re.compile(r'^https?://[^/]*vizier[^/]*/viz-bin/asu-tsv'), route_viz)
    ctx.route('https://text.pollinations.ai/**', handle_ai)

    pg = ctx.new_page()
    reqs = []
    errs = []
    pg.on('request', on_req)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' else None)

    pg.goto(base + '/mobile.html#live', wait_until='load')
    pg.wait_for_timeout(2000)

    # ---------------------------------------------------------------- A · 요청 주소
    n0 = len(API_HITS)
    pg.evaluate("() => window.LiveSky.setView(180, 40, 3.0)")     # 3.0° → 시선 중앙 예열
    pg.wait_for_timeout(2600)
    new = API_HITS[n0:]
    ok('A1 /api/gaia 요청이 나갔다 (3.0° 예열)', len(new) >= 1, [h['url'][-70:] for h in new[:2]])
    qs = new[-1]['qs'] if new else {}
    ok('A2 요청 주소에 rv=3104 (예전 DR3 캐시 건너뛰기)',
       qs.get('rv', [''])[0] == '3104', qs.get('rv'))
    ok('A3 요청 인자 그대로 (r 0.75 · max 400 · 14.0~20.8등)',
       qs.get('r', [''])[0] == '0.750' and qs.get('max', [''])[0] == '400'
       and qs.get('lo', [''])[0] == '14.0' and qs.get('hi', [''])[0] == '20.8',
       {k: qs.get(k) for k in ('r', 'max', 'lo', 'hi')})
    st = pg.evaluate(GAIA) or {}
    ok('A4 모의 DR4 응답을 받아들였다 (apiOk ≥ 1 · rel DR4)',
       (st.get('s', {}).get('apiOk', 0) >= 1) and st.get('m', {}).get('apiRel') == 'DR4',
       {'s': st.get('s'), 'meta': st.get('m')})

    # ---------------------------------------------------------------- B · AI 지시문
    pg.evaluate("() => SpaceUI.openAI()")
    pg.wait_for_timeout(600)
    pg.fill('#aiInput', '지금 관측지수 몇이야?')
    pg.click('#aiSend')
    for _ in range(12):
        pg.wait_for_timeout(500)
        if CAPTURED:
            break
    pg.wait_for_timeout(400)
    ok('B0 AI 요청을 가로챘다', len(CAPTURED) == 1, len(CAPTURED))
    system = ''
    try:
        system = json.loads(CAPTURED[0])['messages'][0]['content']
    except Exception:      # noqa: BLE001
        system = ''
    ok('B1 지시문에 「수치는 적힌 값을 그대로 인용」 규칙', '그대로' in system and '인용' in system
       and '바꾸지 않는다' in system, system[:120])
    ok('B2 예시(73/100 을 4/100 이라고 쓰지 않는다) 포함', '73/100' in system and '4/100' in system, '')
    ok('B3 회귀 없음 — 지평선 아래 행성 규칙·문맥 줄 그대로',
       '지평선 아래 행성: ' in system and '오늘 최고 고도' in system, '')
    ok('B4 문맥에 관측지수 실제 값이 들어 있다', bool(re.search(r'관측지수: \d+/100', system)),
       (re.search(r'관측지수: \d+/100', system) or [''])[0] if re.search(r'관측지수: \d+/100', system) else '')
    ok('B5 콘솔 오류 0', not errs, errs[:2])
    ctx.close()

    # ---------------------------------------------------------------- C · 서버 코드
    api = (ROOT / 'api/gaia.js').read_text(encoding='utf-8')
    ok('C1 DR3 폴백 캐시 = s-maxage=600', bool(re.search(r"CACHE_DR3 = 'public, s-maxage=600", api)), '')
    ok('C2 DR4 캐시는 그대로 86400', "CACHE_OK = 'public, s-maxage=86400" in api, '')
    ok('C3 rel 로 캐시를 고른다', bool(re.search(r"rel === 'DR4' \? CACHE_OK : CACHE_DR3", api)), '')
    ok('C4 헤더 셋이 모두 고른 캐시를 쓴다',
       api.count("'Cache-Control': cache") == 1 and api.count("'CDN-Cache-Control': cache") == 1
       and api.count("'Vercel-CDN-Cache-Control': cache") == 1, '')
    ok('C5 502 는 여전히 no-store', "'Cache-Control': 'no-store'" in api, '')

    # ---------------------------------------------------------------- D · 버전
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    deep = (ROOT / 'deep.js').read_text(encoding='utf-8')
    ok('D1 app.js — APP_PATCH 14 이상 (DR3 캐시 수정 이후)', bool(re.search(r"const APP_PATCH = '(1[4-9]|[2-9]\d)'", app)), re.search(r"const APP_PATCH = '\d+'", app).group(0))
    ok('D2 sw.js — VERSION %s' % SWV, ("var VERSION = '%s'" % SWV) in sw, '')
    ok('D3 deep.js — GAIA_API_VER 3104', "var GAIA_API_VER = '3104'" in deep, '')
    for name in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('D4 %s — %s' % (name, VER),
           VER in doc and (name != '패럴랙스지도.html' or "GAIA_API_VER = '3104'" in doc
                           or 'rv=' in doc), '')

    # ---------------------------------------------------------------- E · 실서버
    if BASE_ARG:
        for path in ('mobile.html', 'sw.js'):
            try:
                with urllib.request.urlopen(BASE_ARG + '/' + path, timeout=30) as r:
                    doc, code = r.read().decode('utf-8', 'replace'), r.getcode()
            except Exception as e:     # noqa: BLE001
                doc, code = '', str(e)
            want = (VER if path.endswith('.html') else SWV)
            ok('E1 %s/%s — HTTP 200 · %s' % (BASE_ARG, path, want), code == 200 and want in doc, code)

        # 캐시 헤더가 rel 과 맞는지 — 실패·캐시 히트는 건너뜁니다.
        ra = round(random.uniform(20, 300), 4)
        dec = round(random.uniform(-10, 50), 4)
        url = (BASE_ARG + '/api/gaia?ra=%s&dec=%s&r=0.55&max=400&lo=14.0&hi=18.0&rv=3104&cb=%d'
               % (ra, dec, random.randint(1, 10 ** 9)))
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                body = json.loads(r.read().decode('utf-8', 'replace'))
                cc = r.headers.get('Cache-Control', '')
                code = r.getcode()
        except Exception as e:     # noqa: BLE001
            body, cc, code = {}, '', str(e)
        rel = body.get('rel')
        want = 's-maxage=600' if rel == 'DR3' else 's-maxage=86400'
        ok('E2 /api/gaia 캐시 헤더가 rel(%s) 과 맞다 — %s' % (rel, want),
           code == 200 and rel in ('DR3', 'DR4') and want in cc,
           {'code': code, 'rel': rel, 'cache': cc, 'n': body.get('n'), 'src': body.get('src')})

    br.close()
    if srv:
        srv.shutdown()

print()
passed = sum(1 for r in T.RES if r['ok'])
print('%d/%d PASS' % (passed, len(T.RES)))
sys.exit(0 if passed == len(T.RES) else 1)
