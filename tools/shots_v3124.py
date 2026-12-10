#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎨 v3.124 — 라이브뷰 낮/밤 지평선 아래·이름표 배경, 도감 서브탭 2×2 스크린샷

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
  python3 tools/shots_v3124.py            # 로컬 (astronomy-site/)
  python3 tools/shots_v3124.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

SHOT = pathlib.Path('/workspace/screenshots/v3124')
SHOT.mkdir(parents=True, exist_ok=True)
SRV = None
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
if not BASE:
    SRV, BASE = T.local_server()
print('base', BASE)

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  document.querySelectorAll('.first-visit button').forEach(b => { if ((b.textContent||'').indexOf('계속') >= 0) b.click(); });
  const fv = document.querySelector('.first-visit-wrap'); if (fv) fv.remove();
  document.querySelectorAll('.toast').forEach(e => e.remove());
}"""


def live_shot(br, w, h, date_str, time_str, name, aim=None, labels=True, red=False):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         device_scale_factor=3, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');"
                        "localStorage.setItem('bw.deepExt','0');}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error'
          and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.goto(BASE + '/mobile.html#live', wait_until='networkidle')
    pg.wait_for_timeout(2500)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    if labels is False:
        pg.evaluate("() => { const c = document.getElementById('liveLabelsChip'); if (c && c.getAttribute('aria-pressed') !== 'false') c.click(); }")
    if red:
        pg.evaluate("() => { document.body.classList.add('red'); OneulBam.redrawLive(); }")
    if aim:
        pg.evaluate("""([az, alt, fov]) => {
          const L = OneulBam.live;
          L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
          OneulBam.redrawLive();
        }""", aim)
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { document.querySelectorAll('.toast').forEach(e => e.remove()); }")
    pg.wait_for_timeout(400)
    info = pg.evaluate("""() => {
      const L = OneulBam.live, c = OneulBam.state.last || {};
      const card = document.getElementById('liveCenterCard');
      const r = card ? card.getBoundingClientRect() : null;
      return { sunAlt: (c.sunHor||{}).alt, az: L.az, alt: L.alt, fov: L.fov,
               card: r ? {w: Math.round(r.width), h: Math.round(r.height), text: card.innerText.replace(/\\s+/g,' ').trim()} : null,
               version: (document.querySelector('[data-app-version]')||{}).textContent };
    }""")
    path = SHOT / ('%s-%dx%d.png' % (name, w, h))
    pg.screenshot(path=str(path))
    print(name, w, 'sunAlt=%.1f' % (info['sunAlt'] if info['sunAlt'] is not None else 99),
          'card=', info['card'], 'errs', errs[:2])
    ctx.close()
    return path, info


def catalog_tab_shot(br, w, h):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         device_scale_factor=3, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.goto(BASE + '/mobile.html#catalog', wait_until='networkidle')
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.evaluate("() => { const t = document.getElementById('tabObjects'); if (t) t.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(500)
    grid = pg.evaluate("""() => {
      const box = document.querySelector('.cat-tabs');
      if (!box) return {err: 'no .cat-tabs'};
      const cs = getComputedStyle(box);
      const tabs = [...box.querySelectorAll('.cat-tab')].map(b => {
        const r = b.getBoundingClientRect();
        return {t: b.innerText.replace(/\\s+/g,' ').trim(), x: Math.round(r.x), y: Math.round(r.y),
                w: Math.round(r.width), h: Math.round(r.height)};
      });
      return {display: cs.display, cols: cs.gridTemplateColumns, rows: cs.gridAutoRows,
              tabs: tabs, overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
    }""")
    r = pg.evaluate("() => { const b = document.querySelector('.cat-tabs').getBoundingClientRect(); return {x:b.x,y:b.y,w:b.width,h:b.height}; }")
    path = SHOT / ('catalog-tabs-%dx%d.png' % (w, h))
    pg.screenshot(path=str(path), clip={'x': max(0, r['x'] - 8), 'y': max(0, r['y'] - 8),
                                       'width': min(w, r['w'] + 16), 'height': r['h'] + 16})
    pg.screenshot(path=str(SHOT / ('catalog-%dx%d.png' % (w, h))))
    print('catalog', w, json.dumps(grid, ensure_ascii=False)[:400], 'errs', errs[:2])
    ctx.close()
    return path, grid


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for w, h in ((390, 844), (430, 932)):
        live_shot(br, w, h, '2026-12-10', '16:33', 'day1633')
        live_shot(br, w, h, '2026-12-10', '22:00', 'night2200')
        catalog_tab_shot(br, w, h)
    # 16:33 · 남서 23° (제보 스크린샷과 같은 시선) + 이름표 끈 상태
    live_shot(br, 390, 844, '2026-12-10', '16:33', 'day1633-sw23', aim=(207, 23, 180))
    live_shot(br, 390, 844, '2026-12-10', '16:33', 'day1633-nolabels', aim=(207, 23, 180), labels=False)
    # 지평선이 화면 가운데에 오도록 내려다본 낮·밤 (지평선 아래 처우 비교)
    live_shot(br, 390, 844, '2026-12-10', '16:33', 'day1633-horizon', aim=(180, 8, 80))
    live_shot(br, 390, 844, '2026-12-10', '22:00', 'night2200-horizon', aim=(180, 8, 80))
    # 해가 막 진 직후(박명) — 낮과 밤 사이가 어색하지 않은지
    live_shot(br, 390, 844, '2026-12-10', '17:40', 'dusk1740-horizon', aim=(240, 8, 80))
    # 레드라이트 모드 — 이름표 판·테두리·땅빛이 무너지지 않는지
    live_shot(br, 390, 844, '2026-12-10', '16:33', 'day1633-red', aim=(207, 23, 180), red=True)
    live_shot(br, 390, 844, '2026-12-10', '22:00', 'night2200-red', aim=(180, 8, 80), red=True)
    br.close()
if SRV:
    SRV.shutdown()
print('saved', SHOT)
