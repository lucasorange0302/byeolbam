#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""☁️ 별너울 v3.106 — AI 도우미 문맥에 「구름·비」 줄 추가

증상: 실서버에서 AI 에게 「지금 관측지수 몇이야? 구름은?」 이라고 물으면
     “관측지수는 6/100이에요. 구름 정보는 사이트 데이터에 없어 확인할 수 없어요.” 라고 답했습니다.
     앱은 그 6/100 을 **구름 86% · 시간당 최대 3.9mm 비** 로 계산해 놓고 있었습니다.
원인: `buildContext()` 에 구름·강수 줄이 없었습니다(관측지·날짜·달·관측지수·행성·대표 천체·도감만).
고침: `구름·비(관측 시간대): 구름 86% · 시간당 최대 강수 3.9mm · 강수확률 26%` 한 줄을 넣었습니다.

  A  요청 본문 문맥에 「구름·비(…)」 줄이 있고 구름 %·강수 mm·확률이 들어 있다
  B  관측지수와 모순되지 않는다(구름 85% 이상이면 관측지수 100 미만)
  C  길이 1,200자 이하 · 「도감:」 줄까지 남는다(잘림 없음)
  D  회귀 없음 — 지평선 위/아래 행성 · 관측지수 · 인사말
  E  콘솔 오류 0 · 버전(원본에서 읽음)이 네 판에 찍힌다

  로컬:   LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
          python3 tools/test_v3106.py
  실서버: python3 tools/test_v3106.py https://parallax-kr.vercel.app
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
                      body=json.dumps({'choices': [{'message': {'content': '구름이 86%로 많아 관측이 어렵습니다.'}}]}))

    ctx.route('https://text.pollinations.ai/**', handle_ai)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' else None)
    pg.goto(base + '/mobile.html#live', wait_until='load')
    pg.wait_for_timeout(3000)     # 구름·강수 자료가 도착할 때까지

    pg.evaluate("() => SpaceUI.openAI()")
    pg.wait_for_timeout(500)
    pg.fill('#aiInput', '지금 구름은?')
    pg.click('#aiSend')
    for _ in range(12):
        pg.wait_for_timeout(500)
        if CAPTURED:
            break
    ok('A0 AI 요청을 가로챘다', len(CAPTURED) == 1, len(CAPTURED))
    system = ''
    try:
        system = json.loads(CAPTURED[0])['messages'][0]['content']
    except Exception:      # noqa: BLE001
        system = ''
    ctx_txt = system.split('[사이트 데이터]')[-1].strip() if '[사이트 데이터]' in system else ''
    m = re.search(r'구름·비\(([^)]+)\): (.+)', ctx_txt)
    ok('A1 문맥에 「구름·비」 줄이 있다', bool(m), ctx_txt[:200])
    line = m.group(2) if m else ''
    ok('A2 구름 % 가 들어 있다', bool(re.search(r'구름 \d+%', line)) or '자료 없음' in line, line[:160])
    ok('A3 강수(최대 mm·확률)도 함께', ('시간당 최대 강수' in line and '강수확률' in line) or '자료 없음' in line, line[:200])

    sc = re.search(r'관측지수: (\d+)/100', ctx_txt)
    cm = re.search(r'구름 (\d+)%', line)
    ok('B1 구름 85% 이상이면 관측지수는 100 미만 (모순 없음)',
       bool(sc) and bool(cm) and (int(cm.group(1)) < 85 or int(sc.group(1)) < 100),
       {'score': sc.group(1) if sc else None, 'cloud': cm.group(1) if cm else None})

    ok('C1 문맥 1,200자 이하 · 「도감:」 줄까지 남는다', 0 < len(ctx_txt) <= 1200 and '도감:' in ctx_txt,
       {'len': len(ctx_txt), 'tail': ctx_txt[-40:]})
    ok('D1 회귀 없음 — 지평선 위·아래 행성·관측지수 줄',
       '지평선 위 행성: ' in ctx_txt and '지평선 아래 행성: ' in ctx_txt and bool(sc), '')
    ans = pg.evaluate("() => document.getElementById('aiDrawer').innerText")
    ok('D2 인사말·「지금 상태」 줄 정상', '지금 상태' in ans and '관측지수' in ans, ans[-120:].replace('\n', ' '))
    ok('E1 콘솔 오류 0', not errs, errs[:2])
    ctx.close()

    for name in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E2 %s — %s%s' % (name, VER, ' · 구름·비 줄' if name == '패럴랙스지도.html' else ''),
           VER in doc and (name != '패럴랙스지도.html' or '구름·비(' in doc), '')

    if BASE_ARG:
        import urllib.request
        for path in ('mobile.html', 'sw.js'):
            try:
                with urllib.request.urlopen(BASE_ARG + '/' + path, timeout=30) as r:
                    doc, code = r.read().decode('utf-8', 'replace'), r.getcode()
            except Exception as e:     # noqa: BLE001
                doc, code = '', str(e)
            want = (VER if path.endswith('.html') else SWV)
            ok('E3 %s/%s — HTTP 200 · %s' % (BASE_ARG, path, want), code == 200 and want in doc, code)

    br.close()
    if srv:
        srv.shutdown()

print()
passed = sum(1 for r in T.RES if r['ok'])
print('%d/%d PASS' % (passed, len(T.RES)))
sys.exit(0 if passed == len(T.RES) else 1)
