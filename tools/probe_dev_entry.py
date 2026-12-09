#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.85 푸터 숨은 개발자 입구 — 실제 터치가 닿는지(가려짐·겹침) 확인."""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for W, H, mobile in [(390, 844, True), (1280, 800, False)]:
        ctx = br.new_context(viewport={'width': W, 'height': H}, is_mobile=mobile, has_touch=mobile,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA if mobile else None)
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(BASE + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
        pg.wait_for_timeout(2500)
        pg.evaluate("() => { const s=document.getElementById('bwSplash'); if(s) s.remove(); const f=document.getElementById('firstVisit'); if(f) f.hidden=true; const w=document.getElementById('bwWelcome'); if(w) w.remove(); }")
        # 맨 아래로
        pg.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        pg.wait_for_timeout(900)
        info = pg.evaluate("""() => {
          const el = document.getElementById('auSecret');
          if (!el) return { found: false };
          const r = el.getBoundingClientRect();
          const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
          const at = document.elementFromPoint(cx, cy);
          const chain = [];
          let n = at;
          while (n && chain.length < 5) { chain.push(n.tagName + (n.id ? '#' + n.id : '') + (n.className && typeof n.className === 'string' ? '.' + n.className.split(' ').join('.') : '')); n = n.parentElement; }
          return { found: true, rect: {x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)},
                   inViewport: r.top >= 0 && r.bottom <= window.innerHeight,
                   hitsSelf: !!at && (at === el || el.contains(at)),
                   top: chain[0], chain: chain,
                   aria: el.getAttribute('aria-label'), title: el.getAttribute('title'),
                   z: getComputedStyle(el).zIndex, pos: getComputedStyle(el).position,
                   parents: (() => { const out = []; let p = el.parentElement; while (p && out.length < 4) { out.push(p.tagName + (p.id ? '#' + p.id : '') + '.' + (typeof p.className === 'string' ? p.className.split(' ')[0] : '')); p = p.parentElement; } return out; })() };
        }""")
        print(W, json.dumps(info, ensure_ascii=False))
        if info.get('found'):
            # 실제 탭 시뮬레이션(좌표 클릭은 실제 입력과 같습니다) — 15번
            r = info['rect']
            for i in range(15):
                pg.mouse.click(r['x'] + r['w'] / 2, r['y'] + r['h'] / 2)
                pg.wait_for_timeout(60)
            pg.wait_for_timeout(700)
            dlg = pg.evaluate("""() => [...document.querySelectorAll('.auth-modal, #authModal, [data-auth-modal]')].map(m => ({vis: !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40, txt: m.innerText.replace(/\\s+/g,' ').slice(0,80)}))""")
            print('   after 15 taps ->', json.dumps(dlg, ensure_ascii=False))
        print('   errors:', errs[:4])
        ctx.close()
    br.close()
