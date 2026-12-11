#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌇 PARALLAX v3.133 → v3.134 기준 (낮/밤 구분 없음) — 라이브뷰·전천 지도의 낮 화면

  남현님 2026-12-11 「그냥 낮이랑 구분하지 말아줘」로, 낮에도 라이브 하늘·전천 지도를
  **밤하늘 팔레트 그대로** 그립니다. 이 도구는 v3.133 의 「낮은 밤보다 밝다」 검사를
  새 기준으로 바꾼 판입니다 — 하늘 바탕색이 낮과 밤에 같은지(픽셀 분포), 땅이 어두운지,
  지평선 아래 별이 땅 너머로 보이는지를 봅니다. 태양 위치·「· 낮」 안내는 그대로인지도 봅니다.

  A  판·캐시 — v3.134 · sw 2026-12-11.6 · 낮 보정 상수(DAY_SKY·dayF·낮 막) 없음
  B  라이브뷰 낮(2026-12-11 15:37) — 하늘 바탕색이 밤과 같음(채널 차 ≤ 4) · 어둡다(평균 휘도 < 45)
     · 지평선 아래 땅 어두움 · 지평선 아래 별이 땅 너머로 보임
  C  라이브뷰 밤(22:00) — 값이 그대로(1~4 차이)
  D  전천 지도 낮(15:38) — 낮 막 없음(빈 하늘 바탕이 밤과 같음) · 태양·「· 낮」 안내 유지
  E  레드라이트 — 낮에도 밤과 같은 붉은 원판
  F  레이아웃 — 360·390·1280 넘침 0 · 콘솔 오류 0
  G  스크린샷 — /workspace/screenshots/v3134/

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
SHOT = pathlib.Path('/workspace/screenshots/v3134')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_REL = re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1)
_PAT = re.search(r"const APP_PATCH = '(\d+)'", _app).group(1)
CUR = 'v%d.%d' % (int(_REL) // 10, (int(_REL) % 10) * 10 + int(_PAT))
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
DISMISS = V.DISMISS

# 하늘 세 띠의 색 분포 — 별·은하수가 닿지 않는 「바탕색」은 10% 분위수와 중앙값으로 봅니다.
BANDS = """() => {
  const cv = document.getElementById('liveCanvas'), L = OneulBam.live, dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const W = cv.width / dpr, H = cv.height / dpr;
  function band(y0, y1) {
    const d = g.getImageData(Math.round(W*0.25*dpr), Math.round(y0*dpr),
                             Math.round(W*0.5*dpr), Math.round((y1-y0)*dpr)).data;
    const r = [], gg = [], b = [];
    for (let i = 0; i < d.length; i += 4) { r.push(d[i]); gg.push(d[i+1]); b.push(d[i+2]); }
    const q = (a, p) => { a.sort((x, y) => x - y); return a[Math.floor(a.length * p)]; };
    const avg = a => Math.round(a.reduce((x, y) => x + y, 0) / a.length);
    return { p10: [q(r, .10), q(gg, .10), q(b, .10)], med: [q(r, .5), q(gg, .5), q(b, .5)],
             avg: [avg(r), avg(gg), avg(b)] };
  }
  const lum = c => Math.round(10 * (0.299*c[0] + 0.587*c[1] + 0.114*c[2])) / 10;
  const out = { top: band(H*0.05, H*0.12), mid: band(H*0.20, H*0.28), low: band(H*0.40, H*0.48) };
  out.lumTop = lum(out.top.avg); out.lumMid = lum(out.mid.avg); out.lumLow = lum(out.low.avg);
  return out;
}"""

BELOW = V.BELOW

# 전천 지도 원판의 하늘 바탕색 분포 — 빈 하늘(어두운 쪽 10%)을 봅니다.
DISC = """() => {
  const svg = document.getElementById('skyMap');
  const disc = [...svg.children].find(e => e.tagName === 'circle');
  const r = disc.getBoundingClientRect();
  return { x: r.x, y: r.y, w: r.width, h: r.height,
           veils: [...svg.children].filter(e => e.tagName === 'circle' &&
             /rgba\\((28,58,100|4,12,26|126,46,30|48,14,9)/.test(e.getAttribute('fill') || '')).length };
}"""


def open_live(br, time_str, w=390, h=844):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#live', viewport=(w, h))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', time_str])
    pg.evaluate("""([az, alt, fov]) => {
      const L = OneulBam.live; L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
      OneulBam.redrawLive(); }""", (180, 6, 80))
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def disc_stats(pg):
    box = pg.evaluate(DISC)
    png = pg.screenshot(clip={'x': box['x'], 'y': box['y'], 'width': box['w'], 'height': box['h']})
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = list(im.getdata())
    L = [0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c in px]
    L.sort()
    low = L[:max(1, len(L) // 10)]
    return {'p25': round(L[len(L) // 4], 1), 'dark10': round(sum(low) / len(low), 1),
            'mean': round(sum(L) / len(L), 1), 'veils': box['veils'],
            'top': px[0] if px else None}


def champ(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def files_and_version():
    ok('A1 앱 판 = v3.134 (APP_PATCH 44)', CUR == 'v3.134', CUR)
    ok('A2 sw VERSION = 2026-12-11.6', SW_VER == '2026-12-11.6', SW_VER)
    ok('A3 정적 판 표기 = 앱 판', ('PARALLAX ' + CUR) in (ROOT / 'index.html').read_text(encoding='utf-8'), CUR)
    ok('A4 낮 보정 상수 없음 — DAY_SKY·dayF·낮 막·낮 땅빛', 'const DAY_SKY' not in _app
       and 'DAY_SKY_RED' not in _app and 'const dayF' not in _app
       and 'function groundTones()' not in _app and 'function drawGroundBase()' not in _app, '')
    ok('A5 낮 지평선 아래 별 감쇠 없음 — underFade 1 · starFade 1',
       'const starFade = 1;' in _app and 'const underFade = 1;' in _app, '')


def live_day(br):
    ctx, pg, errs = open_live(br, '15:37')
    sun = pg.evaluate("() => (OneulBam.state.last.sunHor||{}).alt")
    b = json.loads(pg.evaluate('JSON.stringify((' + BANDS + ')())'))
    ok('B0 낮 조건 (태양 고도 > 10°)', sun is not None and sun > 10, {'sunAlt': round(sun, 1)})
    ok('B1 낮 하늘 바탕색이 어둡다 (위 띠 평균 휘도 < 45)', b['lumTop'] < 45, {'lumTop': b['lumTop'], 'avg': b['top']['avg']})
    ok('B2 하늘색이 남색 계열 (파랑 > 초록 > 빨강)', b['top']['med'][2] > b['top']['med'][1] > b['top']['med'][0], b['top']['med'])
    st = pg.evaluate(BELOW)
    ok('B3 지평선 아래 별이 땅 너머로 보임 (밝은 화소 > 500)', st['nBright'] > 500, st)
    ok('B4 지평선 아래 땅이 어둡다 (p50 < 25)', st['p50'] < 25, st)
    ok('B5 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3134-live-day1537-390x844.png'))
    ctx.close()
    return b


def live_night(br, day):
    ctx, pg, errs = open_live(br, '22:00')
    b = json.loads(pg.evaluate('JSON.stringify((' + BANDS + ')())'))
    ok('C1 밤 하늘 값 그대로 (위 띠 휘도 24~34 · 아래 < 25)',
       24 <= b['lumTop'] <= 34 and b['lumLow'] < 25, {'lumTop': b['lumTop'], 'lumLow': b['lumLow']})
    ok('C2 낮과 밤의 하늘 바탕색이 같음 (10%% 분위수 채널 차 ≤ 4 · 위 %s / 밤 %s)'
       % (day['top']['p10'], b['top']['p10']),
       champ(day['top']['p10'], b['top']['p10']) <= 4 and champ(day['low']['p10'], b['low']['p10']) <= 4,
       {'day': day['top']['p10'], 'night': b['top']['p10']})
    ok('C3 낮과 밤의 하늘 중앙값이 같음 (채널 차 ≤ 4 · 위 %s / 밤 %s)'
       % (day['top']['med'], b['top']['med']), champ(day['top']['med'], b['top']['med']) <= 4,
       {'day': day['top']['med'], 'night': b['top']['med']})
    st = pg.evaluate(BELOW)
    ok('C4 밤 지평선 아래 별이 땅 너머로 보임 (밝은 화소 > 500)', st['nBright'] > 500, st)
    ok('C5 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3134-live-night2200-390x844.png'))
    ctx.close()
    return b


def skymap(br, time_str, name):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', time_str])
    pg.wait_for_timeout(1400)
    pg.evaluate("() => { const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(500)
    c = disc_stats(pg)
    info = pg.evaluate("""() => { const svg = document.getElementById('skyMap');
      return { note: document.getElementById('skyMapNote').textContent,
               sun: /태양\\s*-?\\d+°/.test(svg.textContent || ''),
               nStar: svg.querySelectorAll('circle').length }; }""")
    pg.screenshot(path=str(SHOT / name))
    ctx.close()
    return c, info, errs


def day_skymap(br):
    c, info, errs = skymap(br, '15:38', 'v3134-skymap-day1538-390x844.png')
    ok('D1 낮 원판에 낮 하늘 막(veil) 없음', c['veils'] == 0, {'veils': c['veils']})
    ok('D2 낮 원판 빈 하늘이 어둡다 (p25 < 20 · 어두운 10% < 15)', c['p25'] < 20 and c['dark10'] < 15, c)
    ok('D3 낮 표시 — 「· 낮」 안내 + 성도에 태양', '낮' in info['note'] and info['sun'], info)
    ok('D4 별·별자리 선 35개 이상 (원판이 비지 않음)', info['nStar'] > 35, info['nStar'])
    ok('D5 콘솔 오류 0', errs == [], errs[:2])
    return c


def night_skymap(br, day):
    c, info, errs = skymap(br, '22:00', 'v3134-skymap-night2200-390x844.png')
    ok('D6 밤 원판 그대로 (p25 < 20 · 어두운 10% < 15)', c['p25'] < 20 and c['dark10'] < 15, c)
    ok('D7 낮 원판과 밤 원판의 빈 하늘이 같음 (p25 차 ≤ 3 · 어두운 10%% 차 ≤ 3 — 낮 %s / 밤 %s)'
       % (c['dark10'], day['dark10']), abs(c['p25'] - day['p25']) <= 3 and abs(c['dark10'] - day['dark10']) <= 3,
       {'day': day, 'night': c})
    ok('D8 밤에는 「· 낮」 안내 없음', '낮' not in info['note'], info['note'])
    ok('D9 콘솔 오류 0', errs == [], errs[:2])


def red_day(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(1800)
    pg.evaluate("() => { const b = document.getElementById('btnRed'); if (b) b.click(); }")
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', '15:38'])
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(500)
    c = disc_stats(pg)
    # 빈 하늘 픽셀 하나를 캔버스 대신 SVG 의 skyG 정지점 대신 화면에서 직접 — 왼쪽 위 원판 안쪽
    box = pg.evaluate(DISC)
    png = pg.screenshot(clip={'x': box['x'] + box['w'] * 0.42, 'y': box['y'] + box['h'] * 0.12,
                              'width': 10, 'height': 10})
    im = Image.open(io.BytesIO(png)).convert('RGB')
    px = list(im.getdata())
    rgb = [round(sum(p[i] for p in px) / len(px)) for i in range(3)]
    ok('E1 레드라이트 낮 원판이 붉은 계열 (R > G > B)', rgb[0] > rgb[1] > rgb[2], rgb)
    ok('E2 레드라이트 낮에도 낮 막 없음', c['veils'] == 0, c['veils'])
    ok('E3 레드라이트 콘솔 오류 0', errs == [], errs[:2])
    pg.screenshot(path=str(SHOT / 'v3134-skymap-red-day1538-390x844.png'))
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
        ctx, pg, errs = open_live(br, '15:37')
        ver = pg.evaluate("() => { const v = document.querySelector('[data-app-version]'); return v ? v.textContent : ''; }")
        ok('A6 화면 판 표기 = PARALLAX %s' % CUR, ver.strip() == 'PARALLAX ' + CUR, ver)
        ctx.close()
        day = live_day(br)
        live_night(br, day)
        dc = day_skymap(br)
        night_skymap(br, dc)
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
