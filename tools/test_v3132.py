#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.132 — 2026-12-11 12시 점검 · 🌙 밤하늘 달력의 달 자리(지평선) 반영

  A  판·캐시 — v3.132 · sw 2026-12-11.4 · 네 판 + 단일 파일판 · 공지사항 자료
  B  달력 — 22:00에 달이 지평선 아래인 밤은 % 대신 ↓(진 시각)·↑(뜨는 시각)·없음
     · 12/14(쌍둥이자리) ↓21:53 · 12/9(삭) ↓17:02 · 12/1 ↑00:36 · 12/5~8 없음
     · 12/15 33% · 12/23 100% · 12/28 ↑22:22 · 2027-01-04 ↑04:50(자료의 「새벽 4:50 월출」과 일치)
     · 어두운 밤 = 달 20% 이하 또는 22~4시에 달이 없음 → 12월 11일 · 달력 칸과 요약이 같은 수
     · 모든 칸의 불변식: %가 적힌 칸은 달이 떠 있고 20% 초과, %가 없는 칸은 22:00에 달이 없음
  C  문구·레이아웃 — 범례·힌트 · aria-label(…에 짐/뜸/이 밤 달 없음) · 360~1280 넘침 0 · 레드라이트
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

V132 = (3, 132)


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
        ok('A1 app.js 판 — v%d.%d (v3.132 이상)' % app_ver, app_ver >= V132, [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        swv = (re.search(r"VERSION = '([^']+)'", sw) or [None, ''])[1]
        ok('A2 sw.js 캐시 — %s (2026-12-11.4 이상)' % swv, swv >= '2026-12-11.4', swv)
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            lab = re.findall(r'PARALLAX v3\.\d+', src)
            ok('A3 %s — v3.132 표기' % page, bool(lab) and max(ver_of(x) for x in lab) >= V132,
               sorted(set(lab))[-3:])
        single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
        ok('A4 단일 파일판에 달 자리 계산 포함 — skcMoonInfo · ↓ 시각',
           'function skcMoonInfo' in single and "'↓' + mi.setTxt" in single,
           {'fn': 'function skcMoonInfo' in single})
        src_nd = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
        ndata = json.loads(src_nd.split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
        items = ndata['items']
        ok('A5 공지사항 자료 — %d회 · 맨 위 v%s' % (len(items), items[0]['v']),
           items[0]['v'] >= '3.132' and len(items) >= 103, [items[0]['v'], items[0]['date']])

        # ------------------------------------------------- B 달이 진 밤 (핵심)
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(2400)
        st = skc(pg, '2026-12')
        D = by_date(st)

        def cell(ds):
            return D.get('2026-12-' + ds) or {}

        ok('B1 12월 격자 — %d칸 · 요약「어두운 밤 11일」' % len(st['days']),
           len(st['days']) == 31 and '어두운 밤 11일' in st['note'], st['note'][:120])

        c14 = cell('14')
        ok('B2 12/14 쌍둥이자리 유성우 — 달이 진 밤(↓%s) · 어두운 밤 · %% 대신 시각'
           % c14.get('status', '')[1:], c14.get('status', '').startswith('↓')
           and near(c14.get('status', '')[1:], '21:53') and c14.get('dark') and not c14.get('moonUp')
           and c14.get('ev') and c14.get('pct') is None, c14)
        ok('B3 12/14 aria — 「달 25% · 21:53에 짐」',
           '달 25%' in (c14.get('label') or '') and '에 짐' in (c14.get('label') or ''), c14.get('label'))

        c09, c10 = cell('09'), cell('10')
        ok('B4 12/9 삭 — 달이 17:02에 짐 · 어두운 밤 · 일정 점',
           c09.get('status', '').startswith('↓') and near(c09.get('status', '')[1:], '17:02')
           and c09.get('dark') and c09.get('ev'), c09)
        ok('B5 12/10 — 17:55에 짐(토성–해왕성 근접)',
           near(c10.get('status', '')[1:], '17:55') and c10.get('dark') and c10.get('ev'), c10)

        c11 = cell('11')
        ok('B6 12/11 오늘 — 18:52에 짐 · 어두운 밤 · 오늘 테두리',
           near(c11.get('status', '')[1:], '18:52') and c11.get('dark') and c11.get('today'), c11)

        none_days = [d for d in ('07', '08') if cell(d).get('status') == '없음']
        dawn = [cell(d).get('status') for d in ('05', '06')]
        ok('B7 12/7~8 — 밤새 달이 없어 「없음」 2칸 · 12/5~6은 새벽에 뜸(%s)' % dawn,
           len(none_days) == 2 and all(x.startswith('↑') for x in dawn), dawn)

        c01 = cell('01')
        ok('B8 12/1 — 47%%·00:36에 뜨는 밤(어두운 밤 아님) · ↑ 표기',
           near(c01.get('status', '')[1:], '00:36') and not c01.get('dark') and not c01.get('moonUp'), c01)
        c28 = cell('28')
        ok('B9 12/28 — 74%%·22:22에 뜨는 밤(어두운 밤 아님)',
           near(c28.get('status', '')[1:], '22:22') and not c28.get('dark') and not c28.get('moonUp'), c28)

        c15, c23 = cell('15'), cell('23')
        ok('B10 12/15 33%% · 12/23 100%% — 달이 떠 있는 밤은 그대로 %%',
           c15.get('status') == '33%' and c15.get('moonUp') and not c15.get('dark')
           and c23.get('status') == '100%' and c23.get('moonUp') and not c23.get('dark'), [c15, c23])

        # 불변식 — %가 적힌 칸은 달이 떠 있고 20% 초과, 나머지는 22:00에 달이 없음
        bad = [d for d in st['days']
               if (d['pct'] is not None and not (d['moonUp'] and d['pct'] > 20))
               or (d['pct'] is None and d['moonUp'])]
        ok('B11 불변식 — %% 칸 %d(모두 달이 떠 있고 20%% 초과) · 시각 칸 %d(모두 22:00에 달 없음)'
           % (sum(1 for d in st['days'] if d['pct'] is not None),
              sum(1 for d in st['days'] if d['pct'] is None)), not bad, bad[:4])
        dark_n = sum(1 for d in st['days'] if d['dark'])
        wrong_dark = [d for d in st['days']
                      if d['dark'] != (d['illum'] <= 0.2 or d['upMin'] == 0)]
        ok('B12 어두운 밤 %d칸 = 요약 11일 · 「달 20%% 이하 또는 22~4시 달 없음」과 일치' % dark_n,
           dark_n == 11 and not wrong_dark, {'dark': dark_n, 'wrong': wrong_dark[:4]})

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
        ok('B13 2027-01-04 — 달력 ↑%s = 「오늘 밤」 월출 %s (10분·2분 표본 교차) · 13%% 달이 밤 10시엔 아래'
           % (j4.get('status', '')[1:], ref['rise']),
           j4.get('status', '').startswith('↑') and ref['rise']
           and near(j4.get('status', '')[1:], ref['rise'], 6) and '어두운 밤' in jan['note'],
           [j4.get('status'), ref, jan['note'][:80]])
        nov = skc(pg, '2026-11')
        novpct = {d['date'][5:]: int(re.search(r'달 (\d+)%', d['label']).group(1)) for d in nov['days']}
        ok('B14 2026-11 — 11/9 0%%(금성 최대 밝기 무렵 삭) · 요약에 「어두운 밤」·「금성」',
           '어두운 밤' in nov['note'] and '금성' in nov['note'] and novpct.get('11-09') == 0,
           [nov['note'][:80], novpct.get('11-09')])

        # ------------------------------------------------- C 문구·레이아웃
        txt = pg.evaluate("""() => ({ legend: document.querySelector('.skc-legend').innerText.replace(/\\n/g, ' '),
          hint: document.querySelector('.skc-hint').textContent,
          dayLabels: [...document.querySelectorAll('#skcGrid button.skc-day')].map(b => b.getAttribute('aria-label')) })""")
        ok('C1 범례 — 「달 20% 이하 · 22~4시 달 없음 — 어두운 밤」',
           '22~4시 달 없음' in txt['legend'] and '어두운 밤' in txt['legend'], txt['legend'])
        ok('C2 힌트 — ↓·↑ 시각 안내', '지거나 뜨는 시각' in txt['hint'] and '↓' in txt['hint'], txt['hint'])
        ok('C3 aria — 모든 칸에 「달 N%」 + 시각 칸엔 「…에 짐/뜸/이 밤 달 없음」',
           all(re.search(r'달 \d+%', l) for l in txt['dayLabels'])
           and sum(1 for l in txt['dayLabels'] if ('에 짐' in l or '에 뜸' in l or '이 밤 달 없음' in l)) >= 5,
           txt['dayLabels'][:3])

        for w, h, path, mob, tag in [(360, 800, 'mobile.html', True, 'p360'),
                                     (390, 844, 'mobile.html', True, 'p390')]:
            ctx2, pg2, errs2 = T.open_page(br, base, path, '#calendar', viewport=(w, h), mobile=mob)
            pg2.wait_for_timeout(2000)
            m = pg2.evaluate("""() => {
              const g = document.getElementById('skcGrid');
              const cells = [...g.querySelectorAll('button.skc-day')];
              const clip = cells.filter(c => c.scrollWidth > c.clientWidth + 1).length;
              const txtClip = cells.filter(c => { const t = c.querySelector('.skc-pct');
                return t.scrollWidth > c.clientWidth - 2; }).length;
              return { n: cells.length, clip: clip, txtClip: txtClip,
                cols: getComputedStyle(g).gridTemplateColumns.split(' ').length,
                cellW: Math.round(cells[0].getBoundingClientRect().width),
                ov: document.documentElement.scrollWidth - document.documentElement.clientWidth };
            }""")
            ok('[%s] 칸 %d · 7열 · 넘침 %d · 시각 글자 잘림 %d (칸 %dpx)'
               % (tag, m['n'], m['ov'], m['txtClip'], m['cellW']),
               m['n'] == 31 and m['cols'] == 7 and m['ov'] == 0 and m['clip'] == 0 and m['txtClip'] == 0, m)
            ok('[%s] 콘솔 오류 0' % tag, not errs2, errs2[:2])
            pg2.screenshot(path=str(SHOT / ('deploy-%s-calendar.png' % tag)))
            ctx2.close()

        ctx3, pg3, errs3 = T.open_page(br, base, 'desktop.html', '#calendar', viewport=(1280, 800), mobile=False)
        pg3.wait_for_timeout(2000)
        wide = pg3.evaluate("""() => ({ gridW: Math.round(document.getElementById('skcGrid').getBoundingClientRect().width),
          cell: Math.round(document.querySelector('#skcGrid .skc-day').getBoundingClientRect().height),
          ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        ok('C4 데스크톱 1280 — 격자 %dpx(≤660) · 칸 %dpx · 넘침 %d'
           % (wide['gridW'], wide['cell'], wide['ov']),
           wide['gridW'] <= 660 and wide['cell'] >= 60 and wide['ov'] == 0, wide)
        pg3.screenshot(path=str(SHOT / 'deploy-d1280-calendar.png'))
        ctx3.close()

        # 레드라이트 — 어두운 밤 칸·오늘 테두리·달 채움
        ctx4, pg4, errs4 = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg4.wait_for_timeout(2000)
        pg4.evaluate("() => document.body.classList.add('red')")
        pg4.wait_for_timeout(300)
        red = pg4.evaluate("""() => { const d = document.querySelector('#skcGrid .is-dark');
          const t = document.querySelector('#skcGrid .is-today');
          return { dark: getComputedStyle(d).backgroundColor,
                   todayBorder: t ? getComputedStyle(t).borderTopColor : null,
                   moon: getComputedStyle(document.querySelector('#skcGrid .skc-moon svg .moon-lit')).fill }; }""")
        ok('C5 레드라이트 — 달 채움 %s · 오늘 테두리 %s' % (red['moon'], red['todayBorder']),
           '255, 106, 61' in (red['moon'] or '') and '255, 138, 92' in (red['todayBorder'] or ''), red)
        pg4.screenshot(path=str(SHOT / 'p390-calendar-red.png'))
        ctx4.close()

        # ------------------------------------------------------- D 회귀
        skc(pg, '2026-12')
        evcheck = pg.evaluate("""() => {
          const evs = (window.SKY_DATA.events || []).filter(e => e.date.startsWith('2026-12'));
          const dates = [...new Set(evs.map(e => e.date.slice(5)))];
          const marks = [...document.querySelectorAll('#skcGrid .skc-day.is-event')].map(b => b.getAttribute('data-skc').slice(5));
          return { evDates: dates, marks: marks, evN: evs.length }; }""")
        ok('D1 일정 점 %d칸 = 12월 일정 날짜 %d곳 (일정 %d개)'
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
sys.exit(1 if any(not r['ok'] for r in T.RES) else 0)
