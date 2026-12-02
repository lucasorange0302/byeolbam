#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.95 화면 기록 — 제보 화면 · 겨울밤 오리온 · 시야 180° (390·430 폭)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v395'); OUT.mkdir(parents=True, exist_ok=True)
BASE = sys.argv[1] if len(sys.argv) > 1 else None


def shots(br, base, w, h, tag):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');"
                        "localStorage.setItem('bw.site','seoul');}catch(e){}")
    pg = ctx.new_page()
    pg.goto(base + '/mobile.html#live', wait_until='domcontentloaded', timeout=30000)
    pg.wait_for_function('() => window.LiveSky && window.OneulBam && OneulBam.live', timeout=30000)
    pg.evaluate("() => { const s=document.getElementById('bwSplash'); if (s) s.remove(); }")
    pg.wait_for_timeout(900)
    for sel in ("[data-fv='keep']", '.fv-close', "#locHint [data-fv='keep']"):
        try:
            pg.click(sel, timeout=800)
            break
        except Exception:
            pass
    pg.wait_for_timeout(500)
    # ① 제보와 같은 남쪽 하늘 (157° · −53° · 69°)
    pg.evaluate("() => LiveSky.setView(157, -53, 69)")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / ('v395-south-%s.png' % tag)))
    # ② 겨울밤 오리온 (22:00 · 65°)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-02', '22:00')")
    pg.wait_for_timeout(900)
    pg.evaluate("""() => { const s=OneulBam.state, c=s.last||OneulBam.computeNight();
      const hh=Astro.equatorialToHorizontal(5.2,12.0,s.site.lat,s.site.lon,c.jd); LiveSky.setView(hh.az,hh.alt,65); }""")
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / ('v395-orion-%s.png' % tag)))
    # ③ 시야 180°
    pg.evaluate("() => LiveSky.setView(180, 30, 180)")
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / ('v395-fov180-%s.png' % tag)))
    ctx.close()


with sync_playwright() as p:
    srv = None
    if BASE is None:
        srv, base = T.local_server()
    else:
        base = BASE
    br = p.chromium.launch(args=['--no-sandbox'])
    shots(br, base, 390, 844, '390')
    shots(br, base, 430, 932, '430')
    br.close()
    if srv:
        srv.shutdown()
print('done')
