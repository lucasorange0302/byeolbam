#!/usr/bin/env python3
"""단일 파일판(별너울지도.html) v3.62 스모크 — 중앙 별 카드·정보 창."""
import functools, http.server, pathlib, socketserver, threading, urllib.parse
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
h = functools.partial(Q, directory=str(ROOT))
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = 'http://127.0.0.1:%d' % srv.server_address[1]
url = base + '/' + urllib.parse.quote('별너울지도.html')
with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');}catch(e){}")
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(2600)
    pg.evaluate("""() => { const w=document.getElementById('bwWelcome'); if(w){const x=w.querySelector('[data-bww-close]'); if(x)x.click(); w.hidden=true; w.remove();}
      document.querySelectorAll('.bww-back').forEach(e=>e.remove());
      const fv=document.getElementById('firstVisit'); if(fv) fv.hidden=true;
      const fw=document.querySelector('.first-visit-wrap'); if(fw) fw.style.display='none';
      OneulBam.setViewDate('2026-11-29','22:40'); }""")
    pg.wait_for_timeout(600)
    for nm in ('베가', 'ι Cyg'):
        st = pg.evaluate("""(n) => { const s = SKY_DATA.stars.find(x => x[0] === n);
          const O = OneulBam, c = O.state.last || O.computeNight();
          const h = Astro.equatorialToHorizontal(s[1], s[2], O.state.site.lat, O.state.site.lon, c.jd);
          LiveSky.setView(h.az, h.alt, 42); return 1; }""", nm)
        pg.wait_for_timeout(500)
        card = pg.evaluate("() => { const c = document.getElementById('liveCenterCard'); return { hit: c.classList.contains('is-hit'), txt: c.textContent.trim() }; }")
        print(nm, card)
        if nm == 'ι Cyg':
            pg.click('#liveCenterCard .lc-name'); pg.wait_for_timeout(400)
            info = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return { open: !b.hidden, title: (b.querySelector('h3')||{}).textContent }; }")
            print('info', info)
    print('errors', errs[:2])
    ctx.close(); srv.shutdown(); br.close()
