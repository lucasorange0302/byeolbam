#!/usr/bin/env python3
# 별너울 · 확장 성도 진입 페이드 측정 프로브 — 시야각별 표시 개수·한계 등급·총 알파
#   python3 tools/probe_fade.py [--nogaia]
import functools, http.server, pathlib, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
FOVS = (80, 72, 68, 66, 65, 64, 63, 62, 61, 60, 59, 58, 57, 56, 55, 54, 52, 50, 48, 45, 42, 40)


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    root = 'http://127.0.0.1:%d' % srv.server_address[1]
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            "localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        if '--nogaia' in sys.argv:
            pg.route('**/viz-bin/**', lambda r: r.abort())
            pg.route('**/tap/sync', lambda r: r.abort())
            pg.route('**/api/gaia**', lambda r: r.abort())
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => { const w=document.getElementById('bwWelcome');
            if (w) { const x=w.querySelector('[data-bww-close]'); if(x) x.click(); w.hidden=true; w.remove(); }
            const fv=document.getElementById('firstVisit'); if (fv) { fv.hidden=true; }
            document.getElementById('live').scrollIntoView(); }""")
        # 시야 근처를 훑어 타일을 미리 받아 둡니다(측정은 캐시가 찬 뒤).
        for f in (40, 52, 60, 66):
            pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", f)
            pg.wait_for_timeout(1200)
        print('fov    한계등급  그려짐   알파합   최대알파  알파단계  버킷  프레임ms')
        for f in FOVS:
            pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", f)
            pg.wait_for_timeout(700)
            d = pg.evaluate("""() => {
                const L = window.OneulBam.live;
                const c = document.getElementById('liveCanvas');
                const t0 = performance.now();
                for (let i = 0; i < 3; i++) window.LiveSky.draw ? 0 : 0;
                return { fov: +L.fov.toFixed(2), lim: +(L.deepLimit || 0).toFixed(2),
                         shown: L.deepShown || 0, sum: +(L.deepAlphaSum || 0).toFixed(1),
                         maxa: +(L.deepMaxAlpha || 0).toFixed(3), lv: L.deepAlphaLevels || 0,
                         bk: L.deepBuckets || 0, w: c.width, h: c.height };
            }""")
            print('%-6s %-9s %-8d %-8s %-9s %-9s %-5s' % (
                d['fov'], d['lim'], d['shown'], d['sum'], d['maxa'], d['lv'], d['bk']))
        print('errors:', errs[:3])
        ctx.close()
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
