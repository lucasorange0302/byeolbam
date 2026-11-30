#!/usr/bin/env python3
# 별너울 · 딥스카이 확장 — 시야(fov)에 따른 별 수 곡선 측정 (배포 전 확인용)
import functools, http.server, pathlib, socketserver, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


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
        # --nogaia 이면 외부 Gaia 요청을 막고 로컬 타일 곡선만 봅니다.
        import sys
        if '--nogaia' in sys.argv:
            pg.route('**/viz-bin/**', lambda r: r.abort())
            pg.route('**/tap/sync', lambda r: r.abort())
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => { const w=document.getElementById('bwWelcome');
            if (w) { const x=w.querySelector('[data-bww-close]'); if(x) x.click(); w.hidden=true; w.remove(); }
            document.getElementById('live').scrollIntoView(); }""")
        print('fov     확장그려짐  Gaia그려짐  한계등급  타일보유  타일요청')
        for f in (115, 80, 70, 65, 60, 55, 40, 28, 20, 10, 6, 3, 1, 1 / 60):
            pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", f)
            pg.wait_for_timeout(2500)
            for _ in range(14):              # VizieR 응답이 2~7초라 넉넉히 기다립니다
                if pg.evaluate("() => { const m = DeepSky.gaiaMeta(); return !m.busy; }") and pg.evaluate("() => DeepSky.gaiaMeta().at > 0"):
                    break
                pg.wait_for_timeout(1000)
            pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", f)
            pg.wait_for_timeout(600)
            d = pg.evaluate("""() => { const L = window.OneulBam.live; const s = DeepSky.stats();
                return { fov: +L.fov.toFixed(2), deep: L.deepShown || 0, lim: +(L.deepLimit||0).toFixed(2),
                         held: s.tilesHeld, req: s.tileReq,
                         gaia: (L.hits||[]).filter(h=>h.kind==='gaia').length,
                         meta: DeepSky.gaiaMeta() }; }""")
            print('%-6s  %-8d  %-10d  %-8s  %-8d  %-8d  r=%s n=%s' % (d['fov'], d['deep'], d['gaia'], d['lim'],
                  d['held'], d['req'], d['meta']['r'], d['meta']['n']))
        ctx.close()
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
