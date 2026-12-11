#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎨 PARALLAX v3.124 — 라이브뷰 낮 지평선 아래·이름표 배경 · 도감 서브탭 2×2

  ① 낮(16:33) 지평선 아래가 밤하늘처럼 새까맣던 것 → 하늘 아래 끝 색에서 파생한 지표빛.
  ② 낮 하늘 이름표 뒤의 어두운 네모 판 → 낮에는 판을 걷고 얇은 테두리(halo)로.
  ③ 「시야 중앙」 카드가 「· 남서」/「23°」로 꺾이고 별자리 이름이 뒤로 비치던 것.
  ④ 도감 서브탭 4개가 3+1 로 놓이던 것 → 2×2 격자.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3124.py
  실서버: python3 tools/test_v3124.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3124')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_css_m = (ROOT / 'layout-mobile.css').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_REL = re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1)
_PAT = re.search(r"const APP_PATCH = '(\d+)'", _app).group(1)
CUR = 'v%d.%d' % (int(_REL) // 10, (int(_REL) % 10) * 10 + int(_PAT))
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  document.querySelectorAll('.first-visit button').forEach(b => { if ((b.textContent||'').indexOf('계속') >= 0) b.click(); });
  const fv = document.querySelector('.first-visit-wrap'); if (fv) fv.remove();
  document.querySelectorAll('.toast').forEach(e => e.remove());
}"""

# 캔버스 세로줄을 읽어 지평선(가장 밝은 행 = 지평선 선)과 그 위·아래 색을 돌려줍니다.
PROFILE = """([x, t0, t1, skip]) => {
  const cv = document.getElementById('liveCanvas');
  const L = OneulBam.live;
  const dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const X = Math.round(x * dpr);
  const y0 = Math.round(cv.height * t0), y1 = Math.round(cv.height * t1);
  const img = g.getImageData(X, y0, 1, Math.max(1, y1 - y0)).data;
  const rows = [];
  for (let i = 0; i < img.length; i += 4) rows.push([img[i], img[i+1], img[i+2]]);
  const lum = c => 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2];
  // 지평선 선(가장 밝은 행) 찾기 — 화면 위쪽 절반은 하늘 그라디언트라 이미 밝을 수 있어
  // 「위 8행보다 확 밝은 행」을 지평선으로 봅니다.
  let hz = -1, best = 0;
  for (let i = 6; i < rows.length - 6; i++) {
    const up = (lum(rows[i-4]) + lum(rows[i-5]) + lum(rows[i-6])) / 3;
    const d = lum(rows[i]) - up;
    if (d > best) { best = d; hz = i; }
  }
  const avg = (a, b) => {
    let s = [0, 0, 0], n = 0;
    for (let i = Math.max(0, a); i < Math.min(rows.length, b); i++) { s[0] += rows[i][0]; s[1] += rows[i][1]; s[2] += rows[i][2]; n++; }
    return n ? [Math.round(s[0]/n), Math.round(s[1]/n), Math.round(s[2]/n)] : null;
  };
  const above = avg(hz - 16, hz - 6);
  const below = avg(hz + 8, hz + 26);
  let bright = 0, nBelow = 0;
  for (let i = hz + 12; i < rows.length; i++) { nBelow++; if (lum(rows[i]) > 165) bright++; }
  return { hz: hz, hzY: y0 + hz, best: +best.toFixed(1), above: above, below: below,
           bright: bright, nBelow: nBelow, dpr: dpr, h: cv.height };
}"""


# 지평선 아래(땅) 영역의 밝기 통계 — HUD(버튼·카드)를 피해 가운데 아래만 봅니다.
BELOW = """() => {
  const cv = document.getElementById('liveCanvas'), L = OneulBam.live, dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const x0 = Math.round(10*dpr), w = Math.round((390-80)*dpr);
  const y0 = Math.round(cv.height*0.62), h = Math.round(cv.height*0.18);
  const d = g.getImageData(x0, y0, w, h).data;
  const vals = [];
  for (let i = 0; i < d.length; i += 4) vals.push(0.299*d[i] + 0.587*d[i+1] + 0.114*d[i+2]);
  vals.sort((a,b) => a-b);
  const q = p => vals[Math.min(vals.length-1, Math.floor(vals.length*p))];
  const p50 = q(0.5);
  let n = 0; for (const v of vals) if (v > p50 + 25) n++;
  return {p50: Math.round(p50), p99: Math.round(q(0.99)), max: Math.round(vals[vals.length-1]),
          nBright: n, n: vals.length};
}"""

# 이름표 판(fillRect) 기록 — 낮에는 판을 그리지 않는지 직접 확인합니다.
RECORD_RECTS = """() => {
  if (!window.__plateHooked) {
    window.__plateHooked = 1;
    window.__rects = [];
    const of = CanvasRenderingContext2D.prototype.fillRect;
    CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
      try {
        if (w < 500 && h < 40) window.__rects.push(String(this.fillStyle).replace(/\\s+/g, ''));
      } catch (e) { }
      return of.apply(this, arguments);
    };
  }
  window.__rects.length = 0;
  OneulBam.redrawLive();
  return true;
}"""


def open_live(br, w=390, h=844, date_str='2026-12-10', time_str='16:33', aim=None):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#live', viewport=(w, h))
    pg.wait_for_timeout(2200)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    if aim:
        pg.evaluate("""([az, alt, fov]) => {
          const L = OneulBam.live; L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
          OneulBam.redrawLive();
        }""", aim)
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { document.querySelectorAll('.toast').forEach(e => e.remove()); }")
    return ctx, pg, errs


def files_and_version():
    ok('A1 앱 v3.124 이상 (APP_PATCH 34+)', int(_PAT) >= 34 and int(_REL) >= 39, CUR)
    ok('A2 sw VERSION 2026-12-10.4 이상', tuple(int(x) for x in SW_VER.split('-')[-1].split('.')) >= (4,), SW_VER)
    ok('A3 정적 판 표기 = 앱 판', ('PARALLAX ' + CUR) in (ROOT / 'index.html').read_text(encoding='utf-8'),
       CUR)
    ok('A4 낮 땅빛이 하늘 아래 끝 색에서 파생', 'function groundTones()' in _app
       and "mixRGB(isRed() ? '#1d0805' : '#0d1c3e'" in _app, '')
    ok('A5 이름표 — 밤에는 판, 낮에는 판 걷고 테두리', 'const plateA = clamp(1 - dayF * 1.35, 0, 1);' in _app
       and 'ctx.strokeText(text, tx, ty);' in _app, '')
    ok('A6 낮에는 지평선 아래 이름표를 그리지 않음', 'underGround(tx, ty, w)' in _app
       and 'allowUnder' in _app, '')
    ok('A7 낮 지평선 아래 별자리 선 — 본 경로에서 빼고 40% 진하기로 따로 그림',
       'underSegs.push(a.x, a.y, b.x, b.y)' in _app and 'conA * 0.4' in _app
       and 'const seeUnder = dayF <= 0.02;' in _app, '')
    ok('A7b 낮 하늘·땅빛·전천 지도 낮 막이 한 상수(DAY_SKY)에서 파생',
       "const DAY_SKY = {" in _app and 'const ds = isRed() ? DAY_SKY_RED : DAY_SKY;' in _app, '')
    ok('A8 도감 서브탭 2열 격자 (모바일·620px 이하)', 
       'grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: 1fr;' in _css_m
       and 'grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: 1fr;' in _css, '')
    ok('A9 시야 중앙 카드 — 폭을 내용에 맞춤 + 방위 덩이 줄바꿈 금지',
       'width: max-content' in _css and '.live-center-card .lc-where { white-space: nowrap; }' in _css, '')


def day_ground(br):
    """낮 16:33 — 지평선 위아래가 이어지고, 아래에 별이 훤히 보이지 않는다."""
    ctx, pg, errs = open_live(br, aim=(180, 8, 80))
    sun = pg.evaluate("() => { const c = OneulBam.state.last || {}; return (c.sunHor||{}).alt; }")
    p = json.loads(pg.evaluate('JSON.stringify((' + PROFILE + ')([40, 0.20, 0.98, 2]))'))
    ok('B0 낮 조건(태양 고도 > 0°)', sun is not None and sun > 0, {'sunAlt': sun})
    a, b = p['above'], p['below']
    ok('B1 지평선을 찾음 (밝은 선)', p['hz'] > 0 and p['best'] > 8, p)
    d = [abs(a[i] - b[i]) for i in range(3)]
    ok('B2 지평선 위아래 색이 이어짐 (채널 차 ≤ 30)', max(d) <= 30, {'above': a, 'below': b, 'diff': d})
    lum = 0.299 * b[0] + 0.587 * b[1] + 0.114 * b[2]
    # v3.133 — 남현님 「하늘도 더 어둡게」(2026-12-11 15:37)로 낮 하늘·땅을 한 단계 깊은
    #   남색으로 낮췄습니다. 검사의 뜻은 그대로 「낮 땅이 새까맣지 않다(밤 4 수준이 아니다)」
    #   이므로 바닥값만 70 → 50 으로 낮췄습니다.
    ok('B3 낮 땅이 새까맣지 않음 (휘도 > 50 · 밤은 4 수준)', lum > 50, {'luminance': round(lum, 1), 'rgb': b})
    ok('B4 땅이 하늘과 같은 색 계열 (파랑 > 빨강)', b[2] > b[0] + 20, b)
    st = pg.evaluate(BELOW)
    # v3.133 — 하늘·땅이 어두워진 만큼 p50 바닥만 60 → 45 로(뜻: 땅이 고르고 검지 않다).
    ok('B5 낮 땅이 고르고 별이 훤히 보이지 않음 (p50 > 45 · 밝은 점 < 200)',
       st['p50'] > 45 and st['nBright'] < 200, st)

    # 이름표 뒤 어두운 판 — 낮에는 fillRect 판을 아예 그리지 않아야 합니다.
    nlab = pg.evaluate("() => (OneulBam.live.conLabels||[]).length + (OneulBam.live.starLabels||[]).length")
    pg.evaluate(RECORD_RECTS)
    pg.wait_for_timeout(700)
    plates = pg.evaluate("() => (window.__rects||[]).filter(s => s.indexOf('rgba(3,6,14') === 0 || s.indexOf('rgba(22,3,1') === 0).length")
    ok('B6 낮에는 이름표 판(fillRect)을 그리지 않음 (이름표 %d개)' % nlab, nlab >= 3 and plates == 0,
       {'labels': nlab, 'plates': plates})

    ok('B7 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'test-day1633.png'))
    ctx.close()


def night_ground(br):
    """밤 22:00 — 지평선 아래 별·선이 예전처럼 땅 너머로 은은히 비친다."""
    ctx, pg, errs = open_live(br, date_str='2026-12-10', time_str='22:00', aim=(180, 8, 80))
    sun = pg.evaluate("() => { const c = OneulBam.state.last || {}; return (c.sunHor||{}).alt; }")
    p = json.loads(pg.evaluate('JSON.stringify((' + PROFILE + ')([40, 0.20, 0.98, 2]))'))
    ok('C0 밤 조건(태양 고도 < -18°)', sun is not None and sun < -18, {'sunAlt': sun})
    ok('C1 지평선을 찾음', p['hz'] > 0 and p['best'] > 8, {'hz': p['hz'], 'best': p['best']})
    st = pg.evaluate(BELOW)
    ok('C2 밤 지평선 아래 별이 예전처럼 땅 너머로 보임 (p50 < 25 · 밝은 점 > 100)',
       st['p50'] < 25 and st['nBright'] > 100, st)
    pg.evaluate(RECORD_RECTS)
    pg.wait_for_timeout(700)
    plates = pg.evaluate("() => (window.__rects||[]).filter(s => s.indexOf('rgba(3,6,14') === 0 || s.indexOf('rgba(22,3,1') === 0).length")
    ok('C5 밤에는 이름표 판을 그대로 그림', plates >= 3, {'plates': plates})
    lum = 0.299 * p['below'][0] + 0.587 * p['below'][1] + 0.114 * p['below'][2]
    ok('C3 밤에는 땅이 어둡다 (휘도 < 40)', lum < 40, {'luminance': round(lum, 1), 'rgb': p['below']})
    ok('C4 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'test-night2200.png'))
    ctx.close()


def center_card(br):
    """「시야 중앙」 카드 — 긴 이름 + 방위가 한 줄에 들어가고, 카드 뒤로 이름이 비치지 않는다."""
    ctx, pg, errs = open_live(br)
    res = pg.evaluate("""() => {
      const card = document.getElementById('liveCenterCard');
      const before = card.innerHTML;
      card.innerHTML = '시야 중앙 <button type="button" class="lc-name">궁수자리 h2 Sgr</button>' +
        ' <span class="lc-where">· 남서 23°</span>';
      const r = card.getBoundingClientRect();
      const oneLine = r.height;
      const where = card.querySelector('.lc-where');
      const ws = where ? getComputedStyle(where).whiteSpace : '';
      card.innerHTML = before;
      OneulBam.redrawLive();
      return {h: Math.round(oneLine), w: Math.round(r.width), ws: ws,
              box: getComputedStyle(card).boxSizing, width: getComputedStyle(card).width};
    }""")
    ok('D1 긴 이름 + 방위가 한 줄 (높이 ≤ 40px)', res['h'] <= 40, res)
    ok('D2 방위 덩이 white-space nowrap', res['ws'] == 'nowrap', res['ws'])
    # 카드 자리에는 캔버스 이름표를 그리지 않음 (카드 뒤로 비치던 것)
    mask = pg.evaluate("""() => {
      const card = document.getElementById('liveCenterCard');
      const cv = document.getElementById('liveCanvas');
      const r = card.getBoundingClientRect(), c = cv.getBoundingClientRect();
      const L = OneulBam.live;
      const mid = {x: r.left - c.left + r.width / 2, y: r.top - c.top + r.height / 2};
      const labs = (L.conLabels || []).concat(L.starLabels || []);
      let overlap = 0;
      labs.forEach(l => {
        if (Math.abs(l.x - mid.x) < r.width / 2 + 6 && Math.abs(l.y - mid.y) < r.height / 2 + 10) overlap++;
      });
      return {labCount: labs.length, overlap: overlap, mid: mid, card: {w: r.width, h: r.height}};
    }""")
    ok('D3 카드 자리에 겹친 이름표 0', mask['overlap'] == 0, mask)
    ok('D4 콘솔 오류 0', errs == [], errs[:2])
    ctx.close()


def catalog_tabs(br):
    for w, h in ((390, 844), (430, 932), (360, 800)):
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#catalog', viewport=(w, h))
        pg.wait_for_timeout(2400)
        pg.evaluate(DISMISS)
        pg.evaluate("() => { const t = document.querySelector('.cat-tabs'); if (t) t.scrollIntoView({block:'center'}); }")
        pg.wait_for_timeout(400)
        g = pg.evaluate("""() => {
          const box = document.querySelector('.cat-tabs');
          const cs = getComputedStyle(box);
          const tabs = [...box.querySelectorAll('.cat-tab')].map(b => {
            const r = b.getBoundingClientRect();
            return {t: b.innerText.replace(/\\s+/g,' ').trim(), x: Math.round(r.x), y: Math.round(r.y),
                    w: Math.round(r.width), h: Math.round(r.height)};
          });
          return {display: cs.display, cols: cs.gridTemplateColumns.split(' ').length, tabs: tabs,
                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
        }""")
        rows = {}
        for t in g['tabs']:
            rows.setdefault(t['y'], []).append(t)
        widths = [t['w'] for t in g['tabs']]
        ok('[%d] 도감 서브탭 2×2 (2열 · 2행 · 한 줄 2개)' % w,
           g['display'] == 'grid' and g['cols'] == 2 and len(g['tabs']) == 4
           and len(rows) == 2 and all(len(v) == 2 for v in rows.values()), g)
        ok('[%d] 네 칸 폭이 같고 넘침 0' % w,
           max(widths) - min(widths) <= 1 and g['overflow'] == 0, {'widths': widths, 'ov': g['overflow']})
        ok('[%d] 도감 콘솔 오류 0' % w, errs == [], errs[:2])
        r = pg.evaluate("() => { const b = document.querySelector('.cat-tabs').getBoundingClientRect(); return {x:b.x,y:b.y,w:b.width,h:b.height}; }")
        pg.screenshot(path=str(SHOT / ('test-tabs-%d.png' % w)),
                      clip={'x': max(0, r['x'] - 8), 'y': max(0, r['y'] - 8),
                            'width': min(w, r['w'] + 16), 'height': r['h'] + 16})
        ctx.close()


def desktop_check(br):
    ctx, pg, errs = T.open_page(br, BASE, 'desktop.html', '#live', viewport=(1280, 800), mobile=False)
    pg.wait_for_timeout(2200)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-10', '16:33'])
    pg.wait_for_timeout(1500)
    p = json.loads(pg.evaluate('JSON.stringify((' + PROFILE + ')([60, 0.15, 0.98, 2]))'))
    # v3.128 — 한 열만 재면 별·별자리 선이 걸린 열에서 값이 10~50으로 흔들립니다(캔버스 픽셀).
    #   5개 열의 중앙값으로 봅니다 — 의도(지평선 위아래 색이 이어지는가)는 그대로입니다.
    diffs, samples = [], []
    for x in (40, 90, 140, 190, 240):
        q = json.loads(pg.evaluate('JSON.stringify((' + PROFILE + ')([%d, 0.15, 0.98, 2]))' % x))
        if q['hz'] <= 0 or not q['above'] or not q['below']:
            continue
        diffs.append(max(abs(q['above'][i] - q['below'][i]) for i in range(3)))
        samples.append({'x': x, 'diff': diffs[-1]})
    diffs.sort()
    d = diffs[len(diffs) // 2] if diffs else 999
    ok('E1 데스크톱 낮 지평선 위아래 이어짐 (열 5개 중앙값)', p['hz'] > 0 and len(diffs) >= 3 and d <= 30,
       {'median': d, 'cols': samples, 'above': p['above'], 'below': p['below']})
    over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ok('E2 데스크톱 가로 넘침 0 · 오류 0', over == 0 and errs == [], {'ov': over, 'errs': errs[:2]})
    ctx.close()
    # 데스크톱(1280)에서는 도감 탭이 한 줄(기존 모양 그대로)
    ctx, pg, errs = T.open_page(br, BASE, 'desktop.html', '#catalog', viewport=(1280, 800), mobile=False)
    pg.wait_for_timeout(2400)
    g = pg.evaluate("""() => {
      const box = document.querySelector('.cat-tabs');
      const tabs = [...box.querySelectorAll('.cat-tab')].map(b => Math.round(b.getBoundingClientRect().y));
      return {display: getComputedStyle(box).display, rows: new Set(tabs).size, n: tabs.length};
    }""")
    ok('E3 데스크톱 도감 탭은 한 줄 그대로', g['n'] == 4 and g['rows'] == 1, g)
    ctx.close()


def screenshots():
    shots = ['day1633-sw23-390x844.png', 'night2200-390x844.png', 'day1633-horizon-390x844.png',
             'night2200-horizon-390x844.png', 'catalog-tabs-390x844.png', 'catalog-tabs-430x932.png']
    have = [s for s in shots if (SHOT / s).exists()]
    ok('F 낮·밤·도감 스크린샷 저장됨', len(have) == len(shots), have)


def main():
    global BASE
    srv = None
    if not BASE:
        srv, BASE = T.local_server()
        print('local', BASE)
    files_and_version()
    screenshots()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        ctx, pg, errs = open_live(br)
        ver = pg.evaluate("() => { const v = document.querySelector('[data-app-version]'); return v ? v.textContent : ''; }")
        ok('G1 화면 판 표기 = %s' % CUR, ver.strip() == 'PARALLAX ' + CUR, ver)
        ctx.close()
        day_ground(br)
        night_ground(br)
        center_card(br)
        catalog_tabs(br)
        desktop_check(br)
        br.close()
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n==== %d/%d 통과 ====' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        print('FAIL: ' + ', '.join(r['name'] for r in bad))


if __name__ == '__main__':
    main()
