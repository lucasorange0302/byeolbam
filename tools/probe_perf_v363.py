#!/usr/bin/env python3
"""별너울 v3.72 — 라이브 뷰 프레임 비용 프로파일(원인 찾기용 임시 계측).

밤 하늘에서 3초 동안 매 프레임 시선을 조금씩 움직이며
  1) 프레임 간격 분포(median/p90/최대)와 liveDraw 한 번의 비용
  2) CDP CPU 프로파일 self-time 상위 함수
를 찍습니다. 최적화 전후를 비교하는 용도입니다.
"""
import functools
import http.server
import json
import pathlib
import socketserver
import statistics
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


BENCH = """async (o) => {
  const L = window.LiveSky, O = window.OneulBam;
  O.setViewDate('2026-11-29', '22:30');
  L.setView(120, 30, o.fov || 70);
  // 안정화
  for (let i = 0; i < 20; i++) { L.setView(120 + i * 0.3, 30, o.fov || 70); }
  const frames = [], draws0 = L.draws();
  let last = performance.now();
  await new Promise((res) => {
    let n = 0;
    const loop = () => {
      const now = performance.now();
      frames.push(now - last);
      last = now;
      const t0 = performance.now();
      L.setView(120 + n * 0.35, 30 + Math.sin(n / 10) * 6, o.fov || 70);
      const t1 = performance.now();
      frames.push(t1 - t0);
      last = t1;
      if (++n >= 180) return res();
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  });
  const dt = frames.slice(2);
  const sorted = dt.slice().sort((a, b) => a - b);
  const q = (p) => +sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * p))].toFixed(2);
  return {
    n: dt.length, med: q(0.5), p90: q(0.9), p99: q(0.99), max: +sorted[sorted.length - 1].toFixed(2),
    draws: L.draws() - draws0, mw: L.mw().last, deep: L.deepStats(),
    fov: o.fov || 70
  };
}"""


def top_funcs(profile, n=22):
    nodes = {nd['id']: nd for nd in profile['nodes']}
    self_t = {}
    total = 0.0
    dts = profile['timeDeltas']
    for i, sid in enumerate(profile['samples']):
        d = dts[i] if i < len(dts) else 0
        total += d
        nd = nodes.get(sid)
        if not nd:
            continue
        cf = nd['callFrame']
        key = (cf['functionName'] or '(anon)') + ' @' + (cf['url'] or '').split('/')[-1] + ':' + str(cf['lineNumber'])
        self_t[key] = self_t.get(key, 0) + d
    rows = sorted(self_t.items(), key=lambda kv: -kv[1])[:n]
    return [(k, round(v / 1000.0, 1)) for k, v in rows], round(total / 1000.0, 1)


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
            for fov in (70, 25):
                cdp = ctx.new_cdp_session(pg)
                cdp.send('Profiler.enable')
                cdp.send('Profiler.setSamplingInterval', {'interval': 200})
                cdp.send('Profiler.start')
                r = pg.evaluate(BENCH, {'fov': fov})
                prof = cdp.send('Profiler.stop')['profile']
                cdp.detach()
                rows, tot = top_funcs(prof)
                print('== fov', fov, json.dumps(r, ensure_ascii=False))
                print('   profile total %.1f ms' % tot)
                for k, v in rows:
                    print('   %7.1f  %s' % (v, k))
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
