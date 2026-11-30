#!/usr/bin/env python3
# 라이브 뷰 모든 별 터치 + 더보기 공유 버튼 검증 (로컬 서버, 실제 클릭)
import json, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

PORT = 8765
ROOT = '/workspace/astronomy-site'
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d/' % PORT

errs = []
def attach(pg):
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))

def open_live(pg):
    pg.goto(BASE + 'mobile.html#live', wait_until='load')
    pg.wait_for_timeout(1400)
    pg.evaluate("() => { location.hash = '#live'; }")
    pg.wait_for_timeout(800)
    # 첫 방문 안내 카드가 하늘 위를 덮고 있으면 닫는다(실사용자도 같은 과정)
    if pg.evaluate("() => !!document.getElementById('bwWelcome')"):
        pg.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); else document.querySelector('[data-bww-close]')?.click(); }")
        pg.wait_for_timeout(600)

def stage_rect(pg):
    return pg.evaluate("""() => { const r = document.getElementById('liveStage').getBoundingClientRect();
        return {l:r.left, t:r.top, w:r.width, h:r.height}; }""")

def hits(pg):
    return pg.evaluate("() => window.LiveSky ? window.LiveSky.hits() : []")

def modal(pg):
    return pg.evaluate("""() => { const box = document.getElementById('liveInfo');
        if (!box || box.hidden) return null;
        const h = box.querySelector('.li-head h3'), s = box.querySelector('.li-head p');
        const facts = [...box.querySelectorAll('.li-fact')].map(f => f.textContent.trim());
        const gallery = box.querySelector('#liGallery');
        return { name: h ? h.textContent : null, sub: s ? s.textContent : null, facts: facts,
                 gallery_children: gallery ? gallery.childElementCount : 0,
                 gallery_imgs: gallery ? gallery.querySelectorAll('img').length : 0,
                 gallery_loaded: gallery ? [...gallery.querySelectorAll('img')].filter(i => i.naturalWidth > 0).length : 0 }; }""")

def close_modal(pg):
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(250)

def tap(pg, x, y):
    pg.mouse.click(x, y)
    pg.wait_for_timeout(700)

def elem_at(pg, x, y):
    return pg.evaluate("([x,y]) => { const e = document.elementFromPoint(x,y); return e ? (e.tagName + '#' + (e.id||'') + '.' + (e.className && e.className.toString ? e.className.toString().slice(0,40) : '')) : null; }", [x, y])

def pick_star(hs, lo, hi, r=None):
    cand = [h for h in hs if h['kind'] == 'star' and lo <= (h['mag'] if h['mag'] is not None else 99) <= hi]
    if r:
        cand = [h for h in cand if 25 <= h['x'] <= r['w'] - 25 and 70 <= h['y'] <= r['h'] - 210]
    return cand[0] if cand else None

report = {}

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True,
                    user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    attach(pg)
    open_live(pg)
    hs = hits(pg)
    r = stage_rect(pg)
    starhits = [h for h in hs if h['kind'] == 'star']
    report['mobile'] = {'hits_total': len(hs), 'star_hits': len(starhits),
                        'mag_min': min([h['mag'] for h in starhits]) if starhits else None,
                        'mag_max': max([h['mag'] for h in starhits]) if starhits else None,
                        'stage': [round(r['w']), round(r['h'])]}
    report['other_hits'] = {}
    for h in hs:
        if h['kind'] != 'star':
            report['other_hits'][h['kind']] = report['other_hits'].get(h['kind'], 0) + 1

    tests = []
    def run_star(label, lo, hi, assign=None):
        h = pick_star(hits(pg), lo, hi, r)
        if not h:
            tests.append({'label': label, 'ok': False, 'why': 'no star in range'})
            return
        x, y = r['l'] + h['x'], r['t'] + h['y']
        under = elem_at(pg, x, y)
        tap(pg, x, y)
        m = modal(pg)
        tests.append({'label': label, 'star': h['name'], 'mag': h['mag'], 'abs': [round(x), round(y)],
                      'under': under, 'modal': m['name'] if m else None,
                      'ok': bool(m and m['name'] == h['name']),
                      'sub': m['sub'] if m else None, 'facts': m['facts'] if m else None,
                      'gallery_children': m['gallery_children'] if m else None,
                      'gallery_imgs': m['gallery_imgs'] if m else None,
                      'gallery_loaded': m['gallery_loaded'] if m else None})
        if m:
            close_modal(pg)
    run_star('3.0~3.6등급 정확 터치', 3.0, 3.6)
    run_star('4.0~4.6등급 정확 터치', 4.0, 4.6)
    # 가장 어두운 별(현재 화면에서)
    faint = max(starhits, key=lambda h: h['mag']) if starhits else None
    if faint:
        h = pick_star(hits(pg), faint['mag'] - 0.01, 9, r)
        if h:
            x, y = r['l'] + h['x'], r['t'] + h['y']
            tap(pg, x, y)
            m = modal(pg)
            tests.append({'label': '화면에서 가장 어두운 별 정확 터치', 'star': h['name'], 'mag': h['mag'],
                          'under': elem_at(pg, x, y), 'modal': m['name'] if m else None,
                          'ok': bool(m and m['name'] == h['name']),
                          'gallery_children': m['gallery_children'] if m else None})
            if m: close_modal(pg)

    # 밝은 별: 8px 옆 / 27px 아래
    def isolated_bright():
        for h in sorted([x for x in hits(pg) if x['kind'] == 'star' and x['mag'] <= 2.0], key=lambda x: x['mag']):
            if not (60 <= h['x'] <= r['w'] - 60 and 90 <= h['y'] <= r['h'] - 230): continue
            others = [o for o in hits(pg) if o is not h and o['kind'] == 'star' and ((o['x'] - h['x']) ** 2 + (o['y'] - h['y']) ** 2) < 34 ** 2]
            if not others:
                return h
        return None
    hb = isolated_bright()
    if hb:
        for label, dx, dy in (('밝은 별 8px 옆', 8, 0), ('밝은 별 27px 아래(32px 반경 안)', 0, 27)):
            x, y = r['l'] + hb['x'] + dx, r['t'] + hb['y'] + dy
            tap(pg, x, y)
            m = modal(pg)
            tests.append({'label': label, 'star': hb['name'], 'mag': hb['mag'], 'under': elem_at(pg, x, y),
                          'modal': m['name'] if m else None, 'ok': bool(m and m['name'] == hb['name'])})
            if m: close_modal(pg)
    # 빈 하늘(별 30px 밖) 터치 → 모달 없이 선택 해제
    blank = None
    for yy in range(120, int(r['h']) - 240, 23):
        for xx in range(30, int(r['w']) - 30, 29):
            if all((h['x'] - xx) ** 2 + (h['y'] - yy) ** 2 > 34 ** 2 for h in hits(pg)):
                blank = (xx, yy); break
        if blank: break
    if blank:
        tap(pg, r['l'] + blank[0], r['t'] + blank[1])
        tests.append({'label': '빈 하늘 터치(별 34px 밖)', 'abs': blank, 'modal': modal(pg), 'ok': modal(pg) is None})
    report['mobile_taps'] = tests

    # 사진 갤러리 로딩 확인(어두운 별 하나를 6초 기다려 봄)
    h = pick_star(hits(pg), 4.0, 6.6, r)
    if h:
        tap(pg, r['l'] + h['x'], r['t'] + h['y'])
        pg.wait_for_timeout(6000)
        m = modal(pg)
        report['gallery_after_6s'] = {'star': h['name'], 'mag': h['mag'],
                                      'children': m['gallery_children'] if m else None,
                                      'imgs': m['gallery_imgs'] if m else None,
                                      'loaded': m['gallery_loaded'] if m else None}
        pg.screenshot(path='/workspace/screenshots/live-darkstar-modal-mobile.png')
        close_modal(pg)
    report['mobile_console_errors'] = len(errs)
    report['mobile_errors'] = errs[:6]
    b.close()

    # 데스크톱판
    errs2 = []
    b2 = p.chromium.launch()
    pg2 = b2.new_page(viewport={'width': 1280, 'height': 900})
    attach(pg2)
    errs.clear()
    pg2.goto(BASE + 'desktop.html#live', wait_until='load')
    pg2.wait_for_timeout(1600)
    pg2.evaluate("() => { location.hash = '#live'; }")
    pg2.wait_for_timeout(900)
    if pg2.evaluate("() => !!document.getElementById('bwWelcome')"):
        pg2.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); }")
        pg2.wait_for_timeout(600)
    hs2 = hits(pg2)
    r2 = stage_rect(pg2)
    star2 = [h for h in hs2 if h['kind'] == 'star']
    report['desktop'] = {'hits_total': len(hs2), 'star_hits': len(star2),
                         'mag_min': min([h['mag'] for h in star2]) if star2 else None,
                         'mag_max': max([h['mag'] for h in star2]) if star2 else None}
    # 데스크톱 어두운 별 터치
    dh = pick_star(hits(pg2), 4.0, 6.6, r2)
    if dh:
        tap(pg2, r2['l'] + dh['x'], r2['t'] + dh['y'])
        m = modal(pg2)
        report['desktop_dark_tap'] = {'star': dh['name'], 'mag': dh['mag'], 'modal': m['name'] if m else None,
                                      'ok': bool(m and m['name'] == dh['name'])}
        if m: close_modal(pg2)

    # 공유 버튼 — navigator.share 지원
    pg2.evaluate("""() => { window.__shareCalls = [];
        navigator.share = (d) => { window.__shareCalls.push(d); return Promise.resolve(); }; }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(300)
    has_btn = pg2.evaluate("() => !!document.querySelector('#moreMenu [data-open=\"share\"]')")
    btn_txt = pg2.evaluate("() => { const b = document.querySelector('#moreMenu [data-open=\"share\"]'); return b ? b.textContent.replace(/\\s+/g,' ').trim() : null; }")
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(500)
    report['share'] = {'button': has_btn, 'text': btn_txt,
                       'menu_closed': pg2.evaluate("() => document.getElementById('moreMenu').hidden"),
                       'share_calls': pg2.evaluate("() => window.__shareCalls")}
    # AbortError 조용히 무시
    pg2.evaluate("""() => { navigator.share = () => Promise.reject(Object.assign(new Error('cancel'), {name:'AbortError'}));
        document.getElementById('toast').textContent = ''; document.getElementById('toast').classList.remove('show'); }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(200)
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(700)
    report['share_abort'] = {'toast': pg2.evaluate("() => document.getElementById('toast').textContent"),
                             'toast_shown': pg2.evaluate("() => document.getElementById('toast').classList.contains('show')")}
    # 미지원 → 클립보드 복사 + 안내
    pg2.evaluate("""() => { delete navigator.share; window.__copied = null;
        navigator.clipboard.writeText = (t) => { window.__copied = t; return Promise.resolve(); }; }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(200)
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(600)
    report['share_copy'] = {'copied': pg2.evaluate("() => window.__copied"),
                            'toast': pg2.evaluate("() => document.getElementById('toast').textContent")}
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(300)
    pg2.screenshot(path='/workspace/screenshots/share-menu-desktop.png')
    report['desktop_console_errors'] = len(errs)
    report['desktop_errors'] = errs[:6]
    b2.close()

print(json.dumps(report, ensure_ascii=False, indent=1))
