#!/usr/bin/env python3
# 전천 지도 모든 별 터치 — 추가 검증: 무작위 30개 별 전수 확인, 레드라이트·타임랩스 재렌더 후,
# 화면 회전(가로 844×390) 후에도 같은 별이 잡히는지.
#   python3 tools/test_skymap_dynamic.py [URL]
import sys, json, random, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8792
    ROOT = '/workspace/astronomy-site'

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

errs = []
res = {'base': BASE, 'checks': []}


def ok(name, good, detail):
    res['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:400])


def open_map(pg):
    pg.goto(BASE + 'index.html#skymap', wait_until='load')
    pg.wait_for_timeout(1800)
    pg.evaluate("() => { location.hash = '#skymap'; }")
    pg.wait_for_timeout(1000)
    pg.evaluate("() => { const b = document.getElementById('bwwGo'); if (b) b.click(); }")
    pg.wait_for_timeout(500)


def rect(pg):
    return pg.evaluate("""() => { const r = document.getElementById('skyMap').getBoundingClientRect();
        return { l: r.left, t: r.top, w: r.width, h: r.height }; }""")


def hits(pg):
    return pg.evaluate("""() => { const s = document.getElementById('skyMap');
        return (s._skyHits || []).slice(0, s._skyHitCount || 0)
          .map(h => ({ x: h.x, y: h.y, name: h.name, mag: h.mag, r: h.r })); }""")


def tap_star(pg, h, touch=True):
    """별 좌표를 화면 안으로 스크롤한 뒤 실제 좌표로 누르고, 열린 정보 창의 이름을 돌려준다."""
    for _ in range(2):
        r = rect(pg)
        cx = r['l'] + h['x'] * r['w'] / 420.0
        cy = r['t'] + h['y'] * r['h'] / 420.0
        vh = pg.evaluate("() => innerHeight")
        if 70 <= cy <= vh - 40 and 10 <= cx <= r['l'] + r['w'] - 10:
            break
        pg.evaluate("([y]) => window.scrollTo({ top: scrollY + y - innerHeight / 2, behavior: 'instant' })", [cy])
        pg.wait_for_timeout(250)
    # 스크롤 애니메이션이 끝나 지도 좌표가 고정될 때까지 기다린다(움직이는 중에 누르면 좌표가 어긋난다)
    last = None
    for _ in range(15):
        cur = pg.evaluate("() => [scrollY, innerWidth]")
        if last == cur:
            break
        last = cur
        pg.wait_for_timeout(120)
    r = rect(pg)
    cx = r['l'] + h['x'] * r['w'] / 420.0
    cy = r['t'] + h['y'] * r['h'] / 420.0
    covered = pg.evaluate("""([x, y]) => { const e = document.elementFromPoint(x, y); if (!e) return 'OUT';
        const d = e.closest ? e.closest('[data-sky]') : null;
        return d ? d.getAttribute('data-sky') : ''; }""", [cx, cy])
    if covered == 'OUT':
        return None, covered
    pg.evaluate("() => { document.getElementById('skyInspector').innerHTML = ''; }")
    if touch:
        pg.touchscreen.tap(cx, cy)
    else:
        pg.mouse.click(cx, cy)
    pg.wait_for_timeout(170)
    name = pg.evaluate("""() => { const b = document.getElementById('skyInspector');
        return b && b.textContent.trim() ? (b.querySelector('.si-name') || {}).textContent : null; }""")
    return name, covered


def sample_check(pg, hs, n, label, touch=True, seed=7):
    random.seed(seed)
    sample = random.sample(hs, min(n, len(hs)))
    by_name = {h['name']: h for h in hs}
    good, near, bad = 0, [], []
    for h in sample:
        name, covered = tap_star(pg, h, touch)
        if name and name.replace(' ', '') == h['name'].replace(' ', ''):
            good += 1
            continue
        g = by_name.get(name) if name else None
        if g is not None:
            sep = ((g['x'] - h['x']) ** 2 + (g['y'] - h['y']) ** 2) ** 0.5 * (470.0 / 420.0)
            if sep <= 18:      # 바로 옆 별(지도에서 몇 px 차이) — 화면에서 구분하기 어려운 정상 범위
                near.append({'want': h['name'], 'got': name, 'sep_px': round(sep, 1)})
                continue
        if covered and (covered.startswith('planet:') or covered.startswith('dso:') or covered.startswith('moon:')) and name:
            # 행성·딥스카이·달 마커가 그 자리를 덮고 있으면 마커가 우선(설계된 동작)
            near.append({'want': h['name'], 'got': name, 'marker': covered})
            continue
        bad.append({'want': h['name'], 'mag': round(h['mag'], 2), 'got': name, 'under': covered})
    ok(label, not bad, {'ok': good, 'near_pair': len(near), 'of': len(sample), 'misses': bad[:6],
                        'near_examples': near[:3]})
    return not bad


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2,
                    user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    open_map(pg)
    r = rect(pg)
    hs = hits(pg)
    ok('터치 목록 로드', len(hs) > 300, {'stars': len(hs), 'mag': [min(h['mag'] for h in hs), max(h['mag'] for h in hs)]})

    # 같은 픽셀에 겹치는 쌍성(지도에서 구분 불가능)은 무작위 검사에서 제외한다.
    sep = []
    for i, a in enumerate(hs):
        for b2 in hs:
            if a is b2:
                continue
            d = ((a['x'] - b2['x']) ** 2 + (a['y'] - b2['y']) ** 2) ** 0.5
            if d * (r['w'] / 420.0) < 1.5:
                sep.append([a['name'], b2['name'], round(d, 3)])
                break
    sep_names = set(x[0] for x in sep)
    pool = [h for h in hs if h['name'] not in sep_names]
    ok('겹친 별 점 검사(2px 이내 쌍성은 지도에서 구분 불가)', True,
       {'stars_drawn': len(hs), 'same_pixel_pairs': len(sep), 'examples': sep[:5]})

    sample_check(pg, pool, 30, '무작위 30개 별 전부 자기 정보 열림', seed=11)

    # 레드라이트 재렌더 후
    pg.evaluate("() => { document.body.classList.add('red'); }")
    pg.wait_for_timeout(200)
    pg.evaluate("() => { const c = document.querySelector('[data-tm-now]'); if (c) c.click(); }")
    pg.wait_for_timeout(800)
    hs2 = hits(pg)
    pool2 = [h for h in hs2 if h['name'] not in sep_names]
    sample_check(pg, pool2, 10, '레드라이트 재렌더 후 별 터치', seed=21)
    pg.evaluate("() => { document.body.classList.remove('red'); }")
    pg.wait_for_timeout(300)

    # 타임랩스 재생 → 정지(재생 중에는 화면이 계속 움직여 좌표를 미리 읽어 누르는 자동 검사가 성립하지 않는다)
    pg.evaluate("() => { const el = document.querySelector('[data-tm-play]'); if (el) el.click(); }")
    pg.wait_for_timeout(2200)
    pg.evaluate("() => { const el = document.querySelector('[data-tm-play]'); if (el) el.click(); }")
    pg.wait_for_timeout(600)
    hs3 = hits(pg)
    pool3 = [h for h in hs3 if h['name'] not in sep_names]
    sample_check(pg, pool3, 8, '타임랩스 재생 후(하늘 이동) 별 터치', seed=31)
    pg.evaluate("() => { const el = document.querySelector('[data-tm-play]'); if (el) el.click(); }")
    pg.wait_for_timeout(400)

    # 가로 화면
    pg.set_viewport_size({'width': 844, 'height': 390})
    pg.wait_for_timeout(900)
    r = rect(pg)
    hs4 = hits(pg)
    pool4 = [h for h in hs4 if h['name'] not in sep_names]
    sample_check(pg, pool4, 8, '가로 화면(844×390)에서도 별 터치', seed=41)
    pg.close()
    b.close()

res['console_errors'] = errs
print(json.dumps({'base': BASE, 'fail': sum(1 for c in res['checks'] if not c['ok']), 'console_errors': errs}, ensure_ascii=False))
open('/workspace/.tmp/skymap-dynamic.json', 'w', encoding='utf-8').write(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(1 if (res['console_errors'] or any(not c['ok'] for c in res['checks'])) else 0)
