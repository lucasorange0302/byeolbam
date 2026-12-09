#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 2026-12-09 낮 12시 점검용 프로브 — 정오 시각 계산값·찾기 안내·도감·사진·지역 흐름 읽기

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
    python3 tools/probe_noon_1209.py https://parallax-kr.vercel.app
"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

out = {}


KILL = '''() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
}'''


def dump(page, sel, key):
    el = page.query_selector(sel)
    out[key] = (el.inner_text() if el else None)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True,
                        has_touch=True, user_agent=UA, locale='ko-KR',
                        timezone_id='Asia/Seoul')
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))

    page.goto(BASE + '/mobile.html#today', wait_until='domcontentloaded')
    page.wait_for_timeout(6000)
    dump(page, '#heroSummary', 'summary')
    dump(page, '#dayNote', 'dayNote')
    dump(page, '#coordNote', 'coord')
    dump(page, '#dateInput', 'date')
    out['time'] = page.eval_on_selector('#timeInput', 'e => e.value') if page.query_selector('#timeInput') else None
    # 행성 표 / 추천 카드 등 today 화면 전체 글자
    out['todayText'] = page.eval_on_selector('#today', 'e => e.innerText')

    # ---- 라이브: 지평선 아래 천체(목성) 찾기 안내 ----
    page.goto(BASE + '/mobile.html#live', wait_until='domcontentloaded')
    page.wait_for_timeout(5000)
    page.evaluate(KILL)
    out['liveBefore'] = page.eval_on_selector('#live', 'e => e.innerText')[:600]
    fin = page.query_selector('#liveFindBtn') or page.query_selector('[id*=liveFind]')
    out['findBtn'] = bool(fin)
    if fin:
        fin.click()
        page.wait_for_timeout(800)
        inp = page.query_selector('#liveFindQ') or page.query_selector('#findInput')
        out['findInput'] = bool(inp)
        if inp:
            inp.fill('목성')
            page.wait_for_timeout(900)
            out['findResults'] = page.eval_on_selector('body', '''() => {
              const card = document.querySelector('#liveFindCard') || document.body;
              return (card.innerText||'').slice(0,600);
            }''')
            # 첫 결과 클릭
            res = page.query_selector('#liveFindBody button') or page.query_selector('#liveFindBody > *')
            if res:
                res.click()
                page.wait_for_timeout(2500)
                dump(page, '#liveGuideState', 'guideState')
                dump(page, '#liveGuideName', 'guideName')
                dump(page, '#liveGuideBelow', 'guideBelow')
                out['guideHTML'] = page.eval_on_selector('#liveGuide', 'e => e.innerText') if page.query_selector('#liveGuide') else None
                page.screenshot(path='/workspace/screenshots/noon1209/guide-below.png')
                page.wait_for_timeout(3000)
                dump(page, '#liveGuideState', 'guideState3s')
                out['guideHTML3s'] = page.eval_on_selector('#liveGuide', 'e => e.innerText') if page.query_selector('#liveGuide') else None
            else:
                out['findResultsNoBtn'] = True
    out['consoleErrors'] = errs[:10]
    b.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
