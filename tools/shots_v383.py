#!/usr/bin/env python3
"""v3.83 검증 스크린샷 — 전천 지도(은하수 색) · 자료관(1만 장) · 기록관 · 공유 게시판."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'

def shot(pg, name):
    pg.screenshot(path=str(OUT / ('v383_%s.png' % name)))

def hide(pg):
    pg.evaluate("""() => {
      const sp = document.getElementById('bwSplash'); if (sp) { sp.style.display='none'; sp.remove(); }
      const w = document.getElementById('bwWelcome'); if (w) { w.hidden = true; w.remove(); }
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
    }""")

def main(base=None):
    srv = None
    if not base:
        srv, base = T.local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        for w, h, tag in [(390, 844, '390'), (320, 568, '320')]:
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                                 is_mobile=True, has_touch=True, locale='ko-KR',
                                 timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.removeItem('site');}catch(e){}")
            pg = ctx.new_page()
            pg.goto(base + '/mobile.html#skymap', wait_until='load')
            pg.wait_for_timeout(2600)
            hide(pg)
            pg.wait_for_timeout(500)
            shot(pg, 'skymap_%s' % tag)
            el = pg.query_selector('#skyMap')
            if el:
                el.screenshot(path=str(OUT / ('v383_skymap_map_%s.png' % tag)))
            for view, name in [('#spacearchive', 'archive'), ('#records', 'records'),
                               ('#board', 'board'), ('#mysky', 'mysky')]:
                pg.goto(base + '/mobile.html' + view, wait_until='load')
                pg.wait_for_timeout(3200)
                hide(pg)
                pg.wait_for_timeout(700)
                pg.evaluate("() => window.scrollTo(0, 0)")
                shot(pg, '%s_%s' % (name, tag))
            pg.goto(base + '/mobile.html#today', wait_until='load')
            pg.wait_for_timeout(2200)
            hide(pg)
            pg.wait_for_timeout(500)
            shot(pg, 'cookie_%s' % tag)
            ctx.close()
        br.close()
    if srv: srv.shutdown()

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
