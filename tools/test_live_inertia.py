#!/usr/bin/env python3
"""스텔라리움식 관성 드래그 회전 — 실제 화면에서 검증.

라이브 하늘에서 실시간 트래킹(🧭 센서)이 꺼져 있을 때, 하늘을 손으로 밀고 뗀
힘(속도)만큼 조금 더 부드럽게 감속하며 돌아가는지 봅니다.

  A  빠른 스와이프 → 뗀 뒤에도 관성으로 더 돌고(≥15°) 지수 감쇠로 1.0~2.5초 동안 미끄러짐
  A2 지수 감속 — 앞구간이 크고 마지막 프레임이 잘게 잦아듦
  A3 세게 / 약하게 — 센 힘이 더 멀리 가고, 두 경우 모두 2.5초 안에 정지
  A4 아주 빠른 플릭 → 1.6~2.7초 시원하게 미끄러짐(감쇠 시간상수 380ms)
  A5 손을 떼기 직전 같은 자리 표본(iOS 정체 프레임) 2개 → 속도가 죽지 않고 관성 유지
  B  스와이프 후 손가락을 멈춘 채(170ms) 뗌 → 관성 없음
  C  단순 탭 → 관성 없음 · 천체 정보 카드가 정상으로 열림
  D  관성 중 실시간 트래킹 ON → 관성 즉시 정지(트래킹이 시선의 주인)
  E  관성 중 새 터치 → 즉시 정지 · 관성 중 조준 → 즉시 정지 + 목표로 이동
  F  천정(+90°)·발밑(−90°) 경계 — 관성이 경계를 넘지 않음 (v3.7 — 한계 ±90°)
  G  관성 중 조준 유도(방향 화살표·남은 각도)가 끊김 없이 같이 움직임
  H  슬라이더 표시 동기화 · 가로 넘침 0 · 콘솔 오류 0 (320 / 390 / 1280 · 단일 파일판)

  python3 tools/test_live_inertia.py                          # 로컬 파일 서버
  python3 tools/test_live_inertia.py https://parallax-kr.vercel.app
  python3 tools/test_live_inertia.py https://lucasorange0302.github.io/parallax
"""
import functools
import http.server
import json
import math
import pathlib
import socketserver
import sys
import threading
import time
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/screenshots/live-inertia')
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


def shortest(a, b):
    """방위 두 값의 최단 차(−180~180)."""
    d = (b - a + 180.0) % 360.0 - 180.0
    return d


JS_PRELUDE = """
() => {
  const L = window.LiveSky;
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  /* 무대 안에서 '드래그를 받는' 안전한 점 — 버튼·HUD·중앙 카드·유도 레이어는 앱이 제외합니다. */
  window.__safe = (fx, fy) => {
    const st = document.getElementById('liveStage');
    const r = st.getBoundingClientRect();
    const x = Math.round(r.left + r.width * fx), y = Math.round(r.top + r.height * fy);
    const el = document.elementFromPoint(x, y);
    const bad = el && el.closest && el.closest('button, a, input, .live-zoom, .live-hud-top, .live-center-card, .live-time-card, .live-guide');
    return { x: x, y: y, ok: !bad, tag: el ? (el.id || el.className || el.tagName) : null,
             stage: { x: r.x, y: r.y, w: r.width, h: r.height } };
  };
  window.__st = () => {
    const s = L.state(), i = L.inertia();
    return { az: s.az, alt: s.alt, fov: s.fov, sensor: s.sensor,
             on: i.on, vAz: i.vAz, vAlt: i.vAlt };
  };
  window.__infoShown = () => { const e = document.getElementById('liveInfo'); return !!e && !e.hidden; };
  window.__sliders = () => {
    const az = document.getElementById('liveAz'), alt = document.getElementById('liveAlt');
    return { az: az ? Number(az.value) : null, alt: alt ? Number(alt.value) : null };
  };
  window.__aimNow = () => {
    const a = L.aimState();
    return { on: a.on, angDist: a.angDist, theta: a.theta, inView: a.inView, arrived: a.arrived,
             ax: a.sx, ay: a.sy };
  };
  /* 아주 빠른 플릭 — 브라우저 입력 왕복 없이 6ms 간격으로 실제 PointerEvent 를 무대에 보냅니다.
     (앱의 같은 핸들러를 지나므로 속도 계산·관성 경로가 실기기와 같습니다) */
  window.__flick = async (x0, y0, dx, n, gapMs) => {
    const st = document.getElementById('liveStage');
    const fire = (type, x, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
      pointerId: 77, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
      clientX: x, clientY: y, button: type === 'pointerup' ? 0 : 0, buttons: buttons
    }));
    const wait = (ms) => new Promise(r => setTimeout(r, ms));
    fire('pointerdown', x0, y0, 1);
    for (let i = 1; i <= n; i++) { await wait(gapMs || 6); fire('pointermove', x0 + dx * i / n, y0, 1); }
    await wait(gapMs || 6);
    fire('pointerup', x0 + dx, y0, 0);
    return true;
  };
  /* 같은 자리 표본(손을 떼기 직전 미세 정체)을 섞은 플릭 — iOS 터치의 합쳐진 이동 재현. */
  window.__flickStall = async (x0, y0, dx, n, gapMs, stall) => {
    const st = document.getElementById('liveStage');
    const fire = (type, x, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
      pointerId: 78, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
      clientX: x, clientY: y, button: 0, buttons: buttons
    }));
    const wait = (ms) => new Promise(r => setTimeout(r, ms));
    fire('pointerdown', x0, y0, 1);
    for (let i = 1; i <= n; i++) { await wait(gapMs || 6); fire('pointermove', x0 + dx * i / n, y0, 1); }
    for (let j = 0; j < (stall || 0); j++) { await wait(gapMs || 6); fire('pointermove', x0 + dx, y0, 1); }
    fire('pointerup', x0 + dx, y0, 0);
    return true;
  };
  window.__canvasPainted = () => {
    const cv = document.getElementById('liveCanvas');
    if (!cv) return -1;
    const d = cv.getContext('2d').getImageData(0, 0, Math.min(60, cv.width), Math.min(60, cv.height)).data;
    let n = 0;
    for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++;
    return n;
  };
  return true;
}
"""


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith('-')]
    srv = None
    if arg:
        root = arg[0].rstrip('/')
    else:
        srv, root = local_server()
    errs = []
    ok = True
    report = {}
    OUT.mkdir(parents=True, exist_ok=True)

    def mark(name, cond, msg):
        nonlocal ok
        print(('  %s %s' % (name, msg)) + (' OK' if cond else ' FAIL'), flush=True)
        ok = ok and cond
        return cond

    with sync_playwright() as p:
        b = p.chromium.launch()

        def new_page(w=390, h=844, file=None, mobile=True):
            if mobile:
                ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                                    device_scale_factor=2, user_agent=UA)
            else:
                ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
            try:
                ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            except Exception:
                pass
            pg = ctx.new_page()
            pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.goto(root + '/' + (file or ('mobile.html' if mobile else 'desktop.html')), wait_until='load')
            pg.wait_for_timeout(1700)
            pg.evaluate("""() => {
              const w = document.getElementById('bwWelcome');
              if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
              document.querySelectorAll('.bww-back').forEach(e => e.remove());
              const fv = document.getElementById('firstVisit');
              if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
            }""")
            pg.wait_for_timeout(150)
            pg.evaluate(JS_PRELUDE)
            return ctx, pg

        def st(pg):
            return pg.evaluate("() => window.__st()")

        def close_info(pg):
            """천체 정보 카드가 열려 있으면 닫습니다 — 카드가 무대 드래그를 가로채지 않게."""
            pg.evaluate("() => { const b = document.querySelector('#liveInfo [data-li-close]'); if (b) b.click(); }")
            pg.wait_for_timeout(150)

        def rest(pg, az=180.0, alt=30.0, fov=65.0):
            close_info(pg)
            pg.evaluate("() => window.LiveSky.cancelInertia()")
            pg.evaluate("([a, b, c]) => window.LiveSky.setView(a, b, c)", [az, alt, fov])
            pg.wait_for_timeout(60)

        def swipe(pg, p0, p1, steps=8, gap=0.016, hold=0.0):
            pg.mouse.move(p0['x'], p0['y'])
            pg.mouse.down()
            for i in range(1, steps + 1):
                time.sleep(gap)
                pg.mouse.move(p0['x'] + (p1['x'] - p0['x']) * i / steps,
                              p0['y'] + (p1['y'] - p0['y']) * i / steps)
            if hold:
                time.sleep(hold)
            pg.mouse.up()
            return pg.evaluate("() => window.__st()")

        def traj(pg, ms=3200, gap=0.04):
            out = []
            t0 = time.time()
            while (time.time() - t0) * 1000 < ms:
                s = st(pg)
                s['t'] = round((time.time() - t0) * 1000)
                out.append(s)
                if not s['on'] and s['t'] > 40:
                    break
                time.sleep(gap)
            return out

        def extra(tr, az0, alt0):
            """관성으로 더 돈 양(°): 방위 이동 합 + 고도 이동 합, 그리고 지속 시간."""
            tot = 0.0
            paz, palt = az0, alt0
            first_ms = None
            last_ms = 0
            for s in tr:
                tot += abs(shortest(paz, s['az'])) + abs(s['alt'] - palt)
                if s['on'] and first_ms is None:
                    first_ms = s['t']
                if s['on']:
                    last_ms = s['t']
                paz, palt = s['az'], s['alt']
            return tot, (0 if first_ms is None else last_ms - first_ms), tr

        ctx, pg = new_page()
        print('열림:', pg.url, '|', pg.title(), flush=True)
        safe = pg.evaluate("() => window.__safe(0.30, 0.52)")
        safe2 = pg.evaluate("() => window.__safe(0.62, 0.60)")
        sL = pg.evaluate("() => window.__safe(0.22, 0.50)")
        sM = pg.evaluate("() => window.__safe(0.42, 0.50)")
        sR = pg.evaluate("() => window.__safe(0.78, 0.50)")
        print('  무대 %.0fx%.0f · 드래그 시작점 (%d,%d) 안전 %s / (%d,%d) 안전 %s'
              % (safe['stage']['w'], safe['stage']['h'], safe['x'], safe['y'], safe['ok'],
                 safe2['x'], safe2['y'], safe2['ok']), flush=True)
        if not (safe['ok'] and safe2['ok'] and sL['ok'] and sM['ok'] and sR['ok']):
            raise SystemExit('드래그할 안전한 점을 찾지 못했습니다')

        # ------------------------------------------------------------- A 빠른 스와이프
        rest(pg, 180, 30, 65)
        s0 = st(pg)
        pre = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=8, gap=0.014)
        tr = traj(pg)
        tot, dur, _ = extra(tr, pre['az'], pre['alt'])
        first = next((s for s in tr if s['t'] >= 140), tr[-1])
        last = tr[-1]
        m_first = abs(shortest(pre['az'], first['az'])) + abs(first['alt'] - pre['alt'])
        m_last = abs(shortest(last['az'], tr[-2]['az'])) + abs(tr[-2]['alt'] - last['alt']) if len(tr) > 1 else 0
        started = bool(tr and tr[0]['on'])
        report['A'] = {'스와이프': round(abs(shortest(pre['az'], s0['az'])), 1),
                       '관성 추가 회전': round(tot, 1), '지속 ms': dur,
                       'vAz(도/ms)': round(tr[0]['vAz'], 4) if tr else None,
                       '끝 방위': round(last['az'], 1), '끝 고도': round(last['alt'], 1),
                       '마지막 프레임 이동': round(m_last, 2), '140ms 시점 누적': round(m_first, 1)}
        mark('A 빠른 스와이프 → 관성 추가 회전', started and tot >= 15.0 and 1000 <= dur <= 2500 and not last['on'],
             '추가 %.1f° · %dms 만에 정지 · 시작 속도 %.3f°/ms → 끝 방위 %.1f°'
             % (tot, dur, (tr[0]['vAz'] if tr else 0), last['az']))
        mark('A2 감속(지수) — 뒤로 갈수록 느려짐', m_first > 1.0 and m_last < m_first,
             '앞 140ms %.1f° · 마지막 프레임 %.2f°' % (m_first, m_last))
        pg.screenshot(path=str(OUT / 'inertia-a-390.png'))

        # --------------------------------------------------- A3 센 힘 vs 약한 힘 비교
        rest(pg, 180, 30, 65)
        _ = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=5, gap=0.010)
        tr_strong = traj(pg)
        tot_s, dur_s, _ = extra(tr_strong, tr_strong[0]['az'], tr_strong[0]['alt'])
        rest(pg, 180, 30, 65)
        _ = swipe(pg, sM, {'x': sM['x'] - 55, 'y': sM['y']}, steps=4, gap=0.016)
        tr_soft = traj(pg)
        tot_w, dur_w, _ = extra(tr_soft, tr_soft[0]['az'], tr_soft[0]['alt'])
        report['A3'] = {'센 스와이프': {'추가 회전': round(tot_s, 1), '지속 ms': dur_s},
                        '약한 스와이프': {'추가 회전': round(tot_w, 1), '지속 ms': dur_w}}
        mark('A3 힘에 비례 — 센 스와이프가 더 멀리', tot_s > tot_w + 5 and dur_s <= 2500 and dur_w <= 2500,
             '센 %.1f°(%dms) > 약한 %.1f°(%dms)' % (tot_s, dur_s, tot_w, dur_w))

        # ------------------------------- A4 아주 빠른 플릭 — 1.6~2.7초 시원한 감속 코스트
        rest(pg, 180, 30, 65)
        pre0 = st(pg)
        pg.evaluate("([x, y, dx]) => window.__flick(x, y, dx, 8, 6)", [sR['x'], sR['y'], sL['x'] - sR['x']])
        tr4 = traj(pg)
        tot4, dur4, _ = extra(tr4, pre0['az'], pre0['alt'])
        report['A4'] = {'빠른 플릭 추가 회전': round(tot4, 1), '지속 ms': dur4,
                        '시작 속도(도/ms)': round(tr4[0]['vAz'], 3) if tr4 else None}
        mark('A4 빠른 플릭 → 1.6~2.7초 시원하게 미끄러짐', tot4 >= 60 and 1600 <= dur4 <= 2700 and not tr4[-1]['on'],
             '추가 %.1f° · %dms · 시작 %.3f°/ms' % (tot4, dur4, (tr4[0]['vAz'] if tr4 else 0)))
        pg.screenshot(path=str(OUT / 'inertia-flick-390.png'))

        # ------------------ A5 떼기 직전 같은 자리 표본(iOS 정체 프레임) → 속도가 죽지 않음
        rest(pg, 180, 30, 65)
        pre5 = st(pg)
        pg.evaluate("([x, y, dx]) => window.__flick(x, y, dx, 8, 6)", [sR['x'], sR['y'], sL['x'] - sR['x']])
        tr_n = traj(pg)
        tot_n, dur_n, _ = extra(tr_n, pre5['az'], pre5['alt'])
        v_n = tr_n[0]['vAz'] if tr_n else 0
        rest(pg, 180, 30, 65)
        pre5 = st(pg)
        pg.evaluate("([x, y, dx]) => window.__flickStall(x, y, dx, 8, 6, 2)", [sR['x'], sR['y'], sL['x'] - sR['x']])
        tr_s = traj(pg)
        tot_s5, dur_s5, _ = extra(tr_s, pre5['az'], pre5['alt'])
        v_s = tr_s[0]['vAz'] if tr_s else 0
        report['A5'] = {'정체 없음': {'시작 속도': round(v_n, 3), '추가 회전': round(tot_n, 1), '지속 ms': dur_n},
                        '정체 2프레임': {'시작 속도': round(v_s, 3), '추가 회전': round(tot_s5, 1), '지속 ms': dur_s5}}
        mark('A5 떼기 직전 정체 프레임 2개 → 관성 유지',
             v_n > 0.05 and v_s >= v_n * 0.75 and tot_s5 >= tot_n * 0.7,
             '정상 %.3f°/ms(%.1f°) vs 정체 뒤 %.3f°/ms(%.1f°)' % (v_n, tot_n, v_s, tot_s5))

        # ------------------------------------------------------- B 멈춘 채 뗌 → 관성 없음
        rest(pg, 180, 30, 65)
        pre = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=8, gap=0.014, hold=0.17)
        pg.wait_for_timeout(260)
        after = st(pg)
        tot_b = abs(shortest(pre['az'], after['az'])) + abs(after['alt'] - pre['alt'])
        report['B'] = {'뗀 뒤 이동': round(tot_b, 2), '관성': after['on']}
        mark('B 스와이프 후 멈춘 채 뗌 → 관성 없음', (not after['on']) and tot_b < 0.5,
             '뗀 뒤 %.2f° 만큼만 더 움직임 · 관성 %s' % (tot_b, after['on']))

        # --------------------------------------------------------------- C 단순 탭
        rest(pg, 200, 35, 65)
        hits = [h for h in pg.evaluate("() => window.LiveSky.hits()") if h.get('name')]
        box = safe['stage']
        tap_pt = None
        for h in hits:
            px, py = box['x'] + h['x'], box['y'] + h['y']
            if not (box['x'] + 30 < px < box['x'] + box['w'] - 60 and box['y'] + 70 < py < box['y'] + box['h'] - 80):
                continue
            r = pg.evaluate("([x, y]) => { const el = document.elementFromPoint(x, y); "
                            "return !!(el && el.closest && el.closest('button, a, input, .live-zoom, .live-hud-top, .live-center-card, .live-time-card, .live-guide')); }",
                            [px, py])
            if not r:
                tap_pt = {'x': px, 'y': py, 'name': h['name']}
                break
        if tap_pt:
            before = st(pg)
            pg.mouse.move(tap_pt['x'], tap_pt['y'])
            pg.mouse.down()
            pg.mouse.up()
            pg.wait_for_timeout(320)
            after = st(pg)
            shown = pg.evaluate("() => window.__infoShown()")
            moved = abs(shortest(before['az'], after['az'])) + abs(after['alt'] - before['alt'])
            report['C'] = {'천체': tap_pt['name'], '정보 카드': shown, '이동': round(moved, 2),
                           '관성': after['on']}
            mark('C 탭 → 관성 없음 · 천체 정보 카드 열림', shown and (not after['on']) and moved < 0.3,
                 '「%s」 카드 %s · 이동 %.2f°' % (tap_pt['name'], shown, moved))
            close_info(pg)
        else:
            mark('C 탭 → 천체 정보 카드', False, '탭할 천체를 화면에서 찾지 못했습니다')
        # 탭만으로는 관성이 생기지 않는지(빈 하늘 탭)
        rest(pg, 260, 40, 65)
        before = st(pg)
        pg.mouse.move(safe['x'], safe['y'])
        pg.mouse.down()
        pg.mouse.up()
        pg.wait_for_timeout(200)
        after = st(pg)
        moved = abs(shortest(before['az'], after['az'])) + abs(after['alt'] - before['alt'])
        report['C2'] = {'이동': round(moved, 2), '관성': after['on']}
        mark('C2 빈 하늘 탭 → 시선 그대로', (not after['on']) and moved < 0.2,
             '이동 %.2f° · 관성 %s' % (moved, after['on']))

        # ----------------------------------------- D 관성 중 트래킹 ON → 즉시 정지
        rest(pg, 180, 30, 65)
        _ = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=6, gap=0.012)
        time.sleep(0.06)
        mid = st(pg)
        pg.evaluate("() => window.LiveSky.enableSensor()")
        pg.wait_for_timeout(140)
        off = st(pg)
        pg.wait_for_timeout(260)
        later = st(pg)
        drift = abs(shortest(off['az'], later['az'])) + abs(later['alt'] - off['alt'])
        report['D'] = {'관성 중': mid['on'], '트래킹 후': off['on'], '트래킹': off['sensor'],
                       '그 뒤 흔들림': round(drift, 2), '방위': round(off['az'], 1)}
        mark('D 관성 중 실시간 트래킹 ON → 즉시 정지', mid['on'] and (not off['on']) and off['sensor'] and drift < 6,
             '관성 %s → %s · 센서 %s · 그 뒤 %.2f°' % (mid['on'], off['on'], off['sensor'], drift))
        pg.evaluate("() => window.LiveSky.disableSensor(true)")

        # --------------------------------------- E 관성 중 새 터치 / 조준 → 즉시 정지
        rest(pg, 180, 30, 65)
        _ = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=6, gap=0.012)
        time.sleep(0.05)
        mid = st(pg)
        pg.mouse.move(safe2['x'], safe2['y'])
        pg.mouse.down()
        time.sleep(0.03)
        e1 = st(pg)
        pg.mouse.up()
        pg.wait_for_timeout(220)
        e1b = st(pg)
        report['E1'] = {'관성 중': mid['on'], '새 터치 뒤': e1['on'], '이후 이동': round(abs(shortest(e1['az'], e1b['az'])), 2)}
        mark('E1 관성 중 새 터치 → 즉시 정지', mid['on'] and (not e1['on']) and abs(shortest(e1['az'], e1b['az'])) < 0.5,
             '관성 %s → %s · 그 뒤 %.2f°' % (mid['on'], e1['on'], abs(shortest(e1['az'], e1b['az']))))

        rest(pg, 180, 30, 65)
        _ = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=6, gap=0.012)
        time.sleep(0.05)
        mid = st(pg)
        pg.evaluate("() => { window.OneulBam.aimRaDec(90, 20, '관성 시험'); }")
        pg.wait_for_timeout(140)
        e2 = st(pg)
        aim2 = pg.evaluate("() => window.__aimNow()")
        report['E2'] = {'관성 중': mid['on'], '조준 뒤 관성': e2['on'], '목표': aim2['on'],
                        '방위': round(e2['az'], 1), '고도': round(e2['alt'], 1)}
        mark('E2 관성 중 조준 → 즉시 정지 + 목표로 이동',
             mid['on'] and (not e2['on']) and aim2['on'] and abs(shortest(180, e2['az'])) > 1,
             '관성 %s → %s · 목표 %s · 방위 %.1f°' % (mid['on'], e2['on'], aim2['on'], e2['az']))
        pg.evaluate("() => window.LiveSky.aimClear(true)")

        # ------------------------------------------------- F 고도 경계(천정·발밑)
        rest(pg, 180, 80, 65)
        _ = swipe(pg, sM, {'x': sM['x'], 'y': sM['y'] + 150}, steps=6, gap=0.012)
        tr = traj(pg)
        hi = max(s['alt'] for s in tr) if tr else None
        rest(pg, 180, -78, 65)
        _ = swipe(pg, sM, {'x': sM['x'], 'y': sM['y'] - 150}, steps=6, gap=0.012)
        tr2 = traj(pg)
        lo = min(s['alt'] for s in tr2) if tr2 else None
        report['F'] = {'최고 고도': round(hi, 2) if hi is not None else None,
                       '최저 고도': round(lo, 2) if lo is not None else None}
        mark('F 고도 경계 지킴 (+90 / −90)', hi is not None and lo is not None and hi <= 90.001 and lo >= -90.001,
             '천정 %.2f° · 발밑 %.2f°' % (hi or 0, lo or 0))

        # ------------------------------- G 관성 중 조준 유도가 끊김 없이 같이 움직임
        rest(pg, 200, 30, 65)
        pg.evaluate("() => { window.OneulBam.aimRaDec(280, 35, '관성 유도 시험'); }")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.LiveSky.setView(200, 30, 65)")
        pg.wait_for_timeout(80)
        a0 = pg.evaluate("() => window.__aimNow()")
        _ = swipe(pg, sR, {'x': sL['x'], 'y': sL['y']}, steps=7, gap=0.013)
        samples = []
        t0 = time.time()
        while (time.time() - t0) < 1.4:
            s = pg.evaluate("() => { const s = window.__st(); const a = window.__aimNow(); return { on: s.on, ad: a.angDist, th: a.theta, ax: a.ax, ay: a.ay }; }")
            s['t'] = round((time.time() - t0) * 1000)
            samples.append(s)
            if not s['on'] and len(samples) > 2:
                break
            time.sleep(0.035)
        ads = [s['ad'] for s in samples if s['ad'] is not None]
        jumps = [abs(ads[i] - ads[i - 1]) for i in range(1, len(ads))]
        report['G'] = {'시작 각거리': round(a0['angDist'], 1) if a0['angDist'] is not None else None,
                       '샘플': len(samples),
                       '끝 각거리': round(ads[-1], 1) if ads else None,
                       '샘플 간 최대 변화': round(max(jumps), 2) if jumps else None,
                       '한 샘플 내 최대 이동': round(max(abs(s['th'] or 0) for s in samples), 1) if samples else None}
        moved_g = bool(ads) and abs(ads[-1] - ads[0]) > 0.5
        mark('G 관성 중 조준 유도 동시 이동', moved_g and (max(jumps) if jumps else 99) < 20,
             '각거리 %s° → %s° · 샘플 %.2f° 이하로 연속' % (report['G']['시작 각거리'], report['G']['끝 각거리'],
                                                   max(jumps) if jumps else 0))
        pg.evaluate("() => window.LiveSky.aimClear(true)")

        # ------------------------------------- H 슬라이더 동기화 · 넘침 · 콘솔 오류
        rest(pg, 180, 30, 65)
        _ = swipe(pg, sR, {'x': sL['x'] + 40, 'y': sL['y'] + 30}, steps=6, gap=0.013)
        t0 = time.time()
        while (time.time() - t0) < 3.2 and pg.evaluate("() => window.LiveSky.inertia().on"):
            time.sleep(0.05)
        pg.wait_for_timeout(120)
        hsl = pg.evaluate("() => window.__sliders()")
        hst = st(pg)
        over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        painted = pg.evaluate("() => window.__canvasPainted()")
        report['H-390'] = {'방위 슬라이더': hsl['az'], '방위': round(hst['az'], 1),
                           '고도 슬라이더': hsl['alt'], '고도': round(hst['alt'], 1),
                           '넘침': over, '캔버스 픽셀': painted}
        mark('H 슬라이더·칩 동기화 · 넘침 0', hsl['az'] is not None and abs(hsl['az'] - hst['az']) <= 1.5
             and abs(hsl['alt'] - hst['alt']) <= 1.5 and over == 0 and painted > 100,
             '방위 %s/%s · 고도 %s/%s · 넘침 %dpx · 캔버스 %d'
             % (hsl['az'], round(hst['az'], 1), hsl['alt'], round(hst['alt'], 1), over, painted))

        # 320px · 1280px 에서도 같은 스와이프가 관성을 내는지
        for w, h, tag in ((320, 720, 'H-320'), (1280, 900, 'H-1280')):
            c2, p2 = new_page(w, h, mobile=(w < 600))
            sf = p2.evaluate("() => window.__safe(0.32, 0.50)")
            sf2 = p2.evaluate("() => window.__safe(0.78, 0.50)")
            if not sf['ok']:
                mark(tag, False, '드래그할 점 없음')
                c2.close()
                continue
            p2.evaluate("() => window.LiveSky.setView(180, 30, 65)")
            p2.wait_for_timeout(80)
            pre = swipe(p2, sf2, {'x': sf['x'], 'y': sf['y']}, steps=6, gap=0.013)
            t2 = traj(p2, 3200)
            tot2, dur2, _ = extra(t2, pre['az'], pre['alt'])
            ov2 = p2.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            report[tag] = {'추가 회전': round(tot2, 1), '지속 ms': dur2, '넘침': ov2}
            mark(tag, tot2 >= 15.0 and 900 <= dur2 <= 2600 and ov2 == 0,
                 '추가 %.1f° · %dms · 넘침 %dpx' % (tot2, dur2, ov2))
            if w == 320:
                p2.screenshot(path=str(OUT / 'inertia-320.png'))
            c2.close()

        ctx.close()

        # ------------------------------------------------- 단일 파일판(별너울지도.html)
        sctx, spg = new_page(file=urllib.parse.quote('별너울지도.html'))
        sf = spg.evaluate("() => window.__safe(0.30, 0.52)")
        sf2 = spg.evaluate("() => window.__safe(0.78, 0.52)")
        spg.evaluate("() => window.LiveSky.setView(180, 30, 65)")
        spg.wait_for_timeout(80)
        pre = swipe(spg, sf2, {'x': sf['x'], 'y': sf['y']}, steps=6, gap=0.013)
        t3 = traj(spg, 3200)
        tot3, dur3, _ = extra(t3, pre['az'], pre['alt'])
        ov3 = spg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        report['단일파일'] = {'추가 회전': round(tot3, 1), '지속 ms': dur3, '넘침': ov3}
        mark('단일 파일판', tot3 >= 15.0 and 900 <= dur3 <= 2600 and ov3 == 0,
             '추가 %.1f° · %dms · 넘침 %dpx' % (tot3, dur3, ov3))
        spg.screenshot(path=str(OUT / 'inertia-single-390.png'))
        sctx.close()
        b.close()

    if srv:
        srv.shutdown()
    if errs:
        print('콘솔 오류:', errs[:6])
        ok = False
    else:
        print('콘솔 오류 0건')
    pathlib.Path('/workspace/work/inertia').mkdir(parents=True, exist_ok=True)
    pathlib.Path('/workspace/work/inertia/last.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('결과:', 'ALL OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
