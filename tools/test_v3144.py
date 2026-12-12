#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🍪 PARALLAX v3.144 — 떠다니는 쿠키 겹침 해소 · 🗺️ 지도 「오늘 밤/내일 밤」·가장 맑은 곳

  A  판 — v3.144 · sw 2026-12-12.6 · 네 판 · README·공지 · 새 회피 규칙
  B  🍪 쿠키 — 지도 제목·지도·지도 카드 위에서 0.06 · 빈 자리에서는 그대로 · 하늘 화면 숨김
              · 하늘 화면에서도 ☰ 더보기로 쿠키는 그대로 열림 · 다른 화면에서 다시 뜸
  C  🗺️ 밤 전환 — 「오늘 밤/내일 밤」 · 앱 날짜는 그대로 · 밤마다 예보를 따로 담음(재요청 0)
  D  가장 맑은 곳 — 칩 3 · 점수 내림차순 · 누르면 그 지역 선택 · 목록·카드도 그 밤 기준
  E  겹침 — 세종 이름표가 충남 점을 덮지 않음(실측) · 점 17 · 명소 34 · 지도 타일 요청 0
  F  마감 — 390/1280 넘침 0 · 콘솔 오류 0 · 예보 없음이면 「맑은 하늘로 셈」 유지

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3144.py
  실서버: python3 tools/test_v3144.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3144')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_map = (ROOT / 'kr-map.js').read_text(encoding='utf-8')
_ui = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
CUR = 'v3.144'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)


# ------------------------------------------------------------------ 날씨 고정
def mock_weather(route, req):
    """Open-Meteo — 그날 밤은 12%, 다음 날 밤은 95%. 「내일 밤」을 누르면 점수가 내려가야 합니다."""
    u = urllib.parse.urlparse(req.url)
    q = urllib.parse.parse_qs(u.query)
    lats = (q.get('latitude', ['0'])[0] or '0').split(',')
    start = q.get('start_date', ['2026-12-12'])[0]
    d0 = dt.date.fromisoformat(start)
    rows = []
    for i in range(len(lats)):
        times, cc, pp, pm = [], [], [], []
        for d in range(2):
            day = (d0 + dt.timedelta(days=d)).isoformat()
            for h in range(24):
                times.append('%sT%02d:00' % (day, h))
                cc.append(12 if d == 0 else 95)
                pp.append(2)
                pm.append(0)
        rows.append({'latitude': float(lats[i]), 'longitude': 0, 'timezone': 'Asia/Seoul',
                     'hourly': {'time': times, 'cloud_cover': cc,
                                'precipitation_probability': pp, 'precipitation': pm}})
    route.fulfill(status=200, content_type='application/json',
                  body=json.dumps(rows[0] if len(rows) == 1 else rows))


def open_page(br, base, hash_='#sites', viewport=(390, 844), mobile=True, weather=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block',
                         device_scale_factor=2 if mobile else 1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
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
    pg.wait_for_timeout(2800)
    pg.evaluate("""() => { const b=document.querySelector('#firstVisit [data-fv="keep"]');
        if (b) b.click(); const f=document.getElementById('firstVisit'); if (f) f.hidden=true;
        const t=document.getElementById('toast'); if (t) t.classList.remove('active'); }""")
    pg.wait_for_timeout(200)
    return ctx, pg, errs, reqs


COOKIE_READ = """() => { const el = document.getElementById('cookieFloat');
  return { cls: el.className, op: getComputedStyle(el).opacity, disp: getComputedStyle(el).display,
           on: SpaceUI.cookieFloat().on }; }"""


# ------------------------------------------------------------------ A 소스
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    # v3.145 — 판 고정 검사는 「v3.144 이상」으로 봅니다(다음 판에서도 회귀만 보이게).
    ok('A1 app.js APP_PATCH ≥ 54 → v3.144 이상', bool(m) and int(m.group(1) or 0) >= 54,
       {'patch': m.group(1) if m else None})
    # v3.148 갱신 — 날짜.번호는 문자열 비교가 안 되므로 숫자로 비교
    _swm = re.match(r'^(\d{4}-\d{2}-\d{2})\.(\d+)$', SW_VER)
    ok('A2 sw.js VERSION ≥ 2026-12-12.6',
       bool(_swm) and (_swm.group(1), int(_swm.group(2))) >= ('2026-12-12', 6), {'ver': SW_VER})
    pages = {}
    for n in ('index', 'mobile', 'desktop', '패럴랙스지도'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    bad = [k for k, v in pages.items() if CUR not in v]
    ok('A3 네 판 모두 PARALLAX v3.144', not bad, {'빠짐': bad})
    ok('A4 단일 파일판에 밤 전환·가장 맑은 곳 노드가 인라인됨',
       all(s in pages['패럴랙스지도'] for s in ('id="krMapNights"', 'id="krMapTop"', 'data-kr-night="1"')),
       {})
    ok('A5 쿠키 회피 대상에 패널 머리·data-cf-avoid 가 들어감',
       ".panel-head, [data-cf-avoid]" in _ui, {'sel': re.search(r"var CF_TEXT_SEL = '([^']+)';", _ui).group(1)})
    ok('A6 하늘 화면(#live)에서 떠다니는 쿠키를 숨기는 규칙',
       'html[data-screen="live"] .cookie-float { display: none; }' in _css, {})
    ok('A7 지도에 밤(날짜)별 저장·전환(setNight·nightDate·byDate)',
       all(s in _map for s in ('function setNight', 'function nightDate', 'byDate: {}', 'S.night')), {})
    ok('A8 지도 패널 — 제목·지도·카드가 회피 대상(data-cf-avoid 2곳)',
       'krmap-frame" data-cf-avoid>' in _home and '"krMapCard" data-cf-avoid ' in _home, {})
    ok('A9 README 에 v3.144 절', '「v3.144」' in _readme and 'v3.144' in _readme, {})
    ok('A10 공지사항(data-notices.js)에 v3.144 항목',
       'v3.144' in _noti, {'n': _noti.count('v3.144')})
    foot = re.search(r'<p class="krmap-foot">(.*?)</p>', _home, re.S).group(1)
    plain = re.sub(r'<[^>]+>', '', foot)
    ok('A11 지도 설명문이 짧아짐(문장 3개 · 200자 이하) — 숫자·조건은 그대로',
       len(plain) <= 200 and plain.count('.') <= 3 and '0~100 점' in plain and '맑은 하늘로 셈' in plain,
       {'len': len(plain), 'text': plain[:120]})
    ok('A12 세종 이름표를 점 아래로 내린 이유가 코드에 남음(ly: 13)',
       "ly: 13" in _map and 'v3.144 — 세종' in _map, {})


# ------------------------------------------------------------------ B 쿠키
def section_cookie(br, base):
    ctx, pg, errs, _ = open_page(br, base, '#sites')
    pg.evaluate("() => document.getElementById('krMapPanel').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(400)

    def place(sel):
        return pg.evaluate("""(sel) => { const t = document.querySelector(sel); if (!t) return null;
          const r = t.getBoundingClientRect();
          SpaceUI.moveCookieFloat(r.left + Math.min(r.width / 2, 180) - 20, r.top + Math.min(r.height / 2, 40));
          return [Math.round(r.left), Math.round(r.top)]; }""", sel)

    def faded(limit=3.0):
        """제목 위에 놓은 뒤 쿠키가 흐려질 때까지(최대 3초) 기다립니다 — 900ms 주기 판정이라 여유."""
        t0 = 0.0
        st = pg.evaluate(COOKIE_READ)
        while t0 < limit and not ('is-title' in st['cls'] and float(st['op']) < 0.1):
            pg.wait_for_timeout(200)
            t0 += 0.2
            st = pg.evaluate(COOKIE_READ)
        return st

    for sel, why in (('#krMapPanel .krmap-head h2', '지도 제목'),
                     ('#krMap', '지도(SVG)'),
                     ('#krMapCard', '지도 카드')):
        place(sel)
        st = faded()
        ok('B%s %s 위에서 쿠키가 흐려짐(0.06) — 값을 가리지 않음' % (
            {'#krMapPanel .krmap-head h2': 1, '#krMap': 2, '#krMapCard': 3}[sel], why),
           'is-title' in st['cls'] and float(st['op']) < 0.1, st)

    # 빈 가장자리 — 지도 밖(왼쪽 여백)에서는 흐려지지 않음
    pg.evaluate("() => SpaceUI.moveCookieFloat(2, Math.round(innerHeight * 0.62))")
    for _ in range(12):
        st = pg.evaluate(COOKIE_READ)
        if 'is-title' not in st['cls']:
            break
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(500)          # opacity 전환(.35s)이 끝난 뒤의 값을 읽습니다
    st = pg.evaluate(COOKIE_READ)
    ok('B4 지도 밖 빈 자리에서는 그대로 보임(0.06 아님)', 'is-title' not in st['cls'] and float(st['op']) > 0.3, st)

    a = pg.evaluate("() => [SpaceUI.cookieFloat().x, SpaceUI.cookieFloat().y]")
    pg.wait_for_timeout(1400)
    b = pg.evaluate("() => [SpaceUI.cookieFloat().x, SpaceUI.cookieFloat().y]")
    ok('B5 쿠키는 여전히 떠다님(정지 아님)', a != b, {'from': a, 'to': b})
    pg.screenshot(path=str(SHOT / 'p390_sites_cookie.png'))

    # 하늘 화면 — 숨김
    pg.evaluate("() => window.__views.go('live')")
    pg.wait_for_timeout(1400)
    st = pg.evaluate(COOKIE_READ)
    ok('B6 라이브 하늘에서는 떠다니는 쿠키가 보이지 않음(display:none)', st['disp'] == 'none', st)
    ok('B7 숨김은 화면에만 — 설정은 켜짐 그대로', st['on'] is True, st)
    pg.screenshot(path=str(SHOT / 'p390_live_no_cookie.png'))

    # 하늘 화면에서도 쿠키 드로어는 열림
    pg.evaluate("""() => { const m = document.getElementById('moreMenu');
        if (m && m.hidden === false) { } const btn = document.getElementById('btnMore'); if (btn) btn.click(); }""")
    pg.wait_for_timeout(500)
    pg.evaluate("""() => { const b = document.querySelector('[data-open="cookie"]'); if (b) b.click(); }""")
    pg.wait_for_timeout(900)
    op = pg.evaluate("() => { const d = document.getElementById('cookieDrawer'); return d ? !d.hidden : null; }")
    ok('B8 하늘 화면에서도 ☰ 더보기 → 오늘의 우주 쿠키로 열림', op is True, {'drawer': op})
    pg.evaluate("() => SpaceUI.closeAll ? SpaceUI.closeAll() : null")
    pg.wait_for_timeout(300)

    # 다른 화면으로 돌아오면 다시 뜸
    pg.evaluate("() => window.__views.go('today')")
    pg.wait_for_timeout(1300)
    st = pg.evaluate(COOKIE_READ)
    ok('B9 다른 화면으로 나오면 다시 떠다님(숨김은 하늘 화면만)', st['disp'] != 'none', st)
    ok('B10 쿠키 점검 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ C 밤 전환
def section_nights(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#sites')
    st = pg.evaluate("() => KrMap.state()")
    today = pg.evaluate("() => OneulBam.state.dateStr")
    ok('C1 처음은 「오늘 밤」 — 앱이 고른 날 · 17곳 점수', st['night'] == 0 and st['date'] == today
       and st['scored'] == 17, {'night': st['night'], 'date': st['date'], 'scored': st['scored']})
    lbls = pg.evaluate("() => [...document.querySelectorAll('#krMapNights [data-kr-night]')]"
                       ".map(b => [b.textContent, b.getAttribute('aria-pressed')])")
    ok('C2 토글이 「오늘 밤 / 내일 밤」 두 칸 · 지금 밤이 눌린 상태',
       lbls == [['오늘 밤', 'true'], ['내일 밤', 'false']], lbls)
    base_total = sum(x['score'] or 0 for x in st['regionScores'])
    base_cloud = [x['cloud'] for x in st['regionScores']][:3]
    pg.screenshot(path=str(SHOT / 'p390_map_today.png'))

    pg.evaluate("() => document.querySelector('#krMapNights [data-kr-night=\"1\"]').click()")
    pg.wait_for_timeout(2600)
    st2 = pg.evaluate("() => KrMap.state()")
    d1 = (dt.date.fromisoformat(today) + dt.timedelta(days=1)).isoformat()
    ok('C3 「내일 밤」을 누르면 그 다음 밤으로 — 날짜 +1 · 이름 「내일 밤」',
       st2['night'] == 1 and st2['nightDate'] == d1 and st2['nightLabel'] == '내일 밤', st2['nightDate'])
    ok('C4 내일 밤도 17곳 점수가 계산됨', st2['scored'] == 17, st2['scored'])
    total1 = sum(x['score'] or 0 for x in st2['regionScores'])
    ok('C5 밤이 바뀌면 점수가 실제로 달라짐(내일 밤 구름 95%)', total1 != base_total,
       {'오늘': base_total, '내일': total1})
    ok('C6 카드·목록도 그 밤 기준', pg.evaluate("() => document.getElementById('krMapList').textContent").find('내일 밤') >= 0, {})
    ok('C7 앱의 날짜(오늘 밤 화면)는 건드리지 않음', pg.evaluate("() => OneulBam.state.dateStr") == today,
       pg.evaluate("() => OneulBam.state.dateStr"))
    marks0 = pg.evaluate("() => document.getElementById('krMapNote').textContent")
    ok('C8 머리 요약이 그 밤·그 밤 최고 지역을 적음', '내일 밤' in marks0 and '최고' in marks0, marks0)
    pg.screenshot(path=str(SHOT / 'p390_map_tomorrow.png'))

    # 오늘 밤으로 복귀 — 다시 받지 않음(캐시)
    n_before = len([u for u in reqs if 'open-meteo.com' in u])
    pg.evaluate("() => document.querySelector('#krMapNights [data-kr-night=\"0\"]').click()")
    pg.wait_for_timeout(1200)
    n_after = len([u for u in reqs if 'open-meteo.com' in u])
    st3 = pg.evaluate("() => KrMap.state()")
    ok('C9 「오늘 밤」으로 돌아오면 같은 값 · 새 예보 요청 0',
       st3['night'] == 0 and sum(x['score'] or 0 for x in st3['regionScores']) == base_total
       and n_after == n_before, {'요청': [n_before, n_after]})
    ok('C10 오늘 밤 구름이 처음 값 그대로', [x['cloud'] for x in st3['regionScores']][:3] == base_cloud, {})

    # 카드를 열고 밤을 바꾸면 카드도 따라감
    pg.evaluate("() => KrMap.select('r:31')")
    pg.wait_for_timeout(400)
    c0 = pg.evaluate("() => document.getElementById('krMapCard').textContent")
    pg.evaluate("() => document.querySelector('#krMapNights [data-kr-night=\"1\"]').click()")
    pg.wait_for_timeout(1600)
    c1 = pg.evaluate("() => document.getElementById('krMapCard').textContent")
    ok('C11 고른 지역이 남은 채로 그 밤 점수로 카드가 바뀜',
       '경기' in c1 and c0 != c1, {'오늘': c0[:80], '내일': c1[:80]})
    ok('C12 밤 전환 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ D 가장 맑은 곳
def section_top(br, base):
    ctx, pg, errs, _ = open_page(br, base, '#sites')
    top = pg.evaluate("() => KrMap.state().top")
    chips = pg.evaluate("() => [...document.querySelectorAll('#krMapTop [data-krtop]')].map(b => b.textContent)")
    ok('D1 「가장 맑은 곳」 세 곳 · 점수 내림차순',
       len(top) == 3 and top[0]['score'] >= top[1]['score'] >= top[2]['score'], top)
    ok('D2 지도 위에 칩 세 개로 보임(이름 + 점수)', len(chips) == 3, chips)
    ok('D3 칩은 지도보다 위, 카드보다 위에 있음', pg.evaluate("""() => {
        const t = document.getElementById('krMapTop').getBoundingClientRect();
        const m = document.getElementById('krMap').getBoundingClientRect();
        const c = document.getElementById('krMapCard').getBoundingClientRect();
        return t.bottom <= m.top + 4 && t.top < c.top; }"""), {})
    h = pg.evaluate("() => Math.round(document.querySelector('#krMapTop .kr-top').getBoundingClientRect().height)")
    ok('D4 칩 높이 32px 이상(손끝)', h >= 32, {'h': h})
    pg.evaluate("() => document.querySelector('#krMapTop [data-krtop]').click()")
    pg.wait_for_timeout(600)
    st = pg.evaluate("() => ({ sel: KrMap.state().sel, card: document.getElementById('krMapCard').className,"
                     " text: document.getElementById('krMapCard').textContent })")
    ok('D5 칩을 누르면 그 지역이 골라지고 카드가 열림',
       st['sel'] == 'r:' + top[0]['code'] and 'is-on' in st['card'] and top[0]['name'] in st['text'], st)
    ok('D6 고른 칩이 표시됨(is-sel)', pg.evaluate(
        "() => !!document.querySelector('#krMapTop .kr-top.is-sel')"), {})
    pg.screenshot(path=str(SHOT / 'p390_map_top3.png'))
    ok('D7 가장 맑은 곳 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ E 겹침·지도
def section_overlap(br, base):
    for (w, h, mob) in ((390, 844, True), (1280, 800, False)):
        ctx, pg, errs, reqs = open_page(br, base, '#sites', viewport=(w, h), mobile=mob)
        res = pg.evaluate("""() => {
          const dots = [...document.querySelectorAll('#krMapRegions .kr-reg')].map(g => {
            const d = g.querySelector('.kr-dot').getBoundingClientRect();
            const nm = g.querySelector('.kr-name').getBoundingClientRect();
            return { id: g.getAttribute('data-kr'), cx: d.left + d.width/2, cy: d.top + d.height/2, d: d.width,
                     name: [nm.left, nm.top, nm.right, nm.bottom] };
          });
          const hits = [];
          dots.forEach(a => dots.forEach(b => {
            if (a === b) return;
            const [l, t, r, bo] = a.name;
            const dx = Math.max(l, Math.min(b.cx, r)), dy = Math.max(t, Math.min(b.cy, bo));
            if ((dx - b.cx) ** 2 + (dy - b.cy) ** 2 < (b.d / 2) ** 2) hits.push([a.id, b.id]);
          }));
          const names = [];
          dots.forEach(a => dots.forEach(b => {
            if (a === b) return;
            const [l1, t1, r1, b1] = a.name, [l2, t2, r2, b2] = b.name;
            const ix = Math.min(r1, r2) - Math.max(l1, l2), iy = Math.min(b1, b2) - Math.max(t1, t2);
            if (ix > 0.5 && iy > 0.5) names.push([a.id, b.id]);
          }));
          return { dotHit: hits, nameHit: names,
                   reg: document.querySelectorAll('#krMap .kr-reg').length,
                   site: document.querySelectorAll('#krMap .kr-site').length };
        }""")
        ok('E1 %dpx — 이름표가 다른 지역 점을 덮지 않음(세종 포함)' % w, not res['dotHit'], res['dotHit'])
        ok('E2 %dpx — 지역 이름표끼리 겹침 0' % w, not res['nameHit'], res['nameHit'])
        ok('E3 %dpx — 점 17 · 명소 34 그대로' % w, res['reg'] == 17 and res['site'] == 34, res)
        ext = [u for u in reqs if not u.startswith(base) and 'open-meteo.com' not in u and 'supabase.co' not in u]
        tiles = [u for u in ext if re.search(r'(tile|kakao|google|naver|mapbox|openstreetmap|vworld)', u, re.I)]
        ok('E4 %dpx — 지도 타일·외부 지도 요청 0' % w, not tiles, {'tiles': tiles[:3]})
        ok('E5 %dpx — 콘솔 오류 0' % w, not errs, errs[:4])
        if w == 1280:
            pg.screenshot(path=str(SHOT / 'd1280_map_nights.png'))
        ctx.close()


# ------------------------------------------------------------------ F 마감
def section_finish(br, base):
    # ① 예보를 못 받는 상태에서도 「맑은 하늘로 셈」 · 밤 전환이 오류 없이
    ctx, pg, errs, _ = open_page(br, base, '#sites', weather=False)
    pg.wait_for_timeout(1200)
    pg.evaluate("() => document.querySelector('#krMapNights [data-kr-night=\"1\"]').click()")
    pg.wait_for_timeout(1600)
    pg.evaluate("() => KrMap.select('r:36')")
    pg.wait_for_timeout(400)
    card = pg.evaluate("() => document.getElementById('krMapCard').textContent")
    ok('F1 예보 없음 + 내일 밤 — 카드가 「맑은 하늘로 셈한 값」이라고 밝힘',
       '맑은 하늘로 셈' in card and '예보 없음' in card, card[:160])
    ok('F2 예보 없음에서도 17곳 점수는 달·Bortle 기준으로 나옴',
       pg.evaluate("() => KrMap.state().scored") == 17, {})
    ok('F3 예보 없음 + 밤 전환 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # ② 레드라이트에서 밤 전환 칩·가장 맑은 곳 색
    ctx, pg, errs, _ = open_page(br, base, '#sites')
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(600)
    red = pg.evaluate("""() => { const b = document.querySelector('#krMapNights .chip.is-active');
      return { bg: getComputedStyle(b).backgroundColor, col: getComputedStyle(b).color }; }""")
    nums = [int(x) for x in re.findall(r'\d+', red['bg'])[:3]]
    ok('F4 레드라이트 — 밤 전환 칩이 붉은 계열', nums and nums[0] >= nums[2], red)
    pg.screenshot(path=str(SHOT / 'p390_map_red.png'))
    pg.evaluate("() => document.body.classList.remove('red')")
    ok('F5 레드라이트 콘솔 오류 0', not errs, errs[:4])
    ctx.close()

    # ③ 390·360 넘침 0 · 머리 높이
    for w in (390, 360):
        ctx, pg, errs, _ = open_page(br, base, '#sites', viewport=(w, 800 if w == 360 else 844))
        over = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
        hh = pg.evaluate("() => Math.round(document.querySelector('.krmap-head').getBoundingClientRect().height)")
        ok('F6 %dpx — 가로 넘침 0 · 지도 머리 높이 100px 이하' % w, over == 0 and hh <= 100, {'over': over, 'head': hh})
        ok('F7 %dpx — 콘솔 오류 0' % w, not errs, errs[:4])
        if w == 390:
            pg.screenshot(path=str(SHOT / 'p390_map_head.png'))
        ctx.close()


def main():
    if REMOTE:
        print('== 실서버', BASE)
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            section_cookie(br, BASE)
            section_nights(br, BASE)
            section_top(br, BASE)
            section_overlap(br, BASE)
            section_finish(br, BASE)
            br.close()
    else:
        srv, base = T.local_server()
        print('==', base)
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=['--no-sandbox'])
                section_source()
                section_cookie(br, base)
                section_nights(br, base)
                section_top(br, base)
                section_overlap(br, base)
                section_finish(br, base)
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
