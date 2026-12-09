#!/usr/bin/env python3
"""실서버 검증 — Vercel · GitHub Pages 에서 학습관이 오류 없이 뜨고 넘치지 않는지."""
import pathlib, sys
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/live'); OUT.mkdir(parents=True, exist_ok=True)
SITES = [('vercel', 'https://parallax-kr.vercel.app/'), ('gh', 'https://lucasorange0302.github.io/parallax/')]

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for tag, url in SITES:
        for (vw, vh, page) in [(390, 844, 'mobile.html'), (1280, 800, 'desktop.html')]:
            ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2)
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
            pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg.goto(url + page + '?lu=lu-middle-1#learn', wait_until='load')
            pg.wait_for_timeout(3500)
            pg.evaluate("""() => {
              const fv=document.getElementById('firstVisit'); if(fv&&!fv.hidden){const k=fv.querySelector('[data-fv="keep"]'); if(k)k.click();}
              const w=document.getElementById('bwWelcome'); if(w){const x=w.querySelector('[data-bww-close]'); if(x)x.click();}
            }""")
            pg.wait_for_timeout(700)
            info = pg.evaluate("""() => {
              const open = document.querySelector('.learn-unit.is-open');
              const figs = document.querySelectorAll('.lu-figure, .lu-fig-grid').length;
              const ovf = document.documentElement.scrollWidth - document.documentElement.clientWidth;
              const svgs = Array.from(document.querySelectorAll('.lu-figure svg, .lu-fig-grid svg')).map(s => Math.round(s.getBoundingClientRect().width));
              return {unit: open ? open.id : null, title: open ? open.querySelector('.lu-title').textContent : null,
                      figs, pageOverflow: ovf, svgW: svgs.slice(0,6), sims: document.querySelectorAll('.sim').length};
            }""")
            print(tag, vw, info, 'errors:', errs[:3])
            el = pg.query_selector('#lu-middle-1')
            if el:
                el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
                el.screenshot(path=str(OUT / ('live-%s-%d.png' % (tag, vw))))
            # 검색 동작 확인
            pg.evaluate("() => { const b=document.querySelector('.learn-level[data-level=\"elementary\"]'); if(b) b.click(); }")
            pg.wait_for_timeout(400)
            pg.fill('#luSearch', '우주배경복사')
            pg.wait_for_timeout(700)
            print('   search:', pg.evaluate("() => ({n: document.querySelectorAll('.lu-result').length, note: (document.getElementById('luSearchNote')||{}).textContent})"))
            ctx.close()
    b.close()
print('done')
