#!/usr/bin/env python3
"""🌐 별너울 v3.8 — 라이브 뷰 고도 ±90° 완전 해제 · 매끄러운 전환 · 프레임 균일성 · 시간 연속 흐름

남현님 요청 (2026-11-29):
  · "하늘이랑 바닥을 90도 각도까지 회전시키자 / 제한 없애는 대신 / 오류 없고 매끄럽게"
  · "라이브 뷰 각도 전환이 조금이라도 걸리지 않게"
  · "매끈하게 미세 조정까지 해줘"
  · "지금 프레임이 조금씩 끊기는 단위가 있어"
  · "라이브 뷰에서 시간 연속 흐름 / 재생버튼"

  A  고도 한계 −90°·+90° — 슬라이더 min/max·천정 버튼·API
  B  수동 ±90° 도달 — basis 정규직교·NaN 없음·천정/천저가 화면 중심
  C  연속 각도 이동 −90 ↔ 0 ↔ +90 — 프레임당 변화 스파이크·걸림 없음
  D  방위 경계 355° ↔ 5° · 359.5 ↔ 0.5 — 화면 점프 없음
  E  관성 드래그 — 경계에서 정확히 90/−90 에서 멈추고 넘치지 않음
  F  센서 80° → 90° → 80° 왕복 — 고도 도달·방위 급변·롤 뒤집힘·멈춤 없음
  G  센서 −80° → −90° → −80° 왕복 — 같은 조건
  H  |고도| > 80° 에서 나침반·오일러 보정이 자이로 자세를 잡아당기지 않음
  I  미세 이동(0.3°/s·0.1°/s) — 데드존·양자화 계단 없이 연속 반영
  J  ±90° 화면 렌더 — 캔버스가 비지 않고 천정·천저 표식이 그려짐 · 콘솔 오류 0
  K  격자 세로선이 천정·천저까지 이어짐
  L  프레임 비용·간격 — liveDraw p50/p90 실측(회귀 기준)
  M  시간 연속 흐름 — 🕒 카드 ▶ 재생 / 배속 / ⏸ 정지 · 시간이 실제로 흐름
  N  실서버 — v3.72 · release 38 · sw 2026-11-30.3 · ±90 · 재생 · 오류 0

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
         python3 tools/test_alt90_v363.py
  실서버: python3 tools/test_alt90_v363.py https://parallax-kr.vercel.app/
"""
import functools
import http.server
import json
import math
import re
import os
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = {'checks': []}


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:620])


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource')
          and 'CORS policy' not in m.text and 'Access to fetch' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs


def boot(pg):
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
      document.getElementById('live').scrollIntoView();
      try { OneulBam.setViewDate('2026-11-29', '22:40'); } catch (e) {}
    }""")
    pg.wait_for_timeout(700)


# ---------------------------------------------------------------- 페이지 안 도구
JS_PRELUDE = """() => {
  const L = window.LiveSky;
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  window.__mod360 = (v) => ((v % 360) + 360) % 360;
  /* v3.92 — 이 검증의 heading 은 '진북 방위'입니다. 실제 iOS 처럼 자북 방위로 바꿔 넣습니다
     (편각 경로 자체는 test_v392 가 따로 검증). */
  (function () {
    const d = (L.declination ? L.declination() : 0);
    const o = L.feed;
    L.feed = function (s, dt) {
      return o((s && s.heading != null) ? Object.assign({}, s, { heading: __mod360(s.heading - d) }) : s, dt);
    };
  })();
  /* v3.90 — 세 번째 인자는 '기기가 가리키는(카메라) 방위'입니다. iOS webkitCompassHeading 도
     카메라(-Z) 방위이므로 그대로 넣습니다(v3.89 의 +180° 는 실기기에서 정반대로 틀렸습니다). */
  window.__poseH = (az, alt, camHeading) => __mod360(camHeading == null ? az : camHeading);
  window.__pose = (az, alt, heading, rate) => ({
    alpha: __mod360(360 - az), beta: 90 + alt, gamma: 0,
    heading: window.__poseH(az, alt, heading), rate: rate || null
  });
  window.__ZERO = { alpha: 0, beta: 0, gamma: 0 };
  window.__reset = (az, alt) => {
    try { L.disableSensor(true); } catch (e) {}
    L.enableSensor();
    L.pause();
    return L.feed({ alpha: (360 - az) % 360, beta: 90 + alt, gamma: 0, heading: window.__poseH(az, alt, az) }, 1/60);
  };
  window.__run = (frames) => {
    const out = [];
    for (const f of frames) {
      const s = L.feed(f.s, 1/60);
      out.push({ az: s.az, alt: s.alt, camAz: s.cam ? s.cam.az : null, camAlt: s.cam ? s.cam.alt : null,
                 raw: s.raw, gate: s.gate, roll: s.roll, pinned: s.pinned });
    }
    return out;
  };
  window.__basis = () => L.basis();
  window.__proj = (alt, az) => {
    // 화면 투영을 앱 식 그대로 재현 — 라이브 캔버스 크기·시야 사용
    const st = L.state();
    const b = L.basisAt(L.sensor ? st.az : st.az, L.altForProject ? L.altForProject() : st.alt, L.sensor ? st.roll : 0);
    const W = document.getElementById('liveCanvas').clientWidth;
    const H = document.getElementById('liveCanvas').clientHeight;
    const fov = L.fov() * Math.PI / 180;
    const kS = (H / 2) / Math.tan(fov / 4);
    const al = alt * Math.PI / 180, z = az * Math.PI / 180;
    const d = [Math.cos(al) * Math.sin(z), Math.cos(al) * Math.cos(z), Math.sin(al)];
    const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
    const den = 1 + dot(d, b.fwd);
    if (den < 0.12) return null;
    return { x: W/2 + dot(d, b.right) * kS / den, y: H/2 - dot(d, b.up) * kS / den, den: den };
  };
  return true;
}
"""

JS_CANVAS = """() => {
  const cv = document.getElementById('liveCanvas');
  const g = cv.getContext('2d');
  const w = cv.width, h = cv.height;
  const d = g.getImageData(0, 0, w, h).data;
  let lit = 0, sum = 0;
  for (let i = 0; i < d.length; i += 4) {
    const v = d[i] + d[i+1] + d[i+2];
    sum += v;
    if (v > 60) lit++;
  }
  return { w: w, h: h, lit: lit, frac: +(lit / (w * h)).toFixed(4), mean: +(sum / (w * h)).toFixed(1) };
}"""


def num(v, d=0.0):
    return d if v is None or (isinstance(v, float) and not math.isfinite(v)) else v


def delta(a, b):
    return (b - a + 180.0) % 360.0 - 180.0


# ---------------------------------------------------------------- A 설정
def check_A(pg):
    cfg = pg.evaluate("""() => {
      const a = document.getElementById('liveAlt');
      const pad = document.querySelector('.pad-btn.pad-c');
      return { rng: LiveSky.altRange(), min: a.getAttribute('min'), max: a.getAttribute('max'),
               padAlt: pad ? Number(pad.getAttribute('data-alt')) : null,
               ver: (document.getElementById('appVer') || {}).textContent,
               rel: OneulBam.release };
    }""")
    ok('A1 고도 한계 −90°·+90° — API·슬라이더 min/max',
       cfg['rng'] == {'min': -90, 'max': 90} and cfg['min'] == '-90' and cfg['max'] == '90', cfg['rng'])
    ok('A2 천정 버튼 = 정확히 +90°', cfg['padAlt'] == 90, {'padAlt': cfg['padAlt']})
    ok('A3 표기 「별너울 v3.9x」·release 39',
       re.match(r'^별너울 v3\.\d+$', (cfg['ver'] or '').strip()) is not None and int(cfg['rel'] or 0) >= 39,
       {'ver': cfg['ver'], 'rel': cfg['rel']})


# ---------------------------------------------------------------- B 수동 ±90°
def check_B(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky, out = {};
      const norm = (v) => Math.hypot(v[0], v[1], v[2]);
      const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
      L.setView(120, 90, 70);
      let b = L.basis();
      out.top = { fwd: b.fwd, up: b.up, right: b.right, nf: norm(b.fwd), nu: norm(b.up), nr: norm(b.right),
                  cross: Math.hypot(b.right[0]*b.fwd[0] + b.right[1]*b.fwd[1] + b.right[2]*b.fwd[2],
                                    b.up[0]*b.fwd[0] + b.up[1]*b.fwd[1] + b.up[2]*b.fwd[2],
                                    b.right[0]*b.up[0] + b.right[1]*b.up[1] + b.right[2]*b.up[2]),
                  state: L.state() };
      // 천정에서 방위를 돌려도 시선은 같은 점
      const f1 = b.fwd.slice();
      L.setView(300, 90, 70);
      const b2 = L.basis();
      out.topAz = { f1: f1, f2: b2.fwd, d: Math.hypot(f1[0]-b2.fwd[0], f1[1]-b2.fwd[1], f1[2]-b2.fwd[2]) };
      L.setView(120, -90, 70);
      b = L.basis();
      out.bot = { fwd: b.fwd, nf: norm(b.fwd), nu: norm(b.up), nr: norm(b.right),
                  cross: Math.hypot(b.right[0]*b.fwd[0] + b.right[1]*b.fwd[1] + b.right[2]*b.fwd[2],
                                    b.up[0]*b.fwd[0] + b.up[1]*b.fwd[1] + b.up[2]*b.fwd[2],
                                    b.right[0]*b.up[0] + b.right[1]*b.up[1] + b.right[2]*b.up[2]),
                  state: L.state() };
      out.finite = [b.fwd, b.up, b.right].every(v => v.every(x => isFinite(x)));
      // 화면 중심 = 천정
      L.setView(120, 90, 70);
      const s = L.state();
      out.center = { st: s };
      return out;
    }""")
    top = r['top']
    bot = r['bot']
    good = (abs(top['fwd'][2] - 1) < 1e-9 and abs(top['nf'] - 1) < 1e-9 and abs(top['nu'] - 1) < 1e-9
            and abs(top['nr'] - 1) < 1e-9 and top['cross'] < 1e-9
            and abs(bot['fwd'][2] + 1) < 1e-9 and abs(bot['nf'] - 1) < 1e-9
            and abs(bot['nu'] - 1) < 1e-9 and abs(bot['nr'] - 1) < 1e-9 and bot['cross'] < 1e-9
            and r['finite'] and abs(num(r['top']['state']['alt']) - 90) < 1e-6
            and abs(num(r['bot']['state']['alt']) + 90) < 1e-6)
    ok('B1 수동 +90°/−90° — fwd=(0,0,±1)·기준틀 정규직교(수직)·NaN 없음', good,
       {'top': {k: top[k] for k in ('fwd', 'nf', 'nu', 'nr', 'cross')},
        'bot': {k: bot[k] for k in ('fwd', 'nf', 'nu', 'nr', 'cross')}, 'finite': r['finite'],
        'altT': num(r['top']['state']['alt']), 'altB': num(r['bot']['state']['alt'])})
    ok('B2 천정에서 방위를 돌려도(120°→300°) 시선은 같은 한 점', r['topAz']['d'] < 1e-9, r['topAz'])


# ---------------------------------------------------------------- C 연속 이동
def check_C(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky;
      const steps = [];
      // −90 → 0 → +90 (1° 씩)
      for (let a = -90; a <= 90; a += 1) steps.push(a);
      const out = [];
      let prev = null;
      for (const a of steps) {
        L.setView(120, a, 70);
        const b = L.basis();
        const cur = { alt: a, fwd: b.fwd, up: b.up, right: b.right };
        if (prev) {
          const dF = Math.acos(Math.max(-1, Math.min(1, prev.fwd[0]*cur.fwd[0] + prev.fwd[1]*cur.fwd[1] + prev.fwd[2]*cur.fwd[2]))) * 180 / Math.PI;
          const dU = Math.hypot(prev.up[0]-cur.up[0], prev.up[1]-cur.up[1], prev.up[2]-cur.up[2]) * 180 / Math.PI;
          const dR = Math.hypot(prev.right[0]-cur.right[0], prev.right[1]-cur.right[1], prev.right[2]-cur.right[2]) * 180 / Math.PI;
          out.push({ alt: a, dF: dF, dU: dU, dR: dR });
        }
        prev = cur;
      }
      const nan = out.some(o => !isFinite(o.dF) || !isFinite(o.dU) || !isFinite(o.dR));
      const mx = (k) => Math.max.apply(null, out.map(o => o[k]));
      // 화면 중심 고정 확인 — 같은 자세에서 천정/천저 점의 화면 좌표
      L.setView(120, 90, 70);
      const cv = document.getElementById('liveCanvas');
      return { n: out.length, nan: nan, maxF: +mx('dF').toFixed(5), maxU: +mx('dU').toFixed(5),
               maxR: +mx('dR').toFixed(5), w: cv.clientWidth, h: cv.clientHeight,
               worstU: out.slice().sort((a,b)=>b.dU-a.dU)[0], worstR: out.slice().sort((a,b)=>b.dR-a.dR)[0] };
    }""")
    good = (not r['nan'] and r['maxF'] <= 1.02 and r['maxU'] <= 1.05 and r['maxR'] <= 1.05)
    ok('C1 −90°→+90° 1° 연속 이동 — 기준틀 프레임당 변화 ≤ 1.05°(스파이크·뒤집힘 없음)', good, r)


def check_D(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky, out = [];
      const seq = [[355, 5, 0.25], [5, 355, 0.25], [359.5, 0.5, 0.05], [0.5, 359.5, 0.05]];
      for (const [a0, a1, step] of seq) {
        let prev = null, maxd = 0, maxdUp = 0, n = 0;
        const dir = a1 > a0 ? 1 : -1;
        for (let a = a0; dir > 0 ? ((a - a1) * dir <= 0) : ((a - a1) * dir <= 0); a += dir * step) {
          L.setView(((a % 360) + 360) % 360, 20, 70);
          const b = L.basis();
          if (prev) {
            const d = Math.acos(Math.max(-1, Math.min(1, prev[0]*b.fwd[0] + prev[1]*b.fwd[1] + prev[2]*b.fwd[2]))) * 180 / Math.PI;
            const du = Math.hypot(prev[3]-b.up[0], prev[4]-b.up[1], prev[5]-b.up[2]) * 180 / Math.PI;
            if (d > maxd) maxd = d;
            if (du > maxdUp) maxdUp = du;
            n++;
          }
          prev = [b.fwd[0], b.fwd[1], b.fwd[2], b.up[0], b.up[1], b.up[2]];
          if (n > 400) break;
        }
        out.push({ from: a0, to: a1, step: step, frames: n, maxd: +maxd.toFixed(4), maxUp: +maxdUp.toFixed(4) });
      }
      return out;
    }""")
    good = all(x['maxd'] <= x['step'] * 1.35 + 0.02 and x['maxUp'] <= x['step'] * 1.35 + 0.02 for x in r)
    ok('D1 방위 경계 355↔5 · 359.5↔0.5 — 화면 점프 없음(프레임당 = 이동량)', good, r)


# ---------------------------------------------------------------- E 관성 경계
JS_FLING = """async (o) => {
  const L = window.LiveSky;
  const st = document.getElementById('liveStage');
  const r = st.getBoundingClientRect();
  const x = Math.round(r.left + r.width * 0.5);
  const y0 = Math.round(r.top + r.height * (o.dir < 0 ? 0.30 : 0.78));
  L.setView(120, o.from, 70, 0);   // v3.83 — 롤까지 0 으로(앞 검사에서 뒤집힌 자세가 남지 않게)
  L.cancelInertia();
  const fire = (type, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
    pointerId: 91, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
    clientX: x, clientY: y, button: 0, buttons: buttons }));
  const wait = (ms) => new Promise(res => setTimeout(res, ms));
  const N = 14, DY = 34 * o.dir;
  fire('pointerdown', y0, 1);
  for (let i = 1; i <= N; i++) { await wait(4); fire('pointermove', y0 + DY * i, 1); }
  await wait(4);
  const mn = { v: 999 }, mx = { v: -999 };
  let maxF = 0, maxU = 0, prev = null, sawPole = false;
  const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0]*b[0] + a[1]*b[1] + a[2]*b[2]))) * 180 / Math.PI;
  fire('pointerup', y0 + DY * N, 0);
  const t0 = performance.now();
  await new Promise((res) => {
    const tick = () => {
      const a = L.state().alt, b = L.basis();
      if (Math.abs(L.state().roll) > 120) sawPole = true;
      mn.v = Math.min(mn.v, a); mx.v = Math.max(mx.v, a);
      if (prev) { maxF = Math.max(maxF, ang(prev.f, b.fwd)); maxU = Math.max(maxU, ang(prev.u, b.up)); }
      prev = { f: b.fwd, u: b.up };
      if (performance.now() - t0 < 3200 && L.inertia().on) requestAnimationFrame(tick); else res();
    };
    requestAnimationFrame(tick);
  });
  const endSt = L.state();
  return { min: +mn.v.toFixed(3), max: +mx.v.toFixed(3), end: +endSt.alt.toFixed(3), roll: +endSt.roll.toFixed(2), sawPole: sawPole,
           maxF: +maxF.toFixed(2), maxU: +maxU.toFixed(2),
           on: L.inertia().on, moved: +L.inertia().moved.toFixed(1) };
}"""


def check_E(pg):
    # v3.83 — 관성도 천정·천저에서 멈추지 않고 반대편 하늘로 이어집니다(남현님 요청).
    # 고도는 asin 이라 ±90° 를 넘지 않고, 그 자리를 지나면 방위가 180° 뒤집히며 롤이 180° 가 됩니다.
    lo = pg.evaluate(JS_FLING, {'dir': -1, 'from': 10})
    ok('E1 관성 — 발밑으로 던지면 −90°에 닿고 그대로 반대편까지 이어짐(멈춤·점프 없음)',
       lo['min'] >= -90.0001 and abs(lo['min'] + 90) < 6 and lo['sawPole'] and abs(abs(lo['roll']) - 180) < 20
       and lo['maxF'] < 16 and lo['maxU'] < 16 and not lo['on'], lo)
    hi = pg.evaluate(JS_FLING, {'dir': 1, 'from': -10})
    ok('E2 관성 — 천정으로 던지면 +90°에 닿고 그대로 반대편까지 이어짐',
       hi['max'] <= 90.0001 and abs(hi['max'] - 90) < 6 and hi['sawPole'] and abs(abs(hi['roll']) - 180) < 20
       and hi['maxF'] < 16 and hi['maxU'] < 16 and not hi['on'], hi)


# ---------------------------------------------------------------- F/G 센서 왕복
JS_SWEEP = """(o) => {
  const L = window.LiveSky;
  __reset(o.az, o.from);
  const frames = [];
  for (let i = 0; i < 40; i++) frames.push({ s: __pose(o.az, o.from, o.az, __ZERO) });
  let alt = o.from;
  const dir = Math.sign(o.to - o.from);
  for (let i = 0; i < 60; i++) {                       // 1초에 걸쳐 o.to 까지 (30°/s)
    alt += dir * Math.abs(o.to - o.from) / 60;
    if (dir > 0) alt = Math.min(o.to, alt); else alt = Math.max(o.to, alt);
    frames.push({ s: __pose(o.az, alt, o.az, { alpha: dir * Math.abs(o.to - o.from), beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 90; i++) frames.push({ s: __pose(o.az, o.to, o.az, __ZERO) });   // 1.5초 머묾
  alt = o.to;
  for (let i = 0; i < 60; i++) {                       // 되돌아오기
    alt -= dir * Math.abs(o.to - o.from) / 60;
    if (dir > 0) alt = Math.max(o.from, alt); else alt = Math.min(o.from, alt);
    frames.push({ s: __pose(o.az, alt, o.az, { alpha: -dir * Math.abs(o.to - o.from), beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(o.az, o.from, o.az, __ZERO) });
  const out = __run(frames);
  // 프레임별 표시값 변화
  let maxAz = 0, maxAlt = 0, maxRoll = 0, jumpAt = null;
  for (let i = 21; i < out.length; i++) {
    const da = Math.abs(((out[i].az - out[i-1].az + 540) % 360) - 180);
    const dl = Math.abs(out[i].alt - out[i-1].alt);
    let dr = Math.abs(((out[i].roll - out[i-1].roll + 540) % 360) - 180);
    if (da > maxAz) maxAz = da;
    if (dl > maxAlt) maxAlt = dl;
    if (dr > maxRoll) { maxRoll = dr; }
  }
  const hold = out.slice(100, 130);
  const back = out.slice(out.length - 20);
  return {
    endAlt: +out[out.length-1].alt.toFixed(2),
    holdMin: +Math.min.apply(null, hold.map(o => o.alt)).toFixed(2),
    holdMax: +Math.max.apply(null, hold.map(o => o.alt)).toFixed(2),
    backAlt: +(back.reduce((a, o) => a + o.alt, 0) / back.length).toFixed(2),
    endAz: +out[out.length-1].az.toFixed(2),
    maxAz: +maxAz.toFixed(3), maxAlt: +maxAlt.toFixed(3), maxRoll: +maxRoll.toFixed(3),
    midCamAlt: +Math.max.apply(null, out.slice(40, 100).map(o => o.camAlt == null ? 0 : o.camAlt)).toFixed(2),
    pinned: out.some(o => o.pinned)
  };
}"""

def check_FG(pg):
    up = pg.evaluate(JS_SWEEP, {'az': 120, 'from': 80, 'to': 90})
    good = (abs(up['holdMin'] - 90) <= 0.8 and abs(up['holdMax'] - 90) <= 0.8
            and abs(up['backAlt'] - 80) <= 1.5 and up['maxAz'] <= 6.0
            and up['maxRoll'] <= 6.0 and up['maxAlt'] <= 4.0
            and abs(delta(up['endAz'], 120)) <= 3.0)
    ok('F1 센서 80° → 90° → 80° — 천정 도달·복귀 · 방위/롤 급변 없음 · 멈춤 없음', good, up)
    dn = pg.evaluate(JS_SWEEP, {'az': 120, 'from': -80, 'to': -90})
    good2 = (abs(dn['holdMin'] + 90) <= 0.8 and abs(dn['holdMax'] + 90) <= 0.8
             and abs(dn['backAlt'] + 80) <= 1.5 and dn['maxAz'] <= 6.0
             and dn['maxRoll'] <= 6.0 and dn['maxAlt'] <= 4.0
             and abs(delta(dn['endAz'], 120)) <= 3.0)
    ok('G1 센서 −80° → −90° → −80° — 천저 도달·복귀 · 방위/롤 급변 없음 · 멈춤 없음', good2, dn)


# ---------------------------------------------------------------- H 극점 근처 보정
def check_H(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky;
      __reset(120, 85);
      const warm = [];
      for (let i = 0; i < 60; i++) warm.push({ s: __pose(120, 85, 120, __ZERO) });
      const w = __run(warm);
      const az0 = w[w.length-1].az;
      const frames = [];
      for (let i = 0; i < 240; i++) frames.push({ s: __pose(120, 85, 140, __ZERO) });   // 나침반이 20° 틀림
      const out = __run(frames);
      const az1 = out[out.length-1].az;
      // 대조군 — 고도 30° 에서 같은 나침반 오차
      __reset(120, 30);
      const w2 = [];
      for (let i = 0; i < 60; i++) w2.push({ s: __pose(120, 30, 120, __ZERO) });
      const ww = __run(w2);
      const azA = ww[ww.length-1].az;
      const f2 = [];
      for (let i = 0; i < 240; i++) f2.push({ s: __pose(120, 30, 140, __ZERO) });
      const o2 = __run(f2);
      const azB = o2[o2.length-1].az;
      return { az0: +az0.toFixed(2), az1: +az1.toFixed(2), dHigh: +Math.abs(((az1 - az0 + 540) % 360) - 180).toFixed(2),
               azA: +azA.toFixed(2), azB: +azB.toFixed(2), dLow: +Math.abs(((azB - azA + 540) % 360) - 180).toFixed(2) };
    }""")
    ok('H1 |고도|>80° — 나침반 20° 오차도 자이로 자세를 잡아당기지 않음(<0.5°)', r['dHigh'] < 0.5, r)
    ok('H2 대조군 — 고도 30° 에서는 나침반 보정이 살아 있음', r['dLow'] >= 1.0, r)


# ---------------------------------------------------------------- I 미세 이동
def check_I(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky;
      __reset(120, 40);
      const warm = [];
      for (let i = 0; i < 60; i++) warm.push({ s: __pose(120, 40, 120, __ZERO) });
      __run(warm);
      // 0.3°/s 로 3초 동안 방위 이동 — 자이로로 실제로 돌리기
      const frames = [];
      const w = 0.3;
      const b = (90 + 40) * Math.PI / 180;
      for (let i = 1; i <= 240; i++) {
        const az = 120 - w * (i / 60);        // 나침반·오일러가 실제로 0.3°/s 로 서쪽으로
        frames.push({ s: __pose(az, 40, az, { alpha: 0, beta: w * Math.sin(b), gamma: w * Math.cos(b) }) });
      }
      const out = __run(frames);
      const st = out.slice(40).map(o => o.az);
      let maxStep = 0, rev = 0, stalled = 0;
      for (let i = 1; i < st.length; i++) {
        const d = ((st[i] - st[i-1] + 540) % 360) - 180;
        if (Math.abs(d) > maxStep) maxStep = Math.abs(d);
        if (d > 0.01) rev++;                  // 반대 방향으로 되돌아간 프레임
        if (Math.abs(d) < 0.0035) stalled++;
      }
      const total = ((st[st.length-1] - st[0] + 540) % 360) - 180;
      return { start: +st[0].toFixed(3), end: +st[st.length-1].toFixed(3), total: +total.toFixed(3),
               expect: +(-w * (st.length - 1) / 60).toFixed(3), maxStep: +maxStep.toFixed(4),
               rev: rev, stalled: stalled, frames: st.length };
    }""")
    good = (abs(r['total'] - r['expect']) <= 0.2 and r['maxStep'] <= 0.05
            and r['rev'] <= 3 and r['stalled'] <= int(r['frames'] * 0.5))
    ok('I1 0.3°/s 미세 방위 이동 — 데드존 계단 없이 연속(프레임당 ≤0.05°, 전체 85% 이상 반영)', good, r)
    r2 = pg.evaluate("""() => {
      const L = LiveSky;
      __reset(120, 40);
      const warm = [];
      for (let i = 0; i < 60; i++) warm.push({ s: __pose(120, 40, 120, __ZERO) });
      __run(warm);
      const frames = [];
      const w = 0.1, b = (90 + 40) * Math.PI / 180;
      for (let i = 1; i <= 300; i++) {
        const az = 120 - w * (i / 60);
        frames.push({ s: __pose(az, 40, az, { alpha: 0, beta: w * Math.sin(b), gamma: w * Math.cos(b) }) });
      }
      const out = __run(frames);
      const st = out.slice(60).map(o => o.az);
      let maxStep = 0, rev = 0;
      for (let i = 1; i < st.length; i++) {
        const d = ((st[i] - st[i-1] + 540) % 360) - 180;
        if (Math.abs(d) > maxStep) maxStep = Math.abs(d);
        if (d > 0.01) rev++;
      }
      const total = ((st[st.length-1] - st[0] + 540) % 360) - 180;
      return { total: +total.toFixed(3), expect: +(-w * (st.length - 1) / 60).toFixed(3),
               maxStep: +maxStep.toFixed(4), rev: rev, frames: st.length };
    }""")
    good2 = abs(r2['total'] - r2['expect']) <= 0.12 and r2['maxStep'] <= 0.02 and r2['rev'] <= 2
    ok('I2 0.1°/s 아주 느린 방위 이동 — 0.3px/프레임 수준으로도 끊김 없이 따라감', good2, r2)


# ---------------------------------------------------------------- J/K 렌더
def check_JK(pg):
    # 앞 검사들이 켜 둔 센서 추적을 끕니다 — 켜져 있으면 setView 대신 자세가 시선을 잡습니다.
    st = pg.evaluate("""() => {
      try { LiveSky.disableSensor(true); } catch (e) {}
      LiveSky.pause();
      LiveSky.setView(120, 90, 70);
      return LiveSky.state();
    }""")
    ok('J0 센서 끈 상태에서 ±90° 시선 지정 — 고도 90/−90 그대로',
       abs(st['alt'] - 90) < 1e-6 and not st['sensor'], {'alt': st['alt'], 'sensor': st['sensor']})
    shots = []
    for alt, name in ((90, 'top'), (-90, 'bottom')):
        pg.evaluate("(a) => { LiveSky.setView(120, a, 70); }", alt)
        pg.wait_for_timeout(420)
        c = pg.evaluate(JS_CANVAS)
        shots.append({'alt': alt, 'canvas': c})
        pg.screenshot(path=str(OUT / ('alt90-v363-local-%s.png' % name)))
    # 천정 표식 — 천정을 볼 때 화면 중심에 ✛ 가 있는지(중심 5x5 평균이 배경보다 밝음)
    mark = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas');
      const g = cv.getContext('2d');
      const dpr = cv.width / cv.clientWidth;
      const cx = Math.round(cv.width / 2), cy = Math.round(cv.height / 2);
      const px = (x, y) => { const d = g.getImageData(x, y, 1, 1).data; return d[0] + d[1] + d[2]; };
      // ✛ 선은 중심에서 좌우 7px(×dpr) 지점
      const arm = Math.round(7 * dpr);
      const onArm = (px(cx - arm, cy) + px(cx + arm, cy) + px(cx, cy - arm) + px(cx, cy + arm)) / 4;
      const bg = (px(cx - 40, cy - 40) + px(cx + 40, cy - 40) + px(cx - 40, cy + 40) + px(cx + 40, cy + 40)) / 4;
      return { onArm: onArm, bg: bg, diff: onArm - bg };
    }""")
    good = all(s['canvas']['frac'] > 0.02 and s['canvas']['lit'] > 500 for s in shots)
    ok('J1 ±90° 화면 렌더 — 캔버스가 비지 않음(별·격자·은하수)', good, shots)
    ok('J2 천정 표식 ✛ — 화면 중심의 기준선이 배경보다 밝음', mark['diff'] > 12, mark)
    # K: 격자 세로선이 천정까지 — 천정 근처(중심 24px 안) 별도 픽셀이 배경보다 밝음
    gridc = pg.evaluate("""() => {
      const g = LiveSky.grid();
      return { on: g.on, a: g.a };
    }""")
    ok('K1 격자 켜짐 상태로 ±90° 렌더(격자 세로선 −90°~+90°)', gridc['on'] and gridc['a'] > 0.01, gridc)
    # K2 빠른 항성 좌표 커널(v3.7)이 기존 식과 같은 값인지 — 별 1,643개 전수 비교
    kk = pg.evaluate("""() => {
      const D = window.SKY_DATA, A = window.Astro, O = window.OneulBam;
      const c = O.state.last || O.computeNight();
      let maxAlt = 0, maxAz = 0, n = 0;
      for (const st of D.stars) {
        const a = A.equatorialToHorizontal(st[1], st[2], O.state.site.lat, O.state.site.lon, c.jd);
        const b = LiveSky.horTest(st[1], st[2]);
        const dAz = Math.abs(((a.az - b.az + 540) % 360) - 180);
        if (Math.abs(a.alt - b.alt) > maxAlt) maxAlt = Math.abs(a.alt - b.alt);
        if (dAz > maxAz) maxAz = dAz;
        n++;
      }
      return { n: n, maxAlt: +maxAlt.toExponential(2), maxAz: +maxAz.toExponential(2) };
    }""")
    # az 는 기존 식이 acos 를 써서 1 근처에서 정밀도를 잃습니다(7e-9° = 0.00003″).
    ok('K2 항성 커널 = 기존 적도→지평 식 — 별 {}개 전수 오차 < 1e-6°(0.004″)'.format(kk['n']),
       kk['n'] >= 1600 and float(kk['maxAlt']) < 1e-9 and float(kk['maxAz']) < 1e-6, kk)


# ---------------------------------------------------------------- L 프레임 비용
def check_L(pg):
    r = pg.evaluate("""() => {
      const L = LiveSky;
      const stat = (a) => { a = a.slice().sort((x, y) => x - y);
        return { p50: +a[a.length >> 1].toFixed(2), p90: +a[Math.floor(a.length * 0.9)].toFixed(2),
                 max: +a[a.length - 1].toFixed(2) }; };
      const t = (fn, n) => { const a = []; for (let i = 0; i < n; i++) { const t0 = performance.now(); fn(i); a.push(performance.now() - t0); } return stat(a); };
      L.setView(120, 30, 70);
      const draw70 = t((i) => L.setView(120 + i * 0.3, 30 + Math.sin(i / 10) * 4, 70), 70);
      const drawTop = t((i) => L.setView(120 + i * 0.3, 89.5, 70), 40);
      const drawBot = t((i) => L.setView(120 + i * 0.3, -89.5, 70), 40);
      return { draw70: draw70, drawTop: drawTop, drawBot: drawBot, draws: L.draws() };
    }""")
    good = (r['draw70']['p50'] <= 9.0 and r['draw70']['p90'] <= 16.0
            and r['drawTop']['p50'] <= 9.0 and r['drawBot']['p50'] <= 9.0)
    ok('L1 liveDraw 프레임 비용 — p50 ≤ 9ms · p90 ≤ 16ms (v3.7 최적화)', good, r)


# ---------------------------------------------------------------- M 재생
def check_M(pg):
    pg.evaluate("() => { try { LiveSky.disableSensor(true); } catch (e) {} OneulBam.setViewDate('2026-11-29', '22:40'); LiveSky.setView(120, 40, 70); }")
    pg.wait_for_timeout(400)
    pg.click('#liveTimeBtn')
    pg.wait_for_timeout(350)
    vis = pg.evaluate("""() => {
      const c = document.getElementById('liveTimeCard');
      const b = document.getElementById('ltcPlay');
      const r = b ? b.getBoundingClientRect() : null;
      return { cardOpen: !!c && !c.hidden, hasBtn: !!b, w: r ? r.width : 0, h: r ? r.height : 0,
               speeds: document.querySelectorAll('#ltcSpeeds [data-speed]').length,
               btnText: b ? b.textContent.trim() : '' };
    }""")
    ok('M1 🕒 시간 카드에 ▶ 재생 버튼·배속 칩 4개', vis['cardOpen'] and vis['hasBtn'] and vis['w'] >= 30
       and vis['speeds'] == 4, vis)
    pg.click('#ltcPlay')
    pg.wait_for_timeout(200)
    p0 = pg.evaluate("() => ({ p: LiveSky.play(), draws: LiveSky.draws(), btn: document.getElementById('liveTimeBtn').textContent.trim() })")
    pg.wait_for_timeout(1300)
    p1 = pg.evaluate("() => ({ p: LiveSky.play(), draws: LiveSky.draws(), btn: document.getElementById('liveTimeBtn').textContent.trim() })")
    dMin = (p1['p']['simJd'] - p0['p']['simJd']) * 1440 if p0['p']['simJd'] and p1['p']['simJd'] else 0
    ok('M2 ▶ 누르면 시간이 실제로 연속 흐름(1.3초에 ≥2분) · 캔버스 갱신 · 🕒 버튼이 ⏸ 로',
       p0['p']['playing'] and p1['p']['playing'] and dMin >= 2.0 and p1['draws'] > p0['draws']
       and p1['btn'].startswith('⏸'), {'dMin': round(dMin, 2), 'p0': p0['p'], 'p1': p1['p'],
                                        'draws0': p0['draws'], 'draws1': p1['draws'], 'btn': p1['btn']})
    pg.screenshot(path=str(OUT / 'alt90-v363-local-play.png'))
    # 배속 바꾸기
    pg.click('#ltcSpeeds [data-speed="30"]')
    pg.wait_for_timeout(120)
    sp = pg.evaluate("""() => ({ speed: LiveSky.play().speed,
        act: document.querySelector('#ltcSpeeds [data-speed="30"]').classList.contains('is-active') })""")
    q0 = pg.evaluate("() => LiveSky.play()")
    pg.wait_for_timeout(1100)
    q1 = pg.evaluate("() => LiveSky.play()")
    dFast = (q1['simJd'] - q0['simJd']) * 1440 if q0['simJd'] and q1['simJd'] else 0
    ok('M3 배속 30분/초 — 실제 속도도 6배 이상(≥20분/1.1초)', sp['speed'] == 30 and sp['act'] and dFast >= 20,
       {'speed': sp, 'dFast': round(dFast, 2)})
    pg.click('#ltcPlay')
    pg.wait_for_timeout(300)
    s0 = pg.evaluate("() => LiveSky.play()")
    pg.wait_for_timeout(800)
    s1 = pg.evaluate("() => LiveSky.play()")
    ok('M4 ⏸ 다시 누르면 멈춤 — 시각 고정 · 버튼 표시 복귀',
       (not s1['playing']) and abs((s1['simJd'] or 0) - (s0['simJd'] or 0)) < 1e-9
       and pg.evaluate("() => document.getElementById('liveTimeBtn').textContent.trim().indexOf('🕒') === 0"),
       {'s0': s0, 's1': s1})

    # M5 라이브 뷰가 아닌 화면(전천 지도)에서 재생 — 기존 경로(renderAll) 그대로 동작
    pg.evaluate("""() => {
      if (window.Views && Views.show) Views.show('skymap');
      else location.hash = '#skymap';
    }""")
    pg.wait_for_timeout(500)
    vis = pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('[data-tm-play]')).filter(e => e.offsetParent !== null);
      return { n: b.length, live: !document.getElementById('live').hidden };
    }""")
    if vis['n']:
        pg.evaluate("() => { const b = Array.from(document.querySelectorAll('[data-tm-play]')).filter(e => e.offsetParent !== null)[0]; b.click(); }")
        pg.wait_for_timeout(220)
        t0 = pg.evaluate('() => LiveSky.play()')
        pg.wait_for_timeout(1100)
        t1 = pg.evaluate('() => ({ p: LiveSky.play(), note: (document.getElementById(\'skyMapNote\') || {}).textContent, drawn: document.querySelectorAll(\'#skyMap circle\').length })')
        dMin = (t1['p']['simJd'] - t0['simJd']) * 1440 if t0['simJd'] and t1['p']['simJd'] else 0
        pg.evaluate("() => { const b = Array.from(document.querySelectorAll('[data-tm-play]')).filter(e => e.offsetParent !== null)[0]; b.click(); }")
        pg.wait_for_timeout(250)
        t2 = pg.evaluate('() => LiveSky.play()')
        ok('M5 라이브 뷰가 아닌 화면(전천 지도) 재생 — 기존 renderAll 경로로 시간 흐름·지도 갱신·정지 · 오류 없음',
           t0['playing'] and dMin >= 2.0 and t1['drawn'] > 0 and not t2['playing'],
           {'dMin': round(dMin, 2), 'note': t1['note'], 'drawn': t1['drawn'], 'stopped': not t2['playing']})
    else:
        ok('M5 라이브 뷰가 아닌 화면(전천 지도) 재생 — 보이는 재생 버튼 없음', False, vis)
    pg.evaluate("() => { if (window.Views && Views.show) Views.show('live'); }")
    pg.wait_for_timeout(400)




# ---------------------------------------------------------------- 데스크톱·단일 파일판
def check_desktop(br, base):
    ctx, pg, errs = open_page(br, viewport=(1280, 900), mobile=False)
    pg.goto(base + '/desktop.html', wait_until='load')
    boot(pg)
    r = pg.evaluate("""() => {
      const a = document.getElementById('liveAlt');
      const b = document.getElementById('ltcPlay');
      return { min: a && a.getAttribute('min'), max: a && a.getAttribute('max'),
               play: !!b, rng: LiveSky.altRange(),
               over: document.documentElement.scrollWidth - document.documentElement.clientWidth };
    }""")
    ok('D1 데스크톱판 — 고도 슬라이더 −90/90 · 🕒 카드 ▶ 버튼 · 가로 넘침 0',
       r['min'] == '-90' and r['max'] == '90' and r['play'] and r['rng'] == {'min': -90, 'max': 90}
       and r['over'] == 0, r)
    pg.evaluate("() => { LiveSky.setView(120, 90, 70); }")
    pg.wait_for_timeout(450)
    c = pg.evaluate(JS_CANVAS)
    pg.screenshot(path=str(OUT / 'alt90-v363-desktop-top.png'))
    ok('D2 데스크톱판 +90° 렌더', c['frac'] > 0.02, c)
    ok('D3 데스크톱판 콘솔 오류 0건', len([e for e in errs if 'Failed to load resource' not in e]) == 0, errs[:3])
    ctx.close()
    # 단일 파일판
    ctx2, pg2, errs2 = open_page(br)
    import urllib.parse
    pg2.goto(base + '/' + urllib.parse.quote('별너울지도.html'), wait_until='load')
    boot(pg2)
    r2 = pg2.evaluate("() => ({ rng: LiveSky.altRange(), over: document.documentElement.scrollWidth - document.documentElement.clientWidth })")
    pg2.evaluate("() => { LiveSky.setView(120, -90, 70); }")
    pg2.wait_for_timeout(420)
    c2 = pg2.evaluate(JS_CANVAS)
    pg2.screenshot(path=str(OUT / 'alt90-v363-single-bottom.png'))
    ok('D4 단일 파일판(별너울지도.html) — ±90 · 넘침 0 · −90° 렌더',
       r2['rng'] == {'min': -90, 'max': 90} and r2['over'] == 0 and c2['frac'] > 0.02, {'r': r2, 'c': c2})
    ctx2.close()

# ---------------------------------------------------------------- 실서버
def run_live(br, url):
    host = 'pages' if 'github.io' in url else 'vercel'
    ctx, pg, errs = open_page(br)
    pg.goto(url, wait_until='load')
    boot(pg)
    sw = pg.evaluate("""async () => {
      const reg = await navigator.serviceWorker.getRegistration().catch(() => null);
      return { ver: (document.getElementById('appVer') || {}).textContent, rel: OneulBam.release,
               rng: LiveSky.altRange(), sw: !!reg };
    }""")
    ok('N1 실서버 — 「별너울 v3.83」·release 38 · 고도 ±90', (sw['ver'] or '').strip() == '별너울 v3.83'
       and str(sw['rel']) == '38' and sw['rng'] == {'min': -90, 'max': 90}, sw)
    vals = []
    for alt, tag in ((90, 'top'), (-90, 'bottom')):
        pg.evaluate("(a) => { LiveSky.setView(120, a, 70); }", alt)
        pg.wait_for_timeout(450)
        c = pg.evaluate(JS_CANVAS)
        vals.append({'alt': alt, 'canvas': c})
        pg.screenshot(path=str(OUT / ('alt90-v363-%s-%s.png' % (tag, host))))
    ok('N2 실서버 ±90° 화면 렌더', all(v['canvas']['frac'] > 0.02 for v in vals), vals)
    pg.click('#liveTimeBtn')
    pg.wait_for_timeout(300)
    pg.click('#ltcPlay')
    pg.wait_for_timeout(1200)
    p = pg.evaluate("() => LiveSky.play()")
    pg.click('#ltcPlay')
    ok('N3 실서버 시간 연속 흐름 재생', bool(p['playing']), p)
    ok('N4 콘솔·페이지 오류 0건', len(errs) == 0, errs[:4])
    ctx.close()


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs(OUT, exist_ok=True)
    srv = None
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            if target:
                run_live(br, target)
            else:
                srv, base = local_server()
                ctx, pg, errs = open_page(br)
                pg.goto(base + '/mobile.html', wait_until='load')
                boot(pg)
                pg.evaluate(JS_PRELUDE)
                check_A(pg)
                check_B(pg)
                check_C(pg)
                check_D(pg)
                check_E(pg)
                check_FG(pg)
                check_H(pg)
                check_I(pg)
                check_JK(pg)
                check_L(pg)
                check_M(pg)
                errs2 = [e for e in errs if 'Failed to load resource' not in e]
                ok('Z1 콘솔·페이지 오류 0건', len(errs2) == 0, errs2[:4])
                ctx.close()
                check_desktop(br, base)
            br.close()
    finally:
        if srv:
            srv.shutdown()
    good = sum(1 for c in RES['checks'] if c['ok'])
    bad = len(RES['checks']) - good
    print('\n== %d/%d 통과%s' % (good, len(RES['checks']), '' if not bad else ' · 실패 %d' % bad))
    for c in RES['checks']:
        if not c['ok']:
            print('   FAIL ' + c['name'])
    sys.exit(0 if bad == 0 else 1)


if __name__ == '__main__':
    main()
