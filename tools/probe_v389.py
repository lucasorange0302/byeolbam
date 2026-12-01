#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.89 탐색 — 역재생·나침반 180° 보정·쿠키 흐림/떨림을 손으로 확인한다."""
import json
import math
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright


def qmul(a, b):
    return [a[0]*b[0]-a[1]*b[1]-a[2]*b[2]-a[3]*b[3],
            a[0]*b[1]+a[1]*b[0]+a[2]*b[3]-a[3]*b[2],
            a[0]*b[2]-a[1]*b[3]+a[2]*b[0]+a[3]*b[1],
            a[0]*b[3]+a[1]*b[2]-a[2]*b[1]+a[3]*b[0]]


def qaxis(ax, deg):
    h = math.radians(deg) / 2
    s = math.sin(h)
    return [math.cos(h), ax[0]*s, ax[1]*s, ax[2]*s]


def qrot(q, v):
    p = qmul(qmul(q, [0.0]+list(v)), [q[0], -q[1], -q[2], -q[3]])
    return p[1:]


def qeuler(a, b, g):
    return qmul(qmul(qaxis([0, 0, 1], a), qaxis([1, 0, 0], b)), qaxis([0, 1, 0], g))


def heading_of(q, v):
    x, y, z = qrot(q, v)
    az = math.degrees(math.atan2(x, y)) % 360
    return az, math.hypot(x, y), math.degrees(math.asin(max(-1, min(1, z))))


def main():
    srv, base = T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
        print('errs', errs[:3])

        # ---- 쿠키: 흐린 상태에서 눌리지 않는가
        print('cookie', pg.evaluate("()=>JSON.stringify(SpaceUI.cookieFloat())"))
        pg.evaluate("()=>{ const b=document.getElementById('liveTimeBtn'); const r=b.getBoundingClientRect();"
                    " SpaceUI.moveCookieFloat(r.left+6, r.top+6); }")
        pg.wait_for_timeout(300)
        st = json.loads(pg.evaluate("()=>JSON.stringify(SpaceUI.cookieFloat())"))
        print('over', st['over'], 'rect', st['rect'], 'btn', pg.evaluate(
            "()=>{const b=document.querySelector('.cookie-float .cookie-float-btn');"
            "const cs=getComputedStyle(b);return {pe:cs.pointerEvents, tr:cs.transition, tf:b.style.transform};}"))
        hit = pg.evaluate("""()=>{const b=document.querySelector('.cookie-float .cookie-float-btn');
            const r=b.getBoundingClientRect();
            const e=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2);
            return e? (e.id||e.className||e.tagName): 'none';}""")
        print('elementFromPoint', hit)
        pg.evaluate("()=>{ const b=document.getElementById('liveTimeBtn'); const r=b.getBoundingClientRect();"
                    " SpaceUI.moveCookieFloat(r.left, r.top-200); }")
        pg.wait_for_timeout(200)

        # ---- 역재생: 라이브 카드
        pg.evaluate("()=>document.getElementById('liveTimeBtn').click()")
        pg.wait_for_timeout(300)
        pg.click('#ltcDir [data-dir="-1"]')
        pg.wait_for_timeout(150)
        print('dir btn', pg.evaluate("()=>[...document.querySelectorAll('#ltcDir [data-dir]')].map(b=>b.textContent+'|'+b.getAttribute('aria-pressed'))"))
        print('lbl0', pg.evaluate("()=>document.getElementById('ltcPlayLbl').textContent"))
        pg.evaluate("()=>{ OneulBam.state.tmSpeed = 30; }")
        pg.click('#ltcPlay')
        pg.wait_for_timeout(1600)
        p1 = json.loads(pg.evaluate("()=>JSON.stringify(LiveSky.play())"))
        print('playing', p1)
        print('lbl', pg.evaluate("()=>document.getElementById('ltcPlayLbl').textContent"),
              '|', pg.evaluate("()=>document.getElementById('ltcNow').textContent"),
              '|', pg.evaluate("()=>document.getElementById('liveTimeBtn').textContent"))
        pg.click('#ltcPlay')
        pg.wait_for_timeout(200)

        # ---- 역재생: 전천 지도 도크
        pg.evaluate("()=>{ location.hash='#skymap'; }")
        pg.wait_for_timeout(800)
        dock = pg.evaluate("()=>[...document.querySelectorAll('[data-tm]')].length")
        print('docks', dock)
        pg.evaluate("()=>{ const d=[...document.querySelectorAll('[data-tm]')].find(d=>d.querySelector('[data-tm-dir]')); d.querySelector('[data-tm-dir]').click(); d.querySelector('[data-tm-play]').click(); }")
        pg.wait_for_timeout(1500)
        print('tm', json.loads(pg.evaluate("()=>JSON.stringify(LiveSky.play())")),
              pg.evaluate("()=>document.querySelector('[data-tm-clock]').textContent"),
              pg.evaluate("()=>document.querySelector('[data-tm-speed]').textContent"))
        pg.evaluate("()=>document.querySelector('[data-tm-play]').click()")

        # ---- 나침반 합성 표본
        res = pg.evaluate("""(rows)=>{
            LiveSky.enableSensor();
            const out=[];
            for (const r of rows){
              let last=null;
              for (let i=0;i<80;i++) last=LiveSky.feed({alpha:r.alpha,beta:r.beta,gamma:r.gamma,heading:r.heading}, 0.016);
              const st=LiveSky.state();
              out.push({beta:r.beta, gamma:r.gamma, az:+st.az.toFixed(2), comp: st.compass==null?null:+st.compass.toFixed(2),
                        camAlt: last&&last.cam?+last.cam.alt.toFixed(2):null, want:r.want});
            }
            LiveSky.disableSensor();
            return JSON.stringify(out);
        }""", [])
        print('compass baseline', res)

        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
