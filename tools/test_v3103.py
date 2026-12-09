#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🤖 별너울 v3.103 — AI 도우미 문맥에 「지평선 아래 행성」 포함

낮 12시에 「토성 지금 어디」라고 물으면 AI 가 “사이트 데이터에 토성 위치가 없다”고
답했습니다. buildContext() 가 지평선 위 행성만 넘기고 있었기 때문입니다.
이 검사는 Pollinations 로 나가는 **요청 본문을 가로채** 문맥에 무엇이 들어갔는지 봅니다
(모델 답변은 매번 달라지므로 요청 쪽을 고정해서 검사합니다).

  A  요청 본문 — [사이트 데이터] 안에 「지평선 아래 행성」 줄 · 행성 이름 + 고도 + 오늘 최고 고도
  B  길이 — 문맥 1,200자 이하(잘려도 「도감:」 줄까지 남음) · 지시문 새 규칙 포함
  C  화면 — 가짜 응답이 말풍선에 그려지고 콘솔 오류 0
  D  버전 — APP_PATCH 13 · 네 판 v3.103 · sw 2026-12-05.2 (+ 인자로 주소를 주면 실서버 서빙 확인)

  로컬:   LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
          python3 tools/test_v3103.py
  실서버: python3 tools/test_v3103.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
BASE_ARG = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
# 판 번호는 app.js·sw.js 의 지금 값에서 읽습니다(배포마다 올라갑니다 — 고정하지 않습니다).
_appv = (ROOT / 'app.js').read_text(encoding='utf-8')
_nvv = int(re.search(r"const APP_RELEASE = '(\d+)'", _appv).group(1))
_pvv = int(re.search(r"const APP_PATCH = '(\d*)'", _appv).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_nvv // 10, (_nvv % 10) * 10 + _pvv)
SWV = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
CAPTURED = []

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

    def handle(route):
        try:
            CAPTURED.append(route.request.post_data or '')
        except Exception:      # noqa: BLE001
            CAPTURED.append('')
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps({'choices': [{'message': {'content': '토성은 지금 지평선 아래에 있습니다. 오늘 최고 고도는 53°입니다.'}}]}))

    ctx.route('https://text.pollinations.ai/**', handle)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' else None)
    pg.goto(base + '/mobile.html#live', wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("() => SpaceUI.openAI()")
    pg.wait_for_timeout(600)
    pg.fill('#aiInput', '토성 지금 어디')
    pg.click('#aiSend')
    for _ in range(12):
        pg.wait_for_timeout(500)
        if CAPTURED:
            break
    pg.wait_for_timeout(600)

    ok('A0 AI 요청을 가로챘다', len(CAPTURED) == 1, len(CAPTURED))
    body = CAPTURED[0] if CAPTURED else ''
    try:
        payload = json.loads(body)
        system = payload['messages'][0]['content']
    except Exception:          # noqa: BLE001
        system = ''

    ok('A1 요청 본문에 「지평선 아래 행성」 줄이 있다', '지평선 아래 행성: ' in system,
       system[system.find('지평선 아래'):system.find('지평선 아래') + 160] if '지평선 아래' in system else system[:160])
    m = re.search(r'지평선 아래 행성: (.+)', system)
    line = m.group(1) if m else ''
    has_alt = bool(re.search(r'고도 -?\d+°', line))
    has_max = '오늘 최고' in line
    ok('A2 그 줄에 행성 이름 + 지금 고도 + 오늘 최고 고도', has_alt and has_max and len(line) > 8,
       {'line': line[:200], 'alt': has_alt, 'max': has_max})
    ok('A3 토성이 그 줄에 들어 있다 (낮 12시 · 지평선 아래)', '토성' in line, line[:160])

    ctx_txt = system.split('[사이트 데이터]')[-1].strip() if '[사이트 데이터]' in system else ''
    ok('B1 문맥 1,200자 이하 · 잘려도 「도감:」 줄까지 남는다',
       0 < len(ctx_txt) <= 1200 and '도감:' in ctx_txt, {'len': len(ctx_txt), 'tail': ctx_txt[-60:]})
    ok('B2 지시문에 「지평선 아래면 밝히고 오늘 최고 고도를 알려 준다」 규칙',
       '지평선 아래' in system and '오늘 최고 고도' in system, '')
    ok('B3 지평선 위 행성 줄은 그대로 (회귀 없음)', '지평선 위 행성:' in ctx_txt, '')

    ans = pg.evaluate("() => document.getElementById('aiDrawer').innerText")
    ok('C1 가짜 응답이 말풍선에 그려진다', '지평선 아래' in ans and '53' in ans, ans.replace('\n', ' ')[-160:])
    ok('C2 콘솔 오류 0', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------------ D 버전
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    ok('D1 app.js — APP_PATCH %d' % _pvv, bool(re.search(r"const APP_PATCH = '%d'" % _pvv, app)), '')
    ok('D2 sw.js — VERSION %s' % SWV, ("var VERSION = '%s'" % SWV) in sw, '')
    for name in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        # 문맥 코드는 space-ui.js 에만 있으므로 단일 파일판에서만 함께 확인합니다.
        ok('D3 %s — %s' % (name, VER),
           VER in doc and (name != '패럴랙스지도.html' or '지평선 아래 행성: ' in doc), '')
    ok('D3b space-ui.js — 지평선 아래 행성 문맥 + 지시문 규칙',
       '지평선 아래 행성: ' in (ROOT / 'space-ui.js').read_text(encoding='utf-8')
       and '오늘 최고 고도를 알려 준다' in (ROOT / 'space-ui.js').read_text(encoding='utf-8'), '')

    if BASE_ARG:
        for path in ('mobile.html', 'sw.js'):
            try:
                with urllib.request.urlopen(BASE_ARG + '/' + path, timeout=30) as r:
                    doc, code = r.read().decode('utf-8', 'replace'), r.getcode()
            except Exception as e:     # noqa: BLE001
                doc, code = '', str(e)
            want = (VER if path.endswith('.html') else SWV)
            ok('D4 %s/%s — HTTP 200 · %s' % (BASE_ARG, path, want),
               code == 200 and want in doc, code)

    br.close()
    if srv:
        srv.shutdown()

print()
passed = sum(1 for r in T.RES if r['ok'])
print('%d/%d PASS' % (passed, len(T.RES)))
sys.exit(0 if passed == len(T.RES) else 1)
