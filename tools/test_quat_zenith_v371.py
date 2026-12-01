#!/usr/bin/env python3
"""🧭 별너울 v3.72 — 스텔라리움식 3D 쿼터니언 직접 투영 · 천정·천저 해결

남현님 제보 (2026-11-29, iPhone 실기기 · v3.63):
  · "천정이랑 천저랑 / 계속 빙빙돌아 / 스텔라리우처럼 / 자연스럽게 안돼? /
     내가 90도를 닿지도 못하게 화면이 돌아가"

고친 것
  · 센서 추적 중에는 (방위·고도·롤) 오일러를 거치지 않고 기기 자세(q)에서 화면 기준틀
    { fwd, right, up } 을 직접 뽑습니다 (`quatBasis` · `liveBasis` → `liveProjector`).
    지평선·격자·별·은하수·터치 히트·조준 유도가 모두 이 기준틀을 씁니다.
  · `POLE_KEEP = 85` 로 천정 5° 안에서 자세를 오일러로 덮어쓰던 코드를 없앴습니다
    (그 덮어쓰기가 85°를 지나는 순간 화면을 돌렸습니다).
  · 방위 칩·타일 좌표는 극점을 넘을 때(고도 78° 위에서 60° 넘는 방위 변화) 한 프레임에
    실제 값으로 맞춥니다 — 하늘은 자세에서 직접 그리므로 화면은 그대로입니다.

  A  기존 오일러 기준틀과 동일 — 0°~78° 에서 basis() ≈ camBasis(live.az, live.alt, live.roll)
  B  0° → 85° → 90° → 반대편 80° 연속 회전 — fwd 가 프레임당 1:1(1°), 역전·점프·스핀 0건
  C  천정(+90°)에서 수직축(yaw) 360° — fwd 는 천정에 고정, right·up 만 부드럽게 회전
  D  천저(−90°)에서 같은 조건
  E  가로↔세로 화면 전환(screenAngleDeg) — 시선·하늘 위치 유지, 화면만 90° 회전
  F  센서→수동 인계 — 시선·화면 위가 점프 없이 넘어오고 롤이 0.7초에 수평 복귀 · 수동 ±90° 정상
  G  콘솔·페이지 오류 0건 · 극점 고정(pinned) 0회

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
         python3 tools/test_quat_zenith_v371.py
  실서버: python3 tools/test_quat_zenith_v371.py https://byeonleoul.vercel.app/
"""
import functools
import http.server
import json
import math
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = {'checks': []}


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:700])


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
  const mod = v => ((v % 360) + 360) % 360;
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  window.__mod360 = mod;
  /* v3.92 — 이 검증의 heading 은 '진북 방위'입니다. 실제 iOS 처럼 자북 방위로 바꿔 넣습니다
     (편각 경로 자체는 test_v392 가 따로 검증). */
  (function () {
    const d = (L.declination ? L.declination() : 0);
    const o = L.feed;
    L.feed = function (s, dt) {
      return o((s && s.heading != null) ? Object.assign({}, s, { heading: __mod360(s.heading - d) }) : s, dt);
    };
  })();
  window.__dot = dot;
  window.__cross = cross;
  window.__ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(a, b)))) * 180 / Math.PI;
  // 기기 자세 → 오일러 표본. beta: 90 = 지평선, 180 = 천정, 190 = 천정 너머(반대편)
  window.__pose = (az, beta, heading, rate) => ({
    alpha: mod(360 - az), beta: beta, gamma: 0,
    heading: mod(heading == null ? az : heading), rate: rate || null
  });
  window.__ZERO = { alpha: 0, beta: 0, gamma: 0 };
  window.__reset = (az, alt) => {
    try { L.disableSensor(true); } catch (e) {}
    L.enableSensor();
    L.pause();
    return L.feed({ alpha: mod(360 - az), beta: 90 + alt, gamma: 0, heading: az, rate: null }, 1/60);
  };
  // 한 프레임 진행 — 표시값·자세·화면 기준틀·극점 고정 여부를 함께 남깁니다.
  window.__run = (frames) => {
    const out = [];
    for (const f of frames) {
      const s = L.feed(f.s, 1/60);
      const b = L.basis();
      const t = L.track();
      out.push({ alt: s.alt, az: s.az, camAlt: t.camAlt, camAz: t.camAz, roll: s.roll,
                 pinned: t.pinned, quat: b.quat, f: b.fwd, r: b.right, u: b.up });
    }
    return out;
  };
  window.__norm = (v) => Math.hypot(v[0], v[1], v[2]);
  window.__conv = (b) => (b.f ? b : { f: b.fwd, r: b.right, u: b.up });
  window.__ortho = (b0) => {
    const b = window.__conv(b0);
    return {
      nf: +(window.__norm(b.f)).toFixed(9), nr: +(window.__norm(b.r)).toFixed(9),
      nu: +(window.__norm(b.u)).toFixed(9),
      fr: +Math.abs(dot(b.f, b.r)).toFixed(9), fu: +Math.abs(dot(b.f, b.u)).toFixed(9),
      ru: +Math.abs(dot(b.r, b.u)).toFixed(9)
    };
  };
  // 앱 투영식 그대로 — basis(fwd·right·up)로 (고도, 방위) 점의 화면 좌표
  window.__proj = (b0, alt, az) => {
    const b = window.__conv(b0);
    const cv = document.getElementById('liveCanvas');
    const W = cv.clientWidth, H = cv.clientHeight;
    const fov = L.fov() * Math.PI / 180;
    const kS = (H / 2) / Math.tan(fov / 4);
    const al = alt * Math.PI / 180, z = az * Math.PI / 180;
    const d = [Math.cos(al) * Math.sin(z), Math.cos(al) * Math.cos(z), Math.sin(al)];
    const den = 1 + dot(d, b.f);
    if (den < 0.12) return null;
    return { x: W / 2 + dot(d, b.r) * kS / den, y: H / 2 - dot(d, b.u) * kS / den };
  };
  window.__setScreen = (a) => {
    window.__scr = a;
    try {
      Object.defineProperty(window.screen.orientation, 'angle', { get: () => window.__scr, configurable: true });
    } catch (e) {}
    try { Object.defineProperty(window, 'orientation', { get: () => (a === 270 ? -90 : a), configurable: true }); } catch (e) {}
    window.dispatchEvent(new Event('orientationchange'));
    window.dispatchEvent(new Event('resize'));
    return a;
  };
  /* 프레임 배열 통계 — fwd·up 의 프레임당 변화(부드러움)와 회전 방향(역전) 검사 */
  window.__stats = (out, from, to) => {
    let nan = false, maxF = 0, maxU = 0, minF = 999, minU = 999;
    let rev = 0, jumps = 0, pinned = 0, nonQuat = 0, worstOrtho = 0;
    const ax0 = cross(out[from].f, out[Math.min(from + 1, out.length - 1)].f);
    const na = window.__norm(ax0) || 1;
    const ax = [ax0[0] / na, ax0[1] / na, ax0[2] / na];
    for (let i = from + 1; i <= to; i++) {
      const a = out[i - 1], b = out[i];
      const dF = window.__ang(a.f, b.f), dU = window.__ang(a.u, b.u);
      const signed = Math.atan2(dot(cross(a.f, b.f), ax), dot(a.f, b.f)) * 180 / Math.PI;
      if (!isFinite(dF) || !isFinite(dU) || !isFinite(signed)) nan = true;
      if (dF > maxF) maxF = dF;
      if (dU > maxU) maxU = dU;
      if (dF < minF) minF = dF;
      if (dU < minU) minU = dU;
      if (signed <= 0.05) rev++;              // 멈춤·되돌림
      if (dF > 1.6) jumps++;                  // 점프·스핀
      const o = window.__ortho(b);
      worstOrtho = Math.max(worstOrtho, Math.abs(o.nf - 1), Math.abs(o.nr - 1), Math.abs(o.nu - 1), o.fr, o.fu);
    }
    for (let i = from; i <= to; i++) {
      if (out[i].pinned) pinned++;
      if (!out[i].quat) nonQuat++;
    }
    return { nan: nan, maxF: +maxF.toFixed(4), minF: +minF.toFixed(4), maxU: +maxU.toFixed(4),
             minU: +minU.toFixed(4), rev: rev, jumps: jumps, pinned: pinned, nonQuat: nonQuat,
             ortho: +worstOrtho.toFixed(9) };
  };
  return true;
}
"""


# ---------------------------------------------------------------- A 기존 오일러와 동일
def check_A(pg):
    r = pg.evaluate("""() => {
      const L = window.LiveSky, out = [];
      for (const alt of [0, 20, 40, 60, 78]) {
        __reset(100, alt);
        const warm = [];
        for (let i = 0; i < 30; i++) warm.push({ s: __pose(100, 90 + alt, 100, __ZERO) });
        __run(warm);
        const b = L.basis(), s = L.state();
        const e = L.basisAt(s.az, s.alt, 0);           // 기존(오일러) 경로 · 롤 0
        out.push({ alt: alt, liveAlt: +s.alt.toFixed(2), liveAz: +s.az.toFixed(2), roll: +s.roll.toFixed(2),
                   quat: b.quat, ortho: __ortho(b),
                   dF: +__ang(b.fwd, e.fwd).toFixed(4), dU: +__ang(b.up, e.up).toFixed(4),
                   dR: +__ang(b.right, e.right).toFixed(4) });
      }
      return out;
    }""")
    good = all(x['quat'] and x['dF'] < 0.1 and x['dU'] < 0.1 and x['dR'] < 0.1
               and abs(x['liveAlt'] - x['alt']) < 0.5 for x in r)
    ok('A1 0°~78° — 쿼터니언 기준틀 = 기존 오일러 기준틀(fwd·right·up 오차 ≤0.1°)', good, r)

    roll = pg.evaluate("""() => {
      const L = window.LiveSky;
      __reset(100, 30);
      const warm = [];
      for (let i = 0; i < 30; i++) warm.push({ s: __pose(100, 120, 100, __ZERO) });
      __run(warm);
      const b0 = L.basis();
      const tilt = [];
      for (let i = 0; i < 25; i++) tilt.push({ s: __pose(100, 120, 100, { alpha: 0, beta: 0, gamma: 60 }) });
      __run(tilt);
      const b1 = L.basis(), s1 = L.state();
      // 기대: 기기가 카메라 축 둘레로 +25° 돌면 화면 위는 fwd 둘레로 -25°
      const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
      const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
      const rotAbout = (k, v, deg) => {
        const r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
        const kv = cross(k, v), kd = dot(k, v);
        return [v[0]*c + kv[0]*s + k[0]*kd*(1-c), v[1]*c + kv[1]*s + k[1]*kd*(1-c),
                v[2]*c + kv[2]*s + k[2]*kd*(1-c)];
      };
      const expect = rotAbout(b0.fwd, b0.up, -25);
      return { roll: +s1.roll.toFixed(2), upErr: +__ang(b1.up, expect).toFixed(3),
               fwdMove: +__ang(b0.fwd, b1.fwd).toFixed(3),
               perp: +Math.abs(dot(b1.up, b1.fwd)).toFixed(9) };
    }""")
    good2 = abs(abs(roll['roll']) - 25) < 3.0 and roll['upErr'] < 1.0 and roll['fwdMove'] < 0.3 and roll['perp'] < 1e-6
    ok('A2 기울이기(롤) 25° — 화면 위가 기기 위와 1° 이내 일치 · 시선 고정', good2, roll)


# ---------------------------------------------------------------- B 천정 넘기
JS_THROUGH = """() => {
  const L = window.LiveSky;
  __reset(120, 0);
  const frames = [];
  for (let i = 0; i < 40; i++) frames.push({ s: __pose(120, 90, 120, __ZERO) });          // 0° 기준 자세
  for (let i = 1; i <= 100; i++) {                                                          // 1°/프레임
    const beta = 90 + i;                                                                     // 0° → 90°(천정) → 190(반대편 80°)
    frames.push({ s: __pose(120, beta, i <= 90 ? 120 : 300, { alpha: 60, beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 60; i++) frames.push({ s: __pose(120, 190, 300, __ZERO) });            // 정지
  const out = __run(frames);
  const st = __stats(out, 40, 139);
  const maxAlt = Math.max.apply(null, out.map(o => o.camAlt));
  const hold = out.slice(out.length - 20);
  const endAz = hold.reduce((a, o) => a + o.az, 0) / hold.length;
  const endCamAz = hold.reduce((a, o) => a + o.camAz, 0) / hold.length;
  const endAlt = hold.reduce((a, o) => a + o.alt, 0) / hold.length;
  return {
    st: st, maxAlt: +maxAlt.toFixed(2),
    endAlt: +endAlt.toFixed(2),
    endAz: +endAz.toFixed(2), endCamAz: +endCamAz.toFixed(2),
    altAtPole: +out[130].camAlt.toFixed(2), azAtPole: +out[130].camAz.toFixed(2),
    orthoEnd: __ortho({ f: out[out.length-1].f, r: out[out.length-1].r, u: out[out.length-1].u }),
    dAz: +(((endAz - 120 + 540) % 360) - 180).toFixed(2)
  };
}
"""


def check_B(pg):
    r = pg.evaluate(JS_THROUGH)
    st = r['st']
    good = (not st['nan'] and st['jumps'] == 0 and st['rev'] == 0 and 0.85 <= st['minF'] <= st['maxF'] <= 1.15
            and st['maxU'] <= 1.25 and st['minU'] >= 0.75 and st['pinned'] == 0 and st['nonQuat'] == 0
            and st['ortho'] < 1e-6
            and r['maxAlt'] >= 89.5 and abs(r['endAlt'] - 80) <= 1.5
            and abs(r['dAz'] - 180) <= 2.0 and abs(r['endCamAz'] - 300) <= 2.0)
    ok('B1 센서 0°→85°→90°→반대편 80° — fwd 프레임당 1.0°(1:1) · 역전·점프·스핀 0건 · 천정 도달', good, r)
    ok('B2 90°를 지나쳐도 갇히지 않음 — 반대편 80°·방위 300°(180° 뒤)로 자연스럽게 이어짐',
       abs(r['endAlt'] - 80) <= 1.5 and abs(r['endCamAz'] - 300) <= 2.0 and r['st']['pinned'] == 0,
       {'endAlt': r['endAlt'], 'endCamAz': r['endCamAz'], 'pinned': r['st']['pinned']})


# ---------------------------------------------------------------- C/D 극점 yaw
JS_POLE_TWIST = """(o) => {
  const L = window.LiveSky;
  __reset(120, 0);
  const frames = [];
  for (let i = 0; i < 30; i++) frames.push({ s: __pose(120, 90, 120, __ZERO) });
  const step = o.alt > 0 ? 1 : -1;
  for (let i = 1; i <= 90; i++) {
    frames.push({ s: __pose(120, 90 + step * i, 120, { alpha: 60 * step, beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 30; i++) frames.push({ s: __pose(120, 90 + step * 90, 120, __ZERO) });
  const n0 = frames.length;
  // 극점에서는 기기 Z축(화면축) = 지구 수직축 → rate.gamma 가 곧 yaw(수직축 회전)
  for (let i = 0; i <= 360; i++) {
    frames.push({ s: __pose(120, 90 + step * 90, 120, { alpha: 0, beta: 0, gamma: 60 }) });
  }
  const out = __run(frames);
  let nan = false, minStep = 99, maxStep = -99, acc = 0, pos = 0, neg = 0, drift = 0;
  const fwd0 = out[n0].f;
  for (let i = n0 + 1; i <= n0 + 360; i++) {
    const a = out[i - 1], b = out[i];
    const d = __ang(a.u, b.u);
    const sgn = __dot(__cross(a.u, b.u), b.f);
    if (!isFinite(d)) nan = true;
    minStep = Math.min(minStep, d); maxStep = Math.max(maxStep, d);
    if (sgn < 0) neg++; else if (sgn > 0) pos++;
    acc += d;
    drift = Math.max(drift, __ang(b.f, fwd0));
  }
  const altMin = Math.min.apply(null, out.slice(n0, n0 + 361).map(o => o.camAlt));
  const altMax = Math.max.apply(null, out.slice(n0, n0 + 361).map(o => o.camAlt));
  return {
    nan: nan, minStep: +minStep.toFixed(3), maxStep: +maxStep.toFixed(3), acc: +acc.toFixed(2),
    pos: pos, neg: neg, drift: +drift.toFixed(3), altMin: +altMin.toFixed(3), altMax: +altMax.toFixed(3),
    pinned: out.slice(n0, n0 + 361).filter(o => o.pinned).length,
    nonQuat: out.slice(n0, n0 + 361).filter(o => !o.quat).length,
    lastAlt: +out[n0 + 360].camAlt.toFixed(3), startAlt: +out[n0 - 1].camAlt.toFixed(3),
    ortho: __ortho({ f: out[n0 + 360].f, r: out[n0 + 360].r, u: out[n0 + 360].u })
  };
}
"""


def check_CD(pg):
    top = pg.evaluate(JS_POLE_TWIST, {'alt': 90})
    good = (not top['nan'] and (top['pos'] == 0 or top['neg'] == 0) and top['pinned'] == 0
            and top['nonQuat'] == 0
            and top['drift'] <= 0.6
            and abs(top['startAlt'] - 90) <= 0.6 and abs(top['lastAlt'] - 90) <= 0.6
            and abs(top['altMin']) >= 89.4 and abs(top['altMax']) <= 90.6
            and 0.85 <= top['minStep'] <= top['maxStep'] <= 1.2
            and abs(top['acc'] - 360) <= 3.0 and top['ortho']['nf'] == 1)
    ok('C1 천정(+90°)에서 수직축 360° — 시선 천정 고정 · right/up 만 1°/프레임 · 역전·스파이크 0건', good, top)
    bot = pg.evaluate(JS_POLE_TWIST, {'alt': -90})
    good2 = (not bot['nan'] and (bot['pos'] == 0 or bot['neg'] == 0) and bot['pinned'] == 0
             and bot['nonQuat'] == 0
             and bot['drift'] <= 0.6
             and abs(bot['startAlt'] + 90) <= 0.6 and abs(bot['lastAlt'] + 90) <= 0.6
             and abs(bot['altMin']) <= 90.6 and abs(bot['altMax']) >= 89.4
             and 0.85 <= bot['minStep'] <= bot['maxStep'] <= 1.2
             and abs(bot['acc'] - 360) <= 3.0 and bot['ortho']['nf'] == 1)
    ok('D1 천저(−90°)에서 수직축 360° — 같은 조건(시선 고정 · 화면축만 회전)', good2, bot)


# ---------------------------------------------------------------- E 화면 전환
def check_E(pg):
    r = pg.evaluate("""() => {
      const L = window.LiveSky, out = {};
      __setScreen(0);
      __reset(100, 30);
      const warm = [];
      for (let i = 0; i < 45; i++) warm.push({ s: __pose(100, 120, 100, __ZERO) });
      __run(warm);
      const b0 = L.basis();
      const p0 = __proj(b0, 25, 100);       // 같은 방위·조금 높은 하늘 점
      const q0 = __proj(b0, 40, 130);       // 다른 하늘 점
      __setScreen(90);                       // 화면만 90° (가로)
      const more = [];
      for (let i = 0; i < 12; i++) more.push({ s: __pose(100, 120, 100, __ZERO) });
      __run(more);
      const b1 = L.basis();
      const p1 = __proj(b1, 25, 100);
      const q1 = __proj(b1, 40, 130);
      __setScreen(0);                        // 다시 세로
      const more2 = [];
      for (let i = 0; i < 12; i++) more2.push({ s: __pose(100, 120, 100, __ZERO) });
      __run(more2);
      const b2 = L.basis();
      const r0 = (p) => Math.hypot(p.x - document.getElementById('liveCanvas').clientWidth / 2,
                                   p.y - document.getElementById('liveCanvas').clientHeight / 2);
      const th = (p) => Math.atan2(-(p.y - document.getElementById('liveCanvas').clientHeight / 2),
                                   p.x - document.getElementById('liveCanvas').clientWidth / 2) * 180 / Math.PI;
      let dth = th(p1) - th(p0);
      dth = ((dth + 540) % 360) - 180;
      let dth2 = th(q1) - th(q0);
      dth2 = ((dth2 + 540) % 360) - 180;
      return {
        fwd: +__ang(b0.fwd, b1.fwd).toFixed(4), upRot: +__ang(b0.up, b1.up).toFixed(2),
        upPerp: +Math.abs(__dot(b0.up, b0.fwd)).toFixed(9),
        radial: +Math.abs(r0(p1) / r0(p0) - 1).toFixed(4),
        dth: +dth.toFixed(2), dth2: +dth2.toFixed(2),
        back: +__ang(b0.up, b2.up).toFixed(2), backF: +__ang(b0.fwd, b2.fwd).toFixed(4),
        quat: b1.quat, ortho: __ortho(b1),
        px: [+p0.x.toFixed(1), +p0.y.toFixed(1), +p1.x.toFixed(1), +p1.y.toFixed(1)]
      };
    }""")
    good = (r['fwd'] < 0.02 and abs(r['upRot'] - 90) < 2.0 and r['upPerp'] < 1e-6
            and r['radial'] < 0.02 and abs(abs(r['dth']) - 90) < 2.0 and abs(abs(r['dth2']) - 90) < 2.0
            and r['back'] < 2.0 and r['backF'] < 0.02 and r['quat'] and r['ortho']['nf'] == 1)
    ok('E1 가로↔세로 전환 — 시선 고정 · 화면 위만 90° · 하늘 점은 화면에서 90° 회전 · 복귀 정확', good, r)


# ---------------------------------------------------------------- F 센서→수동 인계
JS_HANDOFF = """() => {
  const L = window.LiveSky;
  __setScreen(0);
  __reset(150, 40);
  const warm = [];
  for (let i = 0; i < 40; i++) warm.push({ s: __pose(150, 130, 150, __ZERO) });
  const tilt = [];
  for (let i = 0; i < 32; i++) tilt.push({ s: __pose(150, 130, 150, { alpha: 0, beta: 0, gamma: 60 }) });
  for (let i = 0; i < 30; i++) tilt.push({ s: __pose(150, 130, 150, __ZERO) });
  __run(warm.concat(tilt));
  const bA = L.basis(), sA = L.state();
  L.disableSensor(true);
  const bB = L.basis();
  return { dF: +__ang(bA.fwd, bB.fwd).toFixed(4), dU: +__ang(bA.up, bB.up).toFixed(4),
           dR: +__ang(bA.right, bB.right).toFixed(4),
           rollBefore: +sA.roll.toFixed(2), rollAfter: +L.state().roll.toFixed(2),
           azBefore: +sA.az.toFixed(2), azAfter: +L.state().az.toFixed(2), quat: bB.quat };
}
"""

JS_HANDOFF_TOP = """() => {
  const L = window.LiveSky;
  __setScreen(0);
  __reset(120, 0);
  const frames = [];
  for (let i = 0; i < 30; i++) frames.push({ s: __pose(120, 90, 120, __ZERO) });
  for (let i = 1; i <= 88; i++) frames.push({ s: __pose(120, 90 + i, 120, { alpha: 60, beta: 0, gamma: 0 }) });
  for (let i = 0; i < 20; i++) frames.push({ s: __pose(120, 178, 120, __ZERO) });
  const out = __run(frames);
  const bA = L.basis(), sA = L.state();
  L.disableSensor(true);
  const bB = L.basis();
  return { alt: +sA.alt.toFixed(2), dF: +__ang(bA.fwd, bB.fwd).toFixed(4),
           dU: +__ang(bA.up, bB.up).toFixed(4), quat: bB.quat };
}
"""

JS_MANUAL = """async () => {
  const L = window.LiveSky;
  await new Promise(r => setTimeout(r, 950));
  const roll = L.state().roll;
  L.setView(150, 90, 70);
  const top = L.basis();
  const sTop = L.state();
  L.setView(150, -90, 70);
  const bot = L.basis();
  L.setView(150, 0, 70);
  const mid = L.basis();
  return { roll: +roll.toFixed(3), topF: top.fwd, botF: bot.fwd,
           oTop: __ortho({ f: top.fwd, r: top.right, u: top.up }),
           oBot: __ortho({ f: bot.fwd, r: bot.right, u: bot.up }),
           altT: sTop.alt, midFw: mid.fwd, quat: mid.quat };
}
"""


def check_F(pg):
    a = pg.evaluate(JS_HANDOFF)
    good = a['dF'] < 0.05 and a['dU'] < 0.05 and a['dR'] < 0.05 and abs(a['azBefore'] - a['azAfter']) < 0.05
    ok('F1 센서→수동 인계 — 시선·화면 위 기준틀이 점프 없이 그대로 넘어옴(≤0.05°)', good, a)
    b = pg.evaluate(JS_HANDOFF_TOP)
    good2 = b['dF'] < 0.05 and b['dU'] < 1.5
    ok('F2 천정(88°)에서 센서를 꺼도 화면이 튀지 않음', good2, b)
    m = pg.evaluate(JS_MANUAL)
    good3 = (abs(m['roll']) < 0.2 and abs(m['topF'][2] - 1) < 1e-6 and abs(m['botF'][2] + 1) < 1e-6
             and m['oTop']['nf'] == 1 and m['oBot']['nf'] == 1
             and abs(m['oTop']['fr']) < 1e-9 and abs(m['oTop']['fu']) < 1e-9
             and abs(m['altT'] - 90) < 1e-6 and abs(m['midFw'][2]) < 1e-9 and not m['quat'])
    ok('F3 수동 전환 뒤 — 롤 0.7초에 수평 복귀 · 수동 ±90° 정상(직교·NaN 없음)', good3, m)


def main():
    server = None
    errs = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        if len(sys.argv) > 1:
            base = sys.argv[1].rstrip('/')
            target = base + '/mobile.html'
        else:
            server, base = local_server()
            target = base + '/mobile.html'
        ctx, pg, errs = open_page(br)
        pg.goto(target, wait_until='load')
        boot(pg)
        pg.evaluate(JS_PRELUDE)
        check_A(pg)
        check_B(pg)
        check_CD(pg)
        check_E(pg)
        check_F(pg)
        ok('G1 콘솔·페이지 오류 0건', not errs, errs[:3])
        br.close()
    if server:
        server.shutdown()
    good = sum(1 for c in RES['checks'] if c['ok'])
    print('\n== %d/%d 통과' % (good, len(RES['checks'])))
    return 0 if good == len(RES['checks']) else 1


if __name__ == '__main__':
    raise SystemExit(main())
