#!/usr/bin/env python3
# 라이브 뷰 모든 별 터치 + 더보기 공유 버튼 최종 검증
#   로컬:  python3 tools/test_allstars_share_final.py
#   실서버: python3 tools/test_allstars_share_final.py https://parallax-kr.vercel.app/
import json, sys, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

LIVE = sys.argv[1] if len(sys.argv) > 1 else None
if LIVE:
    BASE = LIVE if LIVE.endswith('/') else LIVE + '/'
    PAGE = 'mobile.html'
else:
    PORT = 8777
    ROOT = '/workspace/astronomy-site'
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT
    PAGE = 'mobile.html'

errs = []
def attach(pg):
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))

def prep(pg, page, w, h, mobile=False):
    ctx = dict(viewport={'width': w, 'height': h})
    pg.goto(BASE + page + '#live', wait_until='load')
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { location.hash = '#live'; }")
    pg.wait_for_timeout(900)
    if pg.evaluate("() => !!document.getElementById('bwWelcome')"):
        pg.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); else document.querySelector('[data-bww-close]').click(); }")
        pg.wait_for_timeout(600)

def rect(pg):
    return pg.evaluate("() => { const r = document.getElementById('liveStage').getBoundingClientRect(); return {l:r.left,t:r.top,w:r.width,h:r.height}; }")

def hits(pg):
    return pg.evaluate("() => window.LiveSky ? window.LiveSky.hits() : []")

def under(pg, x, y):
    return pg.evaluate("([x,y]) => { const e = document.elementFromPoint(x,y); return e ? e.tagName + '#' + (e.id || '') : null; }", [x, y])

def modal(pg):
    return pg.evaluate("""() => { const b = document.getElementById('liveInfo');
        if (!b || b.hidden) return null;
        const g = b.querySelector('#liGallery'), fig = b.querySelector('#liGallery figure'), img = b.querySelector('#liGallery img');
        return { name: b.querySelector('.li-head h3').textContent, sub: b.querySelector('.li-head p').textContent,
                 facts: [...b.querySelectorAll('.li-fact')].map(f => f.textContent.trim()),
                 gallery_state: fig ? fig.getAttribute('data-state') : null,
                 gallery_imgs: g ? g.querySelectorAll('img').length : 0,
                 gallery_loaded: g ? [...g.querySelectorAll('img')].filter(i => i.naturalWidth > 0).length : 0,
                 gallery_caption: b.querySelector('#liGallery figcaption, #liGallery .sg-cap') ? (b.querySelector('#liGallery figcaption, #liGallery .sg-cap').textContent.slice(0, 60)) : null }; }""")

out = {'base': BASE, 'taps': []}
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True,
                    user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    attach(pg)
    prep(pg, PAGE, 390, 844)
    r = rect(pg); hs = hits(pg)
    stars = [h for h in hs if h['kind'] == 'star']
    out['mobile'] = {'hits': len(hs), 'stars': len(stars),
                     'mag_range': [min(h['mag'] for h in stars), max(h['mag'] for h in stars)] if stars else None}
    out['kinds'] = {}
    for h in hs:
        if h['kind'] != 'star': out['kinds'][h['kind']] = out['kinds'].get(h['kind'], 0) + 1

    def canvas_star(mag_lo, mag_hi, near=None):
        cand = [h for h in stars if mag_lo <= h['mag'] <= mag_hi]
        cand.sort(key=lambda h: h['mag'])
        for h in cand:
            ax, ay = r['l'] + h['x'], r['t'] + h['y']
            if not (20 < ax < r['w'] - 20 and 150 < ay < r['h'] - 210): continue
            if under(pg, ax, ay) != 'CANVAS#liveCanvas': continue
            return h
        return None

    def do_tap(label, h, dx=0, dy=0, expect=None):
        x, y = r['l'] + h['x'] + dx, r['t'] + h['y'] + dy
        pg.mouse.click(x, y); pg.wait_for_timeout(900)
        m = modal(pg)
        got = m['name'] if m else None
        ok = (got == (expect or h['name']))
        out['taps'].append({'label': label, 'star': h['name'], 'mag': h['mag'], 'dxdy': [dx, dy],
                            'under': under(pg, x, y), 'modal': got, 'ok': ok,
                            'gallery_state': m['gallery_state'] if m else None,
                            'gallery_loaded': m['gallery_loaded'] if m else None})
        if m: pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
        return m

    # 여러 등급대 실제 터치
    for label, lo, hi in (('3.0~3.7등급', 3.0, 3.7), ('3.7~4.4등급', 3.7, 4.4), ('4.4~5.1등급', 4.4, 5.1)):
        h = canvas_star(lo, hi)
        if h: do_tap(label + ' 정확 터치', h)
        else: out['taps'].append({'label': label, 'ok': False, 'why': 'no unobstructed star'})
    faint = max(stars, key=lambda h: h['mag'])
    # 가장 어두운 별
    f2 = canvas_star(faint['mag'] - 0.01, 9)
    if f2: do_tap('화면에서 가장 어두운 별 정확 터치', f2)

    # 어두운 별 바로 옆(6px)에 밝은 별이 있어도 누른 별이 잡히는지
    deep = None
    for h in sorted([s for s in stars if 4.2 <= s['mag'] <= 6.6], key=lambda s: -s['mag']):
        near_bright = [o for o in stars if o['mag'] <= 2.5 and 8 <= ((o['x'] - h['x']) ** 2 + (o['y'] - h['y']) ** 2) ** .5 <= 30]
        if not near_bright: continue
        ax, ay = r['l'] + h['x'], r['t'] + h['y']
        if 20 < ax < r['w'] - 20 and 150 < ay < r['h'] - 210 and under(pg, ax, ay) == 'CANVAS#liveCanvas':
            deep = h; break
    if deep: do_tap('밝은 별 8~30px 옆의 어두운 별 정확 터치', deep)

    # 빈 하늘 터치 → 아무 창도 열리지 않아야
    blank = None
    for yy in range(160, int(r['h']) - 220, 17):
        for xx in range(24, int(r['w']) - 24, 17):
            if under(pg, xx, yy) != 'CANVAS#liveCanvas': continue
            if all((h['x'] - xx) ** 2 + (h['y'] - yy) ** 2 > 34 ** 2 for h in hs):
                blank = (xx, yy); break
        if blank: break
    if blank:
        pg.mouse.click(blank[0], blank[1]); pg.wait_for_timeout(700)
        out['taps'].append({'label': '빈 하늘(별 34px 밖) 터치 — 창 없음', 'at': blank,
                            'modal': modal(pg), 'ok': modal(pg) is None})

    # 사진 갤러리 실제 로딩 (SkyView는 느림 — 최대 20초)
    h = canvas_star(3.6, 5.2)
    if h:
        pg.mouse.click(r['l'] + h['x'], r['t'] + h['y']); pg.wait_for_timeout(1200)
        first = modal(pg)
        for _ in range(20):
            pg.wait_for_timeout(1000)
            m = modal(pg)
            if m and m['gallery_loaded'] > 0: break
        out['gallery'] = {'star': h['name'], 'mag': h['mag'], 'open': bool(m),
                          'gallery_state': m['gallery_state'], 'imgs': m['gallery_imgs'], 'loaded': m['gallery_loaded'],
                          'first_1s': first['gallery_loaded'] if first else None,
                          'shown': bool(m and (m['gallery_loaded'] > 0 or m['gallery_state'] == 'fallback'))}
        pg.screenshot(path='/workspace/screenshots/live-darkstar-modal-mobile.png')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)

    # 모바일 더보기 시트의 공유 버튼
    pg.evaluate("""() => { window.__shareCalls = []; navigator.share = (d) => { window.__shareCalls.push(d); return Promise.resolve(); }; }""")
    pg.evaluate("() => document.getElementById('tabMore').click()")
    pg.wait_for_timeout(400)
    mshare = pg.evaluate("() => { const b = document.querySelector('#moreMenu [data-open=\"share\"]'); return b ? {txt: b.textContent.replace(/\\s+/g,' ').trim(), vis: b.getBoundingClientRect().height > 0} : null; }")
    pg.screenshot(path='/workspace/screenshots/share-menu-mobile.png')
    pg.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg.wait_for_timeout(600)
    out['mobile_share'] = {'button': mshare, 'calls': pg.evaluate("() => window.__shareCalls"),
                           'menu_closed': pg.evaluate("() => document.getElementById('moreMenu').hidden")}
    out['mobile_errors'] = errs[:8]
    b.close()

    errs.clear()
    b2 = p.chromium.launch()
    pg2 = b2.new_page(viewport={'width': 1280, 'height': 900})
    attach(pg2)
    prep(pg2, 'desktop.html', 1280, 900)
    r2 = rect(pg2); hs2 = hits(pg2)
    s2 = [h for h in hs2 if h['kind'] == 'star']
    out['desktop'] = {'hits': len(hs2), 'stars': len(s2),
                      'mag_range': [min(h['mag'] for h in s2), max(h['mag'] for h in s2)] if s2 else None}
    cands = sorted([h for h in s2 if 4.2 <= h['mag'] <= 6.6], key=lambda h: -h['mag'])
    for h in cands:
        ax, ay = r2['l'] + h['x'], r2['t'] + h['y']
        if 20 < ax < r2['w'] - 20 and 150 < ay < r2['h'] - 190 and under(pg2, ax, ay) == 'CANVAS#liveCanvas':
            pg2.mouse.click(ax, ay); pg2.wait_for_timeout(900)
            m = modal(pg2)
            out['desktop_dark'] = {'star': h['name'], 'mag': h['mag'], 'modal': m['name'] if m else None,
                                   'ok': bool(m and m['name'] == h['name'])}
            if m: pg2.keyboard.press('Escape'); pg2.wait_for_timeout(300)
            break

    # 데스크톱 드롭다운 공유 3가지 경로
    pg2.evaluate("""() => { window.__shareCalls = []; navigator.share = (d) => { window.__shareCalls.push(d); return Promise.resolve(); }; }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(300)
    dshare = pg2.evaluate("() => { const b = document.querySelector('#moreMenu [data-open=\"share\"]'); return b ? b.textContent.replace(/\\s+/g,' ').trim() : null; }")
    pg2.screenshot(path='/workspace/screenshots/share-menu-desktop.png')
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(500)
    calls = pg2.evaluate("() => window.__shareCalls")
    pg2.evaluate("""() => { navigator.share = () => Promise.reject(Object.assign(new Error('cancel'), {name:'AbortError'}));
        const t = document.getElementById('toast'); t.textContent = ''; t.classList.remove('show'); }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(200)
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(700)
    abort = {'toast': pg2.evaluate("() => document.getElementById('toast').textContent"),
             'shown': pg2.evaluate("() => document.getElementById('toast').classList.contains('show')")}
    pg2.evaluate("""() => { delete navigator.share; window.__copied = null;
        navigator.clipboard.writeText = (t) => { window.__copied = t; return Promise.resolve(); }; }""")
    pg2.evaluate("() => document.getElementById('btnMore').click()")
    pg2.wait_for_timeout(200)
    pg2.evaluate("() => document.querySelector('#moreMenu [data-open=\"share\"]').click()")
    pg2.wait_for_timeout(600)
    copy = {'copied': pg2.evaluate("() => window.__copied"),
            'toast': pg2.evaluate("() => document.getElementById('toast').textContent")}
    out['desktop_share'] = {'button': dshare, 'calls': calls, 'abort': abort, 'copy': copy}
    out['desktop_errors'] = errs[:8]
    b2.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
