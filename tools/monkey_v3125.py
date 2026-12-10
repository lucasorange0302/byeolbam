#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 오후 5시 점검 — 구역별 버튼 전수 클릭(몽키) 감사

  LD_LIBRARY_PATH=... python3 tools/monkey_v3125.py https://parallax-kr.vercel.app [390|1280]

  각 화면의 버튼·탭을 하나씩 눌러 콘솔 오류·페이지 예외를 모으고, 누른 뒤 화면에
  새로 뜬 오류 문구(NaN/undefined)와 가로 넘침을 기록합니다. 되돌릴 수 없는 동작
  (삭제·탈퇴·로그아웃·전송·결제)은 건너뜁니다.
"""
import json
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
W = int(sys.argv[2]) if len(sys.argv) > 2 else 390
H = 844 if W < 700 else 800
PATH = 'mobile.html' if W < 900 else 'desktop.html'
MOBILE = W < 900
VIEWS = ['today', 'live', 'skymap', 'catalog', 'lab', 'guide', 'sites', 'plan',
         'mysky', 'board', 'calendar', 'science', 'learn', 'records', 'news', 'manual', 'mypage']
SKIP = ['삭제', '지우기', '탈퇴', '로그아웃', '신고', '차단', '전체 삭제', '초기화', '보내기', '결제']
FIND = r"""() => {
  const sec = [...document.querySelectorAll('section[data-view]')].find(s => {
    const r = s.getBoundingClientRect(); return r.height > 0;
  });
  if (!sec) return [];
  return [...sec.querySelectorAll('button, [role=tab], [role=switch]')].map((b, i) => {
    const r = b.getBoundingClientRect();
    const st = getComputedStyle(b);
    return { i, id: b.id || '', txt: (b.textContent || '').trim().slice(0, 26),
             vis: r.width > 4 && r.height > 4 && st.display !== 'none' && st.visibility !== 'hidden' };
  }).filter(o => o.vis);
}"""
CLICK = """(i) => {
  const sec = [...document.querySelectorAll('section[data-view]')].find(s => s.getBoundingClientRect().height > 0);
  const els = [...sec.querySelectorAll('button, [role=tab], [role=switch]')].filter(b => {
    const r = b.getBoundingClientRect(); const st = getComputedStyle(b);
    return r.width > 4 && r.height > 4 && st.display !== 'none' && st.visibility !== 'hidden';
  });
  const b = els[i]; if (!b) return false; b.click(); return true;
}"""
CLEAN = """() => {
  document.querySelectorAll('.modal-close, .modal-x, [data-close], .lc-x, .ltc-x, .lch-x, .lf-close').forEach(e => {
    const r = e.getBoundingClientRect(); if (r.width > 0) { try { e.click(); } catch (err) {} }
  });
  document.querySelectorAll('.cookie-float, #cookieFloat').forEach(e => { e.style.display = 'none'; });
  const t = document.getElementById('toast'); if (t) t.classList.remove('show');
  document.querySelectorAll('.sheet-back, .drawer-back, .backdrop').forEach(e => { if (e.getBoundingClientRect().width > 0) { try { e.click(); } catch (err) {} } });
}"""
STATE = """() => {
  const de = document.documentElement;
  const txt = document.body.innerText || '';
  return { ov: de.scrollWidth - de.clientWidth,
           nan: (txt.match(/NaN|undefined|Infinity/g) || []).slice(0, 3),
           hash: location.hash };
}"""

report = []
with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for v in VIEWS:
        ctx, pg, errs = T.open_page(br, BASE, PATH, '#' + v, viewport=(W, H), mobile=MOBILE)
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }""")
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)
        btns = pg.evaluate(FIND)
        print('## %s — 버튼 %d' % (v, len(btns)))
        for i, b in enumerate(btns):
            if any(s in b['txt'] for s in SKIP):
                continue
            errs.clear()
            try:
                pg.evaluate(CLICK, i)
            except Exception:
                continue
            pg.wait_for_timeout(260)
            st = pg.evaluate(STATE)
            bad = errs[:2] if errs else (['NaN: ' + ','.join(st['nan'])] if st['nan'] else (['overflow %d' % st['ov']] if st['ov'] > 0 else []))
            if bad:
                report.append({'view': v, 'btn': b['txt'], 'id': b['id'], 'err': bad})
                print('   !! %s (%s) → %s' % (b['txt'], b['id'], json.dumps(bad, ensure_ascii=False)[:300]))
            pg.evaluate(CLEAN)
            if st['hash'] != '#' + v:
                pg.evaluate("v => { location.hash = '#' + v; }", v)
                pg.wait_for_timeout(700)
        errs.clear()
        ctx.close()
    br.close()

print('\n==== %d 화면 · 문제 %d ====' % (len(VIEWS), len(report)))
