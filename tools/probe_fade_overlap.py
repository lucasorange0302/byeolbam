#!/usr/bin/env python3
# 별너울 · 확장 성도 — 겹침(기본 성도와 중복)·프레임 비용 측정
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
        pg.route('**/viz-bin/**', lambda r: r.abort())
        pg.route('**/tap/sync', lambda r: r.abort())
        pg.route('**/api/gaia**', lambda r: r.abort())
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => { const w=document.getElementById('bwWelcome');
            if (w) { w.hidden=true; w.remove(); }
            const fv=document.getElementById('firstVisit'); if (fv) fv.hidden=true;
            document.getElementById('live').scrollIntoView(); }""")
        for f in (52, 45):
            pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", f)
            pg.wait_for_timeout(1200)
            d = pg.evaluate("""() => {
                const base = window.SKY_DATA.stars;
                const L = window.OneulBam.live;
                const ds = (L.hits || []).filter(h => h.kind === 'deepstar');
                let dup = 0, bright = 0, worst = null;
                for (const h of ds) {
                  if (h.mag > 5.4) continue;
                  bright++;
                  for (const s of base) {
                    if (s[3] > 5.6) continue;
                    const dRa = Math.abs(((s[1] - h.ra / 15 + 540) % 360) - 180) * 15 * Math.cos(h.dec * Math.PI / 180);
                    const dDec = Math.abs(s[2] - h.dec);
                    if (Math.hypot(dRa, dDec) < 0.05) { dup++; if (!worst || h.mag < worst.m) worst = { m: h.mag, b: s[3], n: s[0] }; break; }
                  }
                }
                // 프레임 비용 — 리사이즈로 강제 재그리기 30회
                const t0 = performance.now();
                for (let i = 0; i < 30; i++) { window.LiveSky.repaint ? LiveSky.repaint() : null; }
                const t1 = performance.now();
                return { fov: +L.fov.toFixed(1), shown: L.deepShown, buckets: L.deepBuckets,
                         bright, dup, worst, repaint30: +(t1 - t0).toFixed(1) };
            }""")
            print(d)
        # rAF 프레임 간격 측정 (드래그 없이 정지 상태는 그리지 않으므로 setView 로 그리기 유도)
        print(pg.evaluate("""() => new Promise(res => {
            const L = window.OneulBam.live;
            const ts = [];
            let last = performance.now();
            function step() {
              window.LiveSky.setView(null, null, L.fov * 1.0005);
              const now = performance.now(); ts.push(now - last); last = now;
              if (ts.length < 40) requestAnimationFrame(step); else {
                ts.sort((a,b)=>a-b);
                res({ n: ts.length, med: +ts[20].toFixed(1), p90: +ts[36].toFixed(1), max: +ts[39].toFixed(1) });
              }
            }
            requestAnimationFrame(step);
        })"""))
        ctx.close()
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
