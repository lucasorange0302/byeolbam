#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🧭 별너울 v3.105 — AI 도우미 「지금 상태」 줄이 멈춰 있던 것

증상: AI 서랍 맨 위 「지금 상태: 서울 · … · 관측지수 73」 과 AI 답의 관측지수가 달랐습니다.
원인: 그 줄은 인사말을 만들 때(페이지 시작 직후, 구름·강수 자료가 오기 전) 한 번만 찍혔습니다.
      구름 86%·비가 도착하면 관측지수는 6/100 으로 바뀌는데 화면은 73 그대로였고,
      AI 에게는 6 이 가서 “AI 가 숫자를 틀렸다”로 보였습니다(2026-12-05 기록의 그 사례).
고침: `#aiCtxLine` 으로 감싸고, 서랍을 열 때(openAI)와 보낼 때(sendAI) 다시 찍습니다.

  A  서랍을 열면 「지금 상태」 관측지수 = 그 순간 state.last.score
  B  점수가 바뀌면(구름·강수 도착) 다시 열 때 화면도 따라 바뀐다
  C  보낼 때 찍은 값으로 AI 문맥이 만들어진다(화면 = 문맥)
  D  회귀 없음 — 인사말·지평선 아래 행성 문맥·콘솔 오류 0
  E  버전 — 원본(app.js·sw.js)에서 읽은 수정판이 네 판에 모두 찍힌다

  로컬:   LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
          python3 tools/test_v3105.py
  실서버: python3 tools/test_v3105.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
BASE_ARG = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
_APP = (ROOT / 'app.js').read_text(encoding='utf-8')
_SW = (ROOT / 'sw.js').read_text(encoding='utf-8')
_REL = int(re.search(r"const APP_RELEASE = '(\d+)'", _APP).group(1))
_PAT = int(re.search(r"const APP_PATCH = '(\d+)'", _APP).group(1))
VER = 'PARALLAX v%d.%d' % (_REL // 10, (_REL % 10) * 10 + _PAT)
SWV = re.search(r"var VERSION = '([^']+)'", _SW).group(1)
CAPTURED = []

PROBE = """() => {
  const st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
  const el = document.getElementById('aiCtxLine');
  const m = el ? el.textContent.match(/관측지수 (\\d+)/) : null;
  return {line: el ? el.textContent : null, score: c.score,
          cloud: c.cloud == null ? null : Math.round(c.cloud),
          ok: !!el && !!m && Number(m[1]) === Number(c.score)};
}"""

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
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")

    def handle_ai(route):
        try:
            CAPTURED.append(route.request.post_data or '')
        except Exception:      # noqa: BLE001
            CAPTURED.append('')
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps({'choices': [{'message': {'content': '지금은 구름이 많아 관측이 어렵습니다.'}}]}))

    ctx.route('https://text.pollinations.ai/**', handle_ai)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' else None)
    pg.goto(base + '/mobile.html#live', wait_until='load')
    pg.wait_for_timeout(1200)          # 구름·강수 자료가 오기 전에 여는 경우를 재현

    # ---------------------------------------------------------------- A · 열 때 맞나
    pg.evaluate("() => SpaceUI.openAI()")
    pg.wait_for_timeout(400)
    a = pg.evaluate(PROBE)
    ok('A1 「지금 상태」 줄에 관측지수가 있다', bool(a['line']) and '관측지수' in (a['line'] or ''),
       (a['line'] or '')[:80])
    ok('A2 열 때 — 화면 관측지수 = state.last.score', a['ok'], a)

    # ---------------------------------------------------------------- B · 점수가 바뀌면
    # 구름·강수 자료가 늦게 도착해 점수가 바뀌는 상황을 그대로 만듭니다.
    old = pg.evaluate("() => OneulBam.state.last.score")
    forced = 6 if old != 6 else 71
    pg.evaluate("""(v) => { OneulBam.state.last.score = v; }""", forced)
    pg.evaluate("() => SpaceUI.closeAll ? SpaceUI.closeAll() : document.getElementById('aiDrawer').hidden = true")
    pg.wait_for_timeout(150)
    pg.evaluate("() => SpaceUI.openAI()")
    pg.wait_for_timeout(300)
    b = pg.evaluate(PROBE)
    ok('B1 점수가 바뀌면 다시 열 때 화면도 따라 바뀐다', b['ok'] and str(forced) in (b['line'] or ''),
       {'old': old, 'forced': forced, 'now': b})

    # ---------------------------------------------------------------- C · 보낼 때 문맥
    pg.fill('#aiInput', '지금 관측지수 몇이야?')
    pg.click('#aiSend')
    for _ in range(12):
        pg.wait_for_timeout(500)
        if CAPTURED:
            break
    system = ''
    try:
        system = json.loads(CAPTURED[0])['messages'][0]['content']
    except Exception:      # noqa: BLE001
        system = ''
    ok('C1 AI 요청을 가로챘다', len(CAPTURED) == 1, len(CAPTURED))
    m = re.search(r'관측지수: (\d+)/100', system)
    ok('C2 문맥의 관측지수 = 화면에 찍힌 값 (같은 시점)', bool(m) and int(m.group(1)) == int(forced),
       {'context': m.group(1) if m else None, 'screen': forced})
    ok('C3 인사말·지평선 아래 행성 문맥 회귀 없음',
       'AI 천문 도우미' in system and '지평선 아래 행성: ' in system, '')
    ok('C4 콘솔 오류 0', not errs, errs[:2])
    ctx.close()

    # ---------------------------------------------------------------- D · 네 판 버전
    for name in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('D1 %s — %s · aiCtxLine · refreshCtxLine' % (name, VER),
           VER in doc and (name != '패럴랙스지도.html' or ('aiCtxLine' in doc and 'refreshCtxLine' in doc)), '')

    if BASE_ARG:
        for path in ('mobile.html', 'sw.js'):
            try:
                import urllib.request
                with urllib.request.urlopen(BASE_ARG + '/' + path, timeout=30) as r:
                    doc, code = r.read().decode('utf-8', 'replace'), r.getcode()
            except Exception as e:     # noqa: BLE001
                doc, code = '', str(e)
            want = (VER if path.endswith('.html') else SWV)
            ok('E1 %s/%s — HTTP 200 · %s' % (BASE_ARG, path, want), code == 200 and want in doc, code)

    br.close()
    if srv:
        srv.shutdown()

print()
passed = sum(1 for r in T.RES if r['ok'])
print('%d/%d PASS' % (passed, len(T.RES)))
sys.exit(0 if passed == len(T.RES) else 1)
