#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.126 검증 — 도감 관측 쉬운 순(머리 안내줄·배지) + 지도 도크 배치 + 레일."""
import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = '/workspace/screenshots/v3126'
os.makedirs(OUT, exist_ok=True)
srv, BASE = T.local_server()

def overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    # 1) 도감 — 관측 쉬운 순 머리 안내줄 + 카드 배지
    for w, h in ((390, 844), (1280, 900)):
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if w < 900 else 'desktop.html', '#catalog',
                                    viewport=(w, h), mobile=w < 900)
        pg.wait_for_timeout(2800)
        pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
        pg.select_option('#sortSelect', 'diff')
        pg.wait_for_timeout(1600)
        info = pg.evaluate("""() => {
          const e = document.querySelector('#ucEase');
          const cards = [...document.querySelectorAll('#catalogGrid .obj-card')];
          const kinds = {};
          cards.forEach(c => { const b = c.querySelector('.ease'); if (b) kinds[b.textContent] = (kinds[b.textContent]||0)+1; });
          const bad = cards.filter(c => !c.querySelector('.ease')).length;
          const ov = [];
          for (const c of cards) {
            const b = c.querySelector('.ease'), g = c.querySelector('.geo-now');
            if (!b || !g) continue;
            const rb = b.getBoundingClientRect(), rg = g.getBoundingClientRect();
            if (rb.right > rg.left + 0.5 && rb.left < rg.right) ov.push([b.textContent, rb.right, rg.left]);
            if (rb.right > c.getBoundingClientRect().right) ov.push(['out-of-card', b.textContent, rb.right, c.getBoundingClientRect().right]);
          }
          return {easeHidden: e ? e.hidden : null, easeText: e ? e.textContent.replace(/\\s+/g,' ').slice(0,120) : null,
                  kinds, noBadge: bad, overlap: ov.slice(0,5), n: cards.length,
                  docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
        }""")
        print(w, 'cat', info)
        pg.evaluate("() => { const e = document.querySelector('#ucEase') || document.querySelector('.uc-head'); if (e) e.scrollIntoView({block:'center'}); }")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(OUT, 'catalog-ease-head-%d.png' % w))
        # 사진·관측 불가 카드가 나오는 쪽(깊은 쪽) — 12쪽으로 이동
        pg.evaluate("""() => { for (let i=0;i<12;i++) document.querySelector('#ucNext').click(); }""")
        pg.wait_for_timeout(2500)
        info2 = pg.evaluate("""() => {
          const cards = [...document.querySelectorAll('#catalogGrid .obj-card')];
          const kinds = {};
          cards.forEach(c => { const b = c.querySelector('.ease'); if (b) kinds[b.textContent] = (kinds[b.textContent]||0)+1; });
          return {kinds, page: (document.querySelector('#ucPage')||{}).textContent,
                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
        }""")
        print(w, 'cat page13', info2)
        pg.evaluate("() => { const g = document.querySelector('#catalogGrid'); if (g) g.scrollIntoView({block:'start'}); }")
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(OUT, 'catalog-ease-deep-%d.png' % w))
        print('errs', errs[:2])
        ctx.close()

    # 2) 지도 도크 — 재생 중, 4폭
    for w, h in ((360, 780), (390, 844), (402, 874), (430, 932), (1280, 900)):
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if w < 900 else 'desktop.html', '#skymap',
                                    viewport=(w, h), mobile=w < 900)
        pg.wait_for_timeout(2400)
        pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
        for rev in (False, True):
            if rev:
                pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-dir]'); if (b) b.click(); }")
                pg.wait_for_timeout(300)
            pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-play]'); if (b) b.click(); }")
            pg.wait_for_timeout(1500)
            box = pg.evaluate("""() => {
              const d = document.querySelector('#skymapView .tm-dock');
              const r = el => { if (!el) return null; const b = el.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
              return {dock: r(d), readout: r(d.querySelector('.tm-readout')), clock: r(d.querySelector('[data-tm-clock]')),
                      sim: r(d.querySelector('[data-tm-sim]')), simTxt: (d.querySelector('[data-tm-sim]')||{}).textContent,
                      simHidden: (d.querySelector('[data-tm-sim]')||{}).hidden,
                      quick: r(d.querySelector('.tm-quick')), dial: r(d.querySelector('[data-tm-dial]')),
                      chips: [...d.querySelectorAll('.tm-chip')].map(r), play: r(d.querySelector('.tm-play')),
                      slide: r(d.querySelector('.tm-slide')), dockH: Math.round(d.getBoundingClientRect().height),
                      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
            }""")
            pairs = [('quick', 'dial'), ('clock', 'dial'), ('sim', 'dial'), ('readout', 'dial'), ('quick', 'sim')]
            bad = []
            for a, b in pairs:
                if box.get(a) and box.get(b) and overlap(box[a], box[b]):
                    # 서로 다른 줄이면 세로로 안 겹침 — overlap 함수가 이미 y까지 봄
                    bad.append([a, b])
            if box['dock']:
                for k in ('readout', 'dial', 'play', 'slide'):
                    v = box.get(k)
                    if v and (v[0] < box['dock'][0] - 0.5 or v[2] > box['dock'][2] + 0.5):
                        bad.append(['출구', k, v, box['dock']])
            print(w, 'rev' if rev else 'fwd', 'bad', bad, 'sim', box['simTxt'], box['simHidden'], 'h', box['dockH'], 'ovf', box['overflow'])
            pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-play]'); if (b) b.click(); }")
            pg.wait_for_timeout(300)
            pg.evaluate("() => { const d = document.querySelector('#skymapView .tm-dock'); if (d) d.scrollIntoView({block:'center'}); }")
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(OUT, 'dock-%s-%d.png' % ('rev' if rev else 'fwd', w)))
        print('errs', errs[:2])
        ctx.close()
    br.close()
srv.shutdown()
