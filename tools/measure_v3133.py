#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.133 수치 측정 — 낮 지평선 위/아래 색·휘도, 지평선 아래 밝은 점, 전천 지도 낮 원판 색.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
      python3 tools/measure_v3133.py
"""
import io
import json
import pathlib
import sys

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3124 as V
from playwright.sync_api import sync_playwright

DISMISS = V.DISMISS


def lum(c):
    return round(0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2], 1)


def live(br, base, date_str, time_str, aim=(180, 6, 80)):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    pg.evaluate("""([az, alt, fov]) => {
      const L = OneulBam.live; L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
      OneulBam.redrawLive(); }""", aim)
    pg.wait_for_timeout(1500)
    rows = []
    for x in (40, 90, 140, 240, 300, 350):
        p = json.loads(pg.evaluate('JSON.stringify((' + V.PROFILE + ')([%d, 0.20, 0.98, 2]))' % x))
        if p['hz'] > 0 and p['above'] and p['below']:
            rows.append((x, p))
    st = pg.evaluate(V.BELOW)
    sun = pg.evaluate("() => (OneulBam.state.last.sunHor||{}).alt")
    ctx.close()
    return sun, rows, st, errs


def med(vals):
    vals = sorted(vals)
    return vals[len(vals) // 2]


def main():
    srv, base = T.local_server()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        for t in ('15:37', '16:20', '17:05', '22:00'):
            sun, rows, st, errs = live(br, base, '2026-12-11', t)
            above = [med([r[1]['above'][i] for r in rows]) for i in range(3)]
            below = [med([r[1]['below'][i] for r in rows]) for i in range(3)]
            d = [abs(above[i] - below[i]) for i in range(3)]
            print('%-6s sun %6.1f  above %-14s below %-14s d %-10s lum(above/below) %s/%s  BELOW %s err %s'
                  % (t, sun, above, below, d, lum(above), lum(below), st, errs[:1]))
        # 전천 지도 원판 가운데 색 (낮·밤)
        for tt in ('15:38', '22:00'):
            ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844))
            pg.wait_for_timeout(2200)
            pg.evaluate(DISMISS)
            pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', tt])
            pg.wait_for_timeout(1600)
            box = pg.evaluate("""() => {
              const cv = document.getElementById('skyMap');
              const disc = [...cv.children].find(e => e.tagName === 'circle');
              const r = disc.getBoundingClientRect();
              return { cx: r.x + r.width / 2, cy: r.y + r.height / 2, R: r.width / 2,
                       note: document.getElementById('skyMapNote').textContent };
            }""")
            # 원판 안에서 별·선이 없는 자리(중심에서 위로 0.42R, 좌우 ±8px) 색
            clip = {'x': box['cx'] - 8, 'y': box['cy'] - box['R'] * 0.42 - 8, 'width': 16, 'height': 16}
            png = pg.screenshot(clip=clip)
            im = Image.open(io.BytesIO(png)).convert('RGB')
            px = list(im.getdata())
            avg = [round(sum(c[i] for c in px) / len(px)) for i in range(3)]
            print('skymap %-6s disc 색 %-14s lum %-5s R %d note %r err %s'
                  % (tt, avg, lum(avg), round(box['R']), box['note'], errs[:1]))
            ctx.close()
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
