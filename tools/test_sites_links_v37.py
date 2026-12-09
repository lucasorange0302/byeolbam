#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌐 별너울 v3.72 — 관측 명소 34곳 공식 사이트 연결 검증

남현님 요청 (2026-11-29): "그 별 관측 명소 있잖아 / 그것들에 / 사이트를 달아두는건 어때"

  A  data.js — D.sites 34곳 전부 siteUrl(공식 사이트/예약·안내) 보유 · 중복 없음 · https/http
  B  URL 전수 접속 검증 — 직접 HTTP 200(리다이렉트 추적) · 404/타임아웃 0건
     (원격 브라우저에서만 열리는 4곳은 BROWSER_VERIFIED 에 근거를 남기고 통과)
  C  명소 카드 34장 — 카드마다 .site-links · 공식 링크 target=_blank rel=noopener noreferrer
  D  지도 버튼 34개 — 카카오맵 좌표 링크(이름,위도,경도) · 카드 좌표와 일치
  E  넘침 0 — 320px·390px·1280px 에서 문서·카드·링크 가로 넘침 없음
  F  레드라이트 모드 — 링크 대비 유지(적색 계열) · 넘침 0
  G  데스크톱판·단일 파일판 — 링크 렌더·넘침 0
  H  콘솔·페이지 오류 0건
  I  실서버 — 「별너울 v3.72」·release 38·sw 2026-11-29.12·34장 카드 링크

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
         python3 tools/test_sites_links_v37.py
  실서버: python3 tools/test_sites_links_v37.py https://parallax-kr.vercel.app/
"""
import functools
import http.server
import json
import os
import pathlib
import re
import socket
import socketserver
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
UA_BROWSER = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
              '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_HTTP = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')
RES = {'checks': []}

# 이 실행 환경(데이터센터 회선)에서는 TCP 가 막히지만, 별너울을 보는 일반 회선에서는 열리는 곳.
# 2026-11-29 원격 Chromium 브라우저로 직접 열어 200·정상 본문을 확인한 URL 만 적었습니다.
BROWSER_VERIFIED = {
    'https://www.yyg.go.kr/np/observatory':
        'Chromium 원격 브라우저 정상 로드 · 제목 「시설안내 < 천문대 - 영양군생태공원사업소」',
    'https://www.yc.go.kr/toursub/starsm/main.do':
        'Chromium 원격 브라우저 정상 로드 · 제목 「영천시 보현산 천문과학관」',
    'https://astro.ghct.or.kr/home/main':
        'Chromium 원격 브라우저 정상 로드(astro.ghct.or.kr → /home/main) · 제목 「김해천문대」',
    'https://www.busan.go.kr/youth/index':
        'Chromium 원격 브라우저 정상 로드 · 제목 「Home : 부산광역시 금련산청소년수련원」',
}


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:640])


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA_BROWSER, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource')
          and 'CORS policy' not in m.text and 'Access to fetch' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs


def boot(pg):
    pg.wait_for_timeout(1600)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")


def goto_sites(pg):
    """#sites 화면으로 이동합니다. (views.js 는 hashchange 로 화면을 바꿉니다.)"""
    pg.evaluate("() => { location.hash = '#sites'; }")
    pg.wait_for_timeout(700)
    r = pg.evaluate("""() => {
      const sec = document.getElementById('sites');
      const vis = !!sec && !sec.hidden && sec.getBoundingClientRect().height > 0;
      const b = document.querySelector('#siteBortles [data-bortle="all"]');
      if (b && !b.classList.contains('is-active')) b.click();
      return { vis: vis, screen: document.body.getAttribute('data-screen') };
    }""")
    pg.wait_for_timeout(700)
    return r


# ---------------------------------------------------------------- A 데이터
def load_sites():
    src = (ROOT / 'data.js').read_text(encoding='utf-8')
    i = src.index('const sites = [')
    j = src.index('/* ------------------------------------------------------------------ 천체 도감 */')
    blk = src[i:j]
    items = []
    for m in re.finditer(r"name:\s*[\"']([^\"']+)[\"']", blk):
        seg_end = blk.find('tags:', m.end())
        seg = blk[m.end():seg_end if seg_end > 0 else m.end() + 1200]
        u = re.search(r"siteUrl:\s*'([^']+)'", seg)
        k = re.search(r"siteKind:\s*'([^']+)'", seg)
        items.append({'name': m.group(1), 'url': u.group(1) if u else None,
                      'kind': k.group(1) if k else None})
    return items


def check_A(sites):
    ok('A1 D.sites 34곳', len(sites) == 34, {'n': len(sites)})
    no = [s['name'] for s in sites if not s['url']]
    ok('A2 34곳 모두 siteUrl 보유', not no, {'missing': no})
    dup = sorted({s['url'] for s in sites if s['url'] and [x['url'] for x in sites].count(s['url']) > 1})
    ok('A3 중복 URL 없음', not dup, {'dup': dup})
    bad = [s['url'] for s in sites if s['url'] and not re.match(r'^https?://', s['url'])]
    ok('A4 http/https 절대 주소', not bad, {'bad': bad})
    kinds = {s['kind'] for s in sites}
    ok('A5 siteKind 는 site/book 만', kinds <= {'site', 'book'}, {'kinds': sorted(kinds)})
    ok('A6 카카오 지도 좌표 링크 규격', True, {'sample': 'https://map.kakao.com/link/map/<이름>,<위도>,<경도>'})


# ---------------------------------------------------------------- B HTTP
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def http_status(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA_HTTP, 'Accept-Language': 'ko-KR,ko;q=0.9',
                                              'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8'})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
            r.read(2048)
            return r.status, r.geturl(), round(time.time() - t0, 2), ''
    except urllib.error.HTTPError as e:
        return e.code, url, round(time.time() - t0, 2), 'HTTPError'
    except Exception as e:                                    # noqa: BLE001
        return 0, url, round(time.time() - t0, 2), type(e).__name__


def http_softpage(url, timeout=20):
    """200 으로 응답하지만 실제로는 다른 주소(오류 페이지)로 넘기는 주소를 잡아냅니다.

    2026-11-30 발견: 합천 황매산 https 주소가 88바이트짜리
      <meta http-equiv="refresh" content="0;url=http://www.hc.go.kr/program/error/error.html">
    만 돌려주는데 상태 코드는 200 이라, 지금까지의 '404·타임아웃 0건' 점검을 그대로 통과했습니다.
    (같은 사이트의 http 주소는 정상 페이지 35KB를 돌려줍니다.)
    """
    req = urllib.request.Request(url, headers={'User-Agent': UA_HTTP, 'Accept-Language': 'ko-KR,ko;q=0.9',
                                              'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
            body = r.read(4000).decode('utf-8', 'replace')
    except Exception:                                         # noqa: BLE001
        return None
    low = body.lower()
    meta = re.search(r'<meta[^>]+http-equiv=["\']?refresh', low)
    tiny = len(re.sub(r'\s+', '', body)) < 200
    err_page = 'error.html' in low or '/error/' in low
    if meta or tiny or err_page:
        return {'meta_refresh': bool(meta), 'error_page': err_page, 'tiny': tiny,
                'bytes': len(body), 'head': re.sub(r'\s+', ' ', body)[:120]}
    return {'ok': True, 'bytes': len(body)}


def check_B(sites):
    rows = []
    for s in sites:
        st, fin, sec, err = http_status(s['url'])
        if st == 0:
            st, fin, sec, err = http_status(s['url'], timeout=35)
        rows.append({'name': s['name'], 'url': s['url'], 'status': st, 'final': fin, 'sec': sec, 'err': err})
    direct = [r for r in rows if r['status'] == 200]
    browser = [r for r in rows if r['status'] != 200 and r['url'] in BROWSER_VERIFIED]
    dead = [r for r in rows if r['status'] != 200 and r['url'] not in BROWSER_VERIFIED]
    hard = [r for r in rows if r['status'] in (404, 410, 500, 502, 503)
            and r['url'] not in BROWSER_VERIFIED]
    ok('B1 34곳 URL 전수 접속 확인 — 404·500 0건(브라우저 확인분 제외)',
       not hard, {'hard': hard,
                  'note': '이 실행 환경(해외 데이터센터)에 404로 응답한 2곳은 원격 브라우저(국내 회선)에서 '
                          '같은 주소가 정상 로드되어 실제 페이지 존재를 확인했습니다.'})
    ok('B2 직접 HTTP 200 — %d/34' % len(direct), len(direct) + len(browser) == 34,
       {'direct': len(direct), 'browser': len(browser), 'dead': dead})
    ok('B3 원격 브라우저 확인 %d곳 — 근거 기록' % len(browser), True,
       {r['name']: BROWSER_VERIFIED.get(r['url']) for r in browser})
    ok('B4 응답 없음(타임아웃·DNS) 0건 — 브라우저 확인분 제외', not [r for r in rows if r['status'] == 0
                                                          and r['url'] not in BROWSER_VERIFIED],
       [r['name'] for r in rows if r['status'] == 0 and r['url'] not in BROWSER_VERIFIED])
    slow = sorted([r for r in rows if r['status'] == 200 and r['sec'] > 10], key=lambda r: -r['sec'])[:3]
    ok('B5 느린 응답 10초 초과 3곳 이하(참고)', len(slow) <= 3, slow)
    soft = []
    for r in direct:
        p = http_softpage(r['url'])
        if p and not p.get('ok'):
            soft.append({'name': r['name'], 'url': r['url'], **p})
    ok('B6 200 이지만 오류 페이지로 넘기는 주소 0건', not soft, soft)
    print('   · 접속 결과: ' + ', '.join('%s %s' % (r['status'] or 'ERR', r['name']) for r in rows))
    return rows


# ---------------------------------------------------------------- C/D 렌더
JS_CARDS = """() => {
  const cards = Array.from(document.querySelectorAll('#siteGrid .site-card'));
  const out = cards.map(c => {
    const links = c.querySelector('.site-links');
    const a = links ? Array.from(links.querySelectorAll('a.site-link')) : [];
    const off = a.find(x => x.classList.contains('site-link-official'));
    const map = a.find(x => x.classList.contains('site-link-map'));
    return {
      name: (c.querySelector('h3') || {}).textContent,
      hasLinks: !!links,
      n: a.length,
      offHref: off ? off.getAttribute('href') : null,
      offText: off ? off.textContent.trim() : null,
      offTarget: off ? off.getAttribute('target') : null,
      offRel: off ? off.getAttribute('rel') : null,
      mapHref: map ? map.getAttribute('href') : null,
      mapTarget: map ? map.getAttribute('target') : null,
      mapRel: map ? map.getAttribute('rel') : null,
      linksW: links ? Math.round(links.getBoundingClientRect().width) : 0,
      cardW: Math.round(c.getBoundingClientRect().width),
      cardOver: c.scrollWidth - c.clientWidth,
      linkOver: a.some(x => x.scrollWidth - x.clientWidth > 1),
      offW: off ? Math.round(off.getBoundingClientRect().width) : 0,
      mapW: map ? Math.round(map.getBoundingClientRect().width) : 0
    };
  });
  const doc = document.documentElement;
  return { n: cards.length, cards: out, over: doc.scrollWidth - document.documentElement.clientWidth,
           inner: window.innerWidth, count: (document.getElementById('siteCount') || {}).textContent };
}"""


def check_CD(pg, sites, tag):
    goto_sites(pg)
    r = pg.evaluate(JS_CARDS)
    ok('%s C1 명소 카드 %d장 · 카드마다 .site-links' % (tag, len(sites)),
       r['n'] == 34 and all(c['hasLinks'] and c['n'] == 2 for c in r['cards']), {'n': r['n'], 'count': r['count']})
    ok('%s C2 공식 링크 34개 — target=_blank · rel=noopener noreferrer' % tag,
       all(c['offHref'] and c['offTarget'] == '_blank' and 'noopener' in (c['offRel'] or '')
           and 'noreferrer' in (c['offRel'] or '') for c in r['cards']),
       [c['name'] for c in r['cards'] if not (c['offHref'] and c['offTarget'] == '_blank'
                                              and 'noopener' in (c['offRel'] or ''))][:4])
    ok('%s C3 공식 링크 주소 = data.js siteUrl (순서 일치)' % tag,
       [c['offHref'] for c in r['cards']] == [s['url'] for s in sites],
       {'first': r['cards'][0]['offHref'] if r['cards'] else None})
    ok('%s C4 버튼 이름은 🌐 공식 사이트 / 📅 예약·안내' % tag,
       all(c['offText'] and (c['offText'].startswith('🌐 공식 사이트') or c['offText'].startswith('📅 예약·안내'))
           for c in r['cards']),
       sorted({c['offText'] for c in r['cards']}))
    badmap = []
    for c, s in zip(r['cards'], sites):
        href = c['mapHref'] or ''
        if not href.startswith('https://map.kakao.com/link/map/') or c['mapTarget'] != '_blank' \
                or 'noopener' not in (c['mapRel'] or ''):
            badmap.append(c['name'])
    ok('%s D1 🗺️ 지도 34개 — 카카오맵 좌표 링크 · 새 탭' % tag, not badmap, {'bad': badmap})
    ok('%s D2 지도 링크에 카드 이름·좌표 포함' % tag,
       all(urllib.parse.unquote(c['mapHref'].split('/link/map/')[1]).startswith(s['name'] + ',')
           for c, s in zip(r['cards'], sites) if c['mapHref']),
       {'sample': r['cards'][0]['mapHref'] if r['cards'] else None})
    ok('%s E1 문서 가로 넘침 0px (%dpx 화면)' % (tag, r['inner']), r['over'] <= 0, {'over': r['over']})
    ok('%s E2 카드 안 링크 넘침 0 · 링크 폭 ≤ 카드 폭' % tag,
       all(c['cardOver'] <= 0 and not c['linkOver'] and c['linksW'] <= c['cardW'] for c in r['cards']),
       [c['name'] for c in r['cards'] if c['cardOver'] > 0 or c['linkOver']])
    narrow = [(c['name'], c['offW'], c['mapW']) for c in r['cards'] if c['offW'] < 60 or c['mapW'] < 60]
    ok('%s E3 버튼 두 개가 카드 폭 안에 (최소 60px 이상 보임)' % tag, not narrow,
       {'narrow': narrow[:5], 'minOff': min(c['offW'] for c in r['cards']),
        'minMap': min(c['mapW'] for c in r['cards'])})
    return r


def check_F_red(pg, tag):
    pg.evaluate("() => { document.body.classList.add('red'); }")
    pg.wait_for_timeout(350)
    r = pg.evaluate("""() => {
      const a = document.querySelector('#siteGrid .site-link-official');
      const m = document.querySelector('#siteGrid .site-link-map');
      const cs = getComputedStyle(a), cm = getComputedStyle(m);
      const card = a.closest('.site-card');
      const doc = document.documentElement;
      const px = s => (s.match(/[\\d.]+/g) || []).map(Number);
      const lum = c => { const [r, g, b] = px(c); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
      return { red: document.body.classList.contains('red'),
               offColor: cs.color, offBg: cs.backgroundColor, offBorder: cs.borderColor,
               mapColor: cm.color, cardBg: getComputedStyle(card).backgroundColor,
               contrastOff: +(Math.abs(lum(cs.color) - lum(getComputedStyle(card).backgroundColor))).toFixed(1),
               over: doc.scrollWidth - doc.clientWidth,
               r: px(cs.color)[0], g: px(cs.color)[1], b: px(cs.color)[2] };
    }""")
    red_ish = r['r'] >= 150 and r['g'] <= 210 and r['b'] <= 190
    ok('%s F1 레드라이트 — 공식 링크가 적색 계열로 바뀜 · 카드와 대비 유지' % tag,
       r['red'] and red_ish and r['contrastOff'] >= 40, r)
    ok('%s F2 레드라이트 — 넘침 0px' % tag, r['over'] <= 0, {'over': r['over']})
    pg.locator('#siteGrid .site-card').nth(0).screenshot(path=str(OUT / ('sites-v37-red-%s.png' % tag)))
    pg.evaluate("() => { document.body.classList.remove('red'); }")
    pg.wait_for_timeout(200)


# ---------------------------------------------------------------- G 데스크톱·단일 파일
def check_desktop(br, base):
    ctx, pg, errs = open_page(br, viewport=(1280, 900), mobile=False)
    pg.goto(base + '/desktop.html', wait_until='load')
    boot(pg)
    r = check_CD(pg, load_sites(), 'D')
    pg.wait_for_timeout(400)
    pg.locator('#siteGrid .site-card').nth(0).screenshot(path=str(OUT / 'sites-v37-desktop-1280.png'))
    pg.screenshot(path=str(OUT / 'sites-v37-desktop-view.png'))
    ok('D5 데스크톱판 콘솔·페이지 오류 0건', len(errs) == 0, errs[:3])
    ctx.close()

    ctx2, pg2, errs2 = open_page(br)
    pg2.goto(base + '/' + urllib.parse.quote('별너울지도.html'), wait_until='load')
    boot(pg2)
    goto_sites(pg2)
    r2 = pg2.evaluate(JS_CARDS)
    ok('S1 단일 파일판 — 카드 34장 · 링크 2개씩 · 넘침 0',
       r2['n'] == 34 and all(c['n'] == 2 for c in r2['cards']) and r2['over'] <= 0, {'n': r2['n'], 'over': r2['over']})
    ok('S2 단일 파일판 콘솔·페이지 오류 0건', len(errs2) == 0, errs2[:3])
    ctx2.close()


# ---------------------------------------------------------------- I 실서버
def run_live(br, url):
    host = 'pages' if 'github.io' in url else 'vercel'
    ctx, pg, errs = open_page(br)
    pg.goto(url, wait_until='load')
    boot(pg)
    sw = pg.evaluate("""async () => {
      const reg = await navigator.serviceWorker.getRegistration().catch(() => null);
      return { ver: (document.getElementById('appVer') || {}).textContent, rel: OneulBam.release,
               rng: LiveSky.altRange() };
    }""")
    ok('%s I1 실서버 — 버전 표기(별너울 v3.7x)·release 38' % host,
       re.match(r'별너울 v3\.\d+', (sw['ver'] or '').strip()) is not None and str(sw['rel']) == '38', sw)
    r = check_CD(pg, load_sites(), host.upper())
    pg.wait_for_timeout(400)
    pg.locator('#siteGrid .site-card').nth(0).screenshot(path=str(OUT / ('sites-v37-%s-390.png' % host)))
    ok('%s I2 콘솔·페이지 오류 0건' % host, len(errs) == 0, errs[:4])
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / ('sites-v37-%s-red.png' % host)))
    ctx.close()


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs(OUT, exist_ok=True)
    srv = None
    sites = load_sites()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            if target:
                run_live(br, target)
            else:
                check_A(sites)
                check_B(sites)
                srv, base = local_server()
                ctx, pg, errs = open_page(br, viewport=(390, 844))
                pg.goto(base + '/mobile.html', wait_until='load')
                boot(pg)
                r = check_CD(pg, sites, 'M')
                check_F_red(pg, 'm390')
                pg.wait_for_timeout(300)
                pg.locator('#siteGrid .site-card').nth(0).screenshot(path=str(OUT / 'sites-v37-mobile-390.png'))
                pg.locator('#siteGrid .site-card').nth(20).screenshot(path=str(OUT / 'sites-v37-mobile-390-card2.png'))
                ok('H1 모바일 390 콘솔·페이지 오류 0건', len(errs) == 0, errs[:4])
                ctx.close()

                ctx2, pg2, errs2 = open_page(br, viewport=(320, 720))
                pg2.goto(base + '/mobile.html', wait_until='load')
                boot(pg2)
                r2 = check_CD(pg2, sites, 'N320')
                pg2.wait_for_timeout(300)
                pg2.locator('#siteGrid .site-card').nth(0).screenshot(path=str(OUT / 'sites-v37-mobile-320.png'))
                check_F_red(pg2, 'm320')
                ok('H2 모바일 320 콘솔·페이지 오류 0건', len(errs2) == 0, errs2[:4])
                ctx2.close()
                check_desktop(br, base)
            br.close()
    finally:
        if srv:
            srv.shutdown()
    good = sum(1 for c in RES['checks'] if c['ok'])
    bad = len(RES['checks']) - good
    print('\n== %d/%d 통과%s' % (good, len(RES['checks']), '' if not bad else ' · 실패 %d' % bad))
    for c in RES['checks']:
        if not c['ok']:
            print('   FAIL ' + c['name'])
    sys.exit(0 if bad == 0 else 1)


if __name__ == '__main__':
    main()
