import sys, json
sys.path.insert(0, 'tools')
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = 'tools/out'

srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
    # 1) 라이브 조작 시트(슬라이더)
    pg.evaluate("window.__views.go('live')")
    pg.wait_for_timeout(400)
    pg.evaluate("document.getElementById('liveToolsBtn').click()")
    pg.wait_for_timeout(500)
    pg.screenshot(path=OUT + '/v381_touch_controls.png')
    # 2) 타임랩스 도크
    pg.evaluate("document.getElementById('liveTimeBtn').click()")
    pg.wait_for_timeout(600)
    pg.screenshot(path=OUT + '/v381_touch_timelapse.png')
    # 3) D-Day 레일
    pg.evaluate("window.__views.go('today')")
    pg.wait_for_timeout(500)
    pg.evaluate("(()=>{const e=document.querySelector('.dday-rail'); if(e) e.scrollIntoView({block:'center'});})()")
    pg.wait_for_timeout(500)
    pg.screenshot(path=OUT + '/v381_touch_dday.png')
    # 4) FOV 카드
    pg.evaluate("window.__views.go('live')")
    pg.wait_for_timeout(500)
    pg.evaluate("document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(700)
    pg.screenshot(path=OUT + '/v381_touch_fov.png')
    pg.evaluate("document.querySelector('[data-fov-off]') && document.querySelector('[data-fov-off]').click()")
    # 5) 위성 패널
    pg.evaluate("document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(1400)
    pg.screenshot(path=OUT + '/v381_touch_sat.png')
    # 6) 게시판 + 업로드 폼
    pg.evaluate("window.__views.go('mysky')")
    pg.wait_for_timeout(700)
    pg.screenshot(path=OUT + '/v381_touch_mysky.png')
    pg.evaluate("(()=>{const b=[...document.querySelectorAll('button')].find(x=>/올리기/.test(x.textContent)); if(b) b.click();})()")
    pg.wait_for_timeout(600)
    pg.screenshot(path=OUT + '/v381_touch_mysky_form.png')
    # 7) 실험실 슬라이더
    pg.evaluate("window.__views.go('learn')")
    pg.wait_for_timeout(600)
    pg.evaluate("(()=>{const t=[...document.querySelectorAll('.learn-tab')].find(x=>/lab|실험/.test(x.textContent)); if(t) t.click();})()")
    pg.wait_for_timeout(900)
    pg.evaluate("(()=>{const e=document.querySelector('.sim-controls'); if(e) e.scrollIntoView({block:'center'});})()")
    pg.wait_for_timeout(400)
    pg.screenshot(path=OUT + '/v381_touch_sim.png')
    # 8) 모달 열기(도감 카드)
    pg.evaluate("window.__views.go('catalog')")
    pg.wait_for_timeout(600)
    pg.evaluate("(()=>{const c=document.querySelector('#catalog .obj-card'); if(c) c.click();})()")
    pg.wait_for_timeout(800)
    pg.screenshot(path=OUT + '/v381_touch_modal.png')
    print('errs', errs[:5])
    ctx.close(); br.close()
srv.shutdown()
