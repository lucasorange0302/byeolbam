#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.93 실서버 스크린샷 — 지평선 아래 큰부리새자리 이름 · 전천 지도 이름 · 버전.

  python3 tools/shots_v393.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v393')
OUT.mkdir(parents=True, exist_ok=True)
HOST = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')

CLEAN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = document.querySelector('#firstVisit [data-fv="keep"]');
  if (keep) keep.click();
  const dis = document.querySelector('#locDismiss, [data-loc-dismiss], #firstVisit [data-fv="dismiss"]');
  if (dis) dis.click();
  document.querySelectorAll('.toast').forEach(e => e.remove());
}"""

LOOK_TUC = """(fov) => {
  const s = OneulBam.state;
  const jd = (s.last || OneulBam.computeNight()).jd;
  const h = Astro.equatorialToHorizontal(23.2, -64, s.site.lat, s.site.lon, jd);
  LiveSky.setView(h.az, h.alt + 6, fov);
  return JSON.stringify({alt: +h.alt.toFixed(1), names: LiveSky.conLabels().map(o => o.abbr)});
}"""


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
            mobile = w < 800
            url = HOST + ('/mobile.html' if mobile else '/desktop.html') + '#live'
            ctx, pg, errs = T.open_page(br, HOST, 'mobile.html' if mobile else 'desktop.html', '#live',
                                        viewport=(w, h), mobile=mobile, url=url)
            pg.evaluate(CLEAN)
            pg.wait_for_timeout(300)
            for fov, suffix in ((65, 'fov65'), (85, 'fov85')):
                info = json.loads(pg.evaluate(LOOK_TUC, fov))
                pg.wait_for_timeout(150)
                pg.screenshot(path=str(OUT / ('live-tuc-%s-%s.png' % (tag, suffix))))
                print(tag, suffix, json.dumps(info, ensure_ascii=False)[:220], 'errs', errs[:2])
            ctx.close()

        ctx, pg, errs = T.open_page(br, HOST, 'mobile.html', '#skymap', viewport=(390, 844),
                                    url=HOST + '/mobile.html#skymap')
        pg.evaluate(CLEAN)
        pg.wait_for_timeout(400)
        n = pg.evaluate("() => document.querySelectorAll('#skyMap .sky-con-name').length")
        print('skymap labels', n, 'errs', errs[:2])
        pg.screenshot(path=str(OUT / 'skymap-390.png'))
        ctx.close()
        br.close()


main()
