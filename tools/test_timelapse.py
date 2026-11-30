#!/usr/bin/env python3
"""타임랩스 도크(지도·라이브 두 곳) 동작 검증 + 스크린샷."""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / '별밤지도.html')
URL = pathlib.Path(TARGET).resolve().as_uri()
OUT = pathlib.Path('/workspace/work')
errors = []

READ = """() => {
  const docks = [...document.querySelectorAll('[data-tm]')];
  return docks.map(d => ({
    clock: d.querySelector('[data-tm-clock]').textContent,
    slider: d.querySelector('[data-tm-slider]').value,
    speed: d.querySelector('[data-tm-speed]').textContent,
    play: d.querySelector('[data-tm-play]').textContent,
    needle: d.querySelector('[data-tm-needle]') ? d.querySelector('[data-tm-needle]').getAttribute('transform') : null
  }));
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1280, 'height': 950}, device_scale_factor=2)
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL, wait_until='load')
    pg.wait_for_timeout(900)
    print('docks:', pg.evaluate("document.querySelectorAll('[data-tm]').length"))
    print('init :', json.dumps(pg.evaluate(READ), ensure_ascii=False))

    # 지도 쪽 재생 버튼
    pg.locator('.skymap-panel [data-tm-play]').click()
    pg.wait_for_timeout(600)
    print('+0.6s:', json.dumps(pg.evaluate(READ), ensure_ascii=False))
    pg.wait_for_timeout(1400)
    print('+2.0s:', json.dumps(pg.evaluate(READ), ensure_ascii=False))
    print('inputs:', pg.evaluate("({d:document.getElementById('dateInput').value, t:document.getElementById('timeInput').value, note:document.getElementById('skyMapNote').textContent})"))
    pg.locator('.skymap-panel [data-tm-play]').click()
    pg.wait_for_timeout(200)
    print('paused:', json.dumps(pg.evaluate(READ), ensure_ascii=False))

    # 다이얼 드래그 (오른쪽 위 = 빠르게)
    box = pg.locator('.skymap-panel [data-tm-dial]').bounding_box()
    cx, cy = box['x'] + box['width'] / 2, box['y'] + box['height'] * (27 / 40)
    pg.mouse.move(cx, cy - 12)
    pg.mouse.down()
    pg.mouse.move(cx + 26, cy - 16, steps=8)
    pg.mouse.up()
    pg.wait_for_timeout(200)
    print('dial right:', json.dumps(pg.evaluate(READ), ensure_ascii=False))
    pg.mouse.move(cx, cy - 12)
    pg.mouse.down()
    pg.mouse.move(cx - 26, cy - 10, steps=8)
    pg.mouse.up()
    pg.wait_for_timeout(200)
    print('dial left :', json.dumps(pg.evaluate(READ), ensure_ascii=False))

    # 슬라이더 + 일몰/지금
    pg.locator('.skymap-panel [data-tm-slider]').evaluate("el => { el.value='500'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
    pg.wait_for_timeout(300)
    print('slider500:', json.dumps(pg.evaluate(READ), ensure_ascii=False))
    pg.locator('.skymap-panel [data-tm-now]').click()
    pg.wait_for_timeout(300)
    print('now:', json.dumps(pg.evaluate(READ), ensure_ascii=False))

    # 스크린샷
    pg.locator('.skymap-panel').screenshot(path=str(OUT / 'dock-desktop.png'))
    pg.evaluate("document.getElementById('live').scrollIntoView()")
    pg.wait_for_timeout(800)
    pg.locator('.live-panel').screenshot(path=str(OUT / 'live-panel.png'))

    # 모바일
    m = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    m.on('pageerror', lambda e: errors.append('m-pageerror: ' + str(e)))
    m.goto(URL, wait_until='load')
    m.wait_for_timeout(900)
    m.locator('.skymap-panel').scroll_into_view_if_needed()
    m.wait_for_timeout(500)
    m.locator('.skymap-panel').screenshot(path=str(OUT / 'dock-mobile.png'))
    m.locator('.live-panel').scroll_into_view_if_needed()
    m.wait_for_timeout(600)
    m.locator('.live-panel').screenshot(path=str(OUT / 'live-mobile.png'))
    # 한 화면에 캔버스+도크가 들어오는지
    fit = m.evaluate("""() => {
      const s = document.querySelector('.live-stage').getBoundingClientRect();
      const d = document.querySelector('.tm-dock-live').getBoundingClientRect();
      return {stageH: Math.round(s.height), dockTop: Math.round(d.top), dockH: Math.round(d.height), vh: innerHeight, fits: d.bottom <= innerHeight};
    }""")
    print('mobile live fit:', json.dumps(fit))
    b.close()

print('오류:', errors[:10])
