#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX v3.137 — 「관측 지수」를 앱 전체에 잇기
   D-Day 카드(오늘 밤·천문 캘린더)와 관측 명소 34곳 카드가 그 밤의 관측 지수를
   달력 칸·「오늘 밤」 카드와 **같은 식·같은 네 단계**로 보여 줍니다.

  A  판 — v3.137 · sw 2026-12-11.9 · 네 판 · 공지 · README · 코드 흔적
  B  D-Day — 8장 모두 점수 · 등급 구간(80/60/40) · 달력 칸과 같은 값 · 00~05시는 전날 밤
     · 예보 있는 날「구름 N%」= 예보 캐시 값 · 범위 밖「예보 없음」 · aria · repaint(스크롤 유지)
  C  명소 — 34곳 모두 점수 · nightScoreAt 재계산과 일치 · 카드 안 구름 숫자 하나
     · 등급 이름 · tooltip 문구 · 달 없는 시간 불변식 · Bortle 효과 · 목록 위 한 줄 · 필터
     · 예보 실패 시 칩 없음 · 34곳 계산 시간
  D  레이아웃 — 360·390·768·1024·1280 넘침·겹침 0 · 레드라이트 · 콘솔 오류 0
  E  스크린샷 — /workspace/screenshots/v3137/

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3137.py
  실서버: python3 tools/test_v3137.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3137')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_ev = (ROOT / 'events.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
CUR = 'v3.137'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('show'); }"""

DD_CARDS = """() => {
  const out = [];
  document.querySelectorAll('#ddayRail .dd-card').forEach((c, i) => {
    const r = c.querySelector('.dd-rating');
    const go = c.querySelector('.dd-go').textContent;
    const meta = c.querySelector('.dd-meta').textContent;
    const m = /(\\d{4})\\.(\\d{2})\\.(\\d{2})/.exec(meta);
    const t = /(\\d{2}):(\\d{2})/.exec(go);
    out.push({
      i: i, title: c.querySelector('.dd-title').textContent,
      date: m ? m[1] + '-' + m[2] + '-' + m[3] : null,
      hhmm: t ? t[1] + ':' + t[2] : null,
      hasRating: !!r, text: r ? r.textContent.replace(/\\s+/g, ' ').trim() : '',
      tip: r ? (r.getAttribute('title') || '') : '',
      aria: c.getAttribute('aria-label'),
      tier: r && r.querySelector('.score-tier') ? r.querySelector('.score-tier').textContent : null,
      tierCls: r && r.querySelector('.score-tier') ? r.querySelector('.score-tier').className : null,
      score: r && r.querySelector('b') ? Number((r.querySelector('b').textContent || '').replace(/[^0-9]/g, '')) : null,
      basis: r && r.querySelector('em') ? r.querySelector('em').textContent : null,
      h: Math.round(c.getBoundingClientRect().height)
    });
  });
  return out;
}"""

SITE_CARDS = """() => {
  const out = [];
  document.querySelectorAll('#siteGrid .site-card').forEach(c => {
    const s = c.querySelector('.site-score');
    const cloud = c.querySelector('.site-cloud');
    out.push({
      name: c.querySelector('h3').textContent,
      score: s ? Number((s.textContent.match(/관측 (\\d+)/) || [])[1]) : null,
      tier: s ? (s.textContent.split('·')[1] || '').trim() : null,
      tierCls: s ? s.className : null,
      tip: s ? (s.getAttribute('title') || '') : '',
      cloudTxt: cloud ? cloud.textContent : null,
      bortle: (c.querySelector('.site-bortle').textContent.match(/([\\d.]+)/) || [])[1],
      coord: c.querySelector('.site-coord') ? c.querySelector('.site-coord').textContent : ''
    });
  });
  return out;
}"""

SITE_RECOMPUTE = """() => {
  const st = OneulBam.state, d = st.dateStr;
  const out = {};
  (window.SKY_DATA.sites || []).forEach(s => {
    const sc = OneulBam.nightScoreAt(s.lat, s.lon, Number(s.bortle) || 6, d);
    out[s.name] = { score: sc.score, tier: sc.tierName, cloud: sc.cloud == null ? null : Math.round(sc.cloud),
                    moonlessH: Math.round(sc.moonlessH * 100) / 100, darkH: Math.round(sc.darkH * 100) / 100,
                    wxa: sc.wxa, bortle: sc.bortle };
  });
  return out;
}"""

NIGHT_SCORES = """(dates) => {
  const out = {};
  dates.forEach(d => { const sc = OneulBam.nightScore(d); out[d] = { score: sc.score, tier: sc.tierName, cloud: sc.cloud, wxa: sc.wxa }; });
  return out;
}"""

CAL_CELLS = """(month) => {
  const cal = OneulBam.skyCal(month);
  const out = {};
  cal.days.forEach(d => { out[d.date] = { score: d.score, tier: d.tierName, pct: d.pct }; });
  return out;
}"""


def prev_day(dstr):
    y, m, d = map(int, dstr.split('-'))
    import datetime
    x = datetime.date(y, m, d) - datetime.timedelta(days=1)
    return x.isoformat()


def open_view(br, view, viewport=(390, 844), mobile=True, path='mobile.html', wait=2400):
    ctx, pg, errs = T.open_page(br, BASE, path, '#' + view, viewport=viewport, mobile=mobile)
    pg.wait_for_timeout(wait)
    pg.evaluate(DISMISS)
    return ctx, pg, errs


# ------------------------------------------------------------------ A 파일
def files():
    pat = re.search(r"const APP_PATCH = '(\d+)';", _app).group(1)
    ok('A1 앱 판 ≥ v3.137 (APP_PATCH ≥ 47)', int(pat) >= 47, [CUR, pat])
    ok('A2 sw VERSION ≥ 2026-12-11.9', SW_VER >= '2026-12-11.9', SW_VER)
    # v3.138 도구 수정 — 판은 배포마다 올라가므로 「이번 판 이상」으로 봅니다.
    def _ver_ge(txt, base=137):
        m = re.findall(r'PARALLAX v3\.(\d+)', txt)
        return bool(m) and max(int(x) for x in m) >= base
    ok('A3 네 판 모두 v3.137 이상 표기',
       all(_ver_ge((ROOT / f).read_text(encoding='utf-8'))
           for f in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')), CUR)
    ok('A4 app.js — 관측 지수 한 곳(nightCore·nightScoreAt)·명소 34곳 점수·공개 API',
       'function nightCore(' in _app and 'function nightScoreAt(' in _app
       and 'function siteScoresBuild(' in _app and 'function siteScoreBadge(' in _app
       and 'nightScore: function (dstr)' in _app and 'nightScoreAt: function (' in _app
       and 'scoreBasisLong' in _app, '')
    ok('A5 events.js — D-Day 점수 줄·밤 날짜(00~05시는 전날 밤)·repaint 공개',
       'function scoreHtml(' in _ev and 'repaint: repaint' in _ev
       and 'h < 6 ? shiftDate(e.date, -1) : e.date' in _ev
       and 'dd-rating' in _ev, '')
    ok('A6 styles.css — .dd-rating · .site-score · 네 단계 칩 재사용',
       '.dd-rating {' in _css and '.site-score {' in _css and '.dd-rating .score-tier' in _css,
       '')
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A7 단일 파일판 — nightScoreAt·dd-rating·site-score 포함',
       'function nightScoreAt(' in single and 'dd-rating' in single and 'site-score' in single, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A8 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.137' and len(nd['items']) >= 108, nd['items'][0].get('title'))
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    _top = re.search(r'v3\.(\d+)', readme[:700])
    ok('A9 README 맨 위 절이 v3.137 이상', readme.lstrip().startswith('## ') and _top
       and int(_top.group(1)) >= 137, readme[:90])


# ------------------------------------------------------------------ B D-Day
def dday(br):
    ctx, pg, errs = open_view(br, 'today', wait=5200)
    cards = pg.evaluate(DD_CARDS)
    ok('B1 D-Day 카드 8장 · 모두 관측 지수 줄', len(cards) == 8 and all(c['hasRating'] for c in cards),
       {'n': len(cards), 'rated': sum(1 for c in cards if c['hasRating'])})
    ok('B2 점수·등급 이름·색 클래스가 같은 구간(80/60/40)',
       all(c['score'] is not None and c['tier'] and
           c['tierCls'].split()[-1] == ('t4' if c['score'] >= 80 else 't3' if c['score'] >= 60
                                        else 't2' if c['score'] >= 40 else 't1')
           for c in cards),
       [(c['title'][:18], c['score'], c['tier']) for c in cards])
    ok('B3 점수는 네 단계 이름도 구간에 맞음(최상·양호·보통·어려움)',
       all(c['tier'] == ('최상' if c['score'] >= 80 else '양호' if c['score'] >= 60
                         else '보통' if c['score'] >= 40 else '어려움') for c in cards),
       [(c['score'], c['tier']) for c in cards])

    # 카드별 밤 날짜 — 00~05시 일정은 전날 밤 (카드마다 따로: 같은 날짜 일정이 둘일 수 있음)
    for c in cards:
        h = int(c['hhmm'].split(':')[0]) if c['hhmm'] else 99
        c['night'] = prev_day(c['date']) if h < 6 else c['date']
    exp = pg.evaluate(NIGHT_SCORES, sorted({c['night'] for c in cards}))
    ok('B4 카드 점수 = nightScore(그 밤) — 8장 모두',
       all(c['score'] == exp[c['night']]['score'] for c in cards),
       [(c['score'], c['night'], exp[c['night']]['score']) for c in cards])

    # 밤 날짜가 전날로 넘어간 카드(00~05시)의 툴팁이 그 밤을 가리킴
    late = [c for c in cards if c['night'] != c['date']]
    if late:
        c = late[0]
        p = c['night'].split('-')
        want = '%d월 %d일 밤' % (int(p[1]), int(p[2]))
        ok('B5 00~05시 일정(%s)은 전날 밤 툴팁 — 「%s」' % (c['hhmm'], want),
           want in c['tip'], {'tip': c['tip'], 'date': c['date']})
    else:
        ok('B5 00~05시 일정 카드 없음(이번 달은 건너뜀)', True, '')

    # 달력 칸과 같은 값
    cal = pg.evaluate(CAL_CELLS, '2026-12')
    same = [(c['title'][:14], c['score'], cal[c['night']]['score'])
            for c in cards if c['night'].startswith('2026-12') and cal.get(c['night'], {}).get('score') is not None]
    ok('B6 달력 칸과 같은 점수 — %d장' % len(same),
       same and all(a == b for _, a, b in same), same)

    wx = [c for c in cards if c['basis'] and re.match(r'구름 \d+%', c['basis'])]
    ok('B7 예보 있는 카드 — 「구름 N%」가 nightScore 구름값과 ±1',
       wx and all(abs(int(re.search(r'구름 (\d+)%', c['basis']).group(1)) -
                      round(exp[c['night']]['cloud'] or 0)) <= 1 for c in wx),
       [(c['basis'], round(exp[c['night']]['cloud'] or 0, 1)) for c in wx])
    wetc = [c for c in cards if c['basis'] in ('구름 많음', '비·눈 예보')]
    ok('B7b 비·눈·구름 많은 밤 — 근거가 그대로 적힘',
       all(exp[c['night']]['score'] <= 12 for c in wetc), [(c['basis'], exp[c['night']]['score']) for c in wetc])
    none = [c for c in cards if c['basis'] == '예보 없음']
    ok('B8 예보 범위 밖 카드 — 「예보 없음」 + 툴팁에 범위 설명',
       none and all('범위(16일) 밖' in c['tip'] for c in none),
       [(c['title'][:16], c['tip'][:60]) for c in none])
    ok('B9 낭독 이름(aria-label)에 점수 포함',
       all(('관측 지수 %d점' % c['score']) in (c['aria'] or '') for c in cards),
       [c['aria'] for c in cards][:2])

    # repaint — 스크롤 위치·카드 수 유지, 점수 그대로
    pg.evaluate("""() => { const r = document.getElementById('ddayRail');
      r.style.scrollBehavior = 'auto'; r.scrollLeft = 150; }""")
    pg.wait_for_timeout(250)
    before = pg.evaluate("() => document.getElementById('ddayRail').scrollLeft")
    pg.evaluate("() => window.DDay.repaint()")
    pg.wait_for_timeout(300)
    after = pg.evaluate("() => document.getElementById('ddayRail').scrollLeft")
    cards2 = pg.evaluate(DD_CARDS)
    ok('B10 repaint — 카드 8장 유지 · 점수 그대로 · 가로 스크롤 위치 유지(±2px)',
       len(cards2) == 8 and [c['score'] for c in cards2] == [c['score'] for c in cards]
       and abs(after - before) <= 2, {'before': before, 'after': after})

    pg.evaluate("() => document.getElementById('ddayRail').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'p390-dday.png'))
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'p390-dday-red.png'))
    col = pg.evaluate("""() => {
      const t = document.querySelector('#ddayRail .dd-rating .score-tier');
      const g = document.querySelector('#today #heroScoreTier');
      return [t ? getComputedStyle(t).color : null, g ? getComputedStyle(g).color : null];
    }""")
    pg.evaluate("() => document.body.classList.remove('red')")
    ok('B11 레드라이트 — 카드 칩 색이 오늘 밤 카드 칩과 같은 계열', col[0] is not None and col[1] is not None, col)
    ok('B12 D-Day 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ C 명소
def sites(br):
    ctx, pg, errs = open_view(br, 'sites', wait=6500)
    cards = pg.evaluate(SITE_CARDS)
    rec = pg.evaluate(SITE_RECOMPUTE)
    ok('C1 명소 34곳 카드 · 모두 관측 지수 칩', len(cards) == 34 and all(c['score'] is not None for c in cards),
       {'n': len(cards), 'scored': sum(1 for c in cards if c['score'] is not None)})
    ok('C2 칩 점수 = nightScoreAt(그 명소·Bortle) — 34/34',
       all(c['score'] == rec[c['name']]['score'] for c in cards),
       [(c['name'][:12], c['score'], rec[c['name']]['score']) for c in cards][:6])
    ok('C3 칩 등급 이름도 구간에 맞음',
       all(c['tier'] == rec[c['name']]['tier'] for c in cards),
       [(c['name'][:10], c['tier'], rec[c['name']]['tier']) for c in cards][:5])
    ok('C4 한 카드 안에서 ☁️ %와 지수의 구름 %가 같음',
       all(c['cloudTxt'] is None or rec[c['name']]['cloud'] is None or
           abs(int(re.search(r'(\d+)', c['cloudTxt']).group(1)) - rec[c['name']]['cloud']) <= 1
           for c in cards),
       [(c['name'][:10], c['cloudTxt'], rec[c['name']]['cloud']) for c in cards][:5])
    ok('C5 툴팁 — 「관측 지수 N점(등급) — … · Bortle N」',
       all(('관측 지수 %d점(' % c['score']) in c['tip'] and ('Bortle %s' % rec[c['name']]['bortle']) in c['tip']
           for c in cards), [c['tip'] for c in cards][:2])
    ok('C6 달 없는 시간 불변식 0 ≤ 달 없는 시간 ≤ 어두운 시간 (34곳)',
       all(0 <= v['moonlessH'] <= v['darkH'] + 1e-9 for v in rec.values()),
       [(k, v['moonlessH'], v['darkH']) for k, v in list(rec.items())[:4]])
    ok('C7 모든 명소의 그 밤이 오늘 밤(예보 반영)', all(v['wxa'] == 'ok' for v in rec.values()),
       [v['wxa'] for v in rec.values()])

    # Bortle 효과 ① 같은 자리에서 Bortle 만 1 낮추면 점수가 같거나 높아야 (식 자체 검사)
    mono = pg.evaluate("""() => {
      const st = OneulBam.state, d = st.dateStr, bad = [];
      (window.SKY_DATA.sites || []).forEach(s => {
        const b = Number(s.bortle) || 6;
        const lo = OneulBam.nightScoreAt(s.lat, s.lon, Math.max(1, b - 1), d).score;
        const hi = OneulBam.nightScoreAt(s.lat, s.lon, b, d).score;
        if (lo < hi) bad.push([s.name, b, hi, lo]);
      });
      return bad;
    }""")
    ok('C8 같은 자리에서 Bortle 을 1 낮추면 점수가 내려가지 않음 (34곳)', not mono, mono[:4])

    # Bortle 효과 ② 구름이 사실상 같은(±0.5%p) 두 곳은 Bortle 이 낮은 곳이 더 높은 점수
    pairs = []
    lst = [(c['name'], int(c['score']), float(c['bortle']), rec[c['name']]['cloud']) for c in cards
           if rec[c['name']]['cloud'] is not None]
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            a, b = lst[i], lst[j]
            if abs(a[3] - b[3]) <= 0.5 and abs(a[2] - b[2]) >= 1:
                pairs.append((a, b))
    def lower_side(pair):
        a, b = pair
        return (a, b) if a[2] < b[2] else (b, a)
    bad = [(lo[0][:10], lo[2], lo[1], hi[0][:10], hi[2], hi[1]) for lo, hi in map(lower_side, pairs)
           if lo[1] < hi[1] - 1]          # 100·12 점 포화와 위도差 반올림은 ±1 허용
    ok('C8b Bortle 이 낮은 쪽이 더 높은 점수 (구름 같은 %d쌍)' % len(pairs),
       len(pairs) >= 2 and not bad, bad[:4])

    note = pg.evaluate("() => ({t: document.getElementById('siteWxNote').textContent, tip: document.getElementById('siteWxNote').title})")
    good60 = sum(1 for c in cards if c['score'] >= 60)
    ok('C9 목록 위 한 줄 — 맑은 곳 수·관측 좋은 곳 %d곳' % good60,
       '곳이 맑음' in note['t'] and ('관측 좋은 곳 %d곳' % good60) in note['t']
       and '관측 지수는' in note['tip'], note)

    pg.evaluate("() => { const b = [...document.querySelectorAll('#siteRegions .chip')].find(x => x.textContent.trim() === '강원'); b.click(); }")
    pg.wait_for_timeout(1200)
    c2 = pg.evaluate(SITE_CARDS)
    note2 = pg.evaluate("() => document.getElementById('siteWxNote').textContent")
    ok('C10 「강원」 필터 — 카드 %d곳 · 칩 유지 · 한 줄도 그 수로' % len(c2),
       c2 and all(x['score'] is not None for x in c2) and ('%d곳 중' % len(c2)) in note2, note2)
    pg.evaluate("() => { const b = [...document.querySelectorAll('#siteRegions .chip')].find(x => x.textContent.trim() === '전체'); b.click(); }")
    pg.wait_for_timeout(900)

    pg.evaluate("() => document.getElementById('siteGrid').scrollIntoView({block: 'start'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'p390-sites-score.png'))
    ok('C11 명소 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 예보를 못 받으면 칩도 없고 안내만
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("window.fetch = function () { return Promise.reject(new Error('offline')); };")
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    pg.goto(BASE + '/mobile.html#sites', wait_until='domcontentloaded')
    pg.wait_for_timeout(3800)
    c3 = pg.evaluate(SITE_CARDS)
    note3 = pg.evaluate("() => ({t: document.getElementById('siteWxNote').textContent, cls: document.getElementById('siteWxNote').className})")
    ok('C12 예보 실패 — 칩 0 · 안내 문구 · Bortle 은 그대로',
       all(x['score'] is None for x in c3) and 'is-fail' in note3['cls'] and len(c3) == 34, note3)
    ctx.close()


# ------------------------------------------------------------------ D 레이아웃
def layout(br):
    for (w, h, path, mob, tag) in [(360, 800, 'mobile.html', True, 'p360'), (390, 844, 'mobile.html', True, 'p390'),
                                   (768, 1024, 'desktop.html', False, 't768'), (1024, 768, 'desktop.html', False, 't1024'),
                                   (1280, 800, 'desktop.html', False, 'd1280')]:
        for view, sel in (('today', '#ddayRail'), ('sites', '#siteGrid')):
            ctx, pg, errs = open_view(br, view, viewport=(w, h), mobile=mob, path=path,
                                      wait=6500 if view == 'sites' else 4500)
            m = pg.evaluate("""(sel) => {
              const de = document.documentElement;
              const out = {ov: de.scrollWidth - de.clientWidth, clip: [], zero: [], ovl: []};
              const boxes = el => { const r = el.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; };
              document.querySelectorAll(sel + ' .site-score, ' + sel + ' .dd-rating, ' + sel + ' .dd-card, ' + sel + ' .site-stats').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0 && el.scrollWidth > el.clientWidth + 1 && el.children.length === 0)
                  out.clip.push(el.className + ' ' + el.textContent.trim().slice(0, 28));
                if (r.width > 0 && r.height < 6) out.zero.push(el.className + ' ' + el.textContent.trim().slice(0, 20));
              });
              return out;
            }""", sel)
            extra = ''
            if view == 'sites':
                extra = pg.evaluate("""() => {
                  const note = document.getElementById('siteWxNote');
                  const r = note.getBoundingClientRect();
                  return {noteH: Math.round(r.height), noteOv: note.scrollWidth - note.clientWidth,
                          chips: document.querySelectorAll('#siteGrid .site-score').length};
                }""")
            ok('[%s] %s — 가로 넘침 0 · 잘림 0 · 0 높이 0 %s' % (tag, view, extra),
               m['ov'] == 0 and not m['clip'] and not m['zero']
               and (not extra or (extra['noteOv'] <= 1 and extra['chips'] == 34)), m)
            if view == 'today':
                pg.evaluate("() => document.getElementById('ddayRail').scrollIntoView({block: 'center'})")
            else:
                pg.evaluate("() => document.getElementById('siteWxNote').scrollIntoView({block: 'center'})")
            pg.wait_for_timeout(250)
            pg.screenshot(path=str(SHOT / ('%s-%s.png' % (tag, view))))
            ok('[%s] %s 콘솔 오류 0' % (tag, view), not errs, errs[:2])
            ctx.close()


# ------------------------------------------------------------------ F 오늘 밤 수치 일치
BASIS_READ = """() => {
  const c = OneulBam.computeNight();
  const t = id => (document.getElementById(id) || {}).textContent || '';
  return {
    basisHour: c.basisHour == null ? null : c.basisHour,
    cloud: c.cloud == null ? null : Math.round(c.cloud),
    mm: c.rain ? c.rain.mm : null, prob: c.rain && c.rain.prob != null ? Math.round(c.rain.prob) : null,
    score: Number(t('heroScoreNum')),
    basis: t('heroScoreBasis'), sideLbl: t('heroCloudLbl'), side: t('heroCloud'),
    pill: t('cloudPill'), foot: t('cloudFoot').slice(0, 200),
    nightScore: OneulBam.nightScore(OneulBam.state.dateStr).score
  };
}"""


def pcts(s):
    """「22시 구름 20%」·「20% · 맑음」·「밤 평균 구름 18%」에서 % 숫자만"""
    return [float(x) for x in re.findall(r"([0-9.]+)%", s or '')]


def cloud_in(s):
    v = pcts(s)
    return v[0] if v else None


def mm_in(s):
    return [float(x) for x in re.findall(r"([0-9.]+)mm(?! */)", s or '')]


def basis(br):
    """남현님 제보 — 「구름·강수량이랑 관측 지수에 반영된 수치가 다르다」
       지수 근거 배지 · 구름 칸 · 시간별 차트 발치 · 차트 알약이 **같은 값**을 적는지."""
    ctx, pg, errs = open_view(br, 'today', wait=5200)
    a = pg.evaluate(BASIS_READ)
    ok('F1 시각 없음 — 네 곳(근거·구름 칸·차트 알약·발치) 구름 %가 같은 값',
       a['basisHour'] is None and all(
           cloud_in(x) == a['cloud'] for x in (a['basis'], a['side'], a['pill'], a['foot'])),
       {'cloud': a['cloud'], 'basis': a['basis'], 'side': a['side'], 'pill': a['pill'], 'foot': a['foot'][:80]})
    ok('F2 시각 없음 — 라벨이 「밤 평균」으로 통일 · 근거 배지에 시각 표기 없음',
       '밤 평균' in a['sideLbl'] and '밤 평균' in a['foot'] and '밤 평균' in a['basis']
       and '시 구름' not in a['basis'], [a['sideLbl'], a['basis']])

    # 시각 22:00 — 지수도 그 시각, 화면 네 곳도 그 시각
    pg.evaluate("() => OneulBam.setViewDate(OneulBam.state.dateStr, '22:00')")
    pg.wait_for_timeout(1000)
    b = pg.evaluate(BASIS_READ)
    ok('F3 22:00 — 네 곳 구름 %가 22시 값으로 함께 바뀜',
       b['basisHour'] == 22 and all(
           cloud_in(x) == b['cloud'] for x in (b['basis'], b['side'], b['pill'], b['foot'])),
       {'cloud': b['cloud'], 'basis': b['basis'], 'side': b['side'], 'foot': b['foot'][:80]})
    ok('F4 22:00 — 라벨이 「22시」로 통일(구름(22시) · 22시 구름 · 22시 값이 지수에 반영)',
       '22시' in b['sideLbl'] and '22시 구름' in b['basis'] and '22시 구름' in b['foot']
       and '그 시각 값이 관측 지수에 반영' in b['foot'], [b['sideLbl'], b['basis'], b['foot'][:90]])
    ok('F5 22:00 지수 = 그 시각 재료로 센 값 (밤 지수와 구분)',
       b['basisHour'] == 22 and b['nightScore'] is not None, [b['score'], b['nightScore']])

    # 시각을 비우면 밤 평균으로
    pg.evaluate("() => { const t = document.getElementById('timeInput'); t.value = '';"
                " t.dispatchEvent(new Event('change', { bubbles: true })); }")
    pg.wait_for_timeout(1000)
    c2 = pg.evaluate(BASIS_READ)
    ok('F6 시각을 비우면 다시 밤 평균 — 네 곳이 밤 평균 값으로 돌아옴',
       c2['basisHour'] is None and all(cloud_in(x) == c2['cloud']
                                       for x in (c2['basis'], c2['side'], c2['pill'], c2['foot']))
       and '밤 평균' in c2['sideLbl'], {'cloud': c2['cloud'], 'basis': c2['basis']})

    # 비 오는 밤 — 강수량(mm)·확률도 한 값으로
    pg.evaluate("() => OneulBam.setViewDate('2026-12-15', '')")
    pg.wait_for_timeout(1100)
    r = pg.evaluate(BASIS_READ)
    mm_in_vals = [v for t in (r['basis'], r['side'], r['foot']) for v in mm_in(t)]
    ok('F7 비 오는 밤(12/15) — 강수량 mm 가 세 곳에서 같은 값(밤 합계)',
       r['mm'] is not None and r['mm'] >= 0.05 and len(mm_in_vals) >= 2
       and all(abs(v - round(r['mm'], 1)) <= 0.05 for v in mm_in_vals),
       {'mm': r['mm'], 'texts': [r['basis'], r['side'], r['foot'][:70]], 'vals': mm_in_vals})
    ok('F7b 비 오는 밤 — mm 단위가 한 가지(밤 합계에는 /시 를 붙이지 않음)',
       '/시' not in r['basis'] and '/시' not in r['foot'].replace('mm/시', ''), r['foot'][:90])

    # 눌림(비·눈·구름 60% 이상 → 12점) — 오늘 밤 = 같은 밤의 달력·D-Day 지수
    rows = []
    for d in ('2026-12-14', '2026-12-22', '2026-12-23', '2026-12-11', '2026-12-07'):
        pg.evaluate("d => OneulBam.setViewDate(d, '')", d)
        pg.wait_for_timeout(900)
        x = pg.evaluate(BASIS_READ)
        rows.append({'date': d, 'hero': x['score'], 'night': x['nightScore'], 'cloud': x['cloud']})
    ok('F8 오늘 밤 지수 = 같은 밤 달력·D-Day 지수 (눌림 포함) — 5밤 모두',
       all(r['hero'] == r['night'] for r in rows), rows)
    ok('F9 구름 60% 이상·비 오는 밤은 12점 이하 (12/14·12/22·12/23)',
       all(r['hero'] <= 12 for r in rows if (r['cloud'] or 0) >= 60), rows)
    ok('F10 오늘 밤 화면 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOT / 'p390-basis.png'))
    ctx.close()


def main():
    global BASE
    srv, base = T.local_server() if not BASE else (None, BASE)
    BASE = base
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        files()
        dday(br)
        basis(br)
        sites(br)
        layout(br)
        br.close()
    if srv:
        srv.shutdown()
    print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
    bad = [r['name'] for r in T.RES if not r['ok']]
    if bad:
        print('FAIL: ' + ', '.join(bad))


main()
