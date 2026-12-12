#!/usr/bin/env python3
# 정적 페이지 생성:
#   index.html  → (원본, 자동 라우터 포함)  https://…/  로 들어오면 화면에 맞는 판으로 보냄
#   mobile.html / desktop.html → index.html 원본에서 레이아웃 판만 바꿔 생성
#   패럴랙스지도.html → CSS·JS를 모두 인라인한 단일 파일 (라우터 제외)
#     · 옛 이름 별너울지도.html · 별밤지도.html 은 새 파일로 넘기는 안내판만 남깁니다(404 방지).
import re, os

import pathlib
BASE = str(pathlib.Path(__file__).resolve().parent)
html = open(os.path.join(BASE, 'index.html'), encoding='utf-8').read()

# 0) 수정판 표기 자동 동기화 — app.js 의 APP_RELEASE·APP_PATCH 가 유일한 출처입니다.
#    (v3.101 — index.html 정적 기본값이 v3.99 로 남아 스크립트 계산값(v3.100)과 어긋나던 것을 막습니다.
#     스크립트가 늦게 뜨거나 실행되지 않을 때도 지금 판이 맞게 보입니다.)
_app_src = open(os.path.join(BASE, 'app.js'), encoding='utf-8').read()
_m_rel0 = re.search(r"const APP_RELEASE = '(\d+)'", _app_src)
_m_pat0 = re.search(r"const APP_PATCH = '(\d*)'", _app_src)
assert _m_rel0 and _m_pat0, 'app.js 버전 상수를 찾지 못했습니다'
_n0 = int(_m_rel0.group(1))
_p0 = int(_m_pat0.group(1)) if _m_pat0.group(1) else 0
_ver_label = 'PARALLAX v%d.%d' % (_n0 // 10, (_n0 % 10) * 10 + _p0)
_ver_pat = re.compile(r'(<p class="more-ver" id="appVer" data-app-version title="[^"]*">)PARALLAX v[\d.]+(</p>)')
html, _nsub = _ver_pat.subn(lambda m: m.group(1) + _ver_label + m.group(2), html)
assert _nsub == 1, 'index.html 의 정적 수정판 표기를 찾지 못했습니다(1곳이어야 함: %d)' % _nsub
_index_now = open(os.path.join(BASE, 'index.html'), encoding='utf-8').read()
if _index_now != html:
    open(os.path.join(BASE, 'index.html'), 'w', encoding='utf-8').write(html)
    print('index.html 정적 수정판 표기 →', _ver_label)
css = open(os.path.join(BASE, 'styles.css'), encoding='utf-8').read()
js_files = ['data.js', 'data-extra.js', 'data-conalias.js', 'data-west-myths.js', 'regions-kr.js', 'data-catalog.js', 'space-data.js', 'catalog-photos.js', 'photo-sets.js', 'photo-ui.js', 'gallery.js', 'sky-weather.js', 'astro.js', 'conart.js', 'data-eastern.js', 'eastern.js', 'stars-deep.js', 'splash.js', 'dial.js', 'deep.js', 'hist.js', 'app.js', 'night-card.js', 'kr-map-data.js', 'kr-map.js', 'satellite.min.js', 'data-sat.js', 'sat.js', 'fov.js', 'events.js', 'space-ui.js', 'auth.js', 'favorites.js', 'live-fav.js', 'live-find.js', 'mypage.js', 'mysky.js', 'board.js', 'learn-figs.js', 'learn-plus.js', 'learn-qna.js', 'learn.js', 'lab-sims.js', 'quiz.js', 'records.js', 'news.js', 'data-notices.js', 'notices.js', 'sitefind.js', 'feedback.js', 'views.js', 'pwa.js', 'dev.js']

SINGLE = '패럴랙스지도.html'          # 단일 파일판의 새 이름
LEGACY = ['별너울지도.html', '별밤지도.html']   # 옛 이름 — 404 대신 새 파일로 안내


def stub_page(name, target):
    """옛 이름으로 들어온 링크를 새 단일 파일판으로 넘기는 안내판."""
    return ('<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8">\n'
            '<meta http-equiv="refresh" content="0; url=%s">\n'
            '<title>PARALLAX — 단일 파일판</title>\n'
            '<link rel="canonical" href="%s">\n' % (target, target) +
            '</head><body style="background:#05070f;color:#eef2fb;font-family:system-ui,sans-serif;padding:40px;text-align:center">\n'
            '<p><b>%s</b> 는 이름이 바뀌었습니다.</p>\n'
            '<p><a style="color:#ffd479" href="%s">%s</a> 로 이동합니다.</p>\n'
            '</body></html>\n' % (name, target, target))

ROUTER_OPEN = '<!-- ROUTER-START -->'
ROUTER_CLOSE = '<!-- ROUTER-END -->'
assert ROUTER_OPEN in html and ROUTER_CLOSE in html, 'index.html 라우터 마커가 없습니다'


def strip_router(doc):
    return re.sub(re.escape(ROUTER_OPEN) + r'.*?' + re.escape(ROUTER_CLOSE), '', doc, flags=re.S)


def make_page(doc, mode):
    """index.html 원본 → 모바일판/데스크톱판 전용 페이지."""
    if mode == 'mobile':
        label, icon, note = '모바일판', '📱', '한 손 조작 · 세로 화면 최적화'
    else:
        label, icon, note = '데스크톱판', '🖥️', '와이드 화면 · 다단 대시보드'
    out = strip_router(doc)
    out = out.replace('<html lang="ko">', '<html lang="ko" data-layout="%s">' % mode, 1)
    out = out.replace('<link rel="stylesheet" href="styles.css">',
                      '<link rel="stylesheet" href="styles.css">\n<link rel="stylesheet" href="layout-%s.css">' % mode, 1)
    out = out.replace('<title>PARALLAX — 대한민국 천체관측 가이드</title>',
                      '<title>PARALLAX — %s</title>' % label, 1)
    out = out.replace('<meta name="theme-color" content="#070b14">',
                      '<meta name="theme-color" content="#070b14">\n<meta name="ob-layout" content="%s">' % mode, 1)
    if mode == 'desktop':
        # 폰에서 데스크톱판을 열면 1280px 설계 폭을 그대로 축소해 보여 줍니다.
        # (v3.81 — 핀치·더블탭 확대 금지 속성이 붙은 뒤에도 폭만 바꾸도록 정규식으로 치환)
        out, _n = re.subn(r'<meta name="viewport" content="width=device-width[^"]*">',
                          '<meta name="viewport" content="width=1280, viewport-fit=cover">', out, count=1)
        assert _n == 1, 'desktop viewport 치환 실패'
    out = out.replace('</body>', '<script src="layout.js"></script>\n</body>', 1)
    out = out.replace('<meta name="description" content="',
                      '<meta name="description" content="' + label + ' · ', 1)
    path = os.path.join(BASE, mode + '.html')
    open(path, 'w', encoding='utf-8').write(out)
    print('page', mode, round(os.path.getsize(path) / 1024, 1), 'KB', '·', note)
    return out


def safe(text):
    # </script> 문자열이 인라인 스크립트/스타일을 조기에 닫지 않도록 이스케이프
    return text.replace('</script>', '<\\\\/script>').replace('</style>', '<\\\\/style>')


# 1) 단일 파일 배포본 — 라우터가 없어야 그 파일 자체가 열립니다.
bundle = strip_router(html)

# 단일 파일판은 스스로 완결되어야 하므로, 바깥 파일을 가리키는 매니페스트·홈 아이콘 링크는 뺍니다.
# (메타 태그는 그대로 둡니다 — 홈 화면에 추가했을 때 전체 화면으로 열리는 데 쓰입니다.)
for _pat in (r'[ \t]*<link rel="manifest"[^>]*>\n?', r'[ \t]*<link rel="apple-touch-icon"[^>]*>\n?'):
    bundle = re.sub(_pat, '', bundle)

link = '<link rel="stylesheet" href="styles.css">'
assert link in bundle
bundle = bundle.replace(link, '<style>\n' + safe(css) + '\n</style>', 1)

for name in js_files:
    tag = '<script src="%s"></script>' % name
    if tag not in bundle:
        if name == 'splash.js':
            continue   # 도입화면 스크립트는 도입화면 마크업 바로 뒤에 있음(위에서 이미 인라인됨)
        raise AssertionError(tag)
    src = open(os.path.join(BASE, name), encoding='utf-8').read()
    bundle = bundle.replace(tag, '<script>\n/* ===== %s ===== */\n' % name + safe(src) + '\n</script>', 1)

bundle = bundle.replace('<head>', '<head>\n<!-- PARALLAX · 패럴랙스지도 — 단일 파일 빌드 (CSS·JS 인라인, 외부 의존성 없음) -->', 1)
bundle = bundle.replace('<html lang="ko">', '<html lang="ko" data-single="1">', 1)

# 라우터·판 전용 스크립트가 남아 있으면 안 됩니다.
assert 'location.replace' not in bundle.split('</head>')[0]
assert '<script src="layout.js">' not in bundle

_check = re.sub(r'<script>.*?</script>', '', bundle, flags=re.S)
_check = re.sub(r'<style>.*?</style>', '', _check, flags=re.S)
left = re.findall(r'(?:src|href)="(?!#|https?:|data:)([^"]+)"', _check)
assert not left, left

out = os.path.join(BASE, SINGLE)
open(out, 'w', encoding='utf-8').write(bundle)
print('built', out, len(bundle), 'chars', round(os.path.getsize(out) / 1024, 1), 'KB')
print('script tags:', bundle.count('<script>'), 'style tags:', bundle.count('<style>'))

for _legacy in LEGACY:
    open(os.path.join(BASE, _legacy), 'w', encoding='utf-8').write(stub_page(_legacy, SINGLE))
    print('legacy stub', _legacy, '→', SINGLE)

# 2) 모바일판 · 데스크톱판
make_page(html, 'mobile')
make_page(html, 'desktop')
print('index.html: 자동 라우터 포함 (모바일 UA/폭 ≤768 → mobile.html, 그 외 → desktop.html)')

# 3) 표시용 수정판 번호와 서비스 워커 캐시 번호가 같은 배포인지 함께 찍어 둡니다.
_sw = open(os.path.join(BASE, 'sw.js'), encoding='utf-8').read()
_app = open(os.path.join(BASE, 'app.js'), encoding='utf-8').read()
_m_ver = re.search(r"var VERSION = '([^']+)'", _sw)
_m_rel = re.search(r"const APP_RELEASE = '(\d+)'", _app)
_m_pat = re.search(r"const APP_PATCH = '(\d*)'", _app)
assert _m_ver, 'sw.js VERSION 을 찾지 못했습니다'
assert _m_rel, 'app.js APP_RELEASE 를 찾지 못했습니다'
_n = int(_m_rel.group(1))
_p = int(_m_pat.group(1)) if _m_pat and _m_pat.group(1) else 0
print('수정판 v%d.%d (%d번째%s) · 서비스 워커 캐시 %s' % (
    _n // 10, (_n % 10) * 10 + _p, _n, '· 세부 %d' % _p if _p else '', _m_ver.group(1)))
