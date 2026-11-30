#!/usr/bin/env python3
"""브라우저에서 별밤지도.html 을 실제로 열어 오류·NaN·별자리 수를 확인한다."""
import json, sys, pathlib, re
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / '별밤지도.html')
URL = pathlib.Path(TARGET).resolve().as_uri()

errors, logs = [], []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1280, 'height': 900})
    pg.on('console', lambda m: (logs.append(m.type + ': ' + m.text),
                                errors.append(m.text) if m.type == 'error' else None))
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(1500)

    info = pg.evaluate("""() => {
      const D = window.SKY_DATA || {};
      const svg = document.getElementById('skyMap');
      const out = {
        stars: D.stars ? D.stars.length : 0,
        cons: D.constellations ? D.constellations.length : 0,
        svgCircles: svg ? svg.querySelectorAll('circle').length : 0,
        svgPaths: svg ? svg.querySelectorAll('path').length : 0,
        svgTexts: svg ? svg.querySelectorAll('text').length : 0,
        conLabels: svg ? svg.querySelectorAll('text.sky-con-name').length : 0,
        svgLen: svg ? svg.innerHTML.length : 0,
        nanSvg: svg ? /NaN|undefined/.test(svg.innerHTML) : true,
        bodyNan: /NaN|undefined/.test(document.body.innerText),
        lineStarts: D.constellations ? D.constellations.reduce((s,c)=>s+c.lines.length,0) : 0,
        badIdx: D.constellations ? D.constellations.some(c => c.lines.some(([a,b]) => !(a>=0 && a<D.stars.length && b>=0 && b<D.stars.length))) : true,
        dupNames: (() => { const s=new Set(), d=[]; (D.stars||[]).forEach(x=>{ if(s.has(x[0])) d.push(x[0]); s.add(x[0]); }); return d.slice(0,5); })(),
        badStars: (D.stars||[]).filter(x => !isFinite(x[1]) || !isFinite(x[2]) || !isFinite(x[3])).length,
        badCons: (D.constellations||[]).filter(c => !isFinite(c.raH) || !isFinite(c.decD)).length,
      };
      return out;
    }""")
    print(json.dumps(info, ensure_ascii=False, indent=1))

    # 라이브 뷰까지 그려 본다
    pg.evaluate("document.querySelector('#live')?.scrollIntoView()")
    pg.wait_for_timeout(1200)
    live = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas');
      if (!cv) return {ok:false};
      const ctx = cv.getContext('2d');
      const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
      let lit = 0;
      for (let i = 0; i < d.length; i += 4) if (d[i] + d[i+1] + d[i+2] > 90) lit++;
      return {ok:true, w:cv.width, h:cv.height, lit};
    }""")
    print('live:', json.dumps(live))
    pg.screenshot(path=str(ROOT.parent / 'work/shot-live.png'), full_page=False)
    b.close()

print('\n콘솔 오류 %d건' % len(errors))
for e in errors[:15]:
    print(' !', e)
sys.exit(1 if errors else 0)
