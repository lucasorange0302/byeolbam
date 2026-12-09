#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app'
W = int(sys.argv[2]) if len(sys.argv) > 2 else 390
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': W, 'height': 844 if W < 600 else 800},
                         is_mobile=W < 600, has_touch=W < 600, locale='ko-KR',
                         timezone_id='Asia/Seoul', user_agent=UA_M if W < 600 else None)
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','1');}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
    pg.goto(BASE + ('/mobile.html' if W < 600 else '/desktop.html'), wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove(); const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }")

    # 더보기 → 쿠키 / AI
    if W < 600:
        pg.click('#tabMore')
        pg.wait_for_timeout(700)
    else:
        pg.click('#btnMore')
        pg.wait_for_timeout(700)
    print('more menu items:', pg.evaluate("() => [...document.querySelectorAll('#moreMenu [data-open]')].map(b=>b.dataset.open)"))
    pg.click('#moreMenu [data-open="cookie"]')
    pg.wait_for_timeout(1500)
    print('ck drawer:', pg.evaluate("""() => [...document.querySelectorAll('.space-drawer')].map(d => {
      const r=d.getBoundingClientRect(), st=getComputedStyle(d);
      return {cls:d.className, hidden:d.hidden, disp:st.display, h:Math.round(r.height), w:Math.round(r.width), op:st.opacity};
    })"""))
    print('ck text:', pg.evaluate("() => { const d=document.querySelector('.ck-drawer'); return d?d.innerText.replace(/\\s+/g,' ').slice(0,140):null }"))

    # 쿠키 닫기 — 실제 닫기 버튼
    print('ck close btns:', pg.evaluate("() => { const d=document.querySelector('.ck-drawer'); return d?[...d.querySelectorAll('button')].map(b=>(b.className||'')+'|'+(b.getAttribute('aria-label')||'')+'|'+b.innerText.trim().slice(0,10)).slice(0,8):null }"))

    # 학습관
    pg.evaluate("() => { location.hash = '#learn'; }")
    pg.wait_for_timeout(1400)
    print('learn levels:', pg.evaluate("() => [...document.querySelectorAll('#learnCurriculumBody .learn-levels button')].map(b=>({t:b.innerText.trim().slice(0,14), sel:b.getAttribute('aria-selected')}))"))
    print('learn body len:', pg.evaluate("() => { const b=document.getElementById('learnCurriculumBody'); return {kids:b.children.length, len:b.innerText.length, head:b.innerText.replace(/\\s+/g,' ').slice(0,240)} }"))
    print('learn units:', pg.evaluate("() => document.querySelectorAll('#learnCurriculumBody .learn-unit').length"))
    # 단계 하나 눌러 보기
    if W < 600:
        pg.click('#tabMore'); pg.wait_for_timeout(500); pg.click('#moreMenu a[href="#learn"]'); pg.wait_for_timeout(500)
    pg.evaluate("() => { const l=document.querySelector('#learnCurriculumBody .learn-levels button:nth-child(2)'); if(l) l.click(); }")
    pg.wait_for_timeout(900)
    print('after level2:', pg.evaluate("() => { const b=document.getElementById('learnCurriculumBody'); return {units:document.querySelectorAll('#learnCurriculumBody .learn-unit').length, len:b.innerText.length, head:b.innerText.replace(/\\s+/g,' ').slice(0,200)} }"))
    print('errors:', errs[:10])
    br.close()
