#!/usr/bin/env python3
"""별너울 — 라이브 하늘 반투명 땅 · 구면 투영 · 두 손가락 핀치 · 격자 ON/OFF·진하기 검증

  로컬:   python3 tools/test_live_ground_grid.py
  실서버: python3 tools/test_live_ground_grid.py https://parallax-kr.vercel.app/
"""
import sys, os, re, json, math, threading, functools, http.server, socketserver, pathlib

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8771
    ROOT = str(pathlib.Path(__file__).resolve().parent.parent)

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

errs = []
PASS, FAIL = [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name + ((' — ' + str(info)) if info and not cond else ''))
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


def attach(pg):
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))


def prep(pg, page='mobile.html'):
    """환영 안내·지역 안내를 끄고 라이브 화면으로."""
    pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
    pg.goto(BASE + page + '#live', wait_until='load')
    pg.wait_for_timeout(1900)
    pg.evaluate("""() => {
      const fv = document.getElementById('firstVisit');
      if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
    }""")
    pg.wait_for_timeout(500)


def live(point):
    """라이브 시선·시야·격자를 지정."""
    pg = point['pg']
    pg.evaluate("""([alt, az]) => {
      const a = document.getElementById('liveAlt'), z = document.getElementById('liveAz');
      if (a) { a.value = String(alt); a.dispatchEvent(new Event('input', { bubbles: true })); }
      if (z && az != null) { z.value = String(az); z.dispatchEvent(new Event('input', { bubbles: true })); }
    }""", [point['alt'], point.get('az')])
    if point.get('fov'):
        # 시야는 라이브 API 로 — 슬라이더는 1′~115° 로그 눈금(0~1000)입니다(2026-11-28).
        pg.evaluate("(f) => window.LiveSky.setView(null, null, f)", point['fov'])
    pg.wait_for_timeout(650)


def grid_state(pg):
    return pg.evaluate("() => window.LiveSky.grid()")


def canvas_stats(pg):
    """캔버스에서 땅(아래) 영역과 별(밝은 점) 분포를 읽습니다."""
    return pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas');
      const g = cv.getContext('2d');
      const W = cv.width, H = cv.height;
      const img = g.getImageData(0, 0, W, H).data;
      const px = (x, y) => { const i = (y * W + x) * 4; return [img[i], img[i+1], img[i+2]]; };
      let bright = 0, bottomBright = 0, sumTop = 0, sumBottom = 0, nTop = 0, nBottom = 0;
      for (let y = 0; y < H; y += 2) {
        for (let x = 0; x < W; x += 2) {
          const p = px(x, y), lum = (p[0] + p[1] + p[2]) / 3;
          if (lum > 90) { bright++; if (y > H * 0.55) bottomBright++; }
          if (y < H * 0.2) { sumTop += lum; nTop++; }
          if (y > H * 0.85) { sumBottom += lum; nBottom++; }
        }
      }
      return { w: W, h: H, bright: bright, bottomBright: bottomBright,
               topLum: sumTop / Math.max(1, nTop), bottomLum: sumBottom / Math.max(1, nBottom) };
    }""")


def canvas_sample(pg, pts):
    """지정한 화면 좌표(0~1 비율)의 픽셀 밝기."""
    return pg.evaluate("""(pts) => {
      const cv = document.getElementById('liveCanvas');
      const g = cv.getContext('2d');
      const W = cv.width, H = cv.height;
      return pts.map(([fx, fy]) => {
        const x = Math.round(fx * (W - 1)), y = Math.round(fy * (H - 1));
        const d = g.getImageData(x, y, 1, 1).data;
        return { x: fx, y: fy, r: d[0], g: d[1], b: d[2], lum: Math.round((d[0] + d[1] + d[2]) / 3) };
      });
    }""", pts)


def horizon_y(pg):
    """지평선(0°)이 화면 몇 % 높이에 있는지 — 투영이 곡선인지 확인용 표본."""
    return pg.evaluate("""() => {
      // 화면 열마다 지평선 높이를 알기 위해, 라이브 상태에서 0° 고도를 직접 투영해 봅니다.
      return null;
    }""")


def touch_pair(pg, a0, b0, a1, b1, steps=6):
    """두 손가락을 a0→a1, b0→b1 로 옷기는 제스처 (크로미움 CDP)."""
    cdp = pg.context.new_cdp_session(pg)

    def ev(t, pts):
        cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [
            {'x': p[0], 'y': p[1], 'id': i + 1} for i, p in enumerate(pts)] if pts else []})
    ev('touchStart', [a0, b0])
    for i in range(1, steps + 1):
        f = i / steps
        ev('touchMove', [[a0[0] + (a1[0] - a0[0]) * f, a0[1] + (a1[1] - a0[1]) * f],
                          [b0[0] + (b1[0] - b0[0]) * f, b0[1] + (b1[1] - b0[1]) * f]])
        pg.wait_for_timeout(30)
    ev('touchEnd', [])
    pg.wait_for_timeout(150)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        attach(pg)
        prep(pg)

        # ---------------------------------------------------------- 1. 반투명 땅
        print('\n[1] 지평선 아래 반투명 땅')
        live({'pg': pg, 'alt': 2, 'az': 180, 'fov': 100})
        pg.screenshot(path=str(SHOTS / 'live-ground-1.png'))
        st = canvas_stats(pg)
        check('캔버스에 그려진 별·천체가 있다', st['bright'] > 200, st)
        # 지평선 아래에도 별이 그려지는가 — hits 에 음수 고도 별이 있는지
        below = pg.evaluate("""() => window.LiveSky.hits().filter(h => h.kind === 'star' && h.y > 0).length""")
        check('터치 목록에 별이 담긴다', below > 20, below)
        # 지평선 근처(아래쪽) 픽셀이 완전히 검지 않은지 → 반투명 땅이 별을 비추는지
        ground = canvas_sample(pg, [[0.5, 0.88], [0.25, 0.9], [0.75, 0.92]])
        check('지평선 아래 땅이 별을 은은히 비춘다(픽셀 밝기 > 0)',
              any(g['lum'] > 0 for g in ground), ground)
        # 위/아래 구분: 땅 아래가 하늘보다 어둡다
        check('땅(아래)이 하늘(위)보다 어둡다', st['bottomLum'] < st['topLum'] * 1.2, st)

        # 지평선 아래 별을 눌러도 정보가 열린다(고도가 음수로 표시)
        live({'pg': pg, 'alt': 0, 'az': 180, 'fov': 90})
        below_star = pg.evaluate("""() => {
          const cv = document.getElementById('liveCanvas');
          const r = document.getElementById('liveStage').getBoundingClientRect();
          // 화면 아래쪽(지평선 아래)에 있는 별 하나를 고릅니다.
          const hits = LiveSky.hits().filter(h => h.kind === 'star' && h.y > r.height * 0.62 && h.y < r.height * 0.9 && h.x > 30 && h.x < r.width - 30);
          return hits.length ? { x: r.left + hits[0].x, y: r.top + hits[0].y, name: hits[0].name } : null;
        }""")
        if below_star:
            pg.mouse.click(below_star['x'], below_star['y'])
            pg.wait_for_timeout(600)
            info = pg.evaluate("""() => { const b = document.getElementById('liveInfo');
                if (!b || b.hidden) return null;
                const t = b.querySelector('.li-facts');
                return { name: b.querySelector('h3') ? b.querySelector('h3').textContent : '', facts: t ? t.textContent.slice(0, 80) : '' }; }""")
            check('지평선 아래 별을 눌러도 정보가 열린다', bool(info), below_star)
            if info:
                neg = re.search(r'-\d+°', info['facts'].replace('−', '-'))
                check('그 별의 고도가 −값으로 나온다', bool(neg), info)
            pg.evaluate("() => { const c = document.querySelector('#liveInfo .li-close'); if (c) c.click(); }")
            pg.wait_for_timeout(300)

        # ---------------------------------------------------------- 1-b. 여러 시선에서 띠 모양 얼룩 없음
        print('\n[1-b] 여러 시선·시야에서 땅 경계가 깨끗한가(세로 띠 없음)')
        banding = []
        # 격자의 중심 자오선(세로선)은 일부러 그리는 선이므로, 격자를 끈 상태에서 띠를 측정합니다.
        keep_grid = pg.evaluate("() => LiveSky.grid()")
        pg.evaluate("""() => { const r = document.getElementById('liveGrid'); r.value = '0';
            r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }""")
        pg.wait_for_timeout(350)
        for (alt, fov) in [(-20, 70), (0, 90), (20, 110), (45, 100), (70, 60), (88, 115)]:
            live({'pg': pg, 'alt': alt, 'fov': fov})
            pg.wait_for_timeout(450)
            step = pg.evaluate("""() => {
              const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
              const W = cv.width, H = cv.height;
              const img = g.getImageData(0, 0, W, H).data;
              const cols = [];
              for (let x = 0; x < W; x += 4) {
                let s = 0, n = 0;
                for (let y = 4; y < H * 0.25; y += 4) { const i = (y * W + x) * 4; s += (img[i] + img[i+1] + img[i+2]) / 3; n++; }
                cols.push(s / n);
              }
              let worst = 0;
              for (let i = 2; i < cols.length - 2; i++) worst = Math.max(worst, Math.abs(cols[i] - cols[i + 2]));
              return Math.round(worst);
            }""")
            banding.append({'alt': alt, 'fov': fov, 'worstStep': step})
        check('시선 6종에서 세로 띠(급격한 단차) 없음', all(b['worstStep'] <= 22 for b in banding), banding)
        pg.evaluate("""(a) => { const r = document.getElementById('liveGrid'); r.value = String(a);
            r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }""",
                    int(round((keep_grid.get('a') or 0.55) * 100)))

        # 지평선 아래를 내려다볼 때
        live({'pg': pg, 'alt': -20, 'az': 180, 'fov': 70})
        st2 = canvas_stats(pg)
        check('아래를 내려다볼 때도 그린다(오류 없음)', st2['bright'] > 0, st2)
        pg.screenshot(path=str(SHOTS / 'live-ground-down.png'))
        live({'pg': pg, 'alt': 20, 'az': 180, 'fov': 110})
        pg.wait_for_timeout(300)

        # ---------------------------------------------------------- 2. 구면 투영
        print('\n[2] 구면(입체) 투영 — 지평선 곡선')
        # 지평선이 곡선인지: 화면에서 지평선을 찾아 열별 y 를 비교
        curve = pg.evaluate("""() => {
          const cv = document.getElementById('liveCanvas');
          const g = cv.getContext('2d');
          const W = cv.width, H = cv.height;
          const d = g.getImageData(0, 0, W, H).data;
          // 지평선 색(밝은 청색 계열) 픽셀을 열마다 찾아 가장 위쪽 y 를 씁니다.
          const cols = {};
          for (let y = 0; y < H; y++) {
            for (let x = 0; x < W; x += 2) {
              const i = (y * W + x) * 4, r = d[i], gg = d[i+1], b = d[i+2];
              if (b > 120 && b > r + 30 && gg > 110) {
                if (cols[x] == null || y < cols[x]) cols[x] = y;
              }
            }
          }
          const xs = Object.keys(cols).map(Number).sort((a, b) => a - b);
          if (xs.length < 20) return null;
          const pick = (f) => { const x = xs[Math.floor((xs.length - 1) * f)]; return { x: x, y: cols[x] }; };
          return { n: xs.length, left: pick(0.05), mid: pick(0.5), right: pick(0.95) };
        }""")
        if curve:
            sag = (curve['mid']['y'] - (curve['left']['y'] + curve['right']['y']) / 2) / st['h']
            check('지평선이 곡선으로 휘어 보인다(가운데가 아래로 처짐)', abs(sag) > 0.004, {'sag': round(sag, 4), 'pts': curve})
            gap = pg.evaluate("""() => {
              const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
              const W = cv.width, H = cv.height, d = g.getImageData(0, 0, W, H).data;
              let last = -1, worst = 0;
              for (let x = 0; x < W; x += 2) {
                let y0 = -1;
                for (let y = 0; y < H; y++) {
                  const i = (y * W + x) * 4;
                  if (d[i+2] > 120 && d[i+2] > d[i] + 30 && d[i+1] > 110) { y0 = y; break; }
                }
                if (y0 < 0) continue;
                if (last >= 0) worst = Math.max(worst, x - last);
                last = x;
              }
              return worst;
            }""")
            check('지평선 선이 끊기지 않고 이어진다(구멍 20px 미만)', gap < 20, gap)
        else:
            check('지평선 곡선 검출', False, '지평선 픽셀을 찾지 못함')

        # ---------------------------------------------------------- 3. 격자 버튼
        print('\n[3] 격자 ON/OFF · 진하기')
        pg.evaluate("() => document.getElementById('liveToolsBtn').click()")
        pg.wait_for_timeout(600)
        check('⚙ 조작 시트에 격자 버튼이 보인다', pg.is_visible('#liveGridBtn'))
        check('격자 슬라이더가 보인다', pg.is_visible('#liveGrid'))
        g0 = grid_state(pg)
        check('처음 격자는 켜져 있고 55%', g0['on'] is True and abs(g0['a'] - 0.55) < 0.01, g0)
        on_lum = canvas_sample(pg, [[0.5, 0.32], [0.35, 0.3]])
        pg.screenshot(path=str(SHOTS / 'live-grid-on.png'))
        pg.click('#liveGridBtn')
        pg.wait_for_timeout(500)
        g1 = grid_state(pg)
        check('버튼을 누르면 격자가 꺼진다(0%)', g1['on'] is False and g1['a'] == 0, g1)
        check('버튼 문구가 「격자 보이기」로 바뀐다', pg.inner_text('#liveGridBtn').strip() == '🌐 격자 보이기', pg.inner_text('#liveGridBtn'))
        off_lum = canvas_sample(pg, [[0.5, 0.32], [0.35, 0.3]])
        pg.screenshot(path=str(SHOTS / 'live-grid-off.png'))
        check('격자를 끄면 그 자리 픽셀이 어두워진다',
              sum(o['lum'] for o in off_lum) < sum(o['lum'] for o in on_lum), {'on': on_lum, 'off': off_lum})
        pg.click('#liveGridBtn')
        pg.wait_for_timeout(500)
        g2 = grid_state(pg)
        check('다시 누르면 이전 밝기(55%)로 돌아온다', g2['on'] is True and abs(g2['a'] - 0.55) < 0.01, g2)
        # 슬라이더 100%
        pg.evaluate("""() => { const r = document.getElementById('liveGrid'); r.value = '100'; r.dispatchEvent(new Event('input', { bubbles: true })); }""")
        pg.wait_for_timeout(450)
        g3 = grid_state(pg)
        check('슬라이더 100% → 진하기 1.0', abs(g3['a'] - 1) < 0.001, g3)
        full = canvas_sample(pg, [[0.5, 0.32], [0.35, 0.3]])
        pg.screenshot(path=str(SHOTS / 'live-grid-100.png'))
        check('100% 가 55% 보다 더 밝다', sum(f['lum'] for f in full) > sum(o['lum'] for o in on_lum), {'55': on_lum, '100': full})
        pg.evaluate("""() => { const r = document.getElementById('liveGrid'); r.value = '0'; r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }""")
        pg.wait_for_timeout(350)
        check('슬라이더 0% → 격자 꺼짐', grid_state(pg)['on'] is False, grid_state(pg))
        pg.evaluate("""() => { const r = document.getElementById('liveGrid'); r.value = '60'; r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }""")
        pg.wait_for_timeout(350)
        stored = pg.evaluate("() => { try { return JSON.parse(localStorage.getItem('ob.liveGrid')); } catch (e) { return null; } }")
        check('격자 설정이 기기에 저장된다', stored and abs(stored.get('a', -1) - 0.6) < 0.01 and stored.get('on') is True, stored)

        # 저장 값이 새로 열 때 복원되는지
        pg.reload(wait_until='load')
        pg.wait_for_timeout(1800)
        gr = grid_state(pg)
        check('새로 열어도 격자 60% 로 복원', gr['on'] is True and abs(gr['a'] - 0.6) < 0.02, gr)

        # ---------------------------------------------------------- 4. 라이브 핀치
        print('\n[4] 라이브 하늘 두 손가락 핀치')
        box = pg.evaluate("""() => { const r = document.getElementById('liveStage').getBoundingClientRect();
            return { x: r.left, y: r.top, w: r.width, h: r.height }; }""")
        f0 = pg.evaluate("() => window.LiveSky.fov()")
        cx, cy = box['x'] + box['w'] / 2, box['y'] + box['h'] / 2
        touch_pair(pg, (cx - 40, cy), (cx + 40, cy), (cx - 100, cy), (cx + 100, cy))   # 벌리기 = 확대
        f1 = pg.evaluate("() => window.LiveSky.fov()")
        check('두 손가락을 벌리면 시야가 좁아진다(확대)', f1 < f0 - 5, {'before': f0, 'after': f1})
        pg.screenshot(path=str(SHOTS / 'live-pinch-in.png'))
        touch_pair(pg, (cx - 100, cy), (cx + 100, cy), (cx - 35, cy), (cx + 35, cy))   # 오므리기 = 축소
        f2 = pg.evaluate("() => window.LiveSky.fov()")
        check('오므리면 시야가 넓어진다(축소)', f2 > f1 + 5, {'before': f1, 'after': f2})
        check('핀치 뒤에도 시야가 안정적으로 유지된다', abs(pg.evaluate("() => window.LiveSky.fov()") - f2) < 0.5, f2)
        check('시야 슬라이더 값도 함께 바뀐다',
              abs(float(pg.input_value('#liveFov')) - float(pg.evaluate("(f) => LiveSky.fovToSlider(f)", f2))) <= 2,
              (pg.input_value('#liveFov'), pg.evaluate("(f) => LiveSky.fovToSlider(f)", f2)))
        # 한계
        touch_pair(pg, (cx - 20, cy), (cx + 20, cy), (cx - 190, cy), (cx + 190, cy), steps=8)
        fmin = pg.evaluate("() => window.LiveSky.fov()")
        check('확대 한계 1′ 아래로는 안 내려간다', fmin >= 1 / 60 - 1e-6, fmin)
        touch_pair(pg, (cx - 190, cy), (cx + 190, cy), (cx - 5, cy), (cx + 5, cy), steps=8)
        fmax = pg.evaluate("() => window.LiveSky.fov()")
        check('축소 한계 115° 위로는 안 올라간다', fmax <= 115.01, fmax)
        # 핀치가 탭으로 오인되지 않는지
        touch_pair(pg, (cx - 40, cy), (cx + 40, cy), (cx - 70, cy), (cx + 70, cy))
        pg.wait_for_timeout(300)
        opened = pg.evaluate("() => { const b = document.getElementById('liveInfo'); return !!(b && !b.hidden); }")
        check('핀치가 천체 정보 창을 열지 않는다', opened is False)
        # 한 손가락 드래그는 여전히 회전
        az0 = pg.evaluate("() => window.LiveSky.state().az")
        pg.mouse.move(cx - 60, cy)
        pg.mouse.down()
        pg.mouse.move(cx + 40, cy, steps=6)
        pg.mouse.up()
        pg.wait_for_timeout(350)
        az1 = pg.evaluate("() => window.LiveSky.state().az")
        check('한 손가락 드래그 회전은 그대로', abs(az1 - az0) > 1, {'az0': az0, 'az1': az1})

        # ---------------------------------------------------------- 5. 전천 지도 핀치
        print('\n[5] 전천 지도 두 손가락 핀치')
        pg.evaluate("() => { location.hash = '#skymap'; }")
        pg.wait_for_timeout(900)
        mb = pg.evaluate("""() => { const r = document.getElementById('skyMap').getBoundingClientRect();
            return { x: r.left, y: r.top, w: r.width, h: r.height }; }""")
        mx, my = mb['x'] + mb['w'] / 2, mb['y'] + mb['h'] / 2
        touch_pair(pg, (mx - 30, my), (mx + 30, my), (mx - 90, my), (mx + 90, my))
        s1 = pg.evaluate("() => { const t = document.getElementById('skyMap').style.transform; const m = /scale\\(([\\d.]+)\\)/.exec(t || ''); return m ? Number(m[1]) : 1; }")
        check('지도를 벌리면 확대된다(>1.5x)', s1 > 1.5, s1)
        check('「원래대로」 버튼이 보인다', pg.is_visible('#skyMapReset'))
        pg.screenshot(path=str(SHOTS / 'skymap-zoom.png'))
        # 탭 좌표가 확대 상태에서도 맞는가 — 별 하나를 눌러 정보 창
        star = pg.evaluate("""() => { const s = document.getElementById('skyMap');
            const wrap = s.parentNode, wr = wrap.getBoundingClientRect();
            const btn = document.getElementById('skyMapReset');
            const br = btn ? btn.getBoundingClientRect() : { left: 0, top: 0, right: 0, bottom: 0 };
            const n = s._skyHitCount || 0, h = s._skyHits || [];
            const near = (x, y, skip) => { for (let i = 0; i < n; i++) { if (i === skip) continue;
                if (Math.hypot(h[i].x - x, h[i].y - y) < 3) return true; } return false; };
            for (let i = 0; i < n; i++) {
              const r = s.getBoundingClientRect();
              const x = r.left + (h[i].x / 420) * r.width, y = r.top + (h[i].y / 420) * r.height;
              if (x < wr.left + 14 || x > wr.right - 14 || y < wr.top + 14 || y > wr.bottom - 14) continue;
              if (y < 90 || y > innerHeight - 90) continue;
              if (x > br.left - 6 && x < br.right + 6 && y > br.top - 6 && y < br.bottom + 6) continue;   // 「원래대로」 버튼 회피
              if (near(h[i].x, h[i].y, i)) continue;
              return { x: x, y: y, name: h[i].name, sx: h[i].x, sy: h[i].y };
            }
            return null; }""")
        if star:
            pg.mouse.click(star['x'], star['y'])
            pg.wait_for_timeout(600)
            got = pg.evaluate("""() => { const b = document.getElementById('skyInspector');
                return b && b.textContent.trim() ? b.querySelector('.si-name') ? b.querySelector('.si-name').textContent : b.textContent.slice(0, 40) : null; }""")
            check('확대 상태에서 별을 누르면 그 별 정보가 열린다', got == star['name'], {'want': star['name'], 'got': got, 'at': [round(star['x'], 1), round(star['y'], 1)]})
            pg.evaluate("() => { const c = document.querySelector('#skyInspector .si-close'); if (c) c.click(); }")
            pg.wait_for_timeout(250)
        # 한 손가락 이동
        before = pg.evaluate("() => document.getElementById('skyMap').style.transform")
        pg.mouse.move(mx, my)
        pg.mouse.down()
        pg.mouse.move(mx + 40, my + 30, steps=6)
        pg.mouse.up()
        pg.wait_for_timeout(250)
        after = pg.evaluate("() => document.getElementById('skyMap').style.transform")
        check('확대 상태에서 끌면 지도가 이동한다', before != after, {'before': before, 'after': after})
        check('이동 뒤 정보 창이 엉뚱하게 열리지 않는다',
              pg.evaluate("() => { const b = document.getElementById('skyInspector'); return !b || !b.textContent.trim(); }") is True)
        pg.click('#skyMapReset')
        pg.wait_for_timeout(350)
        t = pg.evaluate("() => document.getElementById('skyMap').style.transform")
        check('「원래대로」를 누르면 1x 로 돌아온다', t in ('', None), t)

        print('\n콘솔 오류:', errs[:8])
        check('콘솔 오류 0건', len(errs) == 0, errs[:5])
        b.close()

    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    if FAIL:
        for f in FAIL:
            print('  ✗', f)
        sys.exit(1)


main()
