#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.85 푸터 숨은 입구 — 겹침·가림·현실적인 탭 속도(사람 손) 확인."""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


def rects_overlap(a, b):
    return not (a['x'] + a['w'] <= b['x'] or b['x'] + b['w'] <= a['x'] or
                a['y'] + a['h'] <= b['y'] or b['y'] + b['h'] <= a['y'])


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for W, H, mobile in [(390, 844, True), (1280, 800, False)]:
        ctx = br.new_context(viewport={'width': W, 'height': H}, is_mobile=mobile, has_touch=mobile,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA if mobile else None)
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg = ctx.new_page()
        pg.goto(BASE + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
        pg.wait_for_timeout(2400)
        pg.evaluate("() => { const s=document.getElementById('bwSplash'); if(s) s.remove(); const f=document.getElementById('firstVisit'); if(f) f.hidden=true; const w=document.getElementById('bwWelcome'); if(w) w.remove(); }")
        pg.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
        pg.wait_for_timeout(800)
        data = pg.evaluate("""() => {
          const el = document.getElementById('auSecret');
          const r = el.getBoundingClientRect();
          const box = {x: r.left, y: r.top, w: r.width, h: r.height};
          const near = [];
          document.querySelectorAll('footer a, footer button, footer p, footer span').forEach(n => {
            if (n === el || n.contains(el)) return;
            const q = n.getBoundingClientRect();
            if (q.width < 1 || q.height < 1) return;
            if (!(q.right <= box.x || box.x + box.w <= q.left || q.bottom <= box.y || box.y + box.h <= q.top)) {
              near.push({tag: n.tagName, txt: n.innerText.trim().slice(0, 30), href: n.getAttribute('href'),
                         r: {x: Math.round(q.left), y: Math.round(q.top), w: Math.round(q.width), h: Math.round(q.height)},
                         z: getComputedStyle(n).zIndex});
            }
          });
          const tabbar = document.getElementById('tabBar');
          const tb = tabbar ? tabbar.getBoundingClientRect() : null;
          return {box: {x: Math.round(box.x), y: Math.round(box.y), w: Math.round(box.w), h: Math.round(box.h)},
                  near: near, tabbarTop: tb ? Math.round(tb.top) : null, vh: window.innerHeight,
                  scrollY: Math.round(window.scrollY), docH: document.documentElement.scrollHeight};
        }""")
        print('\n==', W, json.dumps(data, ensure_ascii=False))
        # 현실적인 탭: 160ms 간격 15번 (touchend 이벤트로)
        r = data['box']
        cx, cy = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
        for i in range(15):
            pg.mouse.click(cx, cy)
            pg.wait_for_timeout(160)
        pg.wait_for_timeout(600)
        res = pg.evaluate("""() => { const m = document.getElementById('authModal');
          return { vis: m ? (!m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40) : false,
                   txt: m ? m.innerText.replace(/\\s+/g,' ').slice(0, 70) : null }; }""")
        print('   160ms×15 →', json.dumps(res, ensure_ascii=False))
        # 다시: 120ms 간격 15번
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)
        for i in range(15):
            pg.mouse.click(cx, cy)
            pg.wait_for_timeout(120)
        pg.wait_for_timeout(600)
        res2 = pg.evaluate("""() => { const m = document.getElementById('authModal');
          return { vis: m ? (!m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40) : false }; }""")
        print('   120ms×15 →', json.dumps(res2, ensure_ascii=False))
        ctx.close()
    br.close()
