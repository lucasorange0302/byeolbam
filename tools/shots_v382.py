#!/usr/bin/env python3
"""v3.82 검증 스크린샷 — 라이브(수동 천정 통과) · 오늘 밤(서울) · 전천 지도(은하수)."""
import sys, base64, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = pathlib.Path(__file__).resolve().parent / 'out'
ROOT = pathlib.Path(__file__).resolve().parent.parent


def shot(pg, name):
    pg.screenshot(path=str(OUT / ('v382_%s.png' % name)))


def main(base=None):
    srv = None
    if not base:
        srv, base = T.local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale='ko-KR',
                             timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.removeItem('site');}catch(e){}")
        pg = ctx.new_page()
        pg.goto(base + '/mobile.html#live', wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => {
          const sp = document.getElementById('bwSplash'); if (sp) { sp.style.display='none'; sp.remove(); }
          const w = document.getElementById('bwWelcome'); if (w) { w.hidden = true; w.remove(); }
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
        }""")
        pg.wait_for_timeout(400)
        shot(pg, 'live_390_before')
        # 수동 드래그로 천정 통과 — 중간(천정)과 통과 뒤를 촬영
        info = pg.evaluate("""async () => {
          const L = window.LiveSky, st = document.getElementById('liveStage'), r = st.getBoundingClientRect();
          const cx = Math.round(r.left + r.width/2), cy = Math.round(r.top + r.height/2);
          L.setView(150, 0, 70, 0);
          const fire=(t,y,b)=>st.dispatchEvent(new PointerEvent(t,{pointerId:9,pointerType:'touch',isPrimary:true,bubbles:true,cancelable:true,clientX:cx,clientY:cy+y,button:0,buttons:b}));
          fire('pointerdown',0,1);
          const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
          for(let i=1;i<=18;i++){ await wait(8); fire('pointermove', 55*i, 1); }
          L.cancelInertia();
          const atPole = L.state();
          for(let i=19;i<=30;i++){ await wait(8); fire('pointermove', 55*i, 1); }
          await wait(8); fire('pointerup', 55*30, 0);
          L.cancelInertia();
          await wait(120);
          const after = L.state();
          return { pole: {alt: +atPole.alt.toFixed(1), az: +atPole.az.toFixed(1), roll: +atPole.roll.toFixed(1)},
                   after: {alt: +after.alt.toFixed(1), az: +after.az.toFixed(1), roll: +after.roll.toFixed(1)} };
        }""")
        print('drag', info)
        shot(pg, 'live_390_past_zenith')
        pg.evaluate("window.LiveSky.setView(180, 30, 70, 0)")
        pg.wait_for_timeout(200)
        pg.evaluate("window.__views.go('today')")
        pg.wait_for_timeout(900)
        shot(pg, 'today_390_seoul')
        pg.evaluate("window.__views.go('skymap')")
        pg.wait_for_timeout(1200)
        shot(pg, 'skymap_390')
        ctx.close()
        # 데스크톱
        ctx = br.new_context(viewport={'width': 1280, 'height': 800}, locale='ko-KR',
                             timezone_id='Asia/Seoul', service_workers='block')
        pg = ctx.new_page()
        pg.goto(base + '/desktop.html#today', wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("try{document.getElementById('bwSplash')?.remove();}catch(e){}")
        shot(pg, 'today_1280_seoul')
        ctx.close()
        br.close()
    if srv:
        srv.shutdown()


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
