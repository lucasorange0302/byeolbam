#!/usr/bin/env python3
"""🎯 조준 유도 — 라이브 하늘 방향 화살표·유도등·조준 링 검증.

도감(대표·전체 2,571종)·기록관·행성표에서 「조준」을 눌렀을 때 라이브 하늘 뷰에
목표가 남고, 실시간 트래킹 중에도 방향 화살표(유도등)·남은 각도·조준 링·도착 강조가
제대로 뜨는지 실제 화면에서 확인합니다.

  A  도감 대표 카드 → 로준 (목표 유지·안내 바)
  B  전체 도감(2,571종) 카드 → 🎯 (적경·적위 목표)
  C  우주 최고 기록관 → 🎯 조준
  D  행성표 → 🎯 조준
  E  실시간 트래킹 ON — 시야 밖: 방향 화살표 각도(좌/우)·남은 각도·지평선 아래 표시
  F  트래킹으로 목표 쪽으로 돌리기 — 각도 변화 → 시야 안 링 → 중앙 도착 강조
  G  ✕ 해제 — 목표·유도등·링이 모두 사라짐
  H  레이아웃 — 320 / 390 / 1280 px · 레드라이트: 가로 넘침 0 · HUD·버튼과 겹침 0

  python3 tools/test_live_guide.py                       # 로컬 파일 서버
  python3 tools/test_live_guide.py https://parallax-kr.vercel.app
"""
import functools
import http.server
import json
import math
import pathlib
import socketserver
import sys
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/screenshots/live-guide')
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


# --- 브라우저 안에서 도는 합성 센서 시퀀스 -------------------------------------------
JS_PRELUDE = """
() => {
  const L = window.LiveSky;
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  window.__mod360 = (v) => ((v % 360) + 360) % 360;
  /* v3.114 — v3.92 부터 앱은 나침반(자북) 값을 자북 편각만큼 진북으로 옮깁니다.
     이 도구는 오랫동안 자세의 heading 을 **진북 방위**로 넣어 왔기 때문에, 앱이 그 값을
     한 번 더 보정해 목표에서 약 9°(서울 편각) 어긋난 자리에 섰습니다 — F(도착 강조)만
     계속 FAIL(잔차 7.8~8.5°) 이었습니다. 이제 앱이 실제로 받는 값처럼 자북으로 바꿔 넣습니다. */
  window.__decl = () => {
    try { return L.magDecl() ? (L.declination() || 0) : 0; } catch (e) { return 0; }
  };
  window.__pose = (az, alt, heading) => {
    const D = window.__decl();
    return {
      alpha: window.__mod360(360 - az), beta: 90 + alt, gamma: 0,
      heading: window.__mod360((heading == null ? az : heading) - D)
    };
  };
  /* 센서 트래킹을 켜고 지정한 자세로 정착시킵니다(실제 onOrientation·onMotion 경로). */
  window.__track = (az, alt, frames) => {
    L.disableSensor(true); L.enableSensor(); L.pause();
    L.feed(__pose(az, alt), 1/60);
    let last = null;
    for (let i = 0; i < (frames || 60); i++) last = L.feed(__pose(az, alt), 1/60);
    return last ? { az: last.az, alt: last.alt } : null;
  };
  /* 트래킹을 켠 채(끄지 않고) 시선만 옮깁니다 — 폰을 돌리는 상황. */
  window.__turn = (az, alt, frames) => {
    let last = null;
    for (let i = 0; i < (frames || 45); i++) last = L.feed(__pose(az, alt), 1/60);
    return last ? { az: last.az, alt: last.alt } : null;
  };
  /* 유도 캔버스에 실제로 링이 그려졌는지 — 목표 화면 좌표 주변 알파 픽셀 수. */
  window.__ringPixels = () => {
    const cv = document.getElementById('liveGuideCanvas');
    const st = window.LiveSky.aimState();
    if (!cv || st.sx == null) return -1;
    const dpr = cv.width / (cv.clientWidth || 1);
    const x = Math.max(0, Math.min(cv.width - 9, Math.round(st.sx * dpr) - 4));
    const y = Math.max(0, Math.min(cv.height - 9, Math.round(st.sy * dpr) - 4));
    const d = cv.getContext('2d').getImageData(x, y, 9, 9).data;
    let n = 0;
    for (let i = 3; i < d.length; i += 4) if (d[i] > 8) n++;
    return n;
  };
  window.__guideDom = () => {
    const R = (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return { x: r.x, y: r.y, w: r.width, h: r.height, shown: !el.hidden && r.width > 0 && r.height > 0 };
    };
    const stage = document.querySelector('#liveStage');
    const sr = stage ? stage.getBoundingClientRect() : null;
    return {
      stage: sr ? { x: sr.x, y: sr.y, w: sr.width, h: sr.height } : null,
      wrap: R('#liveGuide'),
      bar: R('#liveGuideBar'),
      beacon: R('#liveGuideBeacon'),
      pill: R('#liveGuidePill'),
      hud: R('.live-hud-top'),
      quick: R('.live-quick'),
      zoom: R('.live-zoom'),
      center: R('.live-center-card'),
      barName: (document.getElementById('liveGuideName') || {}).textContent || '',
      barState: (document.getElementById('liveGuideState') || {}).textContent || '',
      pillName: (document.getElementById('liveGuideBeaconName') || {}).textContent || '',
      pillAngle: (document.getElementById('liveGuideBeaconAngle') || {}).textContent || '',
      belowShown: !!((document.getElementById('liveGuideBelow') || {}).offsetParent),
      arrowRot: (document.getElementById('liveGuideArrow') || { style: {} }).style.transform || '',
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      view: window.__views ? window.__views.current() : null
    };
  };
  return true;
}
"""


def overlap(a, b, pad=0):
    """두 사각형이 겹치는 넓이(px²)."""
    if not a or not b:
        return 0.0
    ax2, ay2 = a['x'] + a['w'], a['y'] + a['h']
    bx2, by2 = b['x'] + b['w'], b['y'] + b['h']
    w = min(ax2, bx2) - max(a['x'], b['x']) - pad
    h = min(ay2, by2) - max(a['y'], b['y']) - pad
    return round(max(0.0, w) * max(0.0, h), 1)


def inside(inner, outer, tol=0.6):
    if not inner or not outer or inner['w'] <= 0 or inner['h'] <= 0:
        return False
    return (inner['x'] >= outer['x'] - tol and inner['y'] >= outer['y'] - tol and
            inner['x'] + inner['w'] <= outer['x'] + outer['w'] + tol and
            inner['y'] + inner['h'] <= outer['y'] + outer['h'] + tol)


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
    if not OUT.exists():
        OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        b = p.chromium.launch()

        def new_page(kind='mobile', w=390, h=844, file=None):
            if kind == 'mobile':
                ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                                    device_scale_factor=2, user_agent=UA)
            else:
                ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
            pg = ctx.new_page()
            # 첫 방문 안내('bw.welcome.seen')가 클릭을 가로부지 않게 미리 붙여 둡니다.
            try:
                ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            except Exception:
                pass
            pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.goto(root + '/' + (file or kind + '.html'), wait_until='load')
            pg.wait_for_timeout(1700)
            # 알림판(첫 방문 인사)이 있으면 걷어 냅니다 — 화면 조작이 막히지 않게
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

        def aim(pg):
            return {k: v for k, v in pg.evaluate("() => window.LiveSky.aimState()").items()}

        def dom(pg):
            return pg.evaluate("() => window.__guideDom()")

        def tick(pg):
            pg.evaluate("() => window.LiveSky.aimTick()")
            return aim(pg)

        ctx, pg = new_page('mobile')
        print('열림:', pg.url, '|', pg.title(), flush=True)

        def mark(name, cond, msg):
            nonlocal ok
            print(('  %s %s' % (name, msg)) + (' OK' if cond else ' FAIL'), flush=True)
            ok = ok and cond
            return cond

        # ---------------------------------------------------------------- A 대표 도감
        pg.evaluate("() => window.__views.go('catalog')")
        pg.wait_for_selector('#catalogGrid .obj-card .aim-btn[data-aim]', timeout=8000)
        card = pg.query_selector('#catalogGrid .obj-card')
        name_a = pg.evaluate("(el) => el.querySelector('.obj-name').textContent.trim()", card)
        pg.click('#catalogGrid .obj-card .aim-btn[data-aim]')
        pg.wait_for_timeout(700)
        a = tick(pg)
        d = dom(pg)
        report['A'] = {'name': name_a, 'aim': a['name'], 'view': d['view'], 'bar': d['barState']}
        mark('A 대표 도감 조준', a['on'] and a['name'] == name_a and d['view'] == 'live'
             and d['wrap']['shown'] and name_a in d['barName'],
             '목표 %s · 화면 %s · 안내 "%s"' % (a['name'], d['view'], d['barState']))

        # ------------------------------------------------------------ B 전체 도감 2,571
        pg.evaluate("() => window.__views.go('catalog')")
        pg.wait_for_selector('#c2grid .c2-aim', timeout=8000)
        name_b = pg.get_attribute('#c2grid .c2-aim', 'aria-label')
        pg.click('#c2grid .c2-aim')
        pg.wait_for_timeout(900)
        b2 = tick(pg)
        d = dom(pg)
        report['B'] = {'label': name_b, 'aim': b2['name'], 'raH': None if b2['kind'] else True,
                       'bar': d['barState']}
        mark('B 전체 도감 조준', b2['on'] and bool(b2['name']) and b2['name'] in (name_b or '')
             and b2['kind'] is None,
             '적경·적위 목표 "%s" · 안내 "%s"' % (b2['name'], d['barState']))

        # --------------------------------------------------------------- C 기록관 조준
        pg.evaluate("() => window.__views.go('records')")
        pg.wait_for_selector('[data-rec-aim]', timeout=8000, state='attached')
        rid = pg.evaluate("() => { const a = [...document.querySelectorAll('[data-rec-aim]')].find(e => e.offsetParent); return a ? a.getAttribute('data-rec-aim') : null; }")
        pg.click('[data-rec-aim="%s"]' % rid)
        pg.wait_for_timeout(700)
        c = tick(pg)
        d = dom(pg)
        report['C'] = {'aim': c['name'], 'kind': c['kind'], 'bar': d['barState']}
        mark('C 기록관 조준', c['on'] and bool(c['name']) and d['wrap']['shown'],
             '목표 %s · 안내 "%s"' % (c['name'], d['barState']))

        # --------------------------------------------------------------- D 행성표 조준
        pg.evaluate("() => window.__views.go('today')")
        pg.wait_for_selector('#planetTable [data-aim-planet]', timeout=8000)
        planet = pg.get_attribute('#planetTable [data-aim-planet]', 'data-aim-planet')
        pg.click('#planetTable [data-aim-planet]')
        pg.wait_for_timeout(700)
        dd = tick(pg)
        d = dom(pg)
        report['D'] = {'planet': planet, 'aim': dd['name'], 'kind': dd['kind'], 'az': round(dd['az'], 2),
                       'alt': round(dd['alt'], 2)}
        mark('D 행성표 조준', dd['on'] and dd['kind'] == 'planet' and dd['key'] == planet,
             '행성 %s(%s) · 방위 %.1f° 고도 %.1f°' % (planet, dd['name'], dd['az'], dd['alt']))

        # ------------------------------------- E 트래킹 ON · 시야 밖 방향 화살표·각도
        tgt_az, tgt_alt = dd['az'], dd['alt']
        view_alt = max(-55.0, min(75.0, tgt_alt))
        left = pg.evaluate("([a, b]) => window.__track(a, b, 70)", [tgt_az + 70, view_alt])
        e1 = tick(pg)
        d1 = dom(pg)
        right = pg.evaluate("([a, b]) => window.__turn(a, b, 70)", [tgt_az - 70, view_alt])
        e2 = tick(pg)
        d2 = dom(pg)
        report['E'] = {
            '왼쪽 볼 때': {'theta': round(e1['theta'], 1), 'angDist': round(e1['angDist'], 1),
                       'inView': e1['inView'], 'bar': d1['barState'], 'pill': d1['pillAngle']},
            '오른쪽 볼 때': {'theta': round(e2['theta'], 1), 'angDist': round(e2['angDist'], 1),
                        'inView': e2['inView'], 'bar': d2['barState'], 'pill': d2['pillAngle']},
            '목표 유지': e2['on']
        }
        cond_e = (e1['on'] and e2['on'] and not e1['inView'] and not e2['inView']
                  and e1['theta'] < -30 and e2['theta'] > 30
                  and d1['beacon']['shown'] and d2['beacon']['shown']
                  and d1['pill']['shown'] and d2['pill']['shown']
                  and d2['pillAngle'].endswith('°') and overlap(d1['beacon'], d1['hud']) == 0
                  and overlap(d1['beacon'], d1['quick']) == 0)
        mark('E 트래킹 중 방향 화살표', cond_e,
             '왼쪽 θ%+.0f° / 오른쪽 θ%+.0f° · 남은 %s / %s · 유도등 표시 %s·%s · 목표 유지 %s'
             % (e1['theta'], e2['theta'], d1['pillAngle'], d2['pillAngle'],
                d1['beacon']['shown'], d2['beacon']['shown'], e2['on']))

        # ------------------------------- F 목표 쪽으로 돌리기 → 시야 안 링 → 도착 강조
        pg.screenshot(path=str(OUT / 'guide-edge-390.png'))
        mid = pg.evaluate("([a, b]) => window.__turn(a, b, 60)", [tgt_az + 12, view_alt])
        f1 = tick(pg)
        near = pg.evaluate("([a, b]) => window.__turn(a, b, 110)", [tgt_az, tgt_alt])
        f2 = tick(pg)
        d2 = dom(pg)
        ring = pg.evaluate("() => window.__ringPixels()")
        report['F'] = {
            '12° 옆': {'inView': f1['inView'], 'angDist': round(f1['angDist'], 1), 'theta': round(f1['theta'], 1)},
            '목표 자세': {'inView': f2['inView'], 'arrived': f2['arrived'], 'angDist': round(f2['angDist'], 2),
                      'bar': d2['barState']},
            '링 픽셀': ring
        }
        # v3.120 — 밤(00시 이후)에 돌리면 첫 카드가 태양이라 지평선 아래입니다. v3.113 부터
        #   그때는 「방향 도착」(v3.113 이전: 「찾았어요」)이 맞는 문구입니다. 낮에만 도는
        #   검사라 밤에 늘 FAIL 이던 것을 두 문구 다 받도록 고쳤습니다(앱 결함 아님).
        cond_f = (f2['on'] and f2['inView'] and f2['angDist'] < 6 and f2['arrived']
                  and ('찾았어요' in d2['barState'] or '방향 도착' in d2['barState']) and ring > 20
                  and not d2['beacon']['shown'] and not d2['pill']['shown'])
        mark('F 시야 안 → 도착 강조', cond_f,
             '중앙에서 %.1f° · 도착 %s · 링 픽셀 %d · 안내 "%s"'
             % (f2['angDist'], f2['arrived'], ring, d2['barState']))
        pg.screenshot(path=str(OUT / 'guide-arrived-390.png'))

        # 지평선 아래 목표 — 적위 -85°는 한국 위도에서 늘 지평선 아래입니다.
        pg.evaluate("() => { window.OneulBam.aimRaDec(0, -85, '남십자 시험'); }")
        pg.wait_for_timeout(200)
        pb = aim(pg)
        pg.evaluate("([a]) => window.LiveSky.setView(a, -30, 70)", [pb['az']])
        g_below = tick(pg)
        d3 = dom(pg)
        below_ok = (g_below['below'] and ('지평선 아래' in d3['barState']))
        report['F2'] = {'alt': round(g_below['alt'], 1), 'below': g_below['below'], 'bar': d3['barState'],
                        'inView': g_below['inView']}
        print('  F2 지평선 아래 표시: 목표 고도 %+.1f° · 안내 "%s"' % (g_below['alt'], d3['barState']),
              'OK' if below_ok else 'FAIL', flush=True)
        ok = ok and below_ok

        # ------------------------------------------------------------------ G ✕ 해제
        pg.evaluate("() => window.LiveSky.setView(null, null, 65)")
        tick(pg)
        shown_before = dom(pg)['beacon']['shown']
        pg.click('#liveGuideX')
        pg.wait_for_timeout(250)
        g = aim(pg)
        dg = dom(pg)
        ring_after = pg.evaluate("() => window.__ringPixels()")
        report['G'] = {'on': g['on'], 'wrap': dg['wrap']['shown'], 'ring': ring_after}
        mark('G ✕ 목표 해제', (not g['on']) and (not dg['wrap']['shown']) and ring_after in (0, -1),
             '유도등 %s → 해제 뒤 목표 %s · 안내판 %s · 링 픽셀 %s'
             % (shown_before, g['on'], dg['wrap']['shown'], ring_after))

        # ------------------------------- I ⚙ 조작 밖 빠른 트래킹 토글 (센서 상태 동기화)
        def track_ui(pg_):
            return pg_.evaluate("""() => {
              const q = document.getElementById('liveTrackBtnQ');
              const p = document.getElementById('liveSensorBtn');
              const chip = document.getElementById('liveSensorChip');
              return {
                sensor: window.LiveSky.sensorOn(),
                q: q ? q.getAttribute('aria-pressed') : null,
                qOn: q ? q.classList.contains('is-on') : null,
                qLabel: q ? q.getAttribute('aria-label') : '',
                p: p ? p.getAttribute('aria-pressed') : null,
                pTxt: p ? p.textContent.trim() : '',
                chip: chip ? chip.textContent : ''
              };
            }""")

        i0 = track_ui(pg)
        if i0['sensor']:            # E 에서 켜 둔 트래킹을 먼저 빠른 버튼으로 끕니다
            pg.click('#liveTrackBtnQ')
            pg.wait_for_timeout(200)
            i0 = track_ui(pg)
        pg.click('#liveTrackBtnQ')
        pg.wait_for_timeout(150)
        st = pg.evaluate("() => window.LiveSky.state()")
        # 센서 표본을 넣어 '센서 값을 받지 못했습니다' 타임아웃(2.4초)을 피합니다.
        pg.evaluate("([a, b]) => window.__turn(a, b, 20)", [st['az'], max(-60, min(70, st['alt']))])
        i1 = track_ui(pg)
        pg.evaluate("() => document.querySelectorAll('.toast').forEach(t => t.classList.remove('show'))")
        pg.wait_for_timeout(120)
        pg.screenshot(path=str(OUT / 'guide-track-on-390.png'))
        pg.wait_for_timeout(200)
        pg.click('#liveToolsBtn')
        pg.wait_for_timeout(300)
        pg.click('#liveSensorBtn')
        pg.wait_for_timeout(200)
        i2 = track_ui(pg)
        pg.evaluate("() => { const b = document.getElementById('liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(250)
        report['I'] = {'처음': i0, '빠른 버튼으로 켼': i1, '⚙ 조작 버튼으로 끔': i2}
        ok_i = (i0['sensor'] is False and i0['q'] == 'false' and i1['sensor'] is True
                and i1['q'] == 'true' and i1['p'] == 'true' and i1['qOn'] is True
                and '끄기' in (i1['qLabel'] or '') and i1['chip'] != i0['chip']
                and i2['sensor'] is False and i2['q'] == 'false' and i2['p'] == 'false'
                and i2['qOn'] is False)
        mark('I 빠른 트래킹 토글', ok_i,
             '빠른 버튼 %s → %s(패널 %s, %s) → 패널 버튼 %s(빠른 %s)'
             % (i0['q'], i1['q'], i1['p'], i1['chip'], i2['q'], i2['p']))

        # --------------------------------------------------- H 레이아웃(320·390·1280)
        def layout_pass(pg_, label, red=False, offset=65):
            # 잠금 목표를 하나 되살리고(금성), 시야를 그 반대쪽으로 돌려 유도등 상태로 잁니다
            pg_.evaluate("() => window.__views.go('live')")
            pg_.wait_for_timeout(200)
            pg_.evaluate("() => { if (window.OneulBam && window.OneulBam.aimAt) window.OneulBam.aimAt('planet', 'venus'); }")
            pg_.wait_for_timeout(350)
            pg_.evaluate("() => document.querySelectorAll('.toast').forEach(t => t.classList.remove('show'))")
            if red:
                pg_.evaluate("() => document.body.classList.add('red')")
            t = pg_.evaluate("() => window.LiveSky.aimState()")
            # 목표를 시야 밖으로 밀어 유도등을 띄운 상태에서 잰다
            pg_.evaluate("([a, b]) => { const L = window.LiveSky; L.setView(a, b, 65); }",
                         [t['az'] + offset, max(-50, min(70, t['alt']))])
            tick(pg_)
            d_ = dom(pg_)
            stage = d_['stage']
            rowinfo = pg_.evaluate("""() => {
              const row = document.querySelector('.live-quick');
              if (!row) return null;
              const r = row.getBoundingClientRect();
              const btns = [...row.querySelectorAll('button')].filter(b => b.offsetParent !== null);
              return { h: r.height, w: r.width, n: btns.length,
                       track: !!document.getElementById('liveTrackBtnQ') };
            }""")
            checks = {
                '가로 넘침': d_['overflow'],
                '유도등 표시': d_['beacon']['shown'],
                '유도등 안': inside(d_['beacon'], stage),
                '알약 안': inside(d_['pill'], stage),
                '안내 바 안': inside(d_['bar'], stage),
                'HUD 겹침': overlap(d_['beacon'], d_['hud']) + overlap(d_['pill'], d_['hud'])
                + overlap(d_['bar'], d_['hud']),
                '버튼 겹침': overlap(d_['beacon'], d_['quick']) + overlap(d_['pill'], d_['quick'])
                + overlap(d_['beacon'], d_['zoom']) + overlap(d_['pill'], d_['zoom']),
                '빠른 줄 높이': (rowinfo or {}).get('h'),
                '빠른 줄 버튼': (rowinfo or {}).get('n'),
                '중앙카드 겹침': overlap(d_['quick'], d_['center']) + overlap(d_['quick'], d_['zoom']),
            }
            ok_ = (checks['가로 넘침'] == 0 and checks['유도등 표시'] and checks['유도등 안'] and checks['알약 안']
                   and checks['안내 바 안'] and checks['HUD 겹침'] == 0 and checks['버튼 겹침'] == 0
                   and checks['중앙카드 겹침'] == 0 and (checks['빠른 줄 높이'] or 0) <= 44
                   and (checks['빠른 줄 버튼'] or 0) >= 4 and (rowinfo or {}).get('track'))
            report['H-' + label] = checks
            print('  H %s: 넘침 %dpx · 유도등 %s · 알약 %s · 바 %s · HUD 겹침 %s · 버튼 겹침 %s · 빠른 줄 %spx/%s개 · 카드 겹침 %s'
                  % (label, checks['가로 넘침'], checks['유도등 안'], checks['알약 안'],
                     checks['안내 바 안'], checks['HUD 겹침'], checks['버튼 겹침'],
                     checks['빠른 줄 높이'], checks['빠른 줄 버튼'], checks['중앙카드 겹침']),
                  'OK' if ok_ else 'FAIL', flush=True)
            if red:
                pg_.evaluate("() => document.body.classList.remove('red')")
            return ok_

        ok = layout_pass(pg, '390') and ok
        pg.screenshot(path=str(OUT / 'guide-red-390.png')) if False else None

        # 320px — 같은 모바일 판을 좁은 화면으로
        pg.set_viewport_size({'width': 320, 'height': 720})
        pg.wait_for_timeout(500)
        ok = layout_pass(pg, '320') and ok
        pg.screenshot(path=str(OUT / 'guide-320.png'))
        # 레드라이트
        pg.evaluate("() => document.body.classList.add('red')")
        pg.evaluate("() => window.LiveSky.aimTick()")
        pg.wait_for_timeout(250)
        ok = layout_pass(pg, '320-red', red=True) and ok
        pg.evaluate("() => document.body.classList.remove('red')")
        # 가로모드(844×390)
        pg.set_viewport_size({'width': 844, 'height': 390})
        pg.wait_for_timeout(600)
        ok = layout_pass(pg, '844x390', offset=130) and ok
        pg.screenshot(path=str(OUT / 'guide-844x390.png'))
        ctx.close()

        # --------------------------------------------------------- 데스크톱 1280px
        dctx, dpg = new_page('desktop', 1280, 900)
        dpg.evaluate("() => window.__views.go('catalog')")
        dpg.wait_for_selector('#catalogGrid .obj-card .aim-btn[data-aim]', timeout=8000)
        dpg.click('#catalogGrid .obj-card .aim-btn[data-aim]')
        dpg.wait_for_timeout(800)
        dt = tick(dpg)
        d = dom(dpg)
        report['H-1280'] = {'aim': dt['name'], 'overflow': d['overflow'],
                            'beacon': d['beacon']['shown'], 'bar': d['barState']}
        # 넓은 무대·낮은 고도에서는 방위 70° 차가 실제 각거리로는 40°대로 줄어 목표가
        # 화면 가장자리 안에 남습니다(원근 투영). 목표가 확실히 시야 밖(≈70°)이 되도록
        # 방위 차를 고도 cos 로 나눠 잡습니다 — 시각에 따라 목표 고도가 달라져도 같습니다.
        import math as _m
        off = 70.0 / max(0.30, _m.cos(_m.radians(max(-80.0, min(80.0, dt['alt'])))))
        dpg.evaluate("([a, b]) => window.LiveSky.setView(a, b, 65)",
                     [dt['az'] + off, max(-50, min(70, dt['alt']))])
        dt2 = tick(dpg)
        d = dom(dpg)
        report['H-1280']['off_deg'] = round(dt2['angDist'], 1) if dt2['angDist'] is not None else None
        hit = overlap(d['beacon'], d['hud']) + overlap(d['pill'], d['hud']) + overlap(d['beacon'], d['quick'])
        ok_d = (d['overflow'] == 0 and d['beacon']['shown'] and hit == 0 and inside(d['beacon'], d['stage']))
        print('  H 1280: 넘침 %dpx · 시야 밖 %s° · 유도등 표시 %s · HUD·버튼 겹침 %s'
              % (d['overflow'], report['H-1280']['off_deg'], d['beacon']['shown'], hit),
              'OK' if ok_d else 'FAIL', flush=True)
        ok = ok_d and ok
        dpg.screenshot(path=str(OUT / 'guide-1280.png'))
        dctx.close()

        # ------------------------------------------- 단일 파일판(별너울지도.html)
        sctx, spg = new_page('mobile', file=urllib.parse.quote('별너울지도.html'))
        spg.evaluate("() => window.__views.go('catalog')")
        spg.wait_for_selector('#catalogGrid .obj-card .aim-btn[data-aim]', timeout=8000)
        spg.click('#catalogGrid .obj-card .aim-btn[data-aim]')
        spg.wait_for_timeout(800)
        st = tick(spg)
        spg.evaluate("([a, b]) => window.LiveSky.setView(a, b, 70)",
                     [st['az'] + 75, max(-50, min(70, st['alt']))])
        tick(spg)
        sd = dom(spg)
        ok_s = (st['on'] and sd['beacon']['shown'] and sd['overflow'] == 0 and sd['wrap']['shown'])
        report['단일파일'] = {'aim': st['name'], 'beacon': sd['beacon']['shown'], 'overflow': sd['overflow'],
                         'bar': sd['barState']}
        print('  단일 파일판: 목표 %s · 유도등 %s · 넘침 %dpx · 안내 "%s"'
              % (st['name'], sd['beacon']['shown'], sd['overflow'], sd['barState']),
              'OK' if ok_s else 'FAIL', flush=True)
        ok = ok_s and ok
        spg.screenshot(path=str(OUT / 'guide-single-390.png'))
        sctx.close()
        b.close()

    if srv:
        srv.shutdown()
    if errs:
        print('콘솔 오류:', errs[:6])
        ok = False
    else:
        print('콘솔 오류 0건')
    pathlib.Path('/workspace/work/guide/last.json').parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path('/workspace/work/guide/last.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('결과:', 'ALL OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
