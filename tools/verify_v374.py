#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.74 — 합천 황매산 공식 링크(http) 반영 검증 (로컬 다중 파일판·단일 파일판)"""
import functools, http.server, pathlib, socketserver, threading
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
handler = functools.partial(Q, directory=str(ROOT))
srv = S(('127.0.0.1', 0), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d' % srv.server_address[1]
RES = []
def ok(n, g, d=''):
    RES.append((n, g)); print(('PASS ' if g else 'FAIL ') + n + ' :: ' + str(d)[:300])
with sync_playwright() as p:
    br = p.chromium.launch()
    for page, vp, mob in [('/mobile.html', (390, 844), True), ('/desktop.html', (1280, 800), False),
                          ('/별너울지도.html', (390, 844), True)]:
        ctx = br.new_context(viewport={'width': vp[0], 'height': vp[1]}, is_mobile=mob, has_touch=mob,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA if mob else None,
                             service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1')}catch(e){}")
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:150]))
        pg.on('console', lambda m: errs.append(m.text[:150]) if m.type == 'error' and 'Failed to load' not in m.text else None)
        pg.goto(BASE + page, wait_until='domcontentloaded'); pg.wait_for_timeout(3200)
        pg.evaluate("()=>{document.querySelectorAll('#bwWelcome,#firstVisit').forEach(e=>{e.hidden=true;e.style.display='none'})}")
        pg.evaluate("()=>{location.hash='#sites'}"); pg.wait_for_timeout(900)
        r = pg.evaluate("""()=>{
          const cards=[...document.querySelectorAll('#siteGrid .site-card')];
          const c=cards.find(x=>(x.querySelector('h3')||{}).textContent.includes('황매산'));
          const off=c?[...c.querySelectorAll('a.site-link')].find(a=>/^https?:/.test(a.getAttribute('href'))):null;
          return {cards:cards.length, href:off?off.getAttribute('href'):null,
                  target:off?off.getAttribute('target'):null, rel:off?off.getAttribute('rel'):null,
                  ver:(document.getElementById('appVer')||{}).textContent||'',
                  over:document.documentElement.scrollWidth-document.documentElement.clientWidth};
        }""")
        ok(page + ' 황매산 카드 공식 링크 = http 주소', r['href'] == 'http://www.hc.go.kr/hwangmaesan.web', r)
        ok(page + ' 카드 34장 · 새 탭 · 넘침 0 · 오류 0',
           r['cards'] == 34 and r['target'] == '_blank' and 'noopener' in (r['rel'] or '') and r['over'] == 0 and not errs,
           {'errs': errs[:2], 'ver': r['ver']})
        ctx.close()
    br.close()
bad = [n for n, g in RES if not g]
print('\n%d/%d PASS' % (len(RES) - len(bad), len(RES)))
