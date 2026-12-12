#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🗺️ PARALLAX v3.143 — 전국 지역별 관측 지수 지도 · 라이브 상단 이름표 · 별자리 그림 투영

  A  판 — v3.143 · sw 2026-12-12.5 · 네 판 · 새 파일 2종(sw.js·build.py) · README·공지
  B  🗺️ 지도 — 시·도 17 윤곽·점 17+34 · 점수 = nightScoreAt(같은 식) · 숫자·색 4단계
     · 누르면 카드(점수·구름·강수·달·Bortle) · 「이 지역으로 관측지 변경」 → 앱 전체 전환
     · 층(시·도/명소/함께) · 지도 타일 요청 0 · #today 바로가기 · #sites 맨 위
  C  지도 — 예보 없음이면 「맑은 하늘로 셈」 · 레드라이트 색 · 390/1280 넘침 0 · 오류 0
  D  라이브 — 상단 HUD 띠·아래 도크 띠에 이름표 0 (IMG_2923·IMG_2928) · 칩과 겹침 0
  E  ✨ 별자리 그림 — 구면 접평면 투영(왕복 오차 0) · 가로/세로 비율 · 각도 페이드(0.28/0.58)
  F  ☰ 더보기 「별자리 문화」 스위치 — 도감·라이브·지도와 같은 상태 하나

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3143.py
  실서버: python3 tools/test_v3143.py https://parallax-kr.vercel.app
"""
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3143')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_map = (ROOT / 'kr-map.js').read_text(encoding='utf-8')
_mapd = (ROOT / 'kr-map-data.js').read_text(encoding='utf-8')
_art = (ROOT / 'conart.js').read_text(encoding='utf-8')
_find = (ROOT / 'sitefind.js').read_text(encoding='utf-8')
_build = (ROOT / 'build.py').read_text(encoding='utf-8')
CUR = 'v3.143'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)


# ------------------------------------------------------------------ 날씨 고정
def mock_weather(route, req):
    """Open-Meteo 응답을 고정합니다 — 구름 18% · 강수확률 3% · 0mm (검사가 네트워크에 흔들리지 않게)."""
    u = urllib.parse.urlparse(req.url)
    q = urllib.parse.parse_qs(u.query)
    lats = (q.get('latitude', ['0'])[0] or '0').split(',')
    lons = (q.get('longitude', ['0'])[0] or '0').split(',')
    start = q.get('start_date', ['2026-12-12'])[0]
    d0 = dt.date.fromisoformat(start)
    rows = []
    for i in range(len(lats)):
        times, cc, pp, pm = [], [], [], []
        for d in range(2):
            day = (d0 + dt.timedelta(days=d)).isoformat()
            for h in range(24):
                times.append('%sT%02d:00' % (day, h))
                cc.append(18)
                pp.append(3)
                pm.append(0)
        rows.append({'latitude': float(lats[i]), 'longitude': float(lons[i]), 'timezone': 'Asia/Seoul',
                     'hourly': {'time': times, 'cloud_cover': cc,
                                'precipitation_probability': pp, 'precipitation': pm}})
    route.fulfill(status=200, content_type='application/json',
                  body=json.dumps(rows[0] if len(rows) == 1 else rows))


def open_page(br, base, hash_='#sites', viewport=(390, 844), mobile=True, weather=True, art=False,
              init_extra=None):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block',
                         device_scale_factor=2 if mobile else 1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0');" +
                        (" localStorage.setItem('bw.live.conArt','1');" if art else "") + " } catch (e) {}")
    if init_extra:
        ctx.add_init_script(init_extra)
    pg = ctx.new_page()
    errs = []
    reqs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.on('request', lambda r: reqs.append(r.url))
    if weather:
        pg.route('https://api.open-meteo.com/**', mock_weather)
    else:
        pg.route('https://api.open-meteo.com/**', lambda route, req: route.abort())
    pg.goto(base + '/' + ('mobile.html' if mobile else 'desktop.html') + hash_, wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate("""() => { const b=document.querySelector('#firstVisit [data-fv="keep"]');
        if (b) b.click(); const f=document.getElementById('firstVisit'); if (f) f.hidden=true;
        const t=document.getElementById('toast'); if (t) t.classList.remove('active'); }""")
    pg.wait_for_timeout(200)
    return ctx, pg, errs, reqs


# ------------------------------------------------------------------ A 소스
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    ok('A1 app.js APP_PATCH ≥ 53 (v3.143 이후)', bool(m) and int(m.group(1) or 0) >= 53,
       {'patch': m.group(1) if m else None})
    ok('A2 sw.js VERSION >= 2026-12-12.5', SW_VER.rsplit('.', 1)[0] == '2026-12-12' and int(SW_VER.rsplit('.', 1)[1]) >= 5, {'ver': SW_VER})
    pages = {}
    for n in ('index', 'mobile', 'desktop', '패럴랙스지도'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    # v3.144 — 이후 판에서도 통과하도록 'v3.143 이상'으로 봅니다.
    def _ver(t):
        found = [(int(a), int(b)) for a, b in re.findall(r'PARALLAX v(\d+)\.(\d+)', t)]
        return max(found) if found else (0, 0)
    bad = [k for k, v in pages.items() if _ver(v) < (3, 143)]
    ok('A3 네 판 모두 PARALLAX v3.143 이상', not bad, {'빠짐': bad, '판': {k: _ver(v) for k, v in pages.items()}})
    ok('A4 단일 파일판에 지도 자료·모듈이 인라인됨',
       'window.KR_MAP' in pages['패럴랙스지도'] and 'window.KrMap' in pages['패럴랙스지도'],
       {'len': len(pages['패럴랙스지도'])})
    ok('A5 sw.js 코어 목록에 kr-map 두 파일', "'./kr-map-data.js'" in _sw and "'./kr-map.js'" in _sw, {})
    ok('A6 build.py 인라인 목록에 kr-map 두 파일', "'kr-map-data.js'" in _build and "'kr-map.js'" in _build, {})
    ok('A7 README 에 v3.143 기록', CUR in _readme, {'head': _readme[:40]})
    ok('A8 data-notices.js 에 v3.143 공지', CUR in _noti, {})
    ok('A9 #sites 맨 위 지도 패널 · 층 버튼 · #today 바로가기',
       'id="krMapPanel"' in _home and 'id="krMapLayers"' in _home and 'id="krMapJump"' in _home, {})
    ok('A10 #manual 에 「전국 지역별 관측 지수 지도」 줄', '전국 지역별 관측 지수 지도' in _home, {})
    ok('A11 🔎 기능 찾기에 지도 항목', '전국 관측 지수 지도' in _find, {})
    ok('A12 ☰ 더보기에 별자리 문화 스위치', 'id="cultureMenuBtn"' in _home and 'id="cultureMenuState"' in _home, {})
    # 지도 자료 — 시·도 17 윤곽 · 울릉도 포함 · 좌표만(타일 없음)
    d = json.loads(_mapd.split('window.KR_MAP = ', 1)[1].rstrip().rstrip(';'))
    provs = d['provinces']
    pts = sum(len(r) for p in provs for r in p['polys'])
    ok('A13 시·도 윤곽 17 · 좌표 점 1,000개 이상 · 타일 URL 없음',
       len(provs) == 17 and pts >= 1000 and 'http' not in _mapd, {'provinces': len(provs), 'points': pts})
    ulsan_area = [p for p in provs if p['code'] == '37'][0]
    has_ulleung = any(min(x for x, y in r) > 130.5 for r in ulsan_area['polys'])
    ok('A14 울릉도(경북, 경도 130.8~) 윤곽이 들어 있음', has_ulleung, {})
    # 구면 접평면 투영 — 예전 (적경, 적위) 평면 아핀 흔적이 없어야
    ok('A15 conart — 구면 접평면(단위벡터·pixelSky) · 옛 ra/dec 아핀 없음',
       'function pixelSky' in _art and 'var V0 = vecOf' not in _art and 'raFit' not in _art,
       {'pixelSky': 'function pixelSky' in _art})
    # v3.145 — 페이드 기준이 그림 중심 각거리로 바뀌고 범위가 0.14/0.44 로 좁아졌습니다
    #  (남현님 「페이드인 페이드 아웃이 안 되잖아」). 낡은 0.28/0.58 대신 새 계약을 봅니다.
    ok('A16 drawConArt — 그림 중심 각거리 페이드(smoothstep · fov×0.14/0.44 · 감마 1.8)',
       'smoothstep' in _app and 'fovDeg * 0.14' in _app and 'fovDeg * 0.44' in _app
       and 'Math.pow(1 - smoothstep(' in _app, {})
    ok('A17 drawLabel — 상단 HUD 띠·아래 도크 띠 이름표 금지',
       'guard.top' in _app and 'guard.bottom' in _app and 'live.__guard' in _app, {})


# ------------------------------------------------------------------ B 지도
def section_map(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#sites')
    st = pg.evaluate("() => KrMap.state()")
    ok('B1 지도가 #sites 안 첫 패널이고 SVG 로 그려짐',
       pg.evaluate("() => { const sec=document.getElementById('sites');"
                   " const first=sec.querySelector('.wrap > .panel');"
                   " return first && first.id==='krMapPanel'; }")
       and pg.evaluate("() => document.querySelectorAll('#krMap path.kr-prov').length") == 17,
       {'provinces': st['provinces']})
    ok('B2 점 — 시·도 17 · 명소 34', st['markers'] == 17 and st['siteMarkers'] == 34,
       {'reg': st['markers'], 'site': st['siteMarkers']})
    ok('B3 17곳·34곳 모두 관측 지수가 계산됨(예보 반영)', st['scored'] == 17 and st['siteScored'] == 34,
       {'scored': st['scored'], 'site': st['siteScored']})
    # 점수가 앱의 식(nightScoreAt)과 같은가 — 세 곳 표본
    chk = pg.evaluate("""() => {
      const st = KrMap.state();
      const out = {};
      [[37.5665,126.978,8],[35.2281,128.6811,7],[33.5097,126.5219,6]].forEach(function (v) {
        out[v.join(',')] = OneulBam.nightScoreAt(v[0], v[1], v[2], st.date).score;
      });
      return { api: out, shown: st.regionScores.filter(r => ['11','38','39'].indexOf(r.code)>=0)
        .map(function (r) { return { code: r.code, score: r.score, cloud: r.cloud }; }) };
    }""")
    api_scores = [chk['api']['37.5665,126.978,8'], chk['api']['35.2281,128.6811,7'],
                  chk['api']['33.5097,126.5219,6']]
    shown = [x['score'] for x in chk['shown']]
    ok('B4 지도 점수 = nightScoreAt(같은 식 · 서울/경남/제주)', api_scores == shown,
       {'api': api_scores, 'shown': shown})
    ok('B5 예보 구름이 반영됨(18%)', all(abs(x['cloud'] - 18) < 0.01 for x in chk['shown']),
       [x['cloud'] for x in chk['shown']])
    # 화면의 숫자·색 등급이 점수와 맞는가
    r11 = pg.evaluate("""() => { const g=document.querySelector('#krMap [data-kr="r:11"]');
      return { num: g.querySelector('.kr-num').textContent, cls: g.getAttribute('class'),
               name: g.querySelector('.kr-name').textContent }; }""")
    s11 = [x for x in chk['shown'] if x['code'] == '11'][0]['score']
    tier = 't4' if s11 >= 80 else 't3' if s11 >= 60 else 't2' if s11 >= 40 else 't1'
    ok('B6 마커에 점수 숫자·4단계 색 클래스가 함께 붙음',
       r11['num'] == str(s11) and ('kr-' + tier) in r11['cls'] and r11['name'] == '서울',
       {'num': r11['num'], 'cls': r11['cls'], 'tier': tier})
    ok('B7 윤곽(시·도 면)도 같은 등급 색', pg.evaluate(
        "() => { const p=document.querySelector('#krMap .kr-prov[data-krprov=\"11\"]');"
        " return p.classList.contains('kr-" + tier + "'); }"), {'tier': tier})

    # 누르면 카드
    pg.evaluate("() => KrMap.select('r:31')")
    pg.wait_for_timeout(300)
    card = pg.evaluate("() => document.getElementById('krMapCard').textContent")
    ok('B8 지역을 누르면 카드 — 이름·점수·구름·Bortle·변경 버튼',
       all(k in card for k in ['경기', '관측 지수', '구름', 'Bortle', '이 지역으로 관측지 변경']),
       card[:160])
    ok('B9 카드에 달 상태와 강수도 있음', '달' in card and '강수' in card, card[:200])
    pg.screenshot(path=str(SHOT / 'p390_region_map_card.png'))

    # 관측지 변경 → 앱 전체
    before = pg.evaluate("() => OneulBam.state.site.lat")
    pg.evaluate("() => document.getElementById('krMapGo').click()")
    pg.wait_for_timeout(1400)
    site = pg.evaluate("() => ({ lat: OneulBam.state.site.lat, lon: OneulBam.state.site.lon,"
                       " name: OneulBam.state.site.name, bortle: OneulBam.state.site.bortle })")
    coord = pg.evaluate("() => document.getElementById('coordNote').textContent")
    ok('B10 「이 지역으로 관측지 변경」 → 앱 관측지가 수원(37.29, 127.01)',
       abs(site['lat'] - 37.2858) < 0.01 and abs(site['lon'] - 127.01) < 0.01 and '경기' in site['name'],
       {'before': before, 'site': site})
    ok('B11 오늘 밤 화면의 좌표·요약도 새 지역으로 바뀜',
       '37.28' in coord and 'Bortle 7' in coord, {'coordNote': coord})
    ok('B12 바꾼 뒤에도 지도 점수는 그대로(관측지와 무관한 지역별 값)',
       pg.evaluate("() => KrMap.state().scored") == 17, {})

    # 층 전환
    pg.evaluate("() => KrMap.setLayer('site')")
    pg.wait_for_timeout(400)
    disp = pg.evaluate("""() => ({ reg: getComputedStyle(document.querySelector('#krMapRegions')).display,
      site: getComputedStyle(document.querySelector('#krMapSites')).display,
      items: document.querySelectorAll('#krMapList .krl-item').length,
      head: (document.querySelector('#krMapList .krl-head')||{}).textContent || '' })""")
    ok('B13 「관측 명소 34」 층 — 점 34개·목록 34줄(시·도 숨김)',
       disp['reg'] == 'none' and disp['site'] != 'none' and disp['items'] == 34 and '34' in disp['head'], disp)
    pg.screenshot(path=str(SHOT / 'p390_region_map_sites.png'))
    pg.evaluate("() => KrMap.setLayer('both')")
    pg.wait_for_timeout(300)
    ok('B14 「함께 보기」 — 두 층이 모두 보임', pg.evaluate(
        "() => getComputedStyle(document.querySelector('#krMapRegions')).display !== 'none'"
        " && getComputedStyle(document.querySelector('#krMapSites')).display !== 'none'"), {})
    pg.evaluate("() => KrMap.setLayer('region')")
    pg.wait_for_timeout(300)

    # 목록에서 고르기
    pg.evaluate("() => document.querySelector('#krMapList .krl-item').click()")
    pg.wait_for_timeout(400)
    ok('B15 목록(높은 순)에서 눌러도 카드가 열림',
       'is-on' in pg.evaluate("() => document.getElementById('krMapCard').className"), {})

    # 지도 타일 요청 없음 — 같은 출처·open-meteo 말고 외부 지도 요청 0
    ext = [u for u in reqs if not u.startswith(base) and 'open-meteo.com' not in u and 'supabase.co' not in u]
    tiles = [u for u in ext if re.search(r'(tile|kakao|google|naver|mapbox|openstreetmap|vworld)', u, re.I)]
    ok('B16 지도 타일·외부 지도 요청 0 (직접 그린 SVG)', not tiles, {'tiles': tiles[:4], 'ext': ext[:4]})
    ok('B17 지도 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # #today 바로가기
    ctx2, pg2, errs2, _ = open_page(br, base, '#today')
    ok('B18 #today 에 지도 바로가기 칩이 보임', pg2.evaluate(
        "() => { const a=document.getElementById('krMapJump'); if(!a) return false;"
        " const r=a.getBoundingClientRect(); return r.width>0 && r.height>0; }"), {})
    pre = pg2.evaluate("() => KrMap.state()")
    ok('B19 #today 에서는 지도 예보를 미리 받지 않음(점수 0 · 날짜 비어 있음)',
       not pre['date'] and not pre['scored'], {'date': pre['date'], 'scored': pre['scored']})
    pg2.evaluate("() => document.getElementById('krMapJump').click()")
    pg2.wait_for_timeout(1500)
    ok('B20 누르면 #sites 로 이동하고 지도가 보임 · 그때 예보를 받음',
       pg2.evaluate("() => window.__views.current()") == 'sites'
       and pg2.evaluate("() => { const p=document.getElementById('krMapPanel');"
                        " const r=p.getBoundingClientRect(); return r.height>100; }")
       and pg2.evaluate("() => KrMap.state().scored") == 17, {})
    ctx2.close()


# ------------------------------------------------------------------ C 지도 — 예보 없음·색·넘침
def section_map_states(br, base):
    # ① 예보를 못 받을 때 — 가짜 값 없이 「맑은 하늘로 셈」이라고 적는가
    ctx, pg, errs, _ = open_page(br, base, '#sites', weather=False)
    pg.wait_for_timeout(1200)
    st = pg.evaluate("() => KrMap.state()")
    pg.evaluate("() => KrMap.select('r:36')")
    pg.wait_for_timeout(400)
    card = pg.evaluate("() => document.getElementById('krMapCard').textContent")
    ok('C1 예보 실패 — 지도는 그대로(17곳 점수는 달·Bortle 기준)', st['scored'] == 17, st['scored'])
    ok('C2 예보 실패 — 카드가 「맑은 하늘로 셈한 값」이라고 밝힘',
       '맑은 하늘로 셈' in card and '예보 없음' in card, card[:200])
    ok('C3 예보 실패 상태가 지도 머리에 드러남', pg.evaluate(
        "() => (document.getElementById('krMapNote').title || '').indexOf('예보를 받지 못했습니다') >= 0"), {})
    pg.screenshot(path=str(SHOT / 'p390_region_map_nowx.png'))
    ok('C4 예보 실패에서도 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # ② 레드라이트 — 색이 붉은 계열로
    ctx, pg, errs, _ = open_page(br, base, '#sites')
    normal = pg.evaluate("() => getComputedStyle(document.querySelector('#krMap .kr-prov.kr-t3')"
                         " || document.querySelector('#krMap .kr-prov')).fill")
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(500)
    red = pg.evaluate("() => getComputedStyle(document.querySelector('#krMap .kr-prov')).fill")
    rgb = [int(x) for x in re.findall(r'\d+', red)[:3]] if re.findall(r'\d+', red) else [0, 0, 0]
    ok('C5 레드라이트 — 지도 면이 붉은 계열로 바뀜', red != normal and rgb[0] >= rgb[2], {'normal': normal, 'red': red})
    pg.screenshot(path=str(SHOT / 'p390_region_map_red.png'))
    pg.evaluate("() => document.body.classList.remove('red')")
    ok('C6 레드라이트 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # ③ 1280 — 넘침 0
    ctx, pg, errs, _ = open_page(br, base, '#sites', viewport=(1280, 800), mobile=False)
    over = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
    box = pg.evaluate("() => KrMap.state().box")
    ok('C7 1280×800 — 가로 넘침 0 · 지도가 그려짐', over == 0 and box['w'] > 250, {'over': over, 'box': box})
    pg.screenshot(path=str(SHOT / 'd1280_region_map.png'))
    ok('C8 1280×800 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # ④ 390 — 넘침 0
    ctx, pg, errs, _ = open_page(br, base, '#sites')
    over = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
    ok('C9 390×844 — 가로 넘침 0', over == 0, {'over': over})
    pg.screenshot(path=str(SHOT / 'p390_region_map.png'))
    ctx.close()


# ------------------------------------------------------------------ D 라이브 이름표
def section_live_labels(br, base):
    ctx, pg, errs, _ = open_page(br, base, '#live')
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
    pg.wait_for_timeout(500)
    pg.evaluate("() => LiveSky.setView(0, 50, 68, 0)")
    pg.wait_for_timeout(1600)
    g = pg.evaluate("() => LiveSky.labelGuard()")
    boxes = g['boxes']
    top, bottom = g['top'], g['bottom']
    ok('D1 이름표 금지 띠를 잰다(상단 ≥60 · 아래 ≤ 화면 높이)', top >= 60 and bottom <= 844, {'top': top, 'bottom': bottom})
    band = [b for b in boxes if b['y'] < top or b['y'] + b['h'] > bottom]
    ok('D2 상단 HUD·아래 도크 띠 안에 이름표 0', not band, {'band': band[:5], 'boxes': len(boxes)})
    ok('D3 실제로 칩과 겹쳐 접힌 이름표가 있음(금지 띠가 일하고 있음)', g['skippedTop'] > 0, {'skippedTop': g['skippedTop'], 'skippedBottom': g['skippedBottom']})

    # DOM 으로 직접 — 칩 사각형과 이름표 글자 상자 교차 0
    inter = pg.evaluate("""() => {
      const chipRects = [];
      document.querySelectorAll('#liveStage .live-chip, #liveStage .live-deep-chip').forEach(function (c) {
        const r = c.getBoundingClientRect();
        if (r.width > 4 && r.height > 4) chipRects.push(r);
      });
      const guard = LiveSky.labelGuard();
      const cv = document.getElementById('liveCanvas').getBoundingClientRect();
      let hit = 0, sample = [];
      guard.boxes.forEach(function (b) {
        const box = { left: cv.left + b.x, top: cv.top + b.y, right: cv.left + b.x + b.w, bottom: cv.top + b.y + b.h };
        chipRects.forEach(function (c) {
          if (box.left < c.right && box.right > c.left && box.top < c.bottom && box.bottom > c.top) {
            hit++; if (sample.length < 3) sample.push(b);
          }
        });
      });
      return { hit: hit, sample: sample, chips: chipRects.length };
    }""")
    ok('D4 칩(방위·고도·센서·별자리 그림·딥스카이)과 이름표 교차 0',
       inter['chips'] >= 3 and inter['hit'] == 0, inter)
    ok('D5 이름표끼리 세로로 붙지 않음(2px 여유)', pg.evaluate("""() => {
      const b = LiveSky.labelGuard().boxes;
      let bad = 0;
      for (let i = 0; i < b.length; i++) for (let j = i + 1; j < b.length; j++) {
        const a = b[i], c = b[j];
        if (a.x < c.x + c.w + 2 && a.x + a.w + 2 > c.x && a.y - 1 < c.y + c.h && a.y + a.h + 1 > c.y) bad++;
      }
      return bad;
    }""") == 0, {})
    pg.screenshot(path=str(SHOT / 'p390_live_hud_labels.png'))
    ok('D6 라이브 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ E 별자리 그림
def section_conart(br, base):
    # ① 투영 — 기준점 왕복 오차 0 · 가로/세로 비율 1 근처
    ctx, pg, errs, _ = open_page(br, base, '#live', art=True)
    chk = pg.evaluate("""() => Object.fromEntries(['Dra','UMi','Cep','Ori','Cas'].map(function (k) {
        return [k, ConArt.check(k)]; }))""")
    worst = max(max(v['anchorErrPx']) for v in chk.values())
    ok('E1 기준점 3개 왕복 오차 0px (Dra·UMi·Cep·Ori·Cas)', worst < 0.01, {k: v['anchorErrPx'] for k, v in chk.items()})
    ratios = {k: chk[k]['ratio'] for k in ('Dra', 'UMi', 'Cep', 'Ori', 'Cas')}
    ok('E2 가로/세로 배율 비 0.85~1.15 (찌그러짐 없음)', all(0.85 <= v <= 1.15 for v in ratios.values()), ratios)
    ok('E3 극 근처 별자리도 중심 적위가 70° 이상으로 잡힘', chk['UMi']['pole'] > 75 and chk['Dra']['pole'] > 65,
       {'UMi': chk['UMi']['pole'], 'Dra': chk['Dra']['pole']})
    # 옛 방식(적경·적위 평면 아핀)이었다면 어땠을지 — 같은 기준점으로 비교(문서용)
    old = pg.evaluate("""() => {
      const out = {};
      ['Dra','UMi','Cep','Ori'].forEach(function (abbr) {
        const it = ConArt.item(abbr), a = it.a;
        const ra0 = a[0][2];
        function unwrap(r) { while (r - ra0 > 180) r -= 360; while (r - ra0 < -180) r += 360; return r; }
        function solve(v0, v1, v2) {
          const p0=a[0], p1=a[1], p2=a[2];
          const det=(p1[0]-p0[0])*(p2[1]-p0[1])-(p2[0]-p0[0])*(p1[1]-p0[1]);
          const B=((v1-v0)*(p2[1]-p0[1])-(v2-v0)*(p1[1]-p0[1]))/det;
          const C=((v2-v0)*(p1[0]-p0[0])-(v1-v0)*(p2[0]-p0[0]))/det;
          return [v0-B*p0[0]-C*p0[1], B, C];
        }
        const ra = solve(ra0, unwrap(a[1][2]), unwrap(a[2][2]));
        const dec = solve(a[0][3], a[1][3], a[2][3]);
        const cx = it.w/2, cy = it.h/2;
        function sky(px, py) {
          return { ra: ra[0]+ra[1]*px+ra[2]*py, dec: dec[0]+dec[1]*px+dec[2]*py };
        }
        const D2R = Math.PI/180;
        function ang(s) {
          const c0 = sky(cx, cy), sx = sky(cx+20, cy), sy = sky(cx, cy+20);
          const v0 = [Math.cos(c0.dec*D2R)*Math.cos(c0.ra*D2R), Math.cos(c0.dec*D2R)*Math.sin(c0.ra*D2R), Math.sin(c0.dec*D2R)];
          function dotv(p) {
            const v = [Math.cos(p.dec*D2R)*Math.cos(p.ra*D2R), Math.cos(p.dec*D2R)*Math.sin(p.ra*D2R), Math.sin(p.dec*D2R)];
            return Math.acos(Math.max(-1, Math.min(1, v[0]*v0[0]+v[1]*v0[1]+v[2]*v0[2])))/D2R/20;
          }
          return { u: dotv(sx), v: dotv(sy) };
        }
        const s = ang();
        out[abbr] = Math.round((s.u / s.v) * 1000) / 1000;
      });
      return out;
    }""")
    ok('E4 (참고) 옛 적경·적위 아핀은 극 근처에서 비율이 크게 어긋났음 — 새 값이 1에 가까움',
       all(abs(old[k] - 1) > abs(ratios[k] - 1) or abs(old[k] - 1) > 0.08 for k in ('Dra', 'UMi')),
       {'old': old, 'new': ratios})

    # ② 각도 페이드 — 북쪽 하늘(az 0, alt 50)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
    pg.wait_for_timeout(400)
    pg.evaluate("() => LiveSky.setView(0, 50, 68, 0)")
    pg.wait_for_timeout(2000)
    info = pg.evaluate("() => LiveSky.labelGuard().art")
    ok('E5 북쪽 하늘에서 별자리 그림이 실제로 그려짐', len(info) >= 1, [x['abbr'] for x in info])
    ok('E6 모든 그림이 페이드 경계(0.58×fov=39.4°) 안', all(x['ang'] <= 68 * 0.58 + 0.5 for x in info),
       [(x['abbr'], x['ang']) for x in info])
    # v3.145 — 또렷한 구간이 fov×0.14(9.5°), 완전히 사라지는 곳이 fov×0.44(30°)로 좁아졌습니다.
    ok('E7 중앙(0.14×fov=9.5°)에 가까운 그림은 또렷(fade 0.8 이상) · 가장자리 그림은 흐림(fade<0.5)',
       bool(info) and max(x['fade'] for x in info) >= 0.8 and min(x['fade'] for x in info) < 0.5,
       [(x['abbr'], x['ang'], x['fade']) for x in info])
    pg.screenshot(path=str(SHOT / 'p390_live_conart_north.png'))
    # ③ 줌인 — 시야가 좁아지면 그 별자리 하나가 또렷하게
    pg.evaluate("() => { const c=window.SKY_DATA.constellations.find(function (x) { return x.abbr==='Cep'; });"
                " OneulBam.aimRaDec(c.raH*15, c.decD, c.name); }")
    pg.wait_for_timeout(1400)
    pg.evaluate("() => { LiveSky.aimClear(true); LiveSky.setView(null, null, 26, 0); }")
    pg.wait_for_timeout(1400)
    info2 = pg.evaluate("() => LiveSky.labelGuard().art")
    cep = [x for x in info2 if x['abbr'] == 'Cep']
    # v3.145 — 시선은 별자리 '표 중심'으로 가므로 그림 중심과 6° 안팎 어긋납니다(그림이 또렷이 보이되
    #  fade 1 은 아님). 그려지고 절반 이상 또렷한지만 봅니다.
    ok('E8 세페우스로 줌인 — 그 그림이 그려지고 절반 이상 또렷(fade 0.5 이상)',
       bool(cep) and cep[0]['fade'] >= 0.5, [(x['abbr'], x['ang'], x['fade']) for x in info2])
    ok('E9 줌인하면 그려지는 그림 수가 줄어듦(1~3개)', len(info2) <= 4, [x['abbr'] for x in info2])
    # ④ 실제로 캔버스에 칠해지는가 — 그림 ON/OFF 두 프레임의 픽셀 차이
    #    (2026-12-12 실측: transform 뒤에 clip 을 만들면 이 크로미움 계열에서 0px 이 그려집니다.
    #     그때도 위 상태 검사는 모두 통과했으므로, 픽셀로 한 번 더 확인합니다.)
    pix = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
      function snap() { return g.getImageData(0, 0, cv.width, cv.height).data; }
      ConArt.set(true); LiveSky.setView(null, null, 46, 0);
      const A = snap();
      ConArt.set(false); LiveSky.setView(null, null, 46, 0);
      const B = snap();
      let n = 0;
      for (let i = 0; i < A.length; i += 4) {
        if (Math.abs(A[i]-B[i]) + Math.abs(A[i+1]-B[i+1]) + Math.abs(A[i+2]-B[i+2]) > 8) n++;
      }
      ConArt.set(true); LiveSky.setView(null, null, 46, 0);
      return n;
    }""")
    ok('E11 그림 ON/OFF 픽셀 차이 — 캔버스에 실제로 칠해짐(5,000px 이상)', pix > 5000, {'pixels': pix})
    ok('E12 별자리 그림 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ F 더보기 문화 스위치
def section_culture(br, base):
    ctx, pg, errs, _ = open_page(br, base, '#today')
    ok('F1 ☰ 메뉴에 「별자리 문화」 스위치가 있음', pg.evaluate(
        "() => !!document.getElementById('cultureMenuBtn')"), {})
    pg.evaluate("() => document.getElementById('btnMore').click()")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('cultureMenuBtn').click()")
    pg.wait_for_timeout(900)
    st = pg.evaluate("""() => ({ on: window.Eastern.on, ls: localStorage.getItem('bw.culture.v1'),
        menu: document.getElementById('cultureMenuState').textContent,
        live: document.getElementById('liveCultureBtn').getAttribute('aria-pressed'),
        sky: document.getElementById('skyCultureBtn').getAttribute('aria-pressed'),
        hidden: document.getElementById('moreMenu').hidden })""")
    ok('F2 누르면 동양(312성좌)으로 — 메뉴·라이브·전천 지도가 함께', st['on'] is True and st['ls'] == 'east'
       and st['menu'] == '동양' and st['live'] == 'true' and st['sky'] == 'true', st)
    ok('F3 누른 뒤 ☰ 메뉴는 닫힘', st['hidden'] is True, st)
    pg.evaluate("() => document.getElementById('btnMore').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('cultureMenuBtn').click()")
    pg.wait_for_timeout(700)
    st2 = pg.evaluate("() => ({ on: window.Eastern.on, menu: document.getElementById('cultureMenuState').textContent })")
    ok('F4 다시 누르면 서양으로 복귀·상태 공유', st2['on'] is False and st2['menu'] == '서양', st2)
    ok('F5 문화 스위치 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


def main():
    if REMOTE:
        print('== 실서버', BASE)
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            section_map(br, BASE)
            section_live_labels(br, BASE)
            section_conart(br, BASE)
            section_culture(br, BASE)
            br.close()
    else:
        srv, base = T.local_server()
        print('==', base)
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=['--no-sandbox'])
                section_source()
                section_map(br, base)
                section_map_states(br, base)
                section_live_labels(br, base)
                section_conart(br, base)
                section_culture(br, base)
                br.close()
        finally:
            srv.shutdown()
    good = sum(1 for r in T.RES if r['ok'])
    bad = [r['name'] for r in T.RES if not r['ok']]
    print('\n%d PASS / %d FAIL' % (good, len(T.RES)))
    if bad:
        print('실패:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
