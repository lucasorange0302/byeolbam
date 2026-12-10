#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.126 — 라이브 상단 HUD 칩과 별자리·별 이름표가 겹치는지 24방위 × 3고도로 확인."""
import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = '/workspace/screenshots/v3126'
os.makedirs(OUT, exist_ok=True)
srv, BASE = T.local_server()

JS = r"""
(a) => {
  const az = a.az, alt = a.alt, fov = a.fov;
  LiveSky.setView(az, alt, fov);
  const cv = document.querySelector('#liveStage canvas');
  const c = cv.getBoundingClientRect();
  const chips = [...document.querySelectorAll('#liveStage .live-hud-top .live-chip')].map(el => {
    const r = el.getBoundingClientRect();
    return {x: r.left - c.left, y: r.top - c.top, w: r.width, h: r.height, t: el.textContent.trim().slice(0,10)};
  });
  const ctx = cv.getContext('2d');
  const labels = LiveSky.conLabels().map(o => Object.assign({}, o, {align: 'center'}))
    .concat(LiveSky.starLabels().map(o => ({name: o.name, x: o.x, y: o.y, align: 'left'})));
  const bad = [];
  for (const l of labels) {
    let ctxFont;
    if (l.align === 'center') {
      const size = l.rank === 1 ? 12 : l.rank === 2 ? 10.5 : 9.5;
      ctxFont = (l.rank === 1 ? '700 ' : '600 ') + size + 'px system-ui, sans-serif';
    } else ctxFont = '600 11px system-ui, sans-serif';
    ctx.font = ctxFont;
    const w = ctx.measureText(l.name).width;
    const box = l.align === 'center' ? {x: l.x - w / 2, y: l.y - 9, w: w, h: 13}
                                     : {x: l.x, y: l.y - 9, w: w, h: 13};
    for (const ch of chips) {
      if (box.x < ch.x + ch.w && box.x + box.w > ch.x && box.y < ch.y + ch.h && box.y + box.h > ch.y) {
        bad.push({name: l.name, label: [Math.round(box.x), Math.round(box.y), Math.round(w)],
                  chip: [ch.t, Math.round(ch.x), Math.round(ch.y), Math.round(ch.w)]});
      }
    }
  }
  return {labels: labels.length, chips: chips.length, bad: bad.slice(0, 6), nbad: bad.length,
          chipBoxes: (OneulBam.live && OneulBam.live.__chipBoxes) || null};
}
"""

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    total_bad = 0
    for w, h, mobile in ((390, 844, True), (1280, 900, False)):
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if mobile else 'desktop.html', '#live',
                                    viewport=(w, h), mobile=mobile)
        pg.wait_for_timeout(3000)
        pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); if (window.bwCookie) bwCookie.hide && bwCookie.hide(); }")
        # 밤 시각으로 — 오늘 밤 22시
        pg.wait_for_function("() => window.OneulBam && typeof OneulBam.setViewDate === 'function' && window.LiveSky")
        pg.evaluate("() => { const d = new Date(); const ds = d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); OneulBam.setViewDate(ds, '22:30'); }")
        pg.wait_for_timeout(2500)
        pg.evaluate("() => { LiveSky.setView(0, 45, 65); LiveSky.redraw(); }")
        pg.wait_for_timeout(1200)
        worst = 0
        for alt in (20, 45, 70):
            for k in range(0, 24):
                az = k * 15
                pg.evaluate(JS, {'az': az, 'alt': alt, 'fov': 65})
                pg.wait_for_timeout(150)
                # 같은 프레임의 칩 상자·이름표를 함께 읽습니다(한 번 더 확정)
                r = pg.evaluate("""() => {
                  const cv = document.querySelector('#liveCanvas');
                  const c = cv.getBoundingClientRect();
                  const chips = [...document.querySelectorAll('#liveStage .live-hud-top .live-chip')].map(el => {
                    const q = el.getBoundingClientRect();
                    return {x: q.left - c.left, y: q.top - c.top, w: q.width, h: q.height, t: el.textContent.trim().slice(0,10)};
                  });
                  const ctx = cv.getContext('2d');
                  const labels = LiveSky.conLabels().map(o => Object.assign({}, o, {align: 'center'}))
                    .concat(LiveSky.starLabels().map(o => ({name: o.name, x: o.x, y: o.y, align: 'left'})));
                  const bad = [];
                  for (const l of labels) {
                    let ctxFont, w;
                    if (l.align === 'center') {
                      const size = l.rank === 1 ? 12 : l.rank === 2 ? 10.5 : 9.5;
                      ctxFont = (l.rank === 1 ? '700 ' : '600 ') + size + 'px system-ui, sans-serif';
                    } else ctxFont = '600 11px system-ui, sans-serif';
                    ctx.font = ctxFont;
                    w = ctx.measureText(l.name).width;
                    const box = l.align === 'center' ? {x: l.x - w / 2, y: l.y - 9, w: w, h: 13}
                                                     : {x: l.x, y: l.y - 9, w: w, h: 13};
                    for (const ch of chips) {
                      if (box.x < ch.x + ch.w && box.x + box.w > ch.x && box.y < ch.y + ch.h && box.y + box.h > ch.y) {
                        bad.push({name: l.name, label: [Math.round(box.x), Math.round(box.y), Math.round(w)],
                                  chip: [ch.t, Math.round(ch.x), Math.round(ch.y), Math.round(ch.w)]});
                      }
                    }
                  }
                  return {labels: labels.length, chips: chips.length, bad: bad.slice(0,6), nbad: bad.length};
                }""")
                if r['nbad']:
                    total_bad += r['nbad']
                    print('  겹침', {'az': az, 'alt': alt, **{k2: r[k2] for k2 in ('nbad', 'bad')}})
                worst = max(worst, r['nbad'])
                if k == 0 and alt == 45:
                    print(w, 'labels', r['labels'], 'chips', r['chips'])
        print(w, '최악 겹침', worst)
        # 스크린샷 — 한 방위
        pg.evaluate(JS, {'az': 167, 'alt': 53, 'fov': 65})
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(OUT, 'live-hud-%d.png' % w))
        print('errs', errs[:2])
        ctx.close()
    br.close()
srv.shutdown()
print('TOTAL_OVERLAP', total_bad)
