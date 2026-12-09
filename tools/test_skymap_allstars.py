#!/usr/bin/env python3
# 전천 지도(skymap) 모든 별 터치 정보 표시 검증
#   로컬:   python3 tools/test_skymap_allstars.py
#   실서버: python3 tools/test_skymap_allstars.py https://parallax-kr.vercel.app/
#   실서버 데스크톱: python3 tools/test_skymap_allstars.py <URL> desktop
import json, sys, threading, functools, http.server, socketserver, urllib.parse
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
ONLY = sys.argv[2] if len(sys.argv) > 2 else None   # mobile | desktop
SHOTS = '/workspace/screenshots'

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8778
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


def prep(pg):
    pg.goto(BASE + 'index.html#skymap', wait_until='load')
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { location.hash = '#skymap'; }")
    pg.wait_for_timeout(900)
    if pg.evaluate("() => !!document.getElementById('bwWelcome')"):
        pg.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); else { const c = document.querySelector('[data-bww-close]'); if (c) c.click(); } }")
        pg.wait_for_timeout(600)


def map_rect(pg):
    return pg.evaluate("""() => { const s = document.getElementById('skyMap');
        const r = s.getBoundingClientRect();
        return { l: r.left, t: r.top, w: r.width, h: r.height, scale: 420 / r.width }; }""")


def stars(pg):
    return pg.evaluate("""() => { const s = document.getElementById('skyMap');
        const n = s._skyHitCount || 0, p = s._skyHits || [];
        return p.slice(0, n).map(h => ({ x: h.x, y: h.y, name: h.name, mag: h.mag, r: h.r })); }""")


def vis_star_count(pg):
    return pg.evaluate("""() => {
        const hits = (document.getElementById('skyMap')._skyHits || []).slice(0, document.getElementById('skyMap')._skyHitCount || 0);
        const circles = document.querySelectorAll('#skyMap circle').length;
        const paths = document.querySelectorAll('#skyMap path').length;
        return { hits: hits.length, circles, paths }; }""")


def under(pg, cx, cy):
    return pg.evaluate("""([x, y]) => { const e = document.elementFromPoint(x, y);
        if (!e) return null;
        const d = e.closest ? e.closest('[data-sky]') : null;
        return { tag: e.tagName, sky: d ? d.getAttribute('data-sky') : null }; }""", [cx, cy])


def inspector(pg):
    return pg.evaluate("""() => { const b = document.getElementById('skyInspector');
        if (!b || !b.textContent.trim()) return null;
        return { name: b.querySelector('.si-name') ? b.querySelector('.si-name').textContent : null,
                 sub: b.querySelector('.si-sub') ? b.querySelector('.si-sub').textContent : null,
                 text: b.textContent.replace(/\\s+/g, ' ').slice(0, 300) }; }""")


def clear(pg):
    pg.evaluate("() => { document.getElementById('skyInspector').innerHTML = ''; }")
    pg.wait_for_timeout(80)


out = {'base': BASE, 'tests': [], 'fail': 0}


def rec(name, ok, detail):
    out['tests'].append({'name': name, 'ok': bool(ok), 'detail': detail})
    if not ok:
        out['fail'] += 1
    print(('PASS ' if ok else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:400])


def run(pg, tag, touch, mouse):
    r = map_rect(pg)
    ss = stars(pg)
    mags = [s['mag'] for s in ss]
    rec(tag + ' 별 터치 목록', len(ss) > 300 and min(mags) < 2 and max(mags) > 6,
        {'drawn_stars': len(ss), 'mag_range': [min(mags), max(mags)], 'svg': vis_star_count(pg),
         'css_scale': round(r['scale'], 3)})

    def cand(lo, hi, near_avoid=True):
        """등급 구간에서, 위에 딥스카이·행성·달 판정 원이 덮지 않은 별 하나"""
        pool = [s for s in ss if lo <= s['mag'] <= hi]
        pool.sort(key=lambda s: (abs(s['mag'] - (lo + hi) / 2), -s['y']))
        for s in pool:
            cx = r['l'] + s['x'] * r['w'] / 420.0
            cy = r['t'] + s['y'] * r['h'] / 420.0
            if not (r['l'] + 14 < cx < r['l'] + r['w'] - 14 and r['t'] + 30 < cy < r['t'] + r['h'] - 14):
                continue
            u = under(pg, cx, cy)
            if not u:
                continue
            if u['sky'] and not u['sky'].startswith('star:') and not u['sky'].startswith('con:'):
                continue          # 딥스카이·행성·달이 덮은 자리는 이 테스트 대상이 아니다
            if u['tag'] == 'svg' or u['tag'] == 'circle' or u['tag'] == 'path' or u['tag'] == 'text' or u['sky']:
                return s, cx, cy, u
        return None, None, None, None

    bands = [('3등급', 3.0, 3.99), ('4등급', 4.0, 4.99), ('5등급', 5.0, 5.35), ('5.3등급 이상(가장 어두움)', 5.35, 6.6)]
    for label, lo, hi in bands:
        s, cx, cy, u = cand(lo, hi)
        if not s:
            rec(tag + ' ' + label + ' 별', False, {'reason': '해당 등급 별을 찾지 못함'})
            continue
        clear(pg)
        if touch:
            pg.touchscreen.tap(cx, cy)
        else:
            pg.mouse.click(cx, cy)
        pg.wait_for_timeout(260)
        i = inspector(pg)
        ok = bool(i and i['name'] and i['name'].replace(' ', '') == s['name'].replace(' ', '')
                  and i['sub'] and '등급' in i['sub'])
        rec(tag + ' ' + label + ' 별 정보 창', ok,
            {'star': s['name'], 'mag': round(s['mag'], 2), 'tap': [round(cx, 1), round(cy, 1)],
             'under': u, 'inspector': i})

    # 가장 어두운 별(미라 6.47등급 등) 정확히
    dark = [s for s in ss if s['mag'] >= 6.0]
    dark.sort(key=lambda s: -s['mag'])
    for s in dark[:2]:
        cx = r['l'] + s['x'] * r['w'] / 420.0
        cy = r['t'] + s['y'] * r['h'] / 420.0
        u = under(pg, cx, cy)
        if u and u['sky'] and not u['sky'].startswith('star:') and not u['sky'].startswith('con:'):
            continue
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(cx, cy)
        pg.wait_for_timeout(260)
        i = inspector(pg)
        rec(tag + ' 최어두운 별 %s %.2f등급' % (s['name'], s['mag']),
            bool(i and i['name'] and i['name'].replace(' ', '') == s['name'].replace(' ', '')), {'inspector': i})
        break

    # 밝은 별 근처에서 어두운 별을 직접 누르면 그 별이 잡히는지
    found = None
    for s in [x for x in ss if 3.5 <= x['mag'] <= 5.0]:
        nbrs = [b for b in ss if b is not s and abs(b['mag'] - s['mag']) > 0.8
                and (b['x'] - s['x']) ** 2 + (b['y'] - s['y']) ** 2 < 14 ** 2
                and (b['x'] - s['x']) ** 2 + (b['y'] - s['y']) ** 2 > 7 ** 2]
        if not nbrs:
            continue
        cx = r['l'] + s['x'] * r['w'] / 420.0
        cy = r['t'] + s['y'] * r['h'] / 420.0
        u = under(pg, cx, cy)
        if not u or (u['sky'] and not u['sky'].startswith('star:') and not u['sky'].startswith('con:')):
            continue
        found = (s, cx, cy)
        break
    if found:
        s, cx, cy = found
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(cx, cy)
        pg.wait_for_timeout(260)
        i = inspector(pg)
        rec(tag + ' 이웃 별과 붙은 별도 정확히 선택', bool(i and i['name'] and i['name'].replace(' ', '') == s['name'].replace(' ', '')),
            {'star': s['name'], 'mag': round(s['mag'], 2), 'inspector': i and i['name']})

    # 별 판정 반경을 뺀 여유(margin) — 이 값이 양수면 그 점은 어떤 별도 잡지 않는다.
    def margin_at(xx, yy):
        sx = (xx - r['l']) * 420 / r['w']
        sy = (yy - r['t']) * 420 / r['h']
        best = 1e9
        for s in ss:
            d = ((s['x'] - sx) ** 2 + (s['y'] - sy) ** 2) ** 0.5 - s['r'] * r['scale']
            if d < best:
                best = d
        return best, sx, sy

    def nearest_center_px(xx, yy):
        sx = (xx - r['l']) * 420 / r['w']
        sy = (yy - r['t']) * 420 / r['h']
        d = min(((s['x'] - sx) ** 2 + (s['y'] - sy) ** 2) ** 0.5 for s in ss)
        return d / r['scale']

    # 빈 하늘(별에서 먼 곳)은 아무것도 열지 않는다
    def empty_point():
        for yy in range(int(r['t'] + 30), int(r['t'] + r['h'] - 20), 6):
            for xx in range(int(r['l'] + 12), int(r['l'] + r['w'] - 12), 6):
                dx = (xx - (r['l'] + r['w'] / 2)) / (r['w'] / 2)
                dy = (yy - (r['t'] + r['h'] / 2)) / (r['h'] / 2)
                if dx * dx + dy * dy > 0.8:
                    continue
                m, sx, sy = margin_at(xx, yy)
                if m < 5:
                    continue
                u = under(pg, xx, yy)
                if u and u['sky']:
                    continue
                return xx, yy, m
        return None, None, None
    ex, ey, ed = empty_point()
    if ex:
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(ex, ey)
        pg.wait_for_timeout(240)
        rec(tag + ' 빈 하늘 탭은 정보 창을 열지 않음', inspector(pg) is None,
            {'point': [ex, ey], 'star_margin_px': round(ed / r['scale'], 1)})

    # 회귀: 딥스카이·달·행성·별자리 기존 동작
    def find_sky(prefix, min_len=1):
        for yy in range(int(r['t'] + 26), int(r['t'] + r['h'] - 16), 5):
            for xx in range(int(r['l'] + 10), int(r['l'] + r['w'] - 10), 5):
                u = under(pg, xx, yy)
                if u and u['sky'] and u['sky'].startswith(prefix):
                    return xx, yy, u['sky']
        return None, None, None

    for prefix, label in [('dso:', '딥스카이'), ('moon:', '달'), ('planet:', '행성')]:
        x, y, sky = find_sky(prefix)
        if not x:
            rec(tag + ' ' + label + ' 회귀(보이지 않음)', True, {'skipped': True})
            continue
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(x, y)
        pg.wait_for_timeout(260)
        i = inspector(pg)
        rec(tag + ' ' + label + ' 정보 창 회귀', bool(i and i['name']), {'target': sky, 'inspector': i and i['name'], 'sub': i and i['sub']})

    # 별자리 선: 별에서 충분히 먼 지점
    con_pt = None
    for yy in range(int(r['t'] + 26), int(r['t'] + r['h'] - 16), 5):
        for xx in range(int(r['l'] + 10), int(r['l'] + r['w'] - 10), 5):
            u = under(pg, xx, yy)
            if not (u and u['sky'] and u['sky'].startswith('con:')):
                continue
            m, sx, sy = margin_at(xx, yy)
            if nearest_center_px(xx, yy) > 12:
                con_pt = (xx, yy, u['sky'], m, nearest_center_px(xx, yy))
                break
        if con_pt:
            break
    if con_pt:
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(con_pt[0], con_pt[1])
        pg.wait_for_timeout(260)
        i = inspector(pg)
        rec(tag + ' 별자리 정보 창 회귀', bool(i and i['name'] and '별자리' in (i['sub'] or '')),
            {'target': con_pt[2], 'star_margin_px': round(con_pt[3] / r['scale'], 1),
             'nearest_star_px': round(con_pt[4], 1), 'inspector': i and i['name']})
    else:
        rec(tag + ' 별자리 정보 창 회귀(해당 지점 없음)', True, {'skipped': True})

    # 별자리 선 위의 별은 별이 우선
    oncon = None
    for s in ss:
        if not (1.0 <= s['mag'] <= 5.5):
            continue
        cx = r['l'] + s['x'] * r['w'] / 420.0
        cy = r['t'] + s['y'] * r['h'] / 420.0
        u = under(pg, cx, cy)
        if u and u['sky'] and u['sky'].startswith('con:'):
            oncon = (s, cx, cy, u['sky'])
            break
    if oncon:
        s, cx, cy, sky = oncon
        clear(pg)
        (pg.touchscreen.tap if touch else pg.mouse.click)(cx, cy)
        pg.wait_for_timeout(260)
        i = inspector(pg)
        rec(tag + ' 별자리 선 위의 별은 별 정보 우선', bool(i and i['name'] and i['name'].replace(' ', '') == s['name'].replace(' ', '')),
            {'star': s['name'], 'mag': round(s['mag'], 2), 'con': sky, 'inspector': i and i['name']})


with sync_playwright() as p:
    b = p.chromium.launch()

    def newpage(kind):
        if kind == 'mobile':
            return b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True,
                              device_scale_factor=2,
                              user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        return b.new_page(viewport={'width': 1440, 'height': 900})

    for kind in (['mobile', 'desktop'] if not ONLY else [ONLY]):
        pg = newpage(kind)
        attach(pg)
        prep(pg)
        run(pg, kind, touch=(kind == 'mobile'), mouse=(kind == 'desktop'))
        pg.evaluate("() => { window.scrollTo(0, document.getElementById('skymapView').offsetTop); }")
        pg.wait_for_timeout(300)
        try:
            pg.screenshot(path=SHOTS + '/skymap-allstars-' + kind + '.png', full_page=False)
        except Exception as e:
            print('shot fail', e)
        pg.close()

    # 단일 파일판(별너울지도.html)에서도 같은 동작인지
    pg = newpage('mobile')
    attach(pg)
    pg.goto(BASE + urllib.parse.quote('별너울지도.html'), wait_until='load')
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { location.hash = '#skymap'; }")
    pg.wait_for_timeout(900)
    if pg.evaluate("() => !!document.getElementById('bwWelcome')"):
        pg.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
    rr = map_rect(pg)
    ss = stars(pg)
    if not ss:
        rec('단일 파일판 별 터치 목록', False, {'reason': '별 목록 없음'})
    else:
        rec('단일 파일판 별 터치 목록', len(ss) > 300, {'drawn_stars': len(ss)})
        for s in sorted(ss, key=lambda x: -x['mag'])[:1] + sorted([x for x in ss if 4.0 <= x['mag'] <= 5.2], key=lambda x: x['mag'])[:1]:
            cx = rr['l'] + s['x'] * rr['w'] / 420.0
            cy = rr['t'] + s['y'] * rr['h'] / 420.0
            u = under(pg, cx, cy)
            if u and u['sky'] and not u['sky'].startswith('star:') and not u['sky'].startswith('con:'):
                continue
            clear(pg)
            pg.touchscreen.tap(cx, cy)
            pg.wait_for_timeout(280)
            i = inspector(pg)
            rec('단일 파일판 %.2f등급 %s' % (s['mag'], s['name']),
                bool(i and i['name'] and i['name'].replace(' ', '') == s['name'].replace(' ', '')), {'inspector': i and i['name']})
    pg.close()
    b.close()

out['console_errors'] = errs
print(json.dumps({'base': BASE, 'fail': out['fail'], 'tests': len(out['tests']), 'console_errors': errs},
                 ensure_ascii=False))
open('/workspace/.tmp/skymap-test-' + ('live' if URL else 'local') + '.json', 'w', encoding='utf-8').write(
    json.dumps(out, ensure_ascii=False, indent=1))
sys.exit(1 if (out['fail'] or errs) else 0)
