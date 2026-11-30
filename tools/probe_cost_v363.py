#!/usr/bin/env python3
"""별너울 v3.72 — 비용 계측(computeNight / liveDraw / renderAll(fast))."""
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/mobile.html' % srv.server_address[1]


JS = """() => {
  const L = window.LiveSky, O = window.OneulBam;
  O.setViewDate('2026-11-29', '22:30');
  const stat = (arr) => { arr = arr.slice().sort((a,b)=>a-b);
    return {med:+arr[arr.length>>1].toFixed(2), p90:+arr[Math.floor(arr.length*0.9)].toFixed(2), max:+arr[arr.length-1].toFixed(2)}; };
  const t = (fn, n) => { const a=[]; for(let i=0;i<n;i++){const t0=performance.now(); fn(); a.push(performance.now()-t0);} return stat(a); };
  const out = {};
  out.computeNight = t(() => { const c = O.computeNight(); O.state.last = c; }, 30);
  out.liveDraw = t(() => L.setView(120 + Math.random()*2, 30, 70), 60);
  out.drawPaused = t(() => L.setView(120 + Math.random()*2, 30, 70), 60);
  out.renderAllFast = null;
  out.visible = { hidden: document.getElementById('live').hidden,
                  active: document.getElementById('live').classList.contains('is-active'),
                  screen: document.documentElement.getAttribute('data-screen') };
  out.fov = L.fov();
  out.stars = window.SKY_DATA.stars.length;
  return out;
}"""


def main():
    srv, url = local_server()
    url = sys.argv[1] if len(sys.argv) > 1 else url
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                                 service_workers='block', device_scale_factor=2)
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            pg = ctx.new_page()
            pg.goto(url, wait_until='load')
            pg.wait_for_function('window.LiveSky && window.SKY_DATA', timeout=30000)
            time.sleep(1.0)
            print(json.dumps(pg.evaluate(JS), ensure_ascii=False, indent=1))
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
