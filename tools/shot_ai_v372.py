#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📸 별너울 v3.72 — 🤖 AI 천문 도우미 실제 AI 답변 화면 캡처 (실서버)

  · https://parallax-kr.vercel.app — AI 도우미 열고 질문 → 실제 AI 답변 말풍선
  · 무료 AI 한도(약 45초에 1회)에 걸리면 50초 뒤 다시 시도 (최대 3회)
  · 모바일(390×844) · 데스크톱(1280×900) 두 장
"""
import json
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

OUT = pathlib.Path(__file__).resolve().parent / 'out'
OUT.mkdir(parents=True, exist_ok=True)
BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app/'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

READ = """() => {
  const log = document.getElementById('aiLog');
  const msgs = [...log.querySelectorAll('.ai-msg.bot')];
  const lastMsg = msgs[msgs.length - 1];
  const b = lastMsg ? [...lastMsg.querySelectorAll('.ai-bubble')] : [];
  return { last: b.length ? b[b.length - 1].textContent : '',
           metas: lastMsg ? [...lastMsg.querySelectorAll('.ai-meta')].map(e => e.textContent) : [],
           badge: (document.getElementById('aiBadge') || {}).textContent };
}"""


def ask(pg, q):
    pg.evaluate("""(q) => { const i = document.getElementById('aiInput'); i.value = q;
      document.getElementById('aiForm').dispatchEvent(new Event('submit', {bubbles:true, cancelable:true})); }""", q)
    for _ in range(8):
        pg.wait_for_timeout(1500)
        r = pg.evaluate(READ)
        if r['last'] and 'typing' not in r['last'] and not r['last'].endswith('…'):
            if any('붐벼' in m for m in r['metas']):
                return r, True
            return r, False
    return pg.evaluate(READ), False


def shoot(br, w, h, name, mobile):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul', service_workers='block',
                         user_agent=UA if mobile else None, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.splash.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    pg.goto(BASE, wait_until='load')
    pg.wait_for_timeout(2200)
    pg.wait_for_timeout(1600)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.remove(); }
      document.querySelectorAll('.bww, .bww-back, .bww-card').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")
    pg.wait_for_timeout(400)
    pg.evaluate("() => { if (window.SpaceUI) SpaceUI.openAI(); }")
    pg.wait_for_timeout(700)
    for attempt in range(3):
        r, busy = ask(pg, '지금 오산에서 망원경 없이 볼 만한 천체 하나만 알려줘')
        print(name, 'try', attempt + 1, 'busy=', busy, 'badge=', r['badge'])
        print('  →', r['last'][:160].replace('\n', ' '))
        if not busy:
            break
        time.sleep(50)
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / name))
    ctx.close()
    return r


with sync_playwright() as p:
    br = p.chromium.launch()
    r1 = shoot(br, 390, 844, 'v372-ai-live-mobile.png', True)
    time.sleep(50)
    r2 = shoot(br, 1280, 900, 'v372-ai-live-desktop.png', False)
    br.close()
print(json.dumps({'mobile': r1, 'desktop': r2}, ensure_ascii=False)[:1200])
