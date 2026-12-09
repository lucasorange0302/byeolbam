#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""뒤로 가기 동작 정밀 확인 — 실제 내비 클릭 경로"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


def st(pg, label):
    s = pg.evaluate("() => ({ h: location.hash, s: document.body.dataset.screen, n: history.length,"
                    " top: Math.round(window.scrollY) })")
    print('  %-28s %s' % (label, json.dumps(s, ensure_ascii=False)))
    return s


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                         geolocation={'latitude': 37.5665, 'longitude': 126.9780}, permissions=['geolocation'])
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(2400)
    pg.evaluate("() => { const w = document.getElementById('bwWelcome'); if (w) w.remove(); const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }")
    st(pg, 'load')

    # 더보기 → 설명서
    pg.click('#tabMore'); pg.wait_for_timeout(600)
    st(pg, 'more open')
    pg.click('#moreMenu [data-nav="manual"], #moreMenu a[href="#manual"]'); pg.wait_for_timeout(900)
    st(pg, 'click 설명서')

    pg.go_back(); pg.wait_for_timeout(900)
    st(pg, 'back #1')

    # 하단 탭 경로: 라이브 → 도감 → back
    pg.click('#tabBar [data-nav="live"]'); pg.wait_for_timeout(800)
    st(pg, 'tab live')
    pg.click('#tabBar [data-nav="catalog"]'); pg.wait_for_timeout(900)
    st(pg, 'tab catalog')
    pg.go_back(); pg.wait_for_timeout(900)
    st(pg, 'back #2')

    # 창(모달) 뒤로 가기: 도감 카드 열기 → back
    opened = pg.evaluate("() => { const c = document.querySelector('#catalog .cat-card, #catGrid > *'); if (c) { c.click(); return true; } return false; }")
    pg.wait_for_timeout(1000)
    mod = pg.evaluate("() => { const m = document.querySelector('.cat-modal, #catModal, [data-cat-modal]'); return m ? { hidden: m.hidden, cls: m.className } : null; }")
    print('  card opened=%s modal=%s' % (opened, json.dumps(mod, ensure_ascii=False)))
    st(pg, 'card open')
    pg.go_back(); pg.wait_for_timeout(900)
    mod2 = pg.evaluate("() => { const m = document.querySelector('.cat-modal, #catModal, [data-cat-modal]'); return m ? { hidden: m.hidden, cls: m.className } : null; }")
    print('  after back modal=%s' % json.dumps(mod2, ensure_ascii=False))
    st(pg, 'back #3')
    br.close()
