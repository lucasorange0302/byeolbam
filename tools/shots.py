#!/usr/bin/env python3
"""전천 지도·라이브 뷰를 실제 브라우저로 띄워 확인하고 스크린샷을 남긴다."""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / '별밤지도.html')
URL = pathlib.Path(TARGET).resolve().as_uri()
OUT = pathlib.Path('/workspace/work')

errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1280, 'height': 950}, device_scale_factor=2)
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(800)

    # 밤 22시로 고정
    pg.evaluate("""() => {
      const d = new Date();
      const s = d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
      window.OneulBam.setViewDate(s, '22:00');
    }""")
    pg.wait_for_timeout(900)

    pg.locator('#skyMap').screenshot(path=str(OUT / 'map.png'))
    pg.screenshot(path=str(OUT / 'map-section.png'), clip=None)

    # 별자리 클릭 → 인스펙터
    res = pg.evaluate("""() => {
      const svg = document.getElementById('skyMap');
      const g = svg.querySelector('[data-sky^="con:"]');
      if (!g) return {ok:false};
      g.dispatchEvent(new MouseEvent('click', {bubbles:true}));
      const box = document.getElementById('skyInspector');
      return {ok:true, key:g.getAttribute('data-sky'), html:box.innerHTML.slice(0,200), visible:!!box.offsetHeight};
    }""")
    print('con click:', json.dumps(res, ensure_ascii=False)[:400])
    pg.wait_for_timeout(300)
    pg.locator('#skyInspector').screenshot(path=str(OUT / 'inspector-con.png'))

    # 별 클릭
    res2 = pg.evaluate("""() => {
      const svg = document.getElementById('skyMap');
      const el = svg.querySelector('[data-sky^="star:"]');
      if (!el) return {ok:false};
      el.dispatchEvent(new MouseEvent('click', {bubbles:true}));
      const box = document.getElementById('skyInspector');
      return {ok:true, html:box.innerHTML.slice(0,160)};
    }""")
    print('star click:', json.dumps(res2, ensure_ascii=False)[:300])

    # 라이브 뷰
    pg.evaluate("document.getElementById('live').scrollIntoView()")
    pg.wait_for_timeout(1200)
    pg.locator('#liveStage').screenshot(path=str(OUT / 'live-stage.png'))

    stats = pg.evaluate("""() => {
      const lb = window.OneulBam.live;
      return {hits: lb.hits.length, conHits: lb.hits.filter(h=>h.kind==='con').length,
              starHits: lb.hits.filter(h=>h.kind==='star').length,
              fov: lb.fov, labels: lb.labels};
    }""")
    print('live stats:', json.dumps(stats))

    # 줌인 상태도
    pg.evaluate("window.OneulBam.live.fov = 35; window.OneulBam.live.az = 180; window.OneulBam.live.alt = 45;")
    pg.evaluate("document.getElementById('liveZoomIn')?.click()")
    pg.wait_for_timeout(1000)
    pg.locator('#liveStage').screenshot(path=str(OUT / 'live-zoom.png'))

    pg.evaluate("document.getElementById('skyMap')?.scrollIntoView()")
    pg.wait_for_timeout(300)
    b.close()

print('오류', errors[:10])
