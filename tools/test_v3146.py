#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""✨ PARALLAX v3.146 — 별자리 그림을 **한 장 통째로** (조각남·이음매·미끄러짐 해결)

  남현님 실기기 제보(2026-12-12 19시)
    · 「그리고 너는 별자리를 조각내고 있어」 · 「그러지 마」
    · 「폰 화면을 움직일 때 별자리도 같이 회전해」 → ② 손 드래그 때 그림만 따로 돌아감
  v3.145 는 별자리 그림을 4×4 격자(16칸 = 32개 삼각형)로 쪼개 칸마다 그렸습니다. 카메라 뒤로
  넘어가거나 화면 밖으로 나간 칸이 통째로 빠져 그림이 사각형·삼각형 조각으로 잘려 떠다녔습니다.
  v3.146 은 격자·삼각형 클립·임시 캔버스를 걷어 내고, 그림 9점의 최소제곱 아핀 하나로
  **그림 한 장을 한 번에** 그립니다.

  A  판     — v3.146 · sw 2026-12-12.8 · 네 판 · 조각 코드(GRID·tri·artCanvas·clip) 0
  B  조각남 — 실기기 시점에서 그림마다 한 장(parts=1) · 실제 칠한 픽셀이 기대 아핀 렌더와 일치(IoU)
              · 이중 알파 이음매 없음 · 화면을 덮는 큰 그림 없음
  C  별 위  — 그림 중심·모서리가 정확 투영에 붙어 있음 · 시선 0/30/60° 이동에도 미끄러지지 않음
  D  페이드 — 경계(0.44×fov) · 가운데 또렷/가장자리 옅음 · 프레임 보간
  E  조건   — 화면 폭 360·390·1280 · 넓은 시야 140° · ON/OFF · 오류 0
  F  판 성격 — 동양 모드 숨김 · 좁은 시야(FOV 8°)에서 사라짐 · 레드라이트

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3146.py
  실서버: python3 tools/test_v3146.py https://parallax-kr.vercel.app
"""
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3146')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
CUR = 'v3.146'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)
# drawConArt 함수 본문만 떼어 냅니다(다른 화면의 같은 이름·주석에 속지 않게).
_i = _app.index('(function drawConArt() {')
_j = _app.index('})();', _i)
ART_SRC = _app[_i:_j]


def mock_weather(route, req):
    """Open-Meteo — 그날 밤 구름 12% · 강수 0 (화면 숫자를 고정)."""
    u = urllib.parse.urlparse(req.url)
    q = urllib.parse.parse_qs(u.query)
    lats = (q.get('latitude', ['0'])[0] or '0').split(',')
    start = q.get('start_date', ['2026-12-12'])[0]
    d0 = dt.date.fromisoformat(start)
    rows = []
    for i in range(len(lats)):
        times, cc, pp, pm = [], [], [], []
        for d in range(2):
            day = (d0 + dt.timedelta(days=d)).isoformat()
            for h in range(24):
                times.append('%sT%02d:00' % (day, h))
                cc.append(12)
                pp.append(2)
                pm.append(0)
        rows.append({'latitude': float(lats[i]), 'longitude': 0, 'timezone': 'Asia/Seoul',
                     'hourly': {'time': times, 'cloud_cover': cc,
                                'precipitation_probability': pp, 'precipitation': pm}})
    route.fulfill(status=200, content_type='application/json',
                  body=json.dumps(rows[0] if len(rows) == 1 else rows))


def open_page(br, base, hash_='#live', viewport=(390, 844), mobile=True, art=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block',
                         device_scale_factor=2 if mobile else 1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0');"
                        + (" localStorage.setItem('bw.live.conArt','1');" if art else " localStorage.setItem('bw.live.conArt','0');")
                        + " } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.route('https://api.open-meteo.com/**', mock_weather)
    pg.goto(base + '/' + ('mobile.html' if mobile else 'desktop.html') + hash_, wait_until='load')
    pg.wait_for_timeout(3000)
    pg.evaluate("""() => { const f=document.getElementById('firstVisit'); if (f) f.hidden=true;
        const t=document.getElementById('toast'); if (t) t.classList.remove('active');
        const s=document.getElementById('bwSplash'); if (s) s.remove(); }""")
    pg.wait_for_timeout(200)
    return ctx, pg, errs


def fixed_sky(pg, date='2026-12-12', clock='18:30', az=94, alt=53, fov=70):
    """시간·시선 고정 — 실기기 사진(IMG_2929)과 같은 하늘."""
    pg.evaluate("() => OneulBam.setViewDate('%s','%s')" % (date, clock))
    pg.wait_for_timeout(350)
    pg.evaluate("() => { if (window.__views) window.__views.go('live'); }")
    pg.wait_for_timeout(700)
    pg.evaluate("() => ConArt.set(true)")
    pg.wait_for_timeout(2400)
    pg.evaluate("() => LiveSky.setView(%s, %s, %s, 0)" % (az, alt, fov))
    pg.wait_for_timeout(1000)


# ------------------------------------------------------------------ A 판
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    ok('A1 app.js APP_PATCH ≥ 56 → v3.146 이상', bool(m) and int(m.group(1) or 0) >= 56,
       {'patch': m.group(1) if m else None})
    ok('A2 sw.js VERSION ≥ 2026-12-12.8', SW_VER.startswith('2026-12-12.') and int(SW_VER.split('.')[-1]) >= 8,
       {'ver': SW_VER})
    pages = {}
    for n in ('index', 'mobile', 'desktop', '패럴랙스지도'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    bad = [k for k, v in pages.items() if not re.search(r'PARALLAX v3\.(14[6-9]|1[5-9]\d)', v)]
    ok('A3 네 판 모두 PARALLAX v3.146', not bad, {'빠짐': bad})
    ok('A4 격자 분할 코드가 사라짐 — GRID·tri()·artCanvas 호출 없음',
       'const GRID' not in ART_SRC and 'function tri(' not in ART_SRC and 'artCanvas(' not in ART_SRC,
       {'GRID': 'const GRID' in ART_SRC, 'tri': 'function tri(' in ART_SRC,
        'artCanvas': 'artCanvas(' in ART_SRC})
    ok('A5 클립(clip)을 쓰지 않음 — 클립 버그 원천 제거',
       'clip(' not in ART_SRC, {'clip': 'clip(' in ART_SRC})
    ok('A6 한 장 그리기 — ctx.drawImage 한 번 + ctx.setTransform 한 번',
       ART_SRC.count('ctx.drawImage(') == 1 and ART_SRC.count('ctx.setTransform(') == 1,
       {'drawImage': ART_SRC.count('ctx.drawImage('), 'setTransform': ART_SRC.count('ctx.setTransform(')})
    ok('A7 경계 클리핑 없는 투영 projectVecRaw — den >= 0.12 만 확인',
       'function projectVecRaw(' in _app and 'den < 0.12' in _app and
       'live.projectVecRaw = projectVecRaw' in _app and 'screenOfRaw' in _app, {})
    ok('A8 아핀은 9점 최소제곱(3×3 격자) — 3점 보간이 아님',
       'FR = [0, 0.5, 1]' in ART_SRC and '(4 / 9) * sx' in ART_SRC, {})
    ok('A9 안전 장치 — 화면 밖 skip · 투영 폭발(화면 60배) skip',
       '화면 밖' in ART_SRC and 'Math.max(W, H) * 60' in ART_SRC, {})
    ok('A10 README 에 v3.146 절', '「v3.146」' in _readme, {})
    ok('A11 공지사항(data-notices.js)에 v3.146 항목', 'v3.146' in _noti, {'n': _noti.count('v3.146')})
    ok('A12 사용 설명서에 「그림은 한 장으로」 안내', '한 장' in _home, {})


# ------------------------------------------------------------------ B 조각남
# 한 별자리만 켜 놓고(ConArt.item 을 가로챔) ON/OFF 두 프레임을 찍어
# ① 실제로 칠해진 픽셀 마스크 ② 기대 아핀 렌더 마스크 를 비교합니다.
ISO = """([abbr, az, alt, fov]) => {
  const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  const orig = ConArt.item;
  ConArt.item = function (a) { return a === abbr ? orig.call(ConArt, a) : null; };
  ConArt.set(true);
  LiveSky.setView(az, alt, fov, 0); LiveSky.setView(az, alt, fov, 0);
  const info = (LiveSky.labelGuard().art || []).filter(a => a.abbr === abbr)[0] || null;
  const A = g.getImageData(0, 0, W, H).data;
  const acopy = new Uint8ClampedArray(A);
  ConArt.set(false); LiveSky.setView(az, alt, fov, 0);
  const B = g.getImageData(0, 0, W, H).data;
  ConArt.set(true); ConArt.item = orig;
  LiveSky.setView(az, alt, fov, 0);
  if (!info) return { abbr: abbr, drawn: false };

  /* ② 기대 마스크 — 보고된 아핀으로 그림 한 장을 알파 1 로 그린 사본 */
  const it = ConArt.item(abbr), img = ConArt.image(abbr);
  const aff2 = ConArt.affine(it);
  const w = it.w || img.naturalWidth, h = it.h || img.naturalHeight;
  const exp = document.createElement('canvas');
  exp.width = W; exp.height = H;
  const eg = exp.getContext('2d');
  const a6 = info.affine;
  const sc = cv.width / (cv.clientWidth || cv.width);   // 장치 픽셀 / CSS 픽셀
  eg.setTransform(a6[0] * sc, a6[1] * sc, a6[2] * sc, a6[3] * sc, a6[4] * sc, a6[5] * sc);
  eg.drawImage(img, 0, 0, w, h);
  const E = eg.getImageData(0, 0, W, H).data;

  let inter = 0, uni = 0, act = 0, expN = 0;
  const ratios = [];
  for (let i = 0; i < A.length; i += 4) {
    const delta = Math.abs(acopy[i] - B[i]) + Math.abs(acopy[i + 1] - B[i + 1]) + Math.abs(acopy[i + 2] - B[i + 2]);
    const ea = E[i + 3];
    const isA = delta > 4, isE = ea > 6;
    if (isA) act++;
    if (isE) expN++;
    if (isA && isE) inter++;
    if (isA || isE) uni++;
    if (isE && ea > 60) {
      ratios.push(delta / ea);
    }
  }
  /* ③ 독립 확인 — 그림에서 가장 진한 픽셀 몇 개가 '정확 투영' 위치에 실제로 칠해졌는지.
     (기대 렌더가 아니라 ConArt.pixelSky → LiveSky.screenOfRaw 로 따로 계산합니다.) */
  let hits = 0, tries = 0, misses = [];
  const src = document.createElement('canvas');
  src.width = w; src.height = h;
  const sg = src.getContext('2d');
  sg.drawImage(img, 0, 0, w, h);
  for (let gy = 1; gy < 13; gy++) {
    for (let gx = 1; gx < 13; gx++) {
      const px = Math.round(w * gx / 13), py = Math.round(h * gy / 13);
      const a0 = sg.getImageData(px, py, 1, 1).data[3];      // 그 자리 그림 알파
      if (a0 < 120) continue;
      const sk = ConArt.pixelSky(it, aff2, px, py);
      const sp2 = LiveSky.screenOfRaw(sk.ra / 15, sk.dec);
      if (!sp2) continue;
      const dx = Math.round(sp2.x * sc), dy = Math.round(sp2.y * sc);
      if (dx < 0 || dy < 0 || dx >= W || dy >= H) continue;
      tries++;
      let ok = false;
      for (let oy = -3; oy <= 3 && !ok; oy++) {
        for (let ox = -3; ox <= 3 && !ok; ox++) {
          const X = Math.min(W - 1, Math.max(0, dx + ox)), Y = Math.min(H - 1, Math.max(0, dy + oy));
          const i2 = (Y * W + X) * 4;
          const dl = Math.abs(acopy[i2] - B[i2]) + Math.abs(acopy[i2 + 1] - B[i2 + 1]) + Math.abs(acopy[i2 + 2] - B[i2 + 2]);
          if (dl > 4) ok = true;
        }
      }
      if (ok) hits++; else misses.push([px, py, dx, dy]);
    }
  }
  ratios.sort((x, y) => x - y);
  const med = ratios.length ? ratios[Math.floor(ratios.length / 2)] : 0;
  const hi = ratios.length ? ratios[Math.floor(ratios.length * 0.999)] : 0;
  return {
    abbr: abbr, drawn: true, parts: info.parts, alpha: info.alpha, fitMax: info.fitMax,
    box: info.box, ang: info.ang, fade: info.fade,
    actual: act, expected: expN,
    iou: uni ? Math.round((inter / uni) * 10000) / 10000 : 0,
    cover: expN ? Math.round((inter / expN) * 10000) / 10000 : 0,
    ratioMed: Math.round(med * 1000) / 1000,
    ratioP999: Math.round(hi * 1000) / 1000,
    ratioMax: Math.round((hi / (med || 1)) * 100) / 100,
    probes: tries, probeHits: hits, misses: misses.slice(0, 4)
  };
}"""

ART_READ = """() => (LiveSky.labelGuard().art || []).map(a => ({
  abbr: a.abbr, ang: a.ang, fade: a.fade, target: a.target, alpha: a.alpha, parts: a.parts,
  fitMax: a.fitMax, box: a.box, center: a.center, corners: a.corners,
  dCenter: (function () {
    if (!a.center) return null;
    const it = ConArt.item(a.abbr), w = it.w || 320, h = it.h || 320;
    const sk = ConArt.pixelSky(it, ConArt.affine(it), w / 2, h / 2);
    const p = LiveSky.screenOfRaw(sk.ra / 15, sk.dec);
    return p ? Math.round(Math.max(Math.abs(a.center[0] - p.x), Math.abs(a.center[1] - p.y)) * 10) / 10 : null;
  })(),
  dCorner: (function () {
    const it = ConArt.item(a.abbr), w = it.w || 320, h = it.h || 320;
    let worst = 0;
    [[0, 0], [w, 0], [w, h], [0, h]].forEach(function (q, i) {
      if (!a.corners || !a.corners[i]) return;
      const sk = ConArt.pixelSky(it, ConArt.affine(it), q[0], q[1]);
      const p = LiveSky.screenOfRaw(sk.ra / 15, sk.dec);
      if (!p) return;
      worst = Math.max(worst, Math.abs(a.corners[i][0] - p.x), Math.abs(a.corners[i][1] - p.y));
    });
    return Math.round(worst * 10) / 10;
  })()
}))"""


def section_shape(br, base):
    """조각남 — 실기기 시점에서 그림이 한 장으로, 기대 렌더와 같게 칠해지는지."""
    ctx, pg, errs = open_page(br, base)
    fixed_sky(pg)
    arts = pg.evaluate(ART_READ)
    ok('B1 IMG_2929 시점(방위 94°·고도 53°·FOV 70°)에서 그림이 그려짐', len(arts) >= 3,
       [(a['abbr'], a['ang']) for a in arts])
    ok('B2 모든 그림이 한 장(parts = 1) — 격자 조각 없음', all(a['parts'] == 1 for a in arts),
       [(a['abbr'], a['parts']) for a in arts])
    ok('B3 그린 그림이 모두 시야 0.44×FOV(30.8°) 안', all(a['ang'] <= 70 * 0.44 + 0.6 for a in arts),
       [(a['abbr'], a['ang']) for a in arts])
    boxes = [(a['abbr'], a['box']) for a in arts]
    ok('B4 변환이 폭발한 그림 없음 — 상자가 화면의 60배(가로·세로) 이하',
       all(max(b[2], b[3]) <= max(390, 844) * 60 for _, b in boxes), boxes)
    pg.screenshot(path=str(SHOT / 'p390_conart_e53.png'))

    # 그림 하나씩 — 실제로 칠한 픽셀 vs 기대 아핀 렌더
    #   (아주 옅은 그림 alpha 0.03 미만은 캔버스 차이가 1~2단계라 픽셀 비교에서 뺍니다)
    targets = [a['abbr'] for a in arts if a['alpha'] >= 0.03][:4]
    rows = [pg.evaluate(ISO, [abbr, 94, 53, 70]) for abbr in targets]
    drawn = [r for r in rows if r.get('drawn')]
    ok('B5 픽셀 검사용으로 개별 그림을 칠할 수 있음', len(drawn) >= 3, [r['abbr'] for r in drawn])
    ok('B6 실제로 칠해진 픽셀이 기대 아핀 렌더와 일치(IoU 0.95 이상) — 조각·누락 없음',
       all(r['iou'] >= 0.95 for r in drawn) and bool(drawn),
       [(r['abbr'], r['iou'], r['actual'], r['expected']) for r in drawn])
    ok('B7 기대 영역의 97% 이상이 실제로 칠해짐(칸이 빠지지 않음)',
       all(r['cover'] >= 0.97 for r in drawn), [(r['abbr'], r['cover']) for r in drawn])
    ok('B8 이중 알파 이음매 없음 — 실제/기대 밝기 비의 99.9%가 중앙값의 1.3배 이하',
       all(r['ratioMax'] <= 1.3 for r in drawn),
       [(r['abbr'], r['ratioMed'], r['ratioP999'], r['ratioMax']) for r in drawn])
    # 독립 확인 — 그림의 진한 픽셀이 '정확 투영' 자리에 실제로 칠해졌는지(캔버스 행렬 순서 사고 재발 방지)
    probed = [r for r in drawn if r['probes'] >= 3]
    ok('B10 그림 픽셀이 정확 투영 위치에 칠해짐(표본 90% 이상)',
       len(probed) >= 2 and all(r['probeHits'] >= r['probes'] * 0.9 for r in probed),
       [(r['abbr'], r['probeHits'], r['probes'], r.get('misses')) for r in drawn])
    pg.evaluate("() => ConArt.set(true)")
    pg.wait_for_timeout(700)
    ok('B9 별자리 그림 중 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


# ------------------------------------------------------------------ C 별 위 고정
def section_anchor(br, base):
    ctx, pg, errs = open_page(br, base)
    fixed_sky(pg)
    arts = pg.evaluate(ART_READ)
    dc = [(a['abbr'], a['ang'], a['dCenter']) for a in arts if a['dCenter'] is not None]
    dk = [a['dCorner'] for a in arts if a['dCorner'] is not None]
    near = [d for (_, ang, d) in dc if ang <= 70 * 0.2]
    ok('C1 시선 가까이(0.2×FOV=14° 안) 그림 중심이 정확 투영에서 5px 이내',
       bool(near) and max(near) <= 5.0, {'near': near, 'all': dc})
    ok('C1b 모든 그림 중심이 10px 이내(큰 그림의 아핀 한계 안)',
       bool(dc) and max(d for (_, _, d) in dc) <= 10.0, dc)
    ok('C2 네 모서리가 정확 투영에서 15px 이내(그림 한 장의 아핀 한계 안)',
       bool(dk) and max(dk) <= 15.0, {'worst': max(dk) if dk else None})
    ok('C3 9점 최소제곱 잔차(fitMax) 15px 이내', all(a['fitMax'] <= 15 for a in arts),
       [(a['abbr'], a['fitMax']) for a in arts])

    # 시선을 돌려도 그림이 별에서 미끄러지지 않는지
    worst, worstNear, rows = 0.0, 0.0, []
    for daz in (0, 30, 60):
        pg.evaluate("(az) => LiveSky.setView(az, 53, 70, 0)", 94 + daz)
        pg.wait_for_timeout(700)
        for a in pg.evaluate(ART_READ):
            if a['dCenter'] is not None:
                worst = max(worst, a['dCenter'])
                if a['ang'] <= 70 * 0.2:
                    worstNear = max(worstNear, a['dCenter'])
                rows.append([daz, a['abbr'], a['ang'], a['dCenter']])
    ok('C4 시선 0/30/60° 이동에도 그림 중심이 별 좌표에서 5px(가까운 그림)·10px(전체) 넘게 움직이지 않음',
       rows and worstNear <= 5.0 and worst <= 10.0,
       {'worstNear': worstNear, 'worstAll': worst, 'n': len(rows), 'rows': rows[:6]})
    ok('C5 그림이 별자리 선과 함께 움직임(이동 뒤에도 그림이 그려짐)', len(rows) >= 2, {'rows': len(rows)})

    # 실제 손 드래그(PointerEvent) 도중에도 그림이 별 위에 붙어 있는지 — 「손 드래그 때 그림만 회전」
    drag = pg.evaluate("""async () => {
      const st = document.getElementById('liveStage');
      const fire = (type, x, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
        pointerId: 91, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
        clientX: x, clientY: y, button: 0, buttons: buttons }));
      const wait = (ms) => new Promise(r => setTimeout(r, ms));
      LiveSky.cancelInertia();
      LiveSky.setView(94, 53, 70, 0);
      await wait(600);
      const before = LiveSky.state().az;
      fire('pointerdown', 250, 420, 1);
      for (let i = 1; i <= 12; i++) { await wait(16); fire('pointermove', 250 - i * 10, 420, 1); }
      await wait(40);
      const mid = LiveSky.state().az;
      const arts = (LiveSky.labelGuard().art || []).map(a => {
        const it = ConArt.item(a.abbr), w = it.w || 320, h = it.h || 320;
        const sk = ConArt.pixelSky(it, ConArt.affine(it), w / 2, h / 2);
        const p = LiveSky.screenOfRaw(sk.ra / 15, sk.dec);
        const d = (p && a.center) ? Math.max(Math.abs(a.center[0] - p.x), Math.abs(a.center[1] - p.y)) : null;
        return [a.abbr, a.ang, d === null ? null : Math.round(d * 10) / 10];
      });
      fire('pointermove', 130, 420, 1);
      fire('pointerup', 130, 420, 0);
      LiveSky.cancelInertia();
      return { moved: Math.round((mid - before) * 10) / 10, arts: arts };
    }""")
    ds = [(a, ang, d) for (a, ang, d) in drag['arts'] if d is not None]
    near_d = [d for (_, ang, d) in ds if ang <= 70 * 0.2]
    ok('C6 손 드래그 도중에도 그림 중심이 별 좌표에 붙어 있음(5px·전체 10px 이내)',
       bool(ds) and (not near_d or max(near_d) <= 5.0) and max(d for (_, _, d) in ds) <= 10.0,
       drag)
    ok('C6b 드래그로 시선이 실제로 움직였음(검사가 빈손이 아님)', abs(drag['moved']) >= 3, drag['moved'])
    ctx.close()


# ------------------------------------------------------------------ D 페이드
def section_fade(br, base):
    ctx, pg, errs = open_page(br, base)
    fixed_sky(pg)
    arts = pg.evaluate(ART_READ)
    ok('D1 페이드 경계 — 0.44×FOV(30.8°) 밖 그림은 없음',
       all(a['ang'] <= 70 * 0.44 + 0.6 for a in arts), [(a['abbr'], a['ang']) for a in arts])
    inner = [a for a in arts if a['ang'] <= 70 * 0.14 + 0.6]
    edge = [a for a in arts if a['ang'] > 70 * 0.25]
    ok('D2 중앙(≤9.8°) 그림은 또렷(alpha 0.2 이상) · 주변(>17.5°)은 옅음(alpha 0.15 미만)',
       (not inner or all(a['alpha'] >= 0.2 for a in inner)) and
       (not edge or all(a['alpha'] < 0.15 for a in edge)),
       {'inner': [(a['abbr'], a['ang'], a['alpha']) for a in inner],
        'edge': [(a['abbr'], a['ang'], a['alpha']) for a in edge]})
    # 프레임 보간 — 시선을 툭 돌렸을 때 중간값이 있음
    pg.evaluate("() => LiveSky.setView(94, 53, 70, 0)")
    pg.wait_for_timeout(900)
    before = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    pg.evaluate("() => LiveSky.setView(118, 53, 70, 0)")
    pg.wait_for_timeout(60)
    t0 = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    pg.wait_for_timeout(1000)
    t2 = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    common = [k for k in before if k in t2]
    ok('D3 시선을 돌리면 그림 밝기가 한 번에 끊기지 않고 서서히 바뀜(중간값이 있음)',
       bool(common) and any(abs(t0.get(k, -1) - before[k]) < abs(t2.get(k, -1) - before[k]) - 0.05 for k in common),
       {'before': before, 't0': t0, 't2': t2})
    ok('D4 잠시 뒤에는 목표값에 닿음(|fade-target| < 0.03)',
       bool(t2) and all(abs(a['fade'] - a['target']) < 0.03 for a in pg.evaluate(ART_READ)),
       pg.evaluate(ART_READ)[:2])
    ctx.close()


# ------------------------------------------------------------------ E 조건
def section_conditions(br, base):
    # 화면 폭 3종 — 조각남 없이 그려지는지
    for (w, h, mob, name) in [(360, 800, True, 'p360'), (390, 844, True, 'p390'), (1280, 800, False, 'd1280')]:
        ctx, pg, errs = open_page(br, base, viewport=(w, h), mobile=mob)
        fixed_sky(pg)
        arts = pg.evaluate(ART_READ)
        ok('E1 %s — 그림이 그려지고 모두 한 장(parts=1)' % name,
           len(arts) >= 1 and all(a['parts'] == 1 for a in arts), [(a['abbr'], a['parts']) for a in arts])
        ok('E2 %s — 상자가 화면의 60배(가로·세로) 이하' % name,
           all(max(a['box'][2], a['box'][3]) <= max(w, h) * 60 for a in arts),
           [(a['abbr'], a['box']) for a in arts])
        if name == 'p390':
            pg.screenshot(path=str(SHOT / 'p390_conart_e53.png'))
        ctx.close()

    # 넓은 시야 140° · 도마뱀(북서 75°)
    ctx, pg, errs = open_page(br, base)
    fixed_sky(pg)
    pg.evaluate("() => LiveSky.setView(315, 75, 70, 0)")
    pg.wait_for_timeout(1100)
    arts = pg.evaluate(ART_READ)
    ok('E3 IMG_2930 시점(방위 315°·고도 75°·FOV 70°)에서도 그림이 그려지고 한 장',
       len(arts) >= 1 and all(a['parts'] == 1 for a in arts), [(a['abbr'], a['ang']) for a in arts])
    dc = [a['dCenter'] for a in arts if a['dCenter'] is not None]
    ok('E4 그 시점에서도 중심이 3px 이내', bool(dc) and max(dc) <= 3.0, {'worst': max(dc) if dc else None})
    pg.screenshot(path=str(SHOT / 'p390_conart_nw75.png'))

    pg.evaluate("() => LiveSky.setView(180, 40, 140, 0)")
    pg.wait_for_timeout(1200)
    wide = pg.evaluate(ART_READ)
    ok('E5 넓은 시야(140°)에서도 그림이 한 장이고 변환이 폭발하지 않음',
       len(wide) >= 1 and all(a['parts'] == 1 and max(a['box'][2], a['box'][3]) <= 844 * 60 for a in wide),
       [(a['abbr'], a['box'], a['parts']) for a in wide[:6]])
    ok('E6 넓은 시야에서 그려지는 그림 수가 과하지 않음(16장 이하)', len(wide) <= 16, {'n': len(wide)})

    # ON/OFF 픽셀 차이 — 실제로 칠해짐
    pix = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
      function snap() { return g.getImageData(0, 0, cv.width, cv.height).data; }
      LiveSky.setView(94, 53, 70, 0);
      ConArt.set(true); LiveSky.setView(94, 53, 70, 0);
      const A = snap();
      ConArt.set(false); LiveSky.setView(94, 53, 70, 0);
      const B = snap();
      let n = 0;
      for (let i = 0; i < A.length; i += 4) {
        if (Math.abs(A[i]-B[i]) + Math.abs(A[i+1]-B[i+1]) + Math.abs(A[i+2]-B[i+2]) > 8) n++;
      }
      ConArt.set(true); LiveSky.setView(94, 53, 70, 0);
      return n;
    }""")
    ok('E7 그림 ON/OFF 픽셀 차이 — 캔버스에 실제로 칠해짐(2,000px 이상)', pix > 2000, {'pixels': pix})
    ok('E8 조건 검사 중 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


# ------------------------------------------------------------------ F 판 성격
def section_behavior(br, base):
    ctx, pg, errs = open_page(br, base)
    fixed_sky(pg)
    # 동양 모드 — 서양 별자리 그림은 숨김
    pg.evaluate("() => { Eastern.set(true); LiveSky.redraw(); }")
    pg.wait_for_timeout(900)
    east = pg.evaluate("() => LiveSky.east().on")
    on_arts = pg.evaluate("() => (LiveSky.labelGuard().art || []).length")
    pg.evaluate("() => { Eastern.set(false); LiveSky.redraw(); }")
    pg.wait_for_timeout(900)
    back = pg.evaluate("() => (LiveSky.labelGuard().art || []).length")
    ok('F1 동양 성좌 모드에서는 서양 별자리 그림을 숨김(서양으로 돌리면 다시 그림)',
       east and on_arts == 0 and back >= 1, {'eastOn': east, 'eastArts': on_arts, 'westArts': back})

    # 좁은 시야(FOV 8°) — artFade 가 0.14 로 줄어 거의 사라짐
    pg.evaluate("() => LiveSky.setView(94, 53, 8, 0)")
    pg.wait_for_timeout(1200)
    narrow = pg.evaluate(ART_READ)
    pg.evaluate("() => LiveSky.setView(94, 53, 70, 0)")
    pg.wait_for_timeout(1200)
    wide70 = pg.evaluate(ART_READ)
    ok('F2 FOV 8° 에서는 그림이 거의 사라짐(alpha 0.05 이하) · 70° 에서는 또렷(alpha 0.2 이상)',
       (not narrow or all(a['alpha'] <= 0.05 for a in narrow)) and
       any(a['alpha'] >= 0.2 for a in wide70),
       {'fov8': [(a['abbr'], a['alpha']) for a in narrow][:3],
        'fov70': [(a['abbr'], a['alpha']) for a in wide70][:3]})

    # 레드라이트 — 붉은 팔레트로도 한 장
    pg.evaluate("() => { document.body.classList.add('red'); LiveSky.redraw(); }")
    pg.wait_for_timeout(900)
    red = pg.evaluate(ART_READ)
    pg.evaluate("() => { document.body.classList.remove('red'); LiveSky.redraw(); }")
    pg.wait_for_timeout(400)
    ok('F3 레드라이트에서도 그림이 한 장으로 그려짐', len(red) >= 1 and all(a['parts'] == 1 for a in red),
       [(a['abbr'], a['parts']) for a in red])
    ok('F4 판 성격 검사 중 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


def main():
    print('PARALLAX v3.146 검사 — %s' % ('실서버 ' + BASE if REMOTE else '로컬'))
    section_source()
    if REMOTE:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            section_shape(br, BASE)
            section_anchor(br, BASE)
            section_fade(br, BASE)
            section_conditions(br, BASE)
            section_behavior(br, BASE)
            br.close()
    else:
        srv, base = T.local_server()
        print('==', base)
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=['--no-sandbox'])
                section_shape(br, base)
                section_anchor(br, base)
                section_fade(br, base)
                section_conditions(br, base)
                section_behavior(br, base)
                br.close()
        finally:
            srv.shutdown()
    good = sum(1 for r in T.RES if r['ok'])
    bad = [r['name'] for r in T.RES if not r['ok']]
    print('\n%d PASS / %d FAIL' % (good, len(T.RES)))
    if bad:
        print('실패:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
