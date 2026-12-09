#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.99 점검 — #manual 설명서·라이브 이름 레이어·뒤로 가기·320px 좁은 화면"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
OUT = '/workspace/screenshots/sweep1203'


def run(W, tag):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': W, 'height': 844 if W < 600 else 800},
                             is_mobile=W < 600, has_touch=W < 600, locale='ko-KR',
                             timezone_id='Asia/Seoul', user_agent=UA_M if W < 600 else None,
                             geolocation={'latitude': 37.5665, 'longitude': 126.9780},
                             permissions=['geolocation'])
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.goto(BASE + ('/mobile.html' if W < 600 else '/desktop.html'), wait_until='load')
        pg.wait_for_timeout(2600)
        pg.evaluate("""() => { const w = document.getElementById('bwWelcome'); if (w) w.remove();
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }""")

        # --- 설명서 화면
        pg.evaluate("() => { location.hash = '#manual'; }")
        pg.wait_for_timeout(1200)
        man = pg.evaluate("""() => { const s = document.getElementById('manual');
          const el = document.querySelector('main > section[data-view="manual"]') || s;
          const txt = el ? el.innerText : '';
          const rows = el.querySelectorAll('table tbody tr, .mn-row, li').length;
          const tables = el.querySelectorAll('table').length;
          const ov = Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth);
          const bad = [];
          ['NaN', 'undefined', '[object Object]'].forEach(w => { if (txt.indexOf(w) >= 0) bad.push(w); });
          // 가로 스크롤 있어도 되는 표는 section 폭 안에 있어야 함
          let wideTables = 0;
          el.querySelectorAll('table').forEach(t => { const r = t.getBoundingClientRect(); if (r.right > window.innerWidth + 1) wideTables++; });
          return { rows: rows, tables: tables, ov: ov, bad: bad, wideTables: wideTables,
                   len: txt.length, head: txt.replace(/\\s+/g, ' ').slice(0, 160) }; }""")
        print('[%s] manual :: %s' % (tag, json.dumps(man, ensure_ascii=False)))
        pg.screenshot(path='%s/%s-manual.png' % (OUT, tag), full_page=False)
        pg.screenshot(path='%s/%s-manual-full.png' % (OUT, tag), full_page=True)

        # --- 뒤로 가기: 다른 화면 → manual → back
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(800)
        pg.evaluate("() => { location.hash = '#manual'; }")
        pg.wait_for_timeout(900)
        pg.go_back()
        pg.wait_for_timeout(900)
        hist = pg.evaluate("() => ({ hash: location.hash, screen: document.body.dataset.screen })")
        print('[%s] back(from manual) :: %s' % (tag, json.dumps(hist, ensure_ascii=False)))

        # --- 라이브 하늘: 이름 레이어·시야 상한
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(2200)
        live = pg.evaluate("""() => { const s = document.getElementById('live');
          const txt = s ? s.innerText : '';
          const canvas = s ? s.querySelector('canvas') : null;
          const el = document.querySelector('main > section[data-view="live"]') || s;
          const ov = Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth);
          return { ov: ov, canvas: !!canvas, textLen: txt.length,
                   names: !!document.querySelector('[data-layer="names"], .lbl-names, .sky-name'),
                   head: txt.replace(/\\s+/g, ' ').slice(0, 120) }; }""")
        print('[%s] live :: %s' % (tag, json.dumps(live, ensure_ascii=False)))
        pg.screenshot(path='%s/%s-live.png' % (OUT, tag))
        print('[%s] errs :: %s' % (tag, json.dumps(errs[:6], ensure_ascii=False)))
        br.close()


run(int(sys.argv[2]) if len(sys.argv) > 2 else 390, sys.argv[3] if len(sys.argv) > 3 else 'm390')
