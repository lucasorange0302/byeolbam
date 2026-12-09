#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.92 실서버 스크린샷 — 🌐 자북 편각 카드 · 🧭 정확도 안내 배너 · 버전.

  python3 tools/shots_v392.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v392')
OUT.mkdir(parents=True, exist_ok=True)
HOST = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')

CLEAN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = document.querySelector('#firstVisit [data-fv="keep"]');
  if (keep) keep.click();
  document.querySelectorAll('.toast').forEach(e => e.remove());
  if (!document.getElementById('shothide')) {
    const st = document.createElement('style'); st.id = 'shothide';
    st.textContent = '.first-visit-wrap{display:none!important}';
    document.head.appendChild(st);
  }
}"""

FEED = """(n) => { for (let k = 0; k < n; k++)
  LiveSky.feed({alpha: 280, beta: 107, gamma: 0, heading: 71, acc: 48}, 0.016); }"""


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
            mobile = w < 800
            ctx, pg, errs = T.open_page(br, HOST, 'mobile.html' if mobile else 'desktop.html', '#live',
                                        viewport=(w, h), mobile=mobile,
                                        url=HOST + ('/mobile.html' if mobile else '/desktop.html') + '#live')
            pg.evaluate(CLEAN)
            pg.wait_for_timeout(300)

            pg.evaluate("async () => { LiveSky.enableSensor(); await new Promise(d => setTimeout(d, 60)); }")
            pg.evaluate(FEED, 40)
            pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
            pg.wait_for_timeout(520)
            print(tag, 'decl', pg.evaluate("() => document.querySelector('#liveMagDeclState').textContent"),
                  'errs', errs[:2])
            pg.screenshot(path=str(OUT / ('live-declcard-%s.png' % tag)))

            if tag == '390':
                pg.evaluate("() => document.querySelector('#liveMagDecl').click()")
                pg.wait_for_timeout(220)
                pg.screenshot(path=str(OUT / 'live-declcard-off-390.png'))
                pg.evaluate("() => document.querySelector('#liveMagDecl').click()")
                pg.wait_for_timeout(200)

            # 배너 — 시트를 닫고 정확도 48° 를 2.5초 넘게
            pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
            pg.wait_for_timeout(320)
            pg.evaluate(FEED, 190)
            pg.wait_for_timeout(200)
            print(tag, 'hint', pg.evaluate("() => JSON.stringify(LiveSky.compHint())"),
                  'fv', pg.evaluate("() => { const w = document.querySelector('.first-visit-wrap'); return w ? getComputedStyle(w).display + '/' + document.querySelector('#firstVisit').hidden : null; }"))
            pg.screenshot(path=str(OUT / ('live-comphint-%s.png' % tag)))
            ctx.close()

        # 버전 — ☰ 더보기 하단
        ctx, pg, errs = T.open_page(br, HOST, 'mobile.html', '#live', viewport=(390, 844),
                                    url=HOST + '/mobile.html#live')
        pg.evaluate(CLEAN)
        pg.evaluate("""() => {
          const b = document.querySelector('#moreBtn, [data-more], .more-btn')
            || [...document.querySelectorAll('button, a')].find(e => (e.textContent || '').includes('더보기'));
          if (b) b.click();
        }""")
        pg.wait_for_timeout(800)
        pg.evaluate("() => { const e = document.querySelector('#appVer'); if (e) e.scrollIntoView({block: 'end'}); }")
        pg.wait_for_timeout(400)
        print('ver', pg.evaluate("() => document.querySelector('#appVer').textContent"))
        pg.screenshot(path=str(OUT / 'ver-392.png'))
        br.close()


if __name__ == '__main__':
    main()
