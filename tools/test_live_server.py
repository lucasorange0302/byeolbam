#!/usr/bin/env python3
"""별너울 실서버 점검 — 화면별 콘솔 오류·가로 넘침 0, 실제 뉴스 번역 경로(가짜 응답 없이).

  python3 tools/test_live_server.py https://parallax-kr.vercel.app/
"""
import sys, re, pathlib
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app/'
BASE = URL if URL.endswith('/') else URL + '/'
SHOTS = pathlib.Path('/workspace/screenshots'); SHOTS.mkdir(parents=True, exist_ok=True)
VIEWS = ['today', 'skymap', 'live', 'catalog', 'news', 'spacearchive', 'calendar', 'sites', 'lab', 'guide', 'science', 'learn', 'plan']
PASS, FAIL = [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name + ((' — ' + str(info)) if info and not cond else ''))
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


def run(pw, page_name, vp, tag):
    errs = []
    b = pw.chromium.launch()
    pg = b.new_page(viewport=vp, has_touch=(vp['width'] < 800), is_mobile=(vp['width'] < 800), device_scale_factor=2)
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg.goto(BASE + page_name + '#today', wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const fv = document.getElementById('firstVisit');
        if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
        const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); } }""")
    pg.wait_for_timeout(500)
    print('\n== %s (%dx%d)' % (tag, vp['width'], vp['height']))
    over = []
    for v in VIEWS:
        pg.evaluate("(v) => { location.hash = '#' + v; }", v)
        pg.wait_for_timeout(650)
        o = pg.evaluate("""() => {
          const d = document.documentElement;
          const vw = window.innerWidth;
          let worst = 0, who = '';
          document.querySelectorAll('main *').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width < 1 || r.height < 1) return;
            if (el.closest('[style*="overflow"], .sg-track, .tm-slide, .chip-row, .news-grid, .skymap-wrap')) return;
            const right = r.right - vw;
            if (right > worst + 0.5 && !el.classList.contains('hero-glow')) { worst = Math.max(worst, right); who = el.tagName + '.' + el.className; }
          });
          return { doc: d.scrollWidth, win: vw, worst: Math.round(worst), who: String(who).slice(0, 60) };
        }""")
        if o['doc'] > o['win'] + 1:
            over.append((v, o))
    check('%s: 화면 13종 가로 넘침 0' % tag, not over, over[:3])
    real = [e for e in errs if 'Failed to load resource' not in e]
    check('%s: 콘솔·페이지 오류 0' % tag, not real, real[:4])
    b.close()


def news_live(pw):
    print('\n== 실제 뉴스 번역 경로(구글 번역 실제 호출)')
    b = pw.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg.goto(BASE + 'mobile.html#news', wait_until='load')
    pg.wait_for_timeout(1200)
    pg.evaluate("""() => { const fv = document.getElementById('firstVisit');
        if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); } }""")
    pg.wait_for_timeout(2600)
    n = pg.evaluate("() => document.querySelectorAll('#newsGrid .news-card').length")
    btn = pg.evaluate("() => document.querySelectorAll('#newsGrid .news-card .nc-tr').length")
    check('실서버 뉴스 카드 %d건 · 번역 버튼 %d개' % (n, btn), n > 0 and btn > 0, {'cards': n, 'buttons': btn})
    if btn:
        pg.evaluate("() => { window.__opened = []; const o = window.open; window.open = function (u, t, f) { window.__opened.push(u); return null; }; }")
        pg.click('#newsGrid .news-card .nc-tr')
        pg.wait_for_timeout(3500)
        state = pg.evaluate("""() => {
          const card = document.querySelector('#newsGrid .news-card');
          const tr = card.querySelector('.nc-tr');
          return { title: card.querySelector('.nc-title').textContent.trim().slice(0, 60),
                   btn: tr ? tr.textContent.trim() : null,
                   link: card.querySelector('.nc-tr-link') ? card.querySelector('.nc-tr-link').getAttribute('href') : null,
                   opened: window.__opened || [],
                   ko: !!card.querySelector('.nc-ko-mt') };
        }""")
        ok = state['ko'] or state['link'] or state['opened']
        check('번역 또는 폴백이 정상 동작(예외 없음)', bool(ok) and not errs, {'state': state, 'errs': errs})
        print('    상태:', state)
        pg.screenshot(path=str(SHOTS / 'live-news-translate.png'))
    b.close()


with sync_playwright() as pw:
    news_live(pw)
    run(pw, 'mobile.html', {'width': 390, 'height': 844}, '모바일 390')
    run(pw, 'desktop.html', {'width': 1280, 'height': 900}, '데스크톱 1280')
    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  ✗', f)
    sys.exit(1 if FAIL else 0)
