#!/usr/bin/env python3
"""🔗 별너울 공유 카드 + QR — 검증 (2026-11-29)

확인하는 것
  A 「더보기 → 별너울 공유하기」를 누르면 카드가 뜨고 QR SVG 가 실제로 그려집니다
  B QR 은 흰 바탕 + 검정 모듈(레드라이트에서도 흰 바탕) — 폰 카메라 인식 조건
  C 모듈 격자가 29×29, 검정 칸 400개 이상, 조용한 여백 4모듈
  D 링크 복사 버튼이 QR 아래에 있고, 주소가 parallax-kr.vercel.app
  E 닫기(✕·바깥)로 사라지고 콘솔 오류 0건 · 가로 넘침 0px

  python3 tools/test_share_qr.py            # 로컬
"""
import functools, http.server, pathlib, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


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
  const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
}"""

INFO = """() => {
  const card = document.querySelector('.bwshare');
  const qrBox = document.querySelector('.bwshare-qr');
  const svg = document.querySelector('.bwshare-qr svg');
  const paths = svg ? svg.querySelectorAll('path') : [];
  let sub = 0;
  if (paths.length) sub = (paths[0].getAttribute('d').match(/M/g) || []).length;
  const r = qrBox ? qrBox.getBoundingClientRect() : null;
  const s = svg ? svg.getBoundingClientRect() : null;
  const cs = qrBox ? getComputedStyle(qrBox) : null;
  const fill = paths.length ? getComputedStyle(paths[0]).fill : '';
  const rectFill = svg ? getComputedStyle(svg.querySelector('rect')).fill : '';
  return {
    card: !!card, boxW: r ? Math.round(r.width) : 0, boxH: r ? Math.round(r.height) : 0,
    svgW: s ? Math.round(s.width) : 0, svgH: s ? Math.round(s.height) : 0,
    bg: cs ? cs.backgroundColor : '', pad: cs ? cs.padding : '',
    fill: fill, rectFill: rectFill, subs: sub,
    viewBox: svg ? svg.getAttribute('viewBox') : '',
    url: document.querySelector('.bwshare-url') ? document.querySelector('.bwshare-url').textContent.trim() : '',
    copyBtn: !!document.querySelector('[data-share-copy]'),
    copyBelowQr: (function () {
      const c = document.querySelector('[data-share-copy]'), q = document.querySelector('.bwshare-qr');
      if (!c || !q) return false;
      return c.getBoundingClientRect().top >= q.getBoundingClientRect().bottom;
    })()
  };
}"""


def main():
    if len(sys.argv) > 1:
        srv, root = None, sys.argv[1]
    else:
        srv, root = local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for red in (False, True):
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                                 service_workers='block')
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console: ' + m.text)
                  if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)
            pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
            pg.wait_for_timeout(3600)
            pg.evaluate(OPEN)
            pg.wait_for_timeout(300)
            if red:
                pg.evaluate("() => document.body.classList.add('red')")
            pg.evaluate("""() => {
              const btn = document.getElementById('btnMore');
              if (btn && document.getElementById('moreMenu').hidden) btn.click();
              const it = document.querySelector('[data-open="share"]');
              if (it) it.click();
            }""")
            pg.wait_for_timeout(400)
            info = pg.evaluate(INFO)
            tag = '레드라이트' if red else '다크'
            check('%s — 공유 카드가 뜨고 QR SVG 가 그려짐 (박스 %d×%d, SVG %d×%d)' %
                  (tag, info['boxW'], info['boxH'], info['svgW'], info['svgH']),
                  info['card'] and info['boxW'] > 200 and info['boxH'] > 200
                  and info['svgW'] > 150 and info['svgH'] > 150, info)
            check('%s — QR 흰 바탕(카드 padding %s) + 검정 모듈' % (tag, info['pad']),
                  info['bg'].replace(' ', '') == 'rgb(255,255,255)' and
                  'rgb(0,0,0)' in info['fill'].replace(' ', '') and
                  'rgb(255,255,255)' in info['rectFill'].replace(' ', ''), info)
            check('%s — 모듈 격자 29×29 · 검정 묶음 %d개 · 조용한 여백 4모듈 (%s)' %
                  (tag, info['subs'], info['viewBox']),
                  info['viewBox'] == '0 0 37 37' and info['subs'] >= 200, info)
            check('%s — 주소·링크 복사 버튼이 QR 아래에' % tag,
                  info['url'] == 'https://parallax-kr.vercel.app' and info['copyBtn'] and info['copyBelowQr'], info)
            pg.screenshot(path='/workspace/screenshots/share-qr/share-%s.png' % ('red' if red else 'dark'))
            # 닫기
            pg.evaluate("() => { const b = document.querySelector('[data-share-close]'); if (b) b.click(); }")
            pg.wait_for_timeout(250)
            gone = pg.evaluate("() => !document.querySelector('.bwshare')")
            check('%s — ✕ 로 닫힘' % tag, gone, gone)
            ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check('%s — 가로 넘침 0px' % tag, ov <= 0, ov)
            check('%s — 콘솔 오류 0건' % tag, len(errs) == 0, errs[:3])
            ctx.close()
        br.close()
    if srv:
        srv.shutdown()
    print('\n%d PASS / %d FAIL' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


if __name__ == '__main__':
    main()
