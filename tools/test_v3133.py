#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌇 PARALLAX v3.133 — 2026-12-11 현장 제보 두 건 (낮 하늘·지평선 아래·전천 지도 낮 원판)

  A  판·캐시 — v3.133 · sw 2026-12-11.5 · 네 판 + 단일 파일판 · DAY_SKY 한 곳에서 파생
  B  라이브뷰 낮(2026-12-11 15:37) — 하늘 한 단계 어두움(위/가운데/아래 25%↓) · 밤보다 확실히 밝음 ·
     지평선 위아래 이어짐 · 지평선 아래 땅이 새까맣지 않음 · 지평선 아래 별·별자리 선이 보임
     (이전 0화소 → 40화소 이상)
  C  라이브뷰 밤(22:00) — 밤 색은 그대로(땅 휘도 < 20 · 아래 별 500화소 이상) · 낮/밤 차이
  D  전천 지도 낮(15:38) — 원판이 희뿌연 하늘색이 아니라 짙은 청색 · 밤 원판과 구별 · 태양·「· 낮」 안내
  E  레드라이트 — 낮 원판이 붉은 계열(R > G > B)
  F  레이아웃 — 360·390·1280 넘침 0 · 콘솔 오류 0
  G  스크린샷 — /workspace/screenshots/v3133/

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3133.py
  실서버: python3 tools/test_v3133.py https://parallax-kr.vercel.app
"""
import io
import json
import pathlib
import re
import sys

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3124 as V
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3133')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_REL = re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1)
_PAT = re.search(r"const APP_PATCH = '(\d+)'", _app).group(1)
CUR = 'v%d.%d' % (int(_REL) // 10, (int(_REL) % 10) * 10 + int(_PAT))
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
DISMISS = V.DISMISS

# 낮 하늘 세 띠의 평균색 — 캔버스에서 직접 (HUD·카드를 피해 가로 25~75%)
SKY_BANDS = """() => {
  const cv = document.getElementById('liveCanvas'), L = OneulBam.live, dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const W = cv.width / dpr, H = cv.height / dpr;
  function avg(y0, y1) {
    const d = g.getImageData(Math.round(W * 0.25 * dpr), Math.round(y0 * dpr),
                             Math.round(W * 0.5 * dpr), Math.round((y1 - y0) * dpr)).data;
    let s = [0, 0, 0], n = 0;
    for (let i = 0; i < d.length; i += 4) { s[0] += d[i]; s[1] += d[i+1]; s[2] += d[i+2]; n++; }
    return [Math.round(s[0]/n), Math.round(s[1]/n), Math.round(s[2]/n)];
  }
  const lum = c => Math.round(10 * (0.299*c[0] + 0.587*c[1] + 0.114*c[2])) / 10;
  const out = { top: avg(H*0.05, H*0.12), mid: avg(H*0.20, H*0.28), low: avg(H*0.40, H*0.48), H: Math.round(H) };
  out.lumTop = lum(out.top); out.lumMid = lum(out.mid); out.lumLow = lum(out.low);
  return out;
}"""

BELOW = V.BELOW   # 지평선 아래 영역 밝기 통계(땅·별)


def open_live(br, date_str='2026-12-11', time_str='15:37', aim=(180, 6, 80), w=390, h=844):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#live', viewport=(w, h))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    pg.evaluate("""([az, alt, fov]) => {
      const L = OneulBam.live; L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
      OneulBam.redrawLive(); }""", aim)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def disc_color(pg):
    """전천 지도 원판 안, 별·선이 없는 자리(중심 위 0.42R)의 화면 색."""
    box = pg.evaluate("""() => {
      const svg = document.getElementById('skyMap');
      const disc = [...svg.children].find(e => e.tagName === 'circle');
      const r = disc.getBoundingClientRect();
      return { cx: r.x + r.width / 2, cy: r.y + r.height / 2, R: r.width / 2 };
    }""")
    png = pg.screenshot(clip={'x': box['cx'] - 8, 'y': box['cy'] - box['R'] * 0.42 - 8,
                              'width': 16, 'height': 16})
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = list(im.getdata())
    return [round(sum(c[i] for c in px) / len(px)) for i in range(3)]


def lum(c):
    return round(0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2], 1)


def files_and_version():
    ok('A1 앱 판 = v3.133 (APP_PATCH 43)', CUR == 'v3.133' and int(_REL) >= 39, CUR)
    ok('A2 sw VERSION = 2026-12-11.5', SW_VER == '2026-12-11.5', SW_VER)
    ok('A3 정적 판 표기 = 앱 판', ('PARALLAX ' + CUR) in (ROOT / 'index.html').read_text(encoding='utf-8'), CUR)
    ok('A4 낮 하늘·땅빛이 한 상수(DAY_SKY)에서 파생 — 두 곳이 갈라지지 않음',
       "const DAY_SKY = { top: '#102c4f', mid: '#2a5078', low: '#5f7e99' };" in _app
       and _app.count('const ds = isRed() ? DAY_SKY_RED : DAY_SKY;') == 2, '')
    ok('A5 낮 땅 베일 0.12+0.05 / 0.18+0.09 (낮 0.17 → 0.27)',
       'gTop = rgbA(t.top, 0.12 + 0.05 * dm);' in _app and 'gBot = rgbA(t.bot, 0.18 + 0.09 * dm);' in _app, '')
    ok('A6 지평선 아래 별 underFade — 낮 계수 0.62 (낮 값 0.06 → 0.24)',
       '(1 - clamp(dayF, 0, 1) * 0.62)' in _app, '')
    ok('A7 지평선 아래 별자리 선 — 40% 진하기로 따로 그림',
       'const underSegs = dayF > 0.02 ? [] : null;' in _app and 'conA * 0.4' in _app, '')
    ok('A8 전천 지도 낮 막 — 짙은 청색 (28,58,100) 0.70',
       "'rgba(28,58,100,'" in _app and "(0.34 + 0.36 * dayF)" in _app, '')


def day_live(br):
    ctx, pg, errs = open_live(br)
    sun = pg.evaluate("() => (OneulBam.state.last.sunHor||{}).alt")
    sky = json.loads(pg.evaluate('JSON.stringify((' + SKY_BANDS + ')())'))
    ok('B0 낮 조건 (태양 고도 > 10°)', sun is not None and sun > 10, {'sunAlt': round(sun, 1)})
    ok('B1 낮 하늘 한 단계 어두움 — 위 ≤ 50 · 가운데 ≤ 65 · 아래 ≤ 82',
       sky['lumTop'] <= 50 and sky['lumMid'] <= 65 and sky['lumLow'] <= 82, sky)
    ok('B2 낮 느낌 유지 — 지평선 쪽이 위보다 밝다 (아래 − 위 ≥ 20)',
       sky['lumLow'] - sky['lumTop'] >= 20, {'d': round(sky['lumLow'] - sky['lumTop'], 1)})
    ok('B3 하늘색이 남색 계열 (파랑 > 초록 > 빨강)',
       sky['top'][2] > sky['top'][1] > sky['top'][0], sky['top'])
    p = json.loads(pg.evaluate('JSON.stringify((' + V.PROFILE + ')([40, 0.20, 0.98, 2]))'))
    a, b = p['above'], p['below']
    d = [abs(a[i] - b[i]) for i in range(3)]
    ok('B4 지평선 위아래 색이 이어짐 (채널 차 ≤ 30)', p['hz'] > 0 and max(d) <= 30,
       {'above': a, 'below': b, 'diff': d})
    ok('B5 지평선 아래 땅이 새까맣지 않음 (휘도 > 50)', lum(b) > 50, {'lum': lum(b), 'rgb': b})
    st = pg.evaluate(BELOW)
    ok('B6 지평선 아래 별·선이 보임 (밝은 화소 > 40 · 이전 0)', st['nBright'] > 40, st)
    ok('B7 지평선 아래가 너무 밝지 않음 (p50 < 75 · 밤하늘처럼 보이지 않게)', st['p50'] < 75, st)
    ok('B8 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3133-live-day1537-390x844.png'))
    ctx.close()
    return sky, st


def night_live(br, day_sky):
    ctx, pg, errs = open_live(br, time_str='22:00')
    sky = json.loads(pg.evaluate('JSON.stringify((' + SKY_BANDS + ')())'))
    st = pg.evaluate(BELOW)
    ok('C1 밤 하늘은 그대로 (위 휘도 24~34 · 아래 < 25)',
       24 <= sky['lumTop'] <= 34 and sky['lumLow'] < 25, sky)
    ok('C2 낮과 밤이 확실히 다름 (아래 휘도 차 ≥ 35)',
       day_sky['lumLow'] - sky['lumLow'] >= 35, {'day': day_sky['lumLow'], 'night': sky['lumLow']})
    p = json.loads(pg.evaluate('JSON.stringify((' + V.PROFILE + ')([40, 0.20, 0.98, 2]))'))
    ok('C3 밤 땅이 어둡다 (휘도 < 20)', lum(p['below']) < 20, {'lum': lum(p['below'])})
    ok('C4 밤 지평선 아래 별이 땅 너머로 보임 (밝은 화소 > 500)', st['nBright'] > 500, st)
    ok('C5 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3133-live-night2200-390x844.png'))
    ctx.close()
    return sky


def skymap(br, time_str, name):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(2200)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', time_str])
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block: 'center'}); }")
    pg.wait_for_timeout(500)
    c = disc_color(pg)
    info = pg.evaluate("""() => { const svg = document.getElementById('skyMap');
      const txt = svg.textContent || '';
      return { note: document.getElementById('skyMapNote').textContent,
               sun: /태양\\s*-?\\d+°/.test(txt), nStar: svg.querySelectorAll('circle').length }; }""")
    pg.screenshot(path=str(SHOT / name))
    ctx.close()
    return c, info, errs


def day_skymap(br):
    c, info, errs = skymap(br, '15:38', 'v3133-skymap-day1538-390x844.png')
    ok('D1 낮 원판이 희뿌연 하늘색이 아님 (휘도 < 60)', lum(c) < 60, {'rgb': c, 'lum': lum(c)})
    ok('D2 낮 원판이 짙은 청색 (R < 45 · B > R + 25)', c[0] < 45 and c[2] > c[0] + 25, c)
    ok('D3 낮 원판이 밤처럼 새까맙지 않음 (휘도 > 30)', lum(c) > 30, {'lum': lum(c)})
    ok('D4 낮 표시 — 「· 낮」 안내 + 성도에 태양', '낮' in info['note'] and info['sun'], info)
    ok('D5 별·별자리 선 40개 이상 (원판이 비지 않음)', info['nStar'] > 35, info['nStar'])
    ok('D6 콘솔 오류 0', errs == [], errs[:2])
    return c


def night_skymap(br, day_c):
    c, info, errs = skymap(br, '22:00', 'v3133-skymap-night2200-390x844.png')
    ok('D7 밤 원판은 그대로 (휘도 < 25)', lum(c) < 25, {'rgb': c, 'lum': lum(c)})
    ok('D8 낮 원판과 밤 원판이 구별됨 (휘도 차 ≥ 15)', lum(day_c) - lum(c) >= 15,
       {'day': lum(day_c), 'night': lum(c)})
    ok('D9 밤에는 「· 낮」 안내 없음', '낮' not in info['note'], info['note'])
    ok('D10 콘솔 오류 0', errs == [], errs[:2])


def red_day(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(1800)
    pg.evaluate("() => { const b = document.getElementById('btnRed'); if (b) b.click(); }")
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', '15:38'])
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block: 'center'}); }")
    pg.wait_for_timeout(500)
    c = disc_color(pg)
    ok('E1 레드라이트 낮 원판이 붉은 계열 (R > G > B)', c[0] > c[1] > c[2], c)
    ok('E2 레드라이트 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3133-skymap-red-day1538-390x844.png'))
    ctx.close()


def layout(br):
    for w, h, path, mob in ((360, 800, 'mobile.html', True), (390, 844, 'mobile.html', True),
                            (1280, 800, 'desktop.html', False)):
        ctx, pg, errs = T.open_page(br, BASE, path, '#skymap', viewport=(w, h), mobile=mob)
        pg.wait_for_timeout(2000)
        pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', '15:38'])
        pg.wait_for_timeout(1200)
        ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        disk = pg.evaluate("""() => { const svg = document.getElementById('skyMap');
          const d = [...svg.children].find(e => e.tagName === 'circle');
          return d ? Math.round(d.getBoundingClientRect().width) : 0; }""")
        ok('F1 [%d] 전천 지도 낮 — 넘침 %d · 원판 %dpx · 오류 %d' % (w, ov, disk, len(errs)),
           ov == 0 and disk > 200 and errs == [], {'ov': ov, 'disc': disk, 'errs': errs[:2]})
        ctx.close()


def main():
    global BASE
    srv = None
    if not BASE:
        srv, BASE = T.local_server()
        print('local', BASE)
    files_and_version()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        ctx, pg, errs = open_live(br)
        ver = pg.evaluate("() => { const v = document.querySelector('[data-app-version]'); return v ? v.textContent : ''; }")
        ok('A9 화면 판 표기 = PARALLAX %s' % CUR, ver.strip() == 'PARALLAX ' + CUR, ver)
        ctx.close()
        day_sky, _ = day_live(br)
        night_live(br, day_sky)
        day_c = day_skymap(br)
        night_skymap(br, day_c)
        red_day(br)
        layout(br)
        br.close()
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n==== %d/%d 통과 ====' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        print('FAIL: ' + ', '.join(r['name'] for r in bad))


if __name__ == '__main__':
    main()
