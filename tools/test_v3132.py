#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX v3.132 → v3.134 기준 — 밤하늘 달력의 달 자리(지평선)와 관측 지수 색

  A  판·캐시 — v3.134 · sw 2026-12-11.6 · 네 판 + 단일 파일판 · 공지사항 자료
  B  달력 — 22:00에 달이 지평선 아래인 밤은 % 대신 ↓(진 시각)·↑(뜨는 시각)·없음
     · 12/14(쌍둥이자리) ↓21:53 · 12/9(삭) ↓17:02 · 12/1 ↑00:36 · 12/5~8 ↑/없음
     · 12/15 33% · 12/23 100% · 12/28 ↑22:22 · 2027-01-04 ↑04:50(자료의 「새벽 4:50 월출」과 일치)
     · 모든 칸의 불변식: %가 적힌 칸은 달이 떠 있고 20% 초과, %가 없는 칸은 22:00에 달이 없음
     · v3.134 — 칸마다 관측 지수(0~100)·네 단계 색 · 예보 있는 16일은 darkPlan 과 같은 점수
       (예보일 차이 0 · 예보 없는 날은 맑은 하늘 가정 = observingScore(구름 없음))
  C  문구·레이아웃 — 범례 네 단계·힌트·aria-label · 360·390·768·1024·1280 넘침 0 · 레드라이트
  D  회귀 — 일정 점 · D-Day 카드 · 날짜 누르면 그 밤 22:00 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3132.py
  실서버: python3 tools/test_v3132.py https://parallax-kr.vercel.app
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
_srv = None
if not BASE:
    _srv, BASE = T.local_server()
SHOT = pathlib.Path('/workspace/screenshots/v3132')
SHOT.mkdir(parents=True, exist_ok=True)

V134 = (3, 134)


def ver_of(text):
    m = re.search(r'v(\d+)\.(\d+)', text or '')
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def skc(pg, month=None):
    return pg.evaluate("m => window.OneulBam.skyCal(m)", month)


def by_date(st):
    return {d['date']: d for d in st['days']}


def mins(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def near(a, b, tol=2):
    """'21:53' 처럼 적힌 시각이 기대값과 tol 분 이내인지 (자정을 넘는 00:36 도 그대로 비교)."""
    if not a or not re.match(r'^\d\d:\d\d$', a):
        return False
    return abs(mins(a) - mins(b)) <= tol


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])

        # ---------------------------------------------------------------- A 판
        src_app = (ROOT / 'app.js').read_text(encoding='utf-8')
        rel = int(re.search(r"const APP_RELEASE = '(\d+)'", src_app).group(1))
        pat = int(re.search(r"const APP_PATCH = '(\d*)'", src_app).group(1) or 0)
        app_ver = (rel // 10, (rel % 10) * 10 + pat)
        ok('A1 app.js 판 — v%d.%d (v3.134 이상)' % app_ver, app_ver >= V134, [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        swv = (re.search(r"VERSION = '([^']+)'", sw) or [None, ''])[1]
        ok('A2 sw.js 캐시 — %s (2026-12-11.6 이상)' % swv, swv >= '2026-12-11.6', swv)
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            lab = re.findall(r'PARALLAX v3\.\d+', src)
            ok('A3 %s — v3.134 표기' % page, bool(lab) and max(ver_of(x) for x in lab) >= V134,
               sorted(set(lab))[-3:])
        single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
        ok('A4 단일 파일판에 관측 지수 계산 포함 — skcScore · 네 단계',
           'function skcScore' in single and 'function skcTier' in single and 'skc-top' in single,
           {'score': 'function skcScore' in single, 'tier': 'function skcTier' in single})
        src_nd = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
        ndata = json.loads(src_nd.split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
        items = ndata['items']
        ok('A5 공지사항 자료 — %d회 · 맨 위 v%s' % (len(items), items[0]['v']),
           items[0]['v'] >= '3.134' and len(items) >= 104, [items[0]['v'], items[0]['date']])

        # ------------------------------------------------- B 달력 (핵심)
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(3000)
        st = skc(pg, '2026-12')
        D = by_date(st)

        def cell(ds):
            return D.get('2026-12-' + ds) or {}

        ok('B1 12월 격자 — %d칸 · 요약 「관측 좋은 날(60점 이상) N일 · 최고 지수」' % len(st['days']),
           len(st['days']) == 31 and '관측 좋은 날(60점 이상)' in st['note']
           and '최고 지수' in st['note'] and '어두운 밤' not in st['note'], st['note'][:160])

        c14 = cell('14')
        ok('B2 12/14 쌍둥이자리 유성우 — 달이 진 밤(↓%s) · %% 대신 시각 · 관측 지수 있음'
           % c14.get('status', '')[1:], c14.get('status', '').startswith('↓')
           and near(c14.get('status', '')[1:], '21:53') and not c14.get('moonUp')
           and c14.get('ev') and c14.get('pct') is None and c14.get('score') is not None, c14)
        ok('B3 12/14 aria — 「관측 지수 N점」·「달 25% · 21:53에 짐」',
           '관측 지수' in (c14.get('label') or '') and '달 25%' in (c14.get('label') or '')
           and '에 짐' in (c14.get('label') or ''), c14.get('label'))

        c09, c10 = cell('09'), cell('10')
        ok('B4 12/9 삭 — 달이 17:02에 짐 · 일정 점', c09.get('status', '').startswith('↓')
           and near(c09.get('status', '')[1:], '17:02') and c09.get('ev')
           and c09.get('score') == 75, c09)
        ok('B5 12/10 — 17:55에 짐(토성–해왕성 근접) · 75점',
           near(c10.get('status', '')[1:], '17:55') and c10.get('ev') and c10.get('score') == 75, c10)

        c11 = cell('11')
        # v3.138 도구 수정 — 날짜가 넘어가면 「오늘」 테두리·예보 여부가 그날 기준으로 바뀝니다.
        c12 = cell('12')
        ok('B6 12/11 — 18:52에 짐 · 「오늘」 칸은 하나 · 12/12는 예보 반영(wx)',
           near(c11.get('status', '')[1:], '18:52')
           and (c11.get('today') != c12.get('today')) and c12.get('wx'), {'11': c11, '12': c12})

        none_days = [d for d in ('07', '08') if cell(d).get('status') == '없음']
        dawn = [cell(d).get('status') for d in ('05', '06')]
        ok('B7 12/7~8 — 밤새 달이 없어 「없음」 2칸 · 12/5~6은 새벽에 뜸(%s)' % dawn,
           len(none_days) == 2 and all(x.startswith('↑') for x in dawn), dawn)

        c01 = cell('01')
        # v3.135 — 달빛을 밤 전체(달이 떠 있던 시간)로 세면서 47%·00:36 월출 밤은 55 → 67점.
        ok('B8 12/1 — 47%%·00:36에 뜨는 밤 · ↑ 표기 · 예보 밖 맑은 하늘 · 달 없는 시간 5.7시간 반영',
           near(c01.get('status', '')[1:], '00:36') and not c01.get('moonUp')
           and not c01.get('wx') and c01.get('score') > 55
           and abs((c01.get('moonlessH') or 0) - 5.74) < 0.3, c01)
        c28 = cell('28')
        ok('B9 12/28 — 74%%·22:22에 뜨는 밤', near(c28.get('status', '')[1:], '22:22') and not c28.get('moonUp'), c28)

        c15, c23 = cell('15'), cell('23')
        ok('B10 12/15 33%% · 12/23 100%% — 달이 떠 있는 밤은 그대로 %%',
           c15.get('status') == '33%' and c15.get('moonUp')
           and c23.get('status') == '100%' and c23.get('moonUp'), [c15, c23])

        # 불변식 — %가 적힌 칸은 달이 떠 있고 20% 초과, 나머지는 22:00에 달이 없음
        bad = [d for d in st['days']
               if (d['pct'] is not None and not (d['moonUp'] and d['pct'] > 20))
               or (d['pct'] is None and d['moonUp'])]
        ok('B11 불변식 — %% 칸 %d(모두 달이 떠 있고 20%% 초과) · 시각 칸 %d(모두 22:00에 달 없음)'
           % (sum(1 for d in st['days'] if d['pct'] is not None),
              sum(1 for d in st['days'] if d['pct'] is None)), not bad, bad[:4])

        # v3.134 — 점수 = observingScore(같은 재료). 예보 밖은 맑은 하늘, 예보일은 darkPlan 과 같은 값.
        calc = pg.evaluate("""() => { const s = OneulBam.skyCal('2026-12');
          const plan = {}; OneulBam.darkPlan().rows.forEach(r => { plan[r.date] = r; });
          const diff = [];
          s.days.forEach(d => {
            if (!d.wx) return;
            const r = plan[d.date];
            // v3.135 — darkPlan 은 30일을 8분 간격(coarse)으로 훑어 박명·달 시간이 몇 분 다름 → ±1 허용
            if (r && r.hasWx && Math.abs(r.score - d.score) > 1) diff.push({d: d.date, cal: d.score, plan: r.score});
          });
          return { diff: diff, wx: s.days.filter(d => d.wx).length }; }""")
        ok('B12 예보 있는 날 %d일 — 「가장 어두운 밤」(darkPlan)과 점수 차 ≤ 1점 (%d일 어긋남)'
           % (calc['wx'], len(calc['diff'])), calc['wx'] >= 14 and not calc['diff'], calc['diff'][:4])

        # 예보 밖(12/1~12/10) — 달빛·Bortle·어두운 시간만으로 다시 계산해 같은지
        recompute = pg.evaluate("""() => {
          const bortle = OneulBam.state.site.bortle;
          const s = OneulBam.skyCal('2026-12');
          const out = [];
          s.days.forEach(d => {
            if (d.wx || d.score == null) return;
            // observingScore 는 app 밖에서 못 부르므로, 표시된 달 밝기·어두운 시간으로 손검산
            // v3.135 — 달빛은 그 밤 달이 떠 있던 비율만큼
            const frac = (d.moonlessH == null || !(d.darkH > 0)) ? 1
              : Math.max(0, Math.min(1, 1 - d.moonlessH / d.darkH));
            const moonFactor = 1 - Math.pow(d.illum * frac, 1.3) * 0.72;
            const bortleFactor = 1 - (Math.max(1, bortle) - 1) / 9 * 0.85;
            const timeFactor = Math.min(1, d.darkH / 6);
            const want = Math.round(100 * moonFactor * (0.62 + 0.38 * bortleFactor) * (0.7 + 0.3 * timeFactor));
            const want2 = Math.min(100, Math.max(0, want));
            out.push({ date: d.date, got: d.score, want: want2, ok: Math.abs(d.score - want2) <= 1 });
          });
          return out;
        }""")
        badr = [x for x in recompute if not x['ok']]
        ok('B13 예보 밖 %d칸 — 달 밝기×달이 떠 있던 비율·Bortle·어두운 시간 손검산 ±1점'
           % len(recompute), recompute and not badr, badr[:4])

        # 2027-01-04 — 달력의 ↑ 시각이 「오늘 밤」의 월출(2분 표본) 과 같은지 (두 계산 경로 교차 확인)
        jan = skc(pg, '2027-01')
        J = by_date(jan)
        j4 = J.get('2027-01-04') or {}
        ref = pg.evaluate("""() => { const O = window.OneulBam; O.setViewDate('2027-01-04', '23:00');
          const c = O.computeNight();
          const f = jd => { const d = new Date((jd - 2440587.5) * 86400000);
            const k = new Date(d.getTime() + 9 * 3600000);
            return String(k.getUTCHours()).padStart(2, '0') + ':' + String(k.getUTCMinutes()).padStart(2, '0'); };
          return { rise: c.night.moonRise ? f(c.night.moonRise) : null,
                   set: c.night.moonSet ? f(c.night.moonSet) : null, alt: +c.moonHor.alt.toFixed(1) }; }""")
        ok('B14 2027-01-04 — 달력 ↑%s = 「오늘 밤」 월출 %s (10분·2분 표본 교차) · 요약 「최고 지수」'
           % (j4.get('status', '')[1:], ref['rise']),
           j4.get('status', '').startswith('↑') and ref['rise']
           and near(j4.get('status', '')[1:], ref['rise'], 6) and '최고 지수' in jan['note'],
           [j4.get('status'), ref, jan['note'][:80]])
        nov = skc(pg, '2026-11')
        novpct = {d['date'][5:]: int(re.search(r'달 (\d+)%', d['label']).group(1)) for d in nov['days']}
        ok('B15 2026-11 — 11/9 0%%(금성 최대 밝기 무렵 삭) · 요약에 「관측 좋은 날」·「금성」',
           '관측 좋은 날' in nov['note'] and '금성' in nov['note'] and novpct.get('11-09') == 0,
           [nov['note'][:80], novpct.get('11-09')])

        # 최고 지수 칸이 실제 최댓값인지
        top = max(d['score'] for d in st['days'] if d['score'] is not None)
        mtop = re.search(r'최고 지수 (\d+)/(\d+) (\d+)점', st['note'])
        ok('B16 요약의 최고 지수 %s = 격자의 최댓값 %d점' % (mtop.group(0) if mtop else None, top),
           bool(mtop) and int(mtop.group(3)) == top, {'note': st['note'][:100], 'top': top})

        # ------------------------------------------------- C 문구·레이아웃
        txt = pg.evaluate("""() => ({ legend: document.querySelector('.skc-legend').innerText.replace(/\\n/g, ' '),
          hint: document.querySelector('.skc-hint').textContent,
          ceil: (document.getElementById('skcCeil') || {}).textContent || '',
          dayLabels: [...document.querySelectorAll('#skcGrid button.skc-day')].map(b => b.getAttribute('aria-label')),
          tierCls: [...document.querySelectorAll('#skcGrid button.skc-day')].map(b => (b.className.match(/t\\d/) || [''])[0]) })""")
        ok('C1 범례 — 「80+ 최상 · 60~79 양호 · 40~59 보통 · ~39 어려움」',
           all(x in txt['legend'] for x in ('80+ 최상', '60~79 양호', '40~59 보통', '~39 어려움'))
           and '어두운 밤' not in txt['legend'], txt['legend'])
        ok('C2 힌트 — 관측 지수·↓·↑ 시각·관측지 기준 최고점',
           '관측 지수' in txt['hint'] and '↓' in txt['hint'] and '최고입니다' in txt['ceil'], txt['ceil'])
        ok('C3 aria — 모든 칸에 「관측 지수 N점」 + 「달 N%」 + 단계 클래스',
           all('관측 지수' in l and re.search(r'달 \d+%', l) for l in txt['dayLabels'])
           and all(txt['tierCls']) and set(txt['tierCls']) <= {'t1', 't2', 't3', 't4'},
           txt['dayLabels'][:2])

        for w, h, tag in [(360, 800, 'p360'), (390, 844, 'p390')]:
            ctx2, pg2, errs2 = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(w, h), mobile=True)
            pg2.wait_for_timeout(2600)
            pg2.evaluate("() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }")
            pg2.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
            m = pg2.evaluate("""() => {
              const g = document.getElementById('skcGrid');
              const cells = [...g.querySelectorAll('button.skc-day')];
              const clip = cells.filter(c => c.scrollWidth > c.clientWidth + 1).length;
              const txtClip = cells.filter(c => { const t = c.querySelector('.skc-pct');
                return t.scrollWidth > c.clientWidth - 2; }).length;
              const hit = (a, b) => { const r1 = a.getBoundingClientRect(), r2 = b.getBoundingClientRect();
                return !(r1.right <= r2.left || r2.right <= r1.left || r1.bottom <= r2.top || r2.bottom <= r1.top); };
              const overlap = cells.filter(c => { const a = c.querySelector('.skc-d'), b = c.querySelector('.skc-sc');
                return a && b && hit(a, b); }).length;
              const outBox = cells.filter(c => { const r = c.getBoundingClientRect();
                return [...c.querySelectorAll('.skc-d,.skc-sc,.skc-moon,.skc-pct')].some(e => { const q = e.getBoundingClientRect();
                  return q.left < r.left - 0.6 || q.right > r.right + 0.6 || q.top < r.top - 0.6 || q.bottom > r.bottom + 0.6; });
              }).length;
              return { n: cells.length, clip: clip, txtClip: txtClip, overlap: overlap, outBox: outBox,
                cols: getComputedStyle(g).gridTemplateColumns.split(' ').length,
                cellW: Math.round(cells[0].getBoundingClientRect().width),
                cellH: Math.round(cells[0].getBoundingClientRect().height),
                ov: document.documentElement.scrollWidth - document.documentElement.clientWidth };
            }""")
            ok('[%s] 칸 %d · 7열 · 넘침 %d · 잘림 %d · 글자 겹침 %d · 칸 밖 %d (칸 %d×%dpx)'
               % (tag, m['n'], m['ov'], m['clip'] + m['txtClip'], m['overlap'], m['outBox'], m['cellW'], m['cellH']),
               m['n'] == 31 and m['cols'] == 7 and m['ov'] == 0 and m['clip'] == 0 and m['txtClip'] == 0
               and m['overlap'] == 0 and m['outBox'] == 0 and m['cellH'] >= 44, m)
            ok('[%s] 콘솔 오류 0' % tag, not errs2, errs2[:2])
            pg2.screenshot(path=str(SHOT / ('deploy-cal-%s.png' % tag)))
            ctx2.close()

        ctx3, pg3, errs3 = T.open_page(br, base, 'desktop.html', '#calendar', viewport=(1280, 800), mobile=False)
        pg3.wait_for_timeout(2600)
        pg3.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
        wide = pg3.evaluate("""() => ({ gridW: Math.round(document.getElementById('skcGrid').getBoundingClientRect().width),
          cell: Math.round(document.querySelector('#skcGrid .skc-day').getBoundingClientRect().height),
          ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        ok('C4 데스크톱 1280 — 격자 %dpx(≤660) · 칸 %dpx · 넘침 %d'
           % (wide['gridW'], wide['cell'], wide['ov']),
           wide['gridW'] <= 660 and wide['cell'] >= 60 and wide['ov'] == 0, wide)
        pg3.screenshot(path=str(SHOT / 'deploy-cal-d1280.png'))
        ctx3.close()

        # 레드라이트 — 네 단계가 붉은 계열에서도 서로 구별되고, 오늘 테두리·달 채움 유지
        ctx4, pg4, errs4 = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg4.wait_for_timeout(2600)
        pg4.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
        pg4.evaluate("() => document.body.classList.add('red')")
        pg4.wait_for_timeout(350)
        red = pg4.evaluate("""() => { const g = document.getElementById('skcGrid');
          const bg = [...new Set([...g.querySelectorAll('.skc-day.t1,.skc-day.t2,.skc-day.t3')]
            .map(c => getComputedStyle(c).backgroundColor))];
          const t = document.querySelector('#skcGrid .is-today');
          const sc = document.querySelector('#skcGrid .skc-sc');
          return { tiers: bg.length, bgs: bg,
                   todayBorder: t ? getComputedStyle(t).borderTopColor : null,
                   scoreFg: sc ? getComputedStyle(sc).color : null,
                   moon: getComputedStyle(document.querySelector('#skcGrid .skc-moon svg .moon-lit')).fill }; }""")
        def rgb_of(x):
            return [int(v) for v in re.findall(r'\d+', x or '')[:3]]
        reddish = [rgb_of(x) for x in red['bgs']]
        ok('C5 레드라이트 — 단계 색 %d가지(모두 붉은 계열) · 오늘 테두리 %s · 점수색 %s'
           % (red['tiers'], red['todayBorder'], red['scoreFg']),
           red['tiers'] >= 2 and all(len(c) == 3 and c[0] > c[1] >= c[2] for c in reddish)
           and '255, 138, 92' in (red['todayBorder'] or '')
           and '255, 106, 61' in (red['moon'] or ''), red)
        pg4.screenshot(path=str(SHOT / 'deploy-cal-p390-red.png'))
        ctx4.close()

        # ------------------------------------------------------- D 회귀
        skc(pg, '2026-12')
        evcheck = pg.evaluate("""() => {
          const evs = (window.SKY_DATA.events || []).filter(e => e.date.startsWith('2026-12'));
          const dates = [...new Set(evs.map(e => e.date.slice(5)))];
          const marks = [...document.querySelectorAll('#skcGrid .skc-day.is-event')].map(b => b.getAttribute('data-skc').slice(5));
          return { evDates: dates, marks: marks, evN: evs.length }; }""")
        ok('D1 일정 표시 %d칸 = 12월 일정 날짜 %d곳 (일정 %d개)'
           % (len(evcheck['marks']), len(evcheck['evDates']), evcheck['evN']),
           evcheck['marks'] == evcheck['evDates'] and evcheck['evN'] > 0, evcheck)
        dday = pg.evaluate("""() => ({ cards: document.querySelectorAll('#ddayRailCal .dd-card').length,
          body: (document.body.innerText.match(/쌍둥이자리 유성우 극대/g) || []).length })""")
        ok('D2 D-Day — 카드 %d장 · 「쌍둥이자리 유성우 극대」 %d회' % (dday['cards'], dday['body']),
           dday['cards'] == 8 and dday['body'] >= 1, dday)

        pg.evaluate("() => { const b = document.querySelector('#skcGrid .is-event'); b.scrollIntoView({block:'center'}); }")
        pg.wait_for_timeout(250)
        target = pg.evaluate("() => document.querySelector('#skcGrid .is-event').getAttribute('data-skc')")
        pg.click('#skcGrid .is-event')
        pg.wait_for_timeout(1100)
        jump = pg.evaluate("""() => ({ hash: location.hash, date: document.getElementById('dateInput').value,
          time: document.getElementById('timeInput').value,
          view: (document.querySelector('main > section[data-view].is-active') || {}).dataset.view })""")
        ok('D3 일정 날짜(%s)를 누르면 #today · %s %s' % (target, jump['date'], jump['time']),
           jump['hash'] == '#today' and jump['date'] == target and jump['time'] == '22:00'
           and jump['view'] == 'today', jump)
        ok('D4 달력 화면 콘솔 오류 0', not errs, errs[:3])
        ctx.close()
        br.close()


run(BASE)
if _srv:
    _srv.shutdown()
print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
