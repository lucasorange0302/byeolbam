#!/usr/bin/env python3
# 전천 지도에서 딥스카이(초록색 DSO) 표시가 0개인지 확인하고 1× / 3.5× 스크린샷을 남깁니다.
#   python3 tools/shot_skymap_clean.py [URL]
import sys, json, threading, functools, http.server, socketserver, pathlib
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/skymap-clean')
OUT.mkdir(parents=True, exist_ok=True)

URL = sys.argv[1] if len(sys.argv) > 1 else None
if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
    srv = None
else:
    PORT = 8814
    ROOT = '/workspace/astronomy-site'

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

COUNT = """() => {
  const svg = document.getElementById('skyMap');
  const all = [...svg.querySelectorAll('*')];
  const green = all.filter(e => {
    const st = (e.getAttribute('stroke') || '').replace(/\\s/g, '');
    const fl = (e.getAttribute('fill') || '').replace(/\\s/g, '');
    return /rgba\\(126,224,192|#7ee0c0/i.test(st) || /rgba\\(126,224,192|#7ee0c0/i.test(fl);
  });
  const shapes = all.filter(e => ['circle', 'ellipse', 'rect', 'path'].includes(e.tagName));
  return {
    green: green.length,
    greenTags: green.slice(0, 12).map(e => e.tagName + ':' + (e.getAttribute('stroke') || e.getAttribute('fill'))),
    dsoHit: svg.querySelectorAll('[data-sky^="dso:"]').length,
    wideHit: svg.querySelectorAll('[data-sky^="wide:"]').length,
    dsoLabels: svg.querySelectorAll('.sky-dso-label').length,
    dashed: all.filter(e => (e.getAttribute('stroke-dasharray') || '') === '1.5 1.5').length,
    shapes: shapes.length,
    stars: svg.querySelectorAll('.sky-star-label').length,
    cons: svg.querySelectorAll('.sky-con-name').length,
    planets: svg.querySelectorAll('.sky-planet-label').length,
    mwPaths: svg.querySelectorAll('path').length,
    total: all.length
  };
}"""

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    # 환영 안내가 화면을 가리지 않게 미리 '봤음'으로 표시합니다.
    pg.add_init_script("try { localStorage.setItem('bw.welcome.seen', '1'); } catch (e) {}")
    pg.goto(BASE + 'index.html#skymap', wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate("() => { const c = document.querySelector('#bwWelcome .bww-x'); if (c) c.click(); const d = document.getElementById('bwWelcome'); if (d) d.remove(); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(1000)
    pg.evaluate("() => { const el = document.getElementById('skymap'); if (el) el.scrollIntoView({ block: 'center' }); }")
    pg.wait_for_timeout(900)

    res['base'] = BASE
    res['zoom1'] = pg.evaluate(COUNT)
    card = pg.locator('#skymap')
    card.screenshot(path=str(OUT / 'skymap-1x.png'))
    pg.screenshot(path=str(OUT / 'skymap-1x-page.png'))

    pg.evaluate("() => window.__skyZoom(3.5)")
    pg.wait_for_timeout(1200)
    res['zoom35'] = pg.evaluate(COUNT)
    res['zoomLabel'] = pg.evaluate("() => (document.getElementById('skyMapReset') || {}).textContent")
    card.screenshot(path=str(OUT / 'skymap-3.5x.png'))
    pg.screenshot(path=str(OUT / 'skymap-3.5x-page.png'))

    # 라이브 뷰의 딥스카이는 그대로인지 + Gaia 별 크기 위계 확인
    pg.evaluate("() => window.__skyZoom(1)")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { if (window.__views) __views.go('live'); }")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { if (window.LiveSky && LiveSky.setView) LiveSky.setView(null, null, 1); }")
    pg.wait_for_timeout(9000)
    res['live'] = pg.evaluate("""() => ({
      fov: window.OneulBam && OneulBam.live ? OneulBam.live.fov : null,
      deepLimit: window.OneulBam && OneulBam.live ? OneulBam.live.deepLimit : null,
      deepShown: window.OneulBam && OneulBam.live ? OneulBam.live.deepShown : null,
      gaiaHits: window.OneulBam && OneulBam.live && OneulBam.live.hits
        ? OneulBam.live.hits.filter(h => h.kind === 'gaia').length : null,
      deepHits: window.OneulBam && OneulBam.live && OneulBam.live.hits
        ? OneulBam.live.hits.filter(h => h.kind === 'deepstar').length : null
    })""")
    pg.screenshot(path=str(OUT / 'live-1deg.png'))
    res['errs'] = errs[:5]
    ctx.close()
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
