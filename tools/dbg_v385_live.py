#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.85 점검 보조 — 지역 선택·쿠키 서랍·하단 탭·학습관 상태를 자세히 본다."""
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

    # 1) 지역 선택
    pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(900)
    print('province options:', pg.evaluate("() => [...document.querySelectorAll('#provinceSelect option')].map(o=>o.value+'|'+o.text).slice(0,22)"))
    print('district before:', pg.evaluate("() => [...document.querySelectorAll('#districtSelect option')].map(o=>o.value+'|'+o.text)"))
    pg.select_option('#provinceSelect', label='부산광역시')
    pg.wait_for_timeout(1200)
    print('district after 부산:', pg.evaluate("() => [...document.querySelectorAll('#districtSelect option')].map(o=>o.value+'|'+o.text).slice(0,25)"))
    print('summary:', pg.evaluate("() => (document.getElementById('summaryPlace')||{}).textContent"))
    print('cloud children:', pg.evaluate("() => { const c=document.getElementById('cloudChart'); return c? [...c.children].map(e=>e.tagName+'.'+e.className):null }"))
    print('cloudNote:', pg.evaluate("() => (document.getElementById('cloudNote')||{}).textContent"))
    print('cloudFoot:', pg.evaluate("() => (document.getElementById('cloudFoot')||{}).textContent"))

    # 2) 하단 탭
    print('tabbar:', pg.evaluate("() => [...document.querySelectorAll('#tabBar .tab-item')].map(a=>({nav:a.dataset.nav||a.id, txt:a.innerText.trim(), href:a.getAttribute('href')}))"))
    pg.click('#tabBar [data-nav="today"]')
    pg.wait_for_timeout(800)
    print('after tab today:', pg.evaluate("() => document.body.dataset.screen"))
    pg.click('#tabBar [data-nav="catalog"]')
    pg.wait_for_timeout(800)
    print('after tab catalog:', pg.evaluate("() => document.body.dataset.screen"))
    pg.click('#tabMore')
    pg.wait_for_timeout(700)
    print('moreMenu open:', pg.evaluate("() => { const m=document.getElementById('moreMenu'); const r=m.getBoundingClientRect(); return {hidden:m.hidden, disp:getComputedStyle(m).display, h:Math.round(r.height), items:m.querySelectorAll('a,button').length} }"))
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    # 3) 쿠키 서랍
    pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(800)
    print('dock:', pg.evaluate("() => [...document.querySelectorAll('#spaceDock [data-dock]')].map(b=>b.dataset.dock)"))
    pg.click('#spaceDock [data-dock="cookie"]')
    pg.wait_for_timeout(1500)
    print('drawers:', pg.evaluate("""() => [...document.querySelectorAll('.space-drawer')].map(d => {
        const r = d.getBoundingClientRect(); const st = getComputedStyle(d);
        return {cls: d.className, hidden: d.hidden, disp: st.display, vis: st.visibility, op: st.opacity,
                h: Math.round(r.height), w: Math.round(r.width), top: Math.round(r.top), aria: d.getAttribute('aria-hidden')};
    })"""))
    print('cookie title:', pg.evaluate("() => { const d=document.querySelector('.ck-drawer'); return d ? d.innerText.replace(/\\s+/g,' ').slice(0,160) : null }"))

    # 4) 학습관
    pg.evaluate("() => { location.hash = '#learn'; }")
    pg.wait_for_timeout(1200)
    print('learn tabs:', pg.evaluate("() => [...document.querySelectorAll('#learn .learn-tabs > *, #learn [role=tab]')].map(b=>({t:(b.innerText||'').trim().slice(0,20), cls:b.className})).slice(0,8)"))
    print('learn body:', pg.evaluate("() => { const b=document.getElementById('learnCurriculumBody'); return {kids:b.children.length, len:b.innerText.length, head:b.innerText.replace(/\\s+/g,' ').slice(0,200)} }"))
    print('learn full:', pg.evaluate("() => document.getElementById('learn').innerText.replace(/\\s+/g,' ').slice(0,300)"))
    print('errors:', errs[:8])
    br.close()
