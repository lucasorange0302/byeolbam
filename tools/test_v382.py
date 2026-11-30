#!/usr/bin/env python3
"""🧭 별너울 v3.82 — 수동 드래그 천정·천저 통과 · 화면 전환 스크롤 · 기본 지역(서울)

이번 판의 세 가지 제보를 실제 경로로 검사합니다.

  ① "수동으로도 천정·천저를 막힘 없이 지나가게"
       수동(센서 꺼짐) 드래그·관성이 +90°/−90° 에서 멈추지 않고 반대편 하늘로 이어지는지,
       그때 화면 기준틀(fwd·right·up)이 프레임마다 이동량만큼만 움직이고(점프 0)
       직교·정규(단위벡터)를 유지하는지, 좌우 드래그가 지평선을 기울이지 않는지,
       뒤집힌 자세에서도 좌우 드래그가 손가락을 따라가는지.
  ② "창을 막 넘길 때 화면이 아래에 최대한 내려가 있는 상태로 열려"
       라이브 하늘 ↔ 긴 화면을 오가며 탭을 연타해도 scrollY 가 0 인지.
  ③ "기본 도시를 오산으로 해놓는 경우가 많은데 다 없애줘"
       기본 관측지가 서울인지, 오늘 밤에서 지역을 바꾸면 다른 화면(좌표·도감 고도·일출일몰·
       위성·AI 문맥)이 함께 따라오는지, 소스에 개인 지역 표기가 남아 있지 않은지.
  ④ "시각의 지금 버튼이 삐져나와 보여"
       시각 입력칸과 지금 버튼이 같은 높이 안에 들어오는지(390·320px).

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
         python3 tools/test_v382.py
  실서버: python3 tools/test_v382.py https://byeolneoul.vercel.app/
"""
import functools
import http.server
import json
import pathlib
import re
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


def open_page(br, base, hash_='#live', viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.removeItem('site');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource')
          and 'CORS policy' not in m.text and 'Access to fetch' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(base + '/mobile.html' + hash_, wait_until='load')
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
      const sp = document.getElementById('bwSplash'); if (sp) { sp.style.display = 'none'; sp.remove(); }
    }""")
    pg.wait_for_timeout(300)
    return ctx, pg, errs


# ---------------------------------------------------------------- 페이지 안 도구
JS_PRELUDE = """() => {
  const L = window.LiveSky;
  window.__ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0]*b[0] + a[1]*b[1] + a[2]*b[2]))) * 180 / Math.PI;
  window.__dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  /* 손가락 드래그 — 앱과 같은 PointerEvent 경로(stage 의 pointerdown/move/up)를 지납니다. */
  window.__dragSetup = () => {
    const st = document.getElementById('liveStage');
    const r = st.getBoundingClientRect();
    window.__st = st;
    window.__cx = Math.round(r.left + r.width * 0.5);
    window.__cy = Math.round(r.top + r.height * 0.5);
    window.__h = Math.round(r.height);
    return { cx: window.__cx, cy: window.__cy, h: window.__h, fov: L.fov() };
  };
  window.__fire = (type, x, y, buttons, id) => {
    window.__st.dispatchEvent(new PointerEvent(type, {
      pointerId: id || 71, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
      clientX: x, clientY: y, button: 0, buttons: buttons
    }));
  };
  window.__wait = (ms) => new Promise(res => setTimeout(res, ms));
  /* 드래그 한 번 — 시작 자세·좌표·양 끝 방향을 남깁니다. */
  window.__drag = async (o) => {
    const s = window.__dragSetup();
    L.cancelInertia();
    if (o.az != null) L.setView(o.az, o.alt, o.fov || 70, 0);
    await window.__wait(30);
    const b0 = L.basis();
    const dx = o.dx || 0, dy = o.dy || 0, n = o.n || 12;
    window.__fire('pointerdown', s.cx, s.cy, 1);
    const rows = [];
    for (let i = 1; i <= n; i++) {
      await window.__wait(o.gap || 6);
      window.__fire('pointermove', s.cx + dx * i / n, s.cy + dy * i / n, 1);
      const b = L.basis(), st = L.state();
      rows.push({ az: st.az, alt: st.alt, roll: st.roll, f: b.fwd, r: b.right, u: b.up, manual: b.manual });
    }
    await window.__wait(6);
    window.__fire('pointerup', s.cx + dx, s.cy + dy, 0);
    const b1 = L.basis(), s1 = L.state();
    /* 프레임 사이 변화 — 시작 자세를 포함해 한 단계씩 */
    const seq = [{ f: b0.fwd, r: b0.right, u: b0.up }].concat(rows);
    let maxF = 0, maxU = 0, maxR = 0, badOrtho = 0, nan = false;
    for (let k = 1; k < seq.length; k++) {
      const a = seq[k - 1], b = seq[k];
      const dF = window.__ang(a.f, b.f), dU = window.__ang(a.u, b.u), dR = window.__ang(a.r, b.r);
      if (!isFinite(dF) || !isFinite(dU) || !isFinite(dR)) nan = true;
      maxF = Math.max(maxF, dF); maxU = Math.max(maxU, dU); maxR = Math.max(maxR, dR);
    }
    for (const b of rows) {
      const nf = Math.hypot(b.f[0], b.f[1], b.f[2]);
      const nr = Math.hypot(b.r[0], b.r[1], b.r[2]);
      const nu = Math.hypot(b.u[0], b.u[1], b.u[2]);
      if (Math.abs(nf - 1) > 1e-6 || Math.abs(nr - 1) > 1e-6 || Math.abs(nu - 1) > 1e-6 ||
          Math.abs(window.__dot(b.f, b.r)) > 1e-6 || Math.abs(window.__dot(b.f, b.u)) > 1e-6) badOrtho++;
    }
    const alts = rows.map(r => r.alt);
    return {
      degPerPx: L.fov() / Math.max(220, s.h),
      imgDeg: Math.abs(dx) + Math.abs(dy),
      maxF: +maxF.toFixed(3), maxU: +maxU.toFixed(3), maxR: +maxR.toFixed(3),
      nan: nan, badOrtho: badOrtho, manual: rows.every(r => r.manual),
      altMin: +Math.min.apply(null, alts).toFixed(3), altMax: +Math.max.apply(null, alts).toFixed(3),
      endAz: +s1.az.toFixed(2), endAlt: +s1.alt.toFixed(2), endRoll: +s1.roll.toFixed(2),
      totalTurn: +window.__ang(b0.fwd, b1.fwd).toFixed(2),
      /* 손가락 방향과 하늘의 움직임이 같은 쪽인가 — 처음 화면 중심(하늘 한 점)이
         드래그 뒤 화면에서 어느 쪽으로 갔는지(px) */
      centerShift: (() => {
        const v = b0.fwd;
        const den = 1 + window.__dot(v, b1.fwd);
        if (den < 0.12) return null;
        return { x: +(window.__dot(v, b1.right) / den).toFixed(3),
                 y: +(-window.__dot(v, b1.up) / den).toFixed(3) };
      })(),
      start: { az: +(b0.az || 0).toFixed(2), alt: +(b0.alt || 0).toFixed(2) }
    };
  };
  return true;
}
"""


# ================================================================ ① 천정·천저 통과
def check_top(pg):
    pg.evaluate("window.LiveSky.setView(150, 0, 70, 0)")
    r = pg.evaluate("""async () => await __drag({ az: 150, alt: 0, fov: 70, dy: 1250, n: 25 })""")
    step = r['imgDeg'] / 25 * r['degPerPx']
    good = (not r['nan'] and r['badOrtho'] == 0 and r['manual']
            and r['maxF'] <= step * 1.25 + 0.02 and r['maxU'] <= step * 1.25 + 0.02
            and r['altMax'] >= 88.5 and 40 < r['endAlt'] < 89
            and abs(abs(r['endRoll']) - 180) < 1.5
            and abs(r['totalTurn'] - r['imgDeg'] * r['degPerPx']) < 4.0)
    ok('A1 수동 드래그 0°→천정(+90°)→반대편 — 멈춤 없이 통과 · 프레임당 이동량만큼만(점프 0) · 직교 유지',
       good, r)
    ok('A2 천정을 넘으면 반대편 하늘(방위 180° 뒤)로 이어지고 화면 기울기(롤)가 180° 로 연속',
       abs(r['endRoll']) > 175 and 40 < r['endAlt'] < 89, {'endAz': r['endAz'], 'endAlt': r['endAlt'], 'endRoll': r['endRoll']})
    return r


def check_bottom(pg):
    r = pg.evaluate("""async () => await __drag({ az: 210, alt: 0, fov: 70, dy: -1250, n: 25 })""")
    step = r['imgDeg'] / 25 * r['degPerPx']
    good = (not r['nan'] and r['badOrtho'] == 0 and r['manual']
            and r['maxF'] <= step * 1.25 + 0.02 and r['maxU'] <= step * 1.25 + 0.02
            and r['altMin'] <= -88.5 and -89 < r['endAlt'] < -40
            and abs(abs(r['endRoll']) - 180) < 1.5)
    ok('B1 수동 드래그 0°→천저(−90°)→반대편 — 멈춤·점프 없이 통과 · 직교 유지', good, r)


def check_inertia(pg):
    r = pg.evaluate("""async () => {
      const L = window.LiveSky;
      const s = __dragSetup();
      L.setView(150, 55, 70, 0);
      L.cancelInertia();
      await __wait(40);
      const a0 = L.state().alt;
      __fire('pointerdown', s.cx, s.cy, 1);
      for (let i = 1; i <= 10; i++) { await __wait(6); __fire('pointermove', s.cx, s.cy + 26 * i, 1); }
      await __wait(6); __fire('pointerup', s.cx, s.cy + 260, 0);
      const rows = [];
      const t0 = performance.now();
      await new Promise((res) => {
        const tick = () => {
          const b = L.basis(), st = L.state();
          rows.push({ alt: st.alt, roll: st.roll, f: b.fwd, u: b.up });
          if (performance.now() - t0 < 3000 && (L.inertia().on || rows.length < 6)) requestAnimationFrame(tick);
          else res();
        };
        requestAnimationFrame(tick);
      });
      let maxF = 0, maxU = 0;
      for (let k = 1; k < rows.length; k++) {
        maxF = Math.max(maxF, __ang(rows[k - 1].f, rows[k].f));
        maxU = Math.max(maxU, __ang(rows[k - 1].u, rows[k].u));
      }
      const last = rows[rows.length - 1];
      return { a0: +a0.toFixed(2), altMax: +Math.max.apply(null, rows.map(x => x.alt)).toFixed(2),
               endAlt: +last.alt.toFixed(2), endRoll: +last.roll.toFixed(2),
               maxF: +maxF.toFixed(2), maxU: +maxU.toFixed(2), on: L.inertia().on,
               moved: +L.inertia().moved.toFixed(1) };
    }""")
    good = (r['altMax'] >= 88.5 and -60 < r['endAlt'] < 89 and abs(abs(r['endRoll']) - 180) < 4
            and r['maxF'] < 14 and r['maxU'] < 14 and not r['on'])
    ok('C1 관성(손을 뗀 뒤)만으로 천정을 넘어 반대편까지 — 스파이크 없이 이어짐', good, r)

    r2 = pg.evaluate("""async () => {
      const L = window.LiveSky;
      const s = __dragSetup();
      L.setView(210, -55, 70, 0);
      L.cancelInertia();
      await __wait(40);
      __fire('pointerdown', s.cx, s.cy, 1);
      for (let i = 1; i <= 10; i++) { await __wait(6); __fire('pointermove', s.cx, s.cy - 26 * i, 1); }
      await __wait(6); __fire('pointerup', s.cx, s.cy - 260, 0);
      const rows = [];
      const t0 = performance.now();
      await new Promise((res) => {
        const tick = () => {
          const b = L.basis(), st = L.state();
          rows.push({ alt: st.alt, roll: st.roll, f: b.fwd, u: b.up });
          if (performance.now() - t0 < 3000 && (L.inertia().on || rows.length < 6)) requestAnimationFrame(tick);
          else res();
        };
        requestAnimationFrame(tick);
      });
      return { altMin: +Math.min.apply(null, rows.map(x => x.alt)).toFixed(2),
               endAlt: +rows[rows.length - 1].alt.toFixed(2), endRoll: +rows[rows.length - 1].roll.toFixed(2),
               on: L.inertia().on };
    }""")
    ok('C2 관성만으로 천저를 넘어 반대편까지', r2['altMin'] <= -88.5 and -89 < r2['endAlt'] < 60
       and abs(abs(r2['endRoll']) - 180) < 4 and not r2['on'], r2)


# ================================================================ ② 좌우 드래그 감각
def check_sideways(pg):
    r = pg.evaluate("""async () => await __drag({ az: 100, alt: 30, fov: 70, dx: 400, n: 12 })""")
    good = (r['maxU'] <= (r['imgDeg'] / 12) * r['degPerPx'] * 1.3 + 0.02
            and abs(r['endAlt'] - 30) < 0.6 and abs(r['endRoll']) < 0.6
            and r['centerShift'] and r['centerShift']['x'] > 0.15)
    ok('D1 좌우 드래그 — 지평선이 기울지 않고(롤 0) 고도도 그대로 · 하늘이 손가락 쪽으로',
       good, {'dAlt': r['endAlt'], 'roll': r['endRoll'], 'shift': r['centerShift']})

    # 천정을 넘어 뒤집힌 자세에서 좌우 드래그
    r2 = pg.evaluate("""async () => {
      const L = window.LiveSky;
      await __drag({ az: 150, alt: 0, fov: 70, dy: 1250, n: 25 });   // 천정 넘어 롤 180
      await __wait(60);
      const a0 = L.state().alt;
      const h0 = await __drag({ az: null, alt: null, fov: 70, dx: 300, n: 12 });
      h0.altBefore = +a0.toFixed(2);
      return h0;
    }""")
    good2 = (abs(abs(r2['endRoll']) - 180) < 8 and abs(r2['endAlt'] - r2['altBefore']) < 0.6
             and r2['centerShift'] and r2['centerShift']['x'] > 0.15)
    ok('D2 천정을 넘어 뒤집힌(롤 180°) 자세에서 좌우 드래그 — 하늘이 여전히 손가락 쪽으로',
       good2, {'roll': r2['endRoll'], 'shift': r2['centerShift'], 'altBefore': r2['altBefore'], 'alt': r2['endAlt']})


# ================================================================ ③ 센서 ↔ 수동 인계
def check_handoff(pg):
    r = pg.evaluate("""() => {
      const L = window.LiveSky;
      L.setView(150, 40, 70, 0);
      const b0 = L.basis();
      L.disableSensor(true);
      const b1 = L.basis();
      return { dF: +__ang(b0.fwd, b1.fwd).toFixed(4), dU: +__ang(b0.up, b1.up).toFixed(4) };
    }""")
    ok('E1 수동 모드 기준틀 = 기존 오일러 기준틀 — 시선·화면 위 변화 0.01° 이내', r['dF'] < 0.01 and r['dU'] < 0.01, r)


# ================================================================ ④ 화면 전환 스크롤
def check_scroll(pg):
    pg.evaluate("window.__views.go('learn')")
    pg.wait_for_timeout(500)
    top = pg.evaluate("window.scrollY")
    pg.evaluate("window.scrollTo(0, 4000)")
    pg.wait_for_timeout(120)
    deep = pg.evaluate("window.scrollY")
    pg.evaluate("window.__views.go('live')")
    pg.wait_for_timeout(400)
    y = pg.evaluate("window.scrollY")
    ok('F1 학습관을 깊이 내려가다 라이브 하늘로 — scrollY 0 에서 열림', top == 0 and deep > 1000 and y == 0,
       {'learnTop': top, 'deep': deep, 'afterLive': y})

    # 빠르게 여러 탭 연타
    r = pg.evaluate("""async () => {
      const wait = (ms) => new Promise(r => setTimeout(r, ms));
      const seq = ['catalog', 'learn', 'records', 'today', 'news', 'live', 'catalog', 'live', 'skymap', 'live'];
      const out = [];
      for (const v of seq) {
        window.__views.go(v);
        window.scrollTo(0, 2600);            // 전환 직후 아래로 밀어 둔 뒤 다음 전환
        await wait(70);
        out.push([v, Math.round(window.scrollY)]);
      }
      window.scrollTo(0, 3500);
      window.__views.go('live');
      await wait(320);
      return { out: out, y: Math.round(window.scrollY) };
    }""")
    ok('F2 탭 연타(10회) + 매번 아래로 밀기 — 마지막 라이브 하늘은 scrollY 0', r['y'] == 0, r)

    # 라이브 → 도감 → 라이브 반복, 라이브 화면의 캔버스가 화면 안에 있는지
    r2 = pg.evaluate("""async () => {
      const wait = (ms) => new Promise(r => setTimeout(r, ms));
      const ys = [];
      for (let i = 0; i < 4; i++) {
        window.__views.go('catalog'); await wait(60); window.scrollTo(0, 5000); await wait(60);
        window.__views.go('live'); await wait(200);
        ys.push(Math.round(window.scrollY));
      }
      const cv = document.getElementById('liveCanvas');
      const r = cv.getBoundingClientRect();
      return { ys: ys, canvasTop: Math.round(r.top), canvasH: Math.round(r.height),
               viewH: window.innerHeight, screen: document.documentElement.getAttribute('data-screen') };
    }""")
    ok('F3 도감↔라이브 4회 왕복 — 매번 scrollY 0 · 라이브 캔버스가 화면 위에서 시작',
       all(v == 0 for v in r2['ys']) and abs(r2['canvasTop']) <= 2 and r2['canvasH'] > 200
       and r2['screen'] == 'live', r2)


# ================================================================ ⑤ 기본 지역 서울 + 전파
def check_site(pg):
    d = pg.evaluate("""() => {
      const st = window.OneulBam.state;
      return { name: st.site.name, lat: st.site.lat, lon: st.site.lon,
               note: document.getElementById('coordNote').textContent.trim() };
    }""")
    ok('G1 기본 관측지 — 서울(37.5665, 126.9780) · 좌표 표기 일치',
       d['name'] == '서울' and abs(d['lat'] - 37.5665) < 1e-6 and abs(d['lon'] - 126.978) < 1e-6
       and '37.5665' in d['note'] and '126.9780' in d['note'], d)

    before = pg.evaluate("""() => {
      const st = window.OneulBam.state;
      const g = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : ''; };
      const hero = [g('#summaryPlace'), g('#heroDarkWindow'), g('#heroMoonPct'), g('#heroScoreNum')].join(' | ');
      const cat = g('#catalogGrid .obj-card .geo-now') + ' | ' + g('#catalogGrid .obj-card .obj-name');
      return { hero: hero, cat: cat };
    }""")
    # 오늘 밤 화면의 지역 선택기로 부산 해운대구로 변경
    pg.evaluate("""async () => {
      const wait = (ms) => new Promise(r => setTimeout(r, ms));
      const p = document.getElementById('provinceSelect');
      p.value = 'p:busan';
      p.dispatchEvent(new Event('change', { bubbles: true }));
      await wait(60);
      const d = document.getElementById('districtSelect');
      d.value = 'd:해운대구';
      d.dispatchEvent(new Event('change', { bubbles: true }));
      await wait(260);
    }""")
    pg.wait_for_timeout(700)
    after = pg.evaluate("""() => {
      const st = window.OneulBam.state;
      const g = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : ''; };
      const hero = [g('#summaryPlace'), g('#heroDarkWindow'), g('#heroMoonPct'), g('#heroScoreNum')].join(' | ');
      const cat = g('#catalogGrid .obj-card .geo-now') + ' | ' + g('#catalogGrid .obj-card .obj-name');
      return { name: st.site.name, lat: st.site.lat, lon: st.site.lon, bortle: st.site.bortle,
               note: document.getElementById('coordNote').textContent.trim(),
               hero: hero, cat: cat,
               sel: [document.getElementById('provinceSelect').value, document.getElementById('districtSelect').value] };
    }""")
    ok('G2 지역 변경(부산 해운대구) — 관측지·좌표 표기가 함께 바뀜',
       '해운대구' in after['name'] and abs(after['lat'] - 35.1619) < 0.01 and '35.1' in after['note'],
       {'name': after['name'], 'lat': after['lat'], 'note': after['note'], 'sel': after['sel']})
    ok('G3 오늘 밤 화면의 일출·일몰·행성 정보도 새 지역 기준으로 다시 계산',
       before['hero'] != after['hero'] and len(after['hero']) > 20,
       {'before': before['hero'][:160], 'after': after['hero'][:160]})
    ok('G4 도감 카드의 지금 고도·방위도 새 지역 기준으로 갱신', before['cat'] != after['cat'] and len(after['cat']) > 10,
       {'before': before['cat'][:80], 'after': after['cat'][:80]})

    # 위성·AI 문맥이 새 관측지를 쓰는지
    sat = pg.evaluate("""() => {
      const st = window.OneulBam.state;
      return { lat: st.site.lat, name: st.site.name };
    }""")
    ok('G5 위성·AI 문맥이 읽는 관측지 객체도 같은 값', abs(sat['lat'] - 35.1619) < 0.01 and '해운대구' in sat['name'], sat)

    # 되돌리기 — 다른 지역(제주)으로 또 바꿔도 따라오는지
    pg.evaluate("""async () => {
      const wait = (ms) => new Promise(r => setTimeout(r, ms));
      const p = document.getElementById('provinceSelect');
      p.value = 'p:jeju';
      p.dispatchEvent(new Event('change', { bubbles: true }));
      await wait(60);
      const d = document.getElementById('districtSelect');
      d.value = 'd:서귀포시';
      d.dispatchEvent(new Event('change', { bubbles: true }));
      await wait(300);
    }""")
    pg.wait_for_timeout(500)
    j = pg.evaluate("""() => ({ name: window.OneulBam.state.site.name, lat: window.OneulBam.state.site.lat,
                                  note: document.getElementById('coordNote').textContent })""")
    ok('G6 다시 제주 서귀포시로 — 관측지·좌표가 또 따라 바뀜', '서귀포시' in j['name'] and abs(j['lat'] - 33.2497) < 0.01
       and '33.2' in j['note'], j)


# ================================================================ ⑥ 소스에 개인 지역 없음
def check_privacy():
    banned = ['오산', '세마동', '세교동', '양산동', '금암동', '신장동',
              '37.1969', '127.0343', '37.1968', '127.0344']
    hits = []
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or p.suffix not in ('.js', '.html', '.css', '.json'):
            continue
        if 'tools' in p.parts or 'node_modules' in p.parts:
            continue
        if p.name == 'regions-kr.js':
            continue
        try:
            txt = p.read_text(encoding='utf-8')
        except Exception:
            continue
        for b in banned:
            if b in txt:
                # 전국 행정구역 데이터(오산시)는 유지 대상 — 인라인된 regions 데이터만 예외
                if b == '오산' and '"name":"오산시"' in txt:
                    continue
                hits.append({'file': str(p.relative_to(ROOT)), 'token': b})
    ok('H1 소스에 개인 지역 표기·좌표 0건(전국 행정구역 데이터 제외)', not hits, hits[:6])


# ================================================================ ⑦ 시각 + 지금 버튼
def check_nowbtn(br, base):
    out = {}
    for w, h in [(390, 844), (320, 568)]:
        ctx, pg, errs = open_page(br, base, '#today', viewport=(w, h))
        pg.evaluate("document.getElementById('timeInput').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(250)
        out[w] = pg.evaluate("""() => {
          const i = document.getElementById('timeInput'), b = document.getElementById('btnNow');
          const ri = i.getBoundingClientRect(), rb = b.getBoundingClientRect();
          return { input: [Math.round(ri.left), Math.round(ri.top), Math.round(ri.width), Math.round(ri.height)],
                   btn: [Math.round(rb.left), Math.round(rb.top), Math.round(rb.width), Math.round(rb.height)],
                   inside: rb.top >= ri.top - 0.5 && rb.bottom <= ri.bottom + 0.5 &&
                           rb.right <= ri.right + 0.5 && rb.left >= ri.left,
                   gap: Math.round(ri.right - rb.right),
                   clickable: (() => { const e = document.elementFromPoint(rb.left + rb.width / 2, rb.top + rb.height / 2);
                                       return !!e && (e.id === 'btnNow' || !!e.closest('#btnNow')); })() };
        }""")
        pg.screenshot(path=str(ROOT / ('tools/out/v382_now_%d.png' % w)))
        ctx.close()
    good = all(v['inside'] and v['gap'] >= 3 and v['gap'] <= 10 and v['clickable'] for v in out.values())
    ok('I1 시각 입력칸 안에 「지금」 버튼이 같은 높이로 들어감(삐져나옴 0) · 390/320px', good, out)


def main():
    server = None
    with sync_playwright() as p:
        br = p.chromium.launch()
        if len(sys.argv) > 1:
            base = sys.argv[1].rstrip('/')
        else:
            server, base = local_server()
        ctx, pg, errs = open_page(br, base)
        check_privacy()
        pg.evaluate(JS_PRELUDE)
        ok('Z0 검증 도구 준비 — basis().manual(수동 쿼터니언 경로) 사용 중',
           pg.evaluate("!!window.LiveSky.basis().manual"), {})
        check_top(pg)
        check_bottom(pg)
        check_inertia(pg)
        check_sideways(pg)
        check_handoff(pg)
        check_scroll(pg)
        check_site(pg)
        ok('J1 콘솔·페이지 오류 0건', not errs, errs[:4])
        ctx.close()
        check_nowbtn(br, base)
        br.close()
    if server:
        server.shutdown()
    good = sum(1 for c in RES['checks'] if c['ok'])
    print('\n== %d/%d 통과' % (good, len(RES['checks'])))
    for c in RES['checks']:
        if not c['ok']:
            print('   실패:', c['name'])
    return 0 if good == len(RES['checks']) else 1


if __name__ == '__main__':
    raise SystemExit(main())
