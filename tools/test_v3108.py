#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX(패럴랙스) v3.108 — 이름·주소 바꾸기 검증

이번 회차
  A  이름 — 제목·앱 이름·도입화면·헤더가 「PARALLAX」이고 한국어 줄은 「패럴랙스 · …」
  B  옛 이름 — 화면에 보이는 글(innerText)에 「별너울」 0 (모바일 390 · 데스크톱 1280 · 주요 화면)
  C  버전 — 네 판 「PARALLAX v3.108」 · index.html 정적 표기 · sw.js 2026-12-07.2
  D  AI 지시문 — 브라우저 직접 호출·/api/ask 두 곳 모두 「패럴랙스(PARALLAX)」
  E  공유 카드 — 제목·주소가 새 주소 · QR 이 그 주소로 읽힌다(디코더)
  F  단일 파일판 — 패럴랙스지도.html 이 열리고, 옛 이름 두 개는 새 파일로 넘긴다(404 아님)
  G  문서 — README 에 v3.108 항목 · manifest 이름

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3108.py
  실서버: python3 tools/test_v3108.py https://lucasorange0302.github.io/parallax
"""
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent

UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
OLD = '별너울'
NEW_KR = '패럴랙스'

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
SWV = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
# 공유 주소는 app.js 의 SHARE_URL·QR_URL 이 유일한 출처입니다(저장소 이름을 바꾸면 그 값만 바뀝니다).
URL = re.search(r"const SHARE_URL = '([^']+)'", _app).group(1)          # 공유 버튼·공유 시트
QRU = re.search(r"const QR_URL = '([^']+)'", _app).group(1)             # QR·카드에 적히는 주소


PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')


def ctx_for(br, w, h, mobile):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA_M if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    return ctx


def strip(pg):
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
        const w = document.getElementById('bwWelcome'); if (w) w.remove();
        const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")


def visible(pg):
    return pg.evaluate("() => document.body.innerText.replace(/\\s+/g, ' ')")


def run(base):
    # ---------------------------------------------------------------- A · 이름 (파일)
    idx = (ROOT / 'index.html').read_text(encoding='utf-8')
    ok('A1 title — 「PARALLAX — 대한민국 천체관측 가이드」',
       '<title>PARALLAX — 대한민국 천체관측 가이드</title>' in idx,
       re.findall(r'<title>[^<]+</title>', idx))
    ok('A2 og:site_name · twitter · 홈 화면 이름이 PARALLAX',
       'og:site_name" content="PARALLAX"' in idx
       and 'twitter:title" content="PARALLAX — 대한민국 천체관측 가이드"' in idx
       and 'apple-mobile-web-app-title" content="PARALLAX"' in idx
       and 'application-name" content="PARALLAX"' in idx, '')
    ok('A3 도입화면 — h1 PARALLAX · 「패럴랙스 · 대한민국 천체관측 가이드」',
       '<h1 class="bws-logo">PARALLAX</h1>' in idx
       and '패럴랙스 · 대한민국 천체관측 가이드' in idx, '')
    ok('A4 헤더 — strong PARALLAX · small 패럴랙스 · …',
       '<strong>PARALLAX</strong>' in idx and '<small>패럴랙스 · 대한민국 천체관측 가이드</small>' in idx, '')
    man = json.loads((ROOT / 'manifest.webmanifest').read_text(encoding='utf-8'))
    ok('A5 manifest — 「PARALLAX · 패럴랙스 천체관측」 / short PARALLAX',
       man['name'] == 'PARALLAX · 패럴랙스 천체관측' and man['short_name'] == 'PARALLAX', man['name'])

    # ---------------------------------------------------------------- C · 버전 (파일)
    for name in PAGES:
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('C1 %s — 「%s」' % (name, VER), VER in doc, re.findall(r'PARALLAX v3\.\d+', doc)[:2])
    _m = re.search(r'id="appVer"[^>]*>([^<]+)<', idx)
    ok('C2 index.html 정적 표기 「%s」 · sw.js %s' % (VER, SWV),
       bool(_m) and _m.group(1) == VER and ("var VERSION = '%s'" % SWV) in _sw,
       _m.group(1) if _m else None)

    # ---------------------------------------------------------------- D · AI 지시문
    ask = (ROOT / 'api' / 'ask.js').read_text(encoding='utf-8')
    sp = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
    ok('D1 /api/ask 지시문 — 「패럴랙스(PARALLAX)」 · 기능 안내도 패럴랙스',
       ask.count('패럴랙스(PARALLAX)') == 1 and '5. 패럴랙스의 기능' in ask
       and '별너울' not in ask, ask.count('패럴랙스(PARALLAX)'))
    ok('D2 space-ui 지시문·배지 — 「패럴랙스(PARALLAX)」 · 「패럴랙스 AI」',
       sp.count('패럴랙스(PARALLAX)') == 2 and "'패럴랙스 AI'" in sp
       and '별너울' not in sp, sp.count('패럴랙스(PARALLAX)'))

    # ---------------------------------------------------------------- E · 공유 카드 (QR)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = ctx_for(br, 390, 844, True)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
        pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
              if m.type == 'error' and 'Failed to load resource' not in m.text
              and 'net::ERR' not in m.text and 'CORS' not in m.text else None)
        pg.goto(base + '/mobile.html', wait_until='load')
        pg.wait_for_timeout(2200)
        strip(pg)
        pg.evaluate("() => { const m = document.getElementById('moreMenu'); if (m) m.hidden = false; }")
        pg.wait_for_timeout(200)
        pg.click('#moreMenu button[data-open="share"]')
        pg.wait_for_timeout(700)
        card = pg.evaluate("""() => { const c = document.querySelector('.bwshare'); if (!c) return null;
            return {t: (c.querySelector('.bwshare-t') || {}).textContent,
                    u: (c.querySelector('.bwshare-url') || {}).textContent,
                    v: (c.querySelector('.bwshare-ver') || {}).textContent,
                    qr: !!c.querySelector('.bwqr-svg')}; }""")
        ok('E1 공유 카드 — 「패럴랙스 공유하기」 · %s · %s · QR' % (QRU, VER),
           bool(card) and card['t'] == '패럴랙스 공유하기' and card['u'] == QRU
           and card['v'] == VER and card['qr'], card)
        qr_txt = ''
        try:
            import cv2
            shot = ROOT / 'tools' / 'out' / 'v3108-qr.png'
            shot.parent.mkdir(exist_ok=True)
            pg.query_selector('.bwshare-qr').screenshot(path=str(shot))
            img = cv2.imread(str(shot))
            qr_txt = cv2.QRCodeDetector().detectAndDecode(img)[0]
        except Exception as e:      # noqa: BLE001
            errs.append('qr decode: %s' % e)
        ok('E2 QR 이 카드의 주소로 읽힌다 — %r' % qr_txt, qr_txt == QRU, qr_txt)
        pg.evaluate("() => { const c = document.querySelector('.bwshare'); if (c) c.remove(); }")
        ok('E3 공유 카드 콘솔 오류 0', not errs, errs[:4])
        ctx.close()

        # ------------------------------------------------------------ B · 가시 글자
        for label, path, w, h, mob in (('모바일 390', 'mobile.html', 390, 844, True),
                                       ('데스크톱 1280', 'desktop.html', 1280, 800, False)):
            ctx = ctx_for(br, w, h, mob)
            pg = ctx.new_page()
            pg.goto(base + '/' + path, wait_until='load')
            pg.wait_for_timeout(2200)
            strip(pg)
            texts = [visible(pg)]
            # 우리가 쓰는 화면 — 오늘 밤 · 설명서 · 마이페이지 (게시판·사진첩은 방문자가 쓴 글이 섞입니다)
            for hsh in ('#manual', '#mypage', '#today'):
                try:
                    pg.evaluate("(h) => { location.hash = h; }", hsh)
                    pg.wait_for_timeout(700)
                    texts.append(visible(pg))
                except Exception:   # noqa: BLE001
                    pass
            body = ' '.join(texts)
            leaks = sorted(set(re.findall(r'.{0,12}' + OLD + r'.{0,12}', body)))
            ok('B1 %s — 우리 화면의 보이는 글에 「%s」 0' % (label, OLD), not leaks, leaks[:4])
            ok('B2 %s — 「%s」 표기 있음' % (label, NEW_KR), NEW_KR in body, NEW_KR in body)
            # 정보 — 게시판·사진첩에는 예전 이름으로 쓴 글이 남아 있을 수 있습니다(사람이 쓴 글).
            pg.evaluate("() => { location.hash = '#board'; }")
            pg.wait_for_timeout(900)
            u = ' ' + visible(pg) + ' '
            pg.evaluate("() => { location.hash = '#mysky'; }")
            pg.wait_for_timeout(900)
            u += ' ' + visible(pg) + ' '
            old_in_user = sorted(set(re.findall(r'.{0,10}' + OLD + r'.{0,10}', u)))
            ok('B4 %s — 게시판·사진첩 옛 이름 글 (정보)' % label, True, old_in_user[:3])
            over = pg.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
            ok('B3 %s — 가로 넘침 0' % label, over is False, over)
            ctx.close()
        br.close()

    # ---------------------------------------------------------------- F · 단일 파일판·옛 이름
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('F1 패럴랙스지도.html — CSS·JS 인라인이 살아 있는 단일 파일판',
       len(single) > 2_000_000 and '<script src=' not in single and VER in single, len(single))
    for legacy in ('별너울지도.html', '별밤지도.html'):
        doc = (ROOT / legacy).read_text(encoding='utf-8', errors='ignore')
        ok('F2 옛 이름 %s — 새 파일로 넘기는 안내판 (404 아님)' % legacy,
           'url=패럴랙스지도.html' in doc and len(doc) < 2000, len(doc))

    # ---------------------------------------------------------------- G · 문서
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('G1 README — v3.108 항목', 'v3.108' in readme and 'parallax' in readme, '')
    ok('G2 build.py — 패럴랙스지도.html 을 만들고 옛 이름은 안내판',
       "SINGLE = '패럴랙스지도.html'" in (ROOT / 'build.py').read_text(encoding='utf-8'), '')


def live_check(base):
    """실서버 판 — 새 주소에서 이름·버전·단일 파일판·옛 이름 안내판이 서빙되는지."""
    def get(path):
        u = base.rstrip('/') + '/' + urllib.parse.quote(path)
        req = urllib.request.Request(u, headers={'User-Agent': 'parallax-v3108-check'})
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.getcode(), r.read().decode('utf-8', 'replace')

    for path, want in (('mobile.html', VER), ('desktop.html', VER), ('sw.js', "VERSION = '%s'" % SWV)):
        try:
            code, doc = get(path)
        except Exception as e:      # noqa: BLE001
            code, doc = 'ERR', str(e)
        ok('L1 %s — %s' % (path, want), code == 200 and want in doc, code)
    try:
        code, doc = get('index.html')
    except Exception as e:          # noqa: BLE001
        code, doc = 'ERR', str(e)
    ok('L2 index.html — title PARALLAX · 로그인 없이 200', code == 200
       and '<title>PARALLAX — 대한민국 천체관측 가이드</title>' in doc, code)
    for legacy in ('별너울지도.html', '별밤지도.html'):
        try:
            code, doc = get(legacy)
        except Exception as e:      # noqa: BLE001
            code, doc = 'ERR', str(e)
        ok('L3 옛 이름 %s — 200 · 새 파일로 안내' % legacy,
           code == 200 and 'url=패럴랙스지도.html' in doc, code)


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if arg:
        base = arg.rstrip('/')
    else:
        srv, base = T.local_server()
    print('BASE', base)
    run(base)
    if arg:
        live_check(base)
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n%d/%d PASS' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('FAILED:', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
