#!/usr/bin/env python3
"""별너울 — 뉴스 카드 「🌐 번역」 검증 (Spaceflight API·Google 번역은 가짜 응답으로 대체)

  로컬:   python3 tools/test_news_translate.py
  실서버: python3 tools/test_news_translate.py https://parallax-kr.vercel.app/
"""
import sys, json, re, threading, functools, http.server, socketserver, pathlib

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8772
    ROOT = str(pathlib.Path(__file__).resolve().parent.parent)

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

errs = []
PASS, FAIL = [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name + ((' — ' + str(info)) if info and not cond else ''))
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


ARTICLES = {
    'results': [
        {
            'id': 101,
            'title': 'Webb telescope finds water vapor around a rocky exoplanet',
            'summary': 'Astronomers using the James Webb Space Telescope reported the detection of water vapor in the atmosphere of a rocky planet orbiting a nearby star.',
            'url': 'https://example.com/webb-water',
            'image_url': 'https://example.com/a.jpg',
            'news_site': 'Spaceflight Now',
            'published_at': '2026-11-27T02:10:00Z'
        },
        {
            'id': 102,
            'title': 'Falcon 9 launches new weather satellite',
            'summary': 'A Falcon 9 rocket lifted off early Thursday carrying a weather satellite for a national meteorological agency.',
            'url': 'https://example.com/falcon9',
            'image_url': '',
            'news_site': 'NASASpaceflight',
            'published_at': '2026-11-26T18:40:00Z'
        }
    ]
}

KO = {
    'Webb telescope finds water vapor around a rocky exoplanet': '웹 망원경, 암석 외계행성 주변에서 수증기 발견',
    'Astronomers using the James Webb Space Telescope reported the detection of water vapor in the atmosphere of a rocky planet orbiting a nearby star.':
        '제임스 웹 우주망원경을 사용한 천문학자들이 근처 별을 도는 암석 행성의 대기에서 수증기를 검출했다고 보고했다.',
    'Falcon 9 launches new weather satellite': '팰컨 9, 새 기상위성 발사',
    'A Falcon 9 rocket lifted off early Thursday carrying a weather satellite for a national meteorological agency.':
        '팰컨 9 로켓이 목요일 이른 시각 국가 기상청용 기상위성을 싣고 이륙했다.',
}


def ko_for(q):
    return KO.get(q, '번역된 문장')


def json_fulfill(route, body):
    route.fulfill(status=200, content_type='application/json; charset=utf-8',
                  headers={'access-control-allow-origin': '*'}, body=json.dumps(body, ensure_ascii=False))


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")

        translate_fail = {'on': False}

        def api(route):
            json_fulfill(route, ARTICLES)

        def tr(route):
            if translate_fail['on']:
                route.fulfill(status=429, content_type='text/html', body='<html>sorry</html>')
                return
            q = route.request.url.split('&q=')
            import urllib.parse
            text = urllib.parse.unquote(q[1]) if len(q) > 1 else ''
            seg = [[ko_for(text), text, None, None]]
            route.fulfill(status=200, content_type='application/json',
                          headers={'access-control-allow-origin': '*'},
                          body=json.dumps([seg]))

        pg.route(re.compile(r'spaceflightnewsapi\.net'), api)
        pg.route(re.compile(r'translate\.googleapis\.com'), tr)

        pg.goto(BASE + 'mobile.html#news', wait_until='load')
        pg.wait_for_timeout(1800)
        pg.evaluate("""() => { const fv = document.getElementById('firstVisit');
            if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); } }""")
        pg.wait_for_timeout(1200)
        if not pg.evaluate("() => !!document.querySelector('#newsGrid .news-card')"):
            # 뉴스 화면이 아니면 더보기 메뉴로 이동
            pg.evaluate("() => { location.hash = '#news'; }")
            pg.wait_for_timeout(900)

        print('\n[1] 카드 렌더 · 번역 버튼')
        n = pg.evaluate("() => document.querySelectorAll('#newsGrid .news-card').length")
        check('영어 뉴스 카드 2건이 그려진다', n == 2, n)
        nbtn = pg.evaluate("() => document.querySelectorAll('#newsGrid .nc-tr').length")
        check('카드마다 「🌐 번역」 버튼이 있다', nbtn == 2, nbtn)
        check('버튼 문구가 「🌐 번역」', pg.inner_text('#newsGrid .nc-tr').strip() == '🌐 번역', pg.inner_text('#newsGrid .nc-tr'))
        pg.screenshot(path=str(SHOTS / 'news-cards.png'))

        print('\n[2] 번역 실행')
        pg.click('#newsGrid .news-card .nc-tr')
        pg.wait_for_timeout(900)
        title = pg.inner_text('#newsGrid .news-card .nc-title')
        check('제목이 한국어로 바뀐다', '웹 망원경' in title, title)
        summ = pg.inner_text('#newsGrid .news-card .nc-sum')
        check('요약도 한국어로 바뀐다', '제임스 웹' in summ, summ[:60])
        check('기계 번역 배지가 붙는다', pg.evaluate("() => !!document.querySelector('#newsGrid .nc-ko-mt')") is True)
        check('버튼이 「🌐 원문 보기」로 바뀐다', pg.inner_text('#newsGrid .news-card .nc-tr').strip() == '🌐 원문 보기', pg.inner_text('#newsGrid .news-card .nc-tr'))
        check('번역 중 정보 창이 열리지 않는다', pg.evaluate("() => document.getElementById('newsModal').hidden") is True)
        pg.screenshot(path=str(SHOTS / 'news-translated.png'))

        print('\n[3] 원문 보기 토글')
        pg.click('#newsGrid .news-card .nc-tr')
        pg.wait_for_timeout(600)
        title = pg.inner_text('#newsGrid .news-card .nc-title')
        check('원문(영어)로 돌아온다', 'Webb telescope' in title, title)
        check('버튼이 「🌐 한국어로 보기」', pg.inner_text('#newsGrid .news-card .nc-tr').strip() == '🌐 한국어로 보기', pg.inner_text('#newsGrid .news-card .nc-tr'))
        pg.click('#newsGrid .news-card .nc-tr')
        pg.wait_for_timeout(500)
        check('다시 한국어로', '웹 망원경' in pg.inner_text('#newsGrid .news-card .nc-title'))

        print('\n[4] 카드 본문을 누르면 상세 창(번역 유지)')
        pg.click('#newsGrid .news-card .nc-title')
        pg.wait_for_timeout(600)
        check('상세 창이 열린다', pg.evaluate("() => document.getElementById('newsModal').hidden") is False)
        check('상세 창도 한국어 제목', '웹 망원경' in pg.inner_text('#newsModalTitle'), pg.inner_text('#newsModalTitle'))
        check('상세 창에 기계 번역 안내', '기계 번역' in pg.inner_text('#newsModalBody'))
        pg.evaluate("() => { const c = document.querySelector('#newsModal [data-news-close]'); if (c) c.click(); }")
        pg.wait_for_timeout(400)

        print('\n[5] 번역 실패 → 새 창(구글 번역) 안내')
        translate_fail['on'] = True
        pg.evaluate("() => { window.__opened = []; const o = window.open; window.open = function (u, t, f) { window.__opened.push(u); return null; }; }")
        pg.click('#newsGrid .news-card:nth-child(2) .nc-tr')
        pg.wait_for_timeout(1200)
        opened = pg.evaluate("() => window.__opened || []")
        check('실패하면 구글 번역 페이지를 새 창으로 연다',
              len(opened) == 1 and 'translate.google.com/translate' in opened[0] and 'example.com%2Ffalcon9' in opened[0], opened)
        link = pg.evaluate("""() => { const a = document.querySelector('#newsGrid .news-card:nth-child(2) .nc-tr-link');
            return a ? { href: a.getAttribute('href'), text: a.textContent.trim() } : null; }""")
        check('카드에 「새 창에서 번역」 링크가 남는다', link is not None and 'translate.google.com' in link['href'], link)
        check('실패한 카드는 영어 원문 그대로', 'Falcon 9' in pg.inner_text('#newsGrid .news-card:nth-child(2) .nc-title'))
        pg.screenshot(path=str(SHOTS / 'news-translate-fail.png'))

        print('\n콘솔 오류:', errs[:8])
        # [5] 에서 일부러 429 를 돌려주므로 브라우저가 남기는 'Failed to load resource' 는 제외합니다.
        real = [e for e in errs if '429' not in e]
        check('의도한 429 외 콘솔 오류 0건(가짜 응답 기준)', len(real) == 0, real[:5])
        b.close()

    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    if FAIL:
        for f in FAIL:
            print('  ✗', f)
        sys.exit(1)


main()
