#!/usr/bin/env python3
"""은하수 텍스처를 PNG 로 구워 눈으로 보는 도구 (줄무늬·밝기 확인용)."""
import functools, http.server, json, pathlib, socketserver, threading, urllib.parse, base64
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots/mwtex')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def local_server():
    h = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


OPEN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
  if (keep) keep.click();
}"""

DUMP = """() => {
  const W = 1536, H = 384;
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  const g = cv.getContext('2d');
  const img = g.createImageData(W, H);
  for (let j = 0; j < H; j++) {
    const b = 90 - (j + 0.5) * 180 / H;
    for (let i = 0; i < W; i++) {
      const l = (i + 0.5) * 360 / W;
      const s = LiveSky.mwTex(l, b);
      const o = (j * W + i) * 4;
      img.data[o] = s[0] * 4; img.data[o+1] = s[1] * 4; img.data[o+2] = s[2] * 4; img.data[o+3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return cv.toDataURL('image/png');
}"""


def main():
    srv, root = local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        pg = ctx.new_page()
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(2500)
        pg.evaluate(OPEN)
        pg.wait_for_timeout(400)
        url = pg.evaluate(DUMP)
        OUT.mkdir(parents=True, exist_ok=True)
        p = OUT / 'mw-texture-x4.png'
        p.write_bytes(base64.b64decode(url.split(',')[1]))
        print('saved', p)
        # 은하 중심~반대 방향 띠 단면(b = 0) 값을 훑어 끊김을 봅니다
        row = pg.evaluate("""() => {
          const out = [];
          for (let l = 0; l < 360; l += 5) {
            let s = 0;
            for (let b = -3; b <= 3; b += 1) { const v = LiveSky.mwTex(l, b); s += (v[0]+v[1]+v[2]) / 3; }
            out.push(Math.round(s / 7));
          }
          return out;
        }""")
        print('b=±3 평균(5° 간격):', row)
        st = pg.evaluate("() => JSON.stringify(LiveSky.mw())")
        print('stats', st)
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
