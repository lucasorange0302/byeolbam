#!/usr/bin/env python3
"""도감 사진·시간별 구름양·통합 목차 검증 (헤드리스 Chromium)."""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / '별밤지도.html')
URL = pathlib.Path(TARGET).resolve().as_uri()
OUT = pathlib.Path('/workspace/work')
OUT.mkdir(exist_ok=True)

errors, logs = [], []

def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1280, 'height': 900})
        pg.on('console', lambda m: (logs.append(m.type + ': ' + m.text),
                                    errors.append(m.text) if m.type == 'error' else None))
        pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(2500)

        base = pg.evaluate("""() => {
          const nav = [...document.querySelectorAll('.main-nav .nav-link')].map(a => [a.textContent.trim(), a.getAttribute('href')]);
          const more = !!document.getElementById('moreMenu');
          const tabs = [...document.querySelectorAll('.cat-tab')].map(t => t.textContent.trim());
          const dup = ['navToggle','sectionChips'].filter(id => document.getElementById(id));
          const headerH = document.querySelector('.site-header').getBoundingClientRect().height;
          return {nav, more, tabs, dup, headerH};
        }""")
        print('BASE:', json.dumps(base, ensure_ascii=False))

        # 더보기 열기/닫기
        pg.click('#btnMore')
        pg.wait_for_timeout(300)
        menu = pg.evaluate("""() => {
          const m = document.getElementById('moreMenu');
          const r = m.getBoundingClientRect();
          return {hidden: m.hidden, w: Math.round(r.width), h: Math.round(r.height),
                  items: [...m.querySelectorAll('.more-item')].map(x => x.textContent.replace(/\\s+/g,' ').trim()),
                  overflowX: document.documentElement.scrollWidth > window.innerWidth};
        }""")
        print('MENU:', json.dumps(menu, ensure_ascii=False))
        pg.screenshot(path=str(OUT / 'more-menu-desktop.png'))
        pg.click('#btnMore')
        pg.wait_for_timeout(200)

        # 도감 탭 전환
        tabres = pg.evaluate("""() => {
          document.getElementById('tabConst').click();
          const constOpen = !document.getElementById('panelConstellations').hidden;
          const objHidden = document.getElementById('panelObjects').hidden;
          const cards = document.querySelectorAll('#conGrid .con-card, #conGrid article').length;
          document.getElementById('tabObjects').click();
          return {constOpen, objHidden, cards, back: !document.getElementById('panelObjects').hidden};
        }""")
        print('TABS:', json.dumps(tabres, ensure_ascii=False))

        # 구름 패널 상태
        wx = pg.evaluate("""() => {
          const pill = document.getElementById('cloudPill');
          const cols = [...document.querySelectorAll('#cloudChart .cc-col')];
          return {pill: pill && pill.textContent, cols: cols.length,
                  vals: cols.slice(0,4).map(c => c.querySelector('.cc-val').textContent),
                  best: !!document.querySelector('.cc-recommend'),
                  foot: document.getElementById('cloudFoot').textContent.slice(0,120),
                  score: document.getElementById('heroScoreNum').textContent,
                  basis: document.getElementById('heroScoreBasis').textContent,
                  cloudSide: document.getElementById('heroCloud').textContent};
        }""")
        print('WX:', json.dumps(wx, ensure_ascii=False))
        pg.locator('#cloudPanel').screenshot(path=str(OUT / 'cloud-panel.png'))

        # 도감 상세(확장 2,571) — M42 / M31 / Jupiter / NGC7000 / Vega
        def open_card(code):
            pg.evaluate("""(code) => {
              const inp = document.getElementById('c2q');
              inp.value = code;
              inp.dispatchEvent(new Event('input', {bubbles:true}));
            }""", code)
            pg.wait_for_timeout(500)
            ok = pg.evaluate("""(code) => {
              const card = document.querySelector('#c2grid [data-c2="' + code + '"]') ||
                           document.querySelector('#c2grid .c2-card');
              if (!card) return false;
              card.click();
              return card.getAttribute('data-c2');
            }""", code)
            pg.wait_for_timeout(4500)
            res = pg.evaluate("""() => {
              const img = document.querySelector('#smPhoto img');
              const cap = document.querySelector('#smPhoto .cp-title');
              const credit = document.querySelector('#smPhoto .cp-credit');
              const fb = document.querySelector('#smPhoto .cp-fallback');
              const skel = document.querySelector('#smPhoto .cp-skel');
              return {
                state: document.querySelector('#smPhoto .catphoto')?.getAttribute('data-state'),
                src: img ? img.getAttribute('src')?.slice(0, 90) : null,
                w: img ? img.naturalWidth : 0,
                complete: img ? img.complete : false,
                title: cap ? cap.textContent : null,
                credit: credit ? credit.textContent : null,
                fallback: fb ? !fb.hidden : null,
                skel: skel ? getComputedStyle(skel).display : null,
                brokenVisible: !!(img && img.complete && img.naturalWidth === 0 && getComputedStyle(img).display !== 'none')
              };
            }""")
            res['clicked'] = ok
            return res

        results = {}
        for code in ['M42', 'M31', 'Jupiter', 'NGC7000', 'Vega']:
            results[code] = open_card(code)
            print('CARD', code, json.dumps(results[code], ensure_ascii=False))
            if code == 'M42':
                pg.screenshot(path=str(OUT / 'modal-m42.png'))
            pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
            pg.wait_for_timeout(300)

        # 기본 도감 모달(openObject) 사진
        pg.evaluate("window.OneulBam.openObject('m42')")
        pg.wait_for_timeout(3500)
        main_modal = pg.evaluate("""() => {
          const img = document.querySelector('#modalBody .catphoto img');
          return {state: document.querySelector('#modalBody .catphoto')?.getAttribute('data-state'),
                  w: img ? img.naturalWidth : 0, title: document.querySelector('#modalBody .cp-title')?.textContent};
        }""")
        print('MAIN MODAL:', json.dumps(main_modal, ensure_ascii=False))
        pg.locator('#modal .modal-card').screenshot(path=str(OUT / 'modal-main-m42.png'))
        pg.evaluate("document.getElementById('modalClose').click()")

        # 레드라이트 + 모바일
        pg.click('#btnRed')
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT / 'red-desktop.png'))
        pg.click('#btnRed')
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(700)
        mob = pg.evaluate("""() => {
          const hd = document.querySelector('.site-header').getBoundingClientRect();
          const nav = document.querySelector('.main-nav').getBoundingClientRect();
          return {headerH: Math.round(hd.height), navVisible: nav.width > 0 && nav.height > 0,
                  overflowX: document.documentElement.scrollWidth > window.innerWidth,
                  navRight: Math.round(nav.right), vw: window.innerWidth};
        }""")
        print('MOBILE:', json.dumps(mob, ensure_ascii=False))
        pg.screenshot(path=str(OUT / 'mobile-header.png'), clip={'x':0,'y':0,'width':390,'height':300})
        pg.click('#btnMore')
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / 'mobile-more.png'))
        mm = pg.evaluate("""() => {
          const m = document.getElementById('moreMenu').getBoundingClientRect();
          return {w: Math.round(m.width), left: Math.round(m.left), right: Math.round(m.right), h: Math.round(m.height),
                  overflowX: document.documentElement.scrollWidth > window.innerWidth};
        }""")
        print('MOBILE MENU:', json.dumps(mm, ensure_ascii=False))
        pg.click('#btnMore')
        pg.locator('#cloudPanel').screenshot(path=str(OUT / 'cloud-panel-mobile.png'))
        pg.click('#btnRed')
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / 'mobile-red.png'))

        b.close()

run()
print('\n콘솔 오류 %d건' % len(errors))
for e in errors[:20]:
    print(' -', e)
