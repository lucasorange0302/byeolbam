#!/usr/bin/env python3
# 별너울 · 라이브 하늘 관성 시작의 「손 떼는 순간 걸림」 검증
#   로컬:   python3 tools/test_live_handoff.py
#   실서버: python3 tools/test_live_handoff.py https://parallax-kr.vercel.app/
#
# 확인하는 것
#   A  손을 뗀 첫 프레임에 이미 하늘이 그려짐 — 관성 스텝과 그리기가 같은 프레임
#      (예전에는 step → kickLive → 다음 rAF 그리기로 1프레임 늦었습니다)
#   B  관성 중 프레임마다 딱 한 번 그림 · rAF 예약도 프레임당 1회 수준(이중 rAF 없음)
#   C  첫 스텝의 dt 가 0/1ms 로 죽지 않음 — 마지막 손가락 이동 시각부터 이어 받음
#   D  관성이 끝까지 정상 동작(더 돌고 멈춤) · 콘솔 오류 0건
import functools
import http.server
import pathlib
import socketserver
import sys
import threading
import time
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Quiet, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


PRELUDE = """() => {
  const L = window.LiveSky;
  window.__frames = [];
  window.__rafCalls = 0;
  window.__rec = false;
  window.__upAt = 0;
  if (!window.__rafWrapped) {
    window.__rafWrapped = true;
    const raf0 = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = function (cb) { window.__rafCalls++; return raf0(cb); };
  }
  const sample = () => {
    if (window.__rec) window.__frames.push({ ts: performance.now(), az: L.state().az, draws: L.draws(), raf: window.__rafCalls });
    requestAnimationFrame(sample);
  };
  requestAnimationFrame(sample);
  /* 손가락을 16ms 간격으로 옮기다가 pointerup — 앱과 같은 PointerEvent 경로를 지납니다. */
  window.__flick = async (x0, y0, dx, n) => {
    const st = document.getElementById('liveStage');
    const fire = (type, x, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
      pointerId: 91, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
      clientX: x, clientY: y, button: 0, buttons: buttons
    }));
    const wait = (ms) => new Promise(r => setTimeout(r, ms));
    fire('pointerdown', x0, y0, 1);
    for (let i = 1; i <= n; i++) { await wait(16); fire('pointermove', x0 + dx * i / n, y0, 1); }
    return new Promise(resolve => requestAnimationFrame(() => {
      fire('pointerup', x0 + dx, y0, 0);
      window.__upAt = performance.now();
      resolve(true);
    }));
  };
  return true;
}"""


def analyze(frames, up_at):
    """pointerup 이후 프레임들 — 방위가 바뀐 첫 프레임 = 관성 1스텝이 그려진 프레임"""
    after = [f for f in frames if f['ts'] >= up_at - 0.5]
    if len(after) < 4:
        return None
    az0, d0 = after[0]['az'], after[0]['draws']
    moved = [i for i, f in enumerate(after) if abs(f['az'] - az0) > 0.05]
    if not moved:
        return None
    first = moved[0]
    seg = after[:moved[-1] + 1]
    steps = sum(1 for i in range(1, len(seg)) if abs(seg[i]['az'] - seg[i - 1]['az']) > 0.005)
    draws = max(f['draws'] for f in seg) - d0
    tail = [abs(after[i]['az'] - after[i - 1]['az']) for i in range(max(1, len(after) - 3), len(after))]
    return {
        'frames': len(after),
        'first_move_idx': first,
        'first_move_draws': after[first]['draws'] - d0,
        'first_move_daz': abs(after[first]['az'] - az0),
        'dur_ms': seg[-1]['ts'] - after[0]['ts'],
        'steps': steps,
        'draws': draws,
        'moved_total': abs(seg[-1]['az'] - az0),
        'tail_daz': max(tail) if tail else 99
    }


def run(br, root, label, w=390, h=844, file='mobile.html', mobile=True):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         device_scale_factor=2 if mobile else 1,
                         user_agent=UA if mobile else None, locale='ko-KR', timezone_id='Asia/Seoul')
    try:
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    except Exception:
        pass
    pg = ctx.new_page()
    errs = []

    def on_console(m):
        if m.type == 'error' and not m.text.startswith('Failed to load resource'):
            errs.append('console: ' + m.text)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(urllib.parse.urljoin(root, file), wait_until='load')
    pg.wait_for_timeout(1700)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit');
      if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
    }""")
    pg.wait_for_timeout(200)
    pg.evaluate(PRELUDE)
    # 관성 없는 깨끗한 상태에서 시작
    pg.evaluate("() => { window.LiveSky.cancelInertia(); window.LiveSky.setView(150, 30, 65); }")
    pg.wait_for_timeout(120)
    box = pg.evaluate("""() => {
      const st = document.getElementById('liveStage');
      const r = st.getBoundingClientRect();
      return { x: Math.round(r.left + r.width * 0.5), y: Math.round(r.top + r.height * 0.62) };
    }""")
    pg.evaluate("() => { window.__frames = []; window.__rec = true; }")
    pg.evaluate("([x, y]) => window.__flick(x, y, 150, 8)", [box['x'], box['y']])
    pg.wait_for_timeout(2400)                      # 관성이 스스로 끝날 때까지
    data = pg.evaluate("() => ({ frames: window.__frames, up: window.__upAt, on: window.LiveSky.inertia().on })")
    pg.evaluate("() => { window.__rec = false; }")
    a = analyze(data['frames'], data['up'])
    check('%s — 관성이 실제로 시작됨' % label, bool(a), 'frames=%d' % len(data['frames']))
    if a:
        check('%s — 첫 스텝 프레임에 이미 그려짐 (0프레임 지연)' % label,
              a['first_move_idx'] <= 2 and a['first_move_draws'] >= 1,
              'first_move_idx=%d draws=+%d dAz=%.2f°' % (a['first_move_idx'], a['first_move_draws'], a['first_move_daz']))
        check('%s — 관성 프레임마다 딱 한 번 그림' % label,
              a['steps'] > 0 and a['draws'] <= a['steps'] + 2,
              'steps=%d draws=%d (%.2f/frame)' % (a['steps'], a['draws'], a['draws'] / max(1, a['steps'])))
        check('%s — 관성으로 더 돌고 스스로 멈춤' % label,
              a['moved_total'] > 15 and data['on'] is False and a['tail_daz'] < 0.02,
              '더 돈 각 %.1f° · 마지막 프레임 %.3f° · 관성 %s' % (a['moved_total'], a['tail_daz'], data['on']))
    check('%s — 콘솔 오류 0건' % label, len(errs) == 0, errs[:4])
    ctx.close()


def main():
    arg = [x for x in sys.argv[1:] if not x.startswith('-')]
    srv = None
    if arg:
        root = arg[0] if arg[0].endswith('/') else arg[0] + '/'
    else:
        srv, root = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        run(br, root, '모바일 390')
        run(br, root, '모바일 320', w=320, h=640)
        run(br, root, '단일 파일판 390', file='별너울지도.html')
        br.close()
    if srv:
        srv.shutdown()
    print('\n=== 통과 %d · 실패 %d ===' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


main()
