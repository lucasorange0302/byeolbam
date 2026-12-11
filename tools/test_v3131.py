#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.131 — 2026-12-11 03시 야간 대규모 업데이트

  A  판·캐시 — v3.131 · sw 2026-12-11.3 · 네 판 + 단일 파일판 · 공지사항 자료
  B  🌙 밤하늘 달력 — 한 달 격자(날수·요일 정렬·오늘 표시) · 달 밝기 % · 관측 지수(색·점수, v3.134) ·
     천문 일정 점(그 달 자료와 일치) · 날짜를 누르면 그 밤 22:00 · 달 넘기기·이번 달 ·
     넓은 화면 폭 · 레드라이트
  C  ☰ 더보기 기능 찾기 — 폰 키보드가 올라와도 결과가 가려지지 않음(visualViewport) ·
     결과를 누르면 키보드 내림 · 「달력」·「어두운 밤」으로 달력 찾기 · 퀴즈 문구(5~100문제)
  D  문구 — 조작 사전 「📅 천문 캘린더」 2항목 · 캘린더 머리 안내
  E  넘침·콘솔 오류 (360·390·768·1024·1280) · 일정 목록 회귀

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3131.py
  실서버: python3 tools/test_v3131.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3131')
SHOT.mkdir(parents=True, exist_ok=True)

V131 = (3, 131)


def ver_of(text):
    m = re.search(r'v(\d+)\.(\d+)', text or '')
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def open_more(pg, mob):
    pg.click('#tabMore' if mob else '#btnMore')
    pg.wait_for_timeout(450)


def skc_state(pg, month=None):
    return pg.evaluate("""m => window.OneulBam.skyCal(m)""", month)


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])

        # ---------------------------------------------------------------- A 판
        src_app = (ROOT / 'app.js').read_text(encoding='utf-8')
        rel = int(re.search(r"const APP_RELEASE = '(\d+)'", src_app).group(1))
        pat = int(re.search(r"const APP_PATCH = '(\d*)'", src_app).group(1) or 0)
        app_ver = (rel // 10, (rel % 10) * 10 + pat)
        ok('A1 app.js 판 — v%d.%d (v3.131 이상)' % app_ver, app_ver >= V131, [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        swv = (re.search(r"VERSION = '([^']+)'", sw) or [None, ''])[1]
        ok('A2 sw.js 캐시 — %s (2026-12-11.3 이상)' % swv, swv >= '2026-12-11.3', swv)
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            lab = re.findall(r'PARALLAX v3\.\d+', src)
            ok('A3 %s — v3.131 표기' % page, bool(lab) and max(ver_of(x) for x in lab) >= V131,
               sorted(set(lab))[-3:])
        single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
        ok('A4 단일 파일판에 밤하늘 달력 포함', 'id="skcGrid"' in single and 'skc-day' in single,
           {'grid': 'id="skcGrid"' in single})
        src_nd = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
        ndata = json.loads(src_nd.split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
        items = ndata['items']
        ok('A5 공지사항 자료 — %d회 · 맨 위 v%s' % (len(items), items[0]['v']),
           items[0]['v'] >= '3.131' and len(items) >= 103, [items[0]['v'], items[0]['date']])

        # ------------------------------------------------------- B 밤하늘 달력
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(2200)

        box = pg.evaluate("""() => {
          const p = document.getElementById('skyCalPanel');
          if (!p) return null;
          const r = p.getBoundingClientRect();
          return { w: Math.round(r.width), vis: !!p.offsetParent,
                   label: document.getElementById('skcLabel').textContent,
                   note: document.getElementById('skcNote').textContent,
                   hint: document.querySelector('.skc-hint').textContent,
                   dow: [...document.querySelectorAll('.skc-dow span')].map(x => x.textContent).join(''),
                   cols: getComputedStyle(document.getElementById('skcGrid')).gridTemplateColumns.split(' ').length };
        }""")
        ok('B1 「🌙 밤하늘 달력」 패널 — 폭 %s · 요일 %s · 7열'
           % (box and box['w'], box and box['dow']),
           bool(box) and box['vis'] and box['dow'] == '일월화수목금토' and box['cols'] == 7, box)

        st = skc_state(pg)
        y, m = int(st['month'][:4]), int(st['month'][5:7])
        import calendar as _cal
        days_in = _cal.monthrange(y, m)[1]
        first_dow = (_cal.monthrange(y, m)[0] + 1) % 7      # 파이썬은 월요일=0 · 달력은 일요일=0
        ok('B1b %s — %d일 · 1일이 %s요일(앞 빈칸 %d칸)'
           % (st['label'], days_in, '일월화수목금토'[first_dow], first_dow),
           len(st['days']) == days_in and st['days'][0]['date'].endswith('-%02d' % 1),
           {'n': len(st['days']), 'first': st['days'][0]['date'] if st['days'] else None})
        out = pg.evaluate("() => document.querySelectorAll('#skcGrid .skc-day.is-out').length")
        ok('B1c 앞 빈칸 %d칸 — 1일 요일과 맞음' % out, out == first_dow, out)

        # 달 밝기 — 그 달의 삭(0%)과 보름(100%)이 자료의 일정과 맞는지
        #  v3.132 — 22:00에 달이 없는 날은 % 대신 시각(↓·↑·없음)이 적히므로 aria-label 에서 달 %를 읽습니다.
        pcts = {d['date'][5:]: int(re.search(r'달 (\d+)%', d['label']).group(1)) for d in st['days']}
        nov = [d for d in pcts if pcts[d] == 0]
        full = [d for d in pcts if pcts[d] >= 99]
        ok('B2 달 밝기 — 가장 어두운 날 %s 0%% · 가장 밝은 날 %s' % (nov, full),
           bool(nov) and bool(full), {'nov': nov, 'full': full, 'note': st['note'][:100]})
        # 12월 기준 고정 확인 (12/9 삭·12/24 보름달)
        if (y, m) == (2026, 12):
            ok('B2b 2026-12 — 삭 12/8~9 0% · 보름 12/23~24 100%',
               pcts.get('12-08') == 0 and pcts.get('12-09') == 0 and
               pcts.get('12-23') == 100 and pcts.get('12-24') == 100, pcts)
            # v3.134 — 요약이 「어두운 밤 N일」에서 「관측 좋은 날(60점 이상) · 최고 지수」로 바뀌었습니다.
            ok('B2c 12월 요약 — 「최고 지수 12/7 75점」(달이 가장 어두운 밤)·「쌍둥이자리 유성우」',
               re.search(r'최고 지수 12/([0-9]+) 75점', st['note']) is not None
               and '쌍둥이자리 유성우' in st['note'], st['note'])
        # v3.134 — 어두운 밤 표시 대신 날마다 관측 지수(0~100)와 네 단계 색이 붙습니다.
        scored = [d for d in st['days'] if d['score'] is not None]
        good_n = sum(1 for d in st['days'] if (d['score'] or 0) >= 60)
        ok('B3 관측 지수 — %d칸 모두 0~100 점수 · 요약 「관측 좋은 날(60점 이상) %d일」'
           % (len(scored), good_n),
           len(scored) == len(st['days']) and good_n > 0
           and ('관측 좋은 날(60점 이상) %d일' % good_n) in st['note'],
           {'scored': len(scored), 'good': good_n, 'note': st['note'][:140]})
        ok('B3b 점수와 색 등급이 짝 — 최상 80+ · 양호 60+ · 보통 40+ · 어려움 ~39',
           all(d['tier'] == ('t4' if d['score'] >= 80 else 't3' if d['score'] >= 60
                             else 't2' if d['score'] >= 40 else 't1') for d in scored)
           and all(d['tier'] for d in scored), st['days'][:2])

        # 일정 점 — 그 달 SKY_DATA.events 날짜와 일치
        evcheck = pg.evaluate("""m => {
          const evs = (window.SKY_DATA.events || []).filter(e => e.date.startsWith(m));
          const dates = [...new Set(evs.map(e => e.date.slice(5)))];
          const marks = [...document.querySelectorAll('#skcGrid .skc-day.is-event')].map(b => b.getAttribute('data-skc').slice(5));
          return { evDates: dates, marks: marks, evN: evs.length,
                   note: document.getElementById('skcNote').textContent };
        }""", st['month'])
        ok('B4 일정 점 %d칸 = 그 달 일정 날짜 %d곳 (일정 %d개)'
           % (len(evcheck['marks']), len(evcheck['evDates']), evcheck['evN']),
           evcheck['marks'] == evcheck['evDates'] and evcheck['evN'] > 0, evcheck)

        today_cell = [d for d in st['days'] if d['today']]
        ok('B5 오늘 칸 — %s 하나 · aria-label 에 달 %% 포함'
           % (today_cell[0]['date'] if today_cell else '—'),
           len(today_cell) == 1 and today_cell[0]['date'] == st['today'] and
           pg.evaluate("""() => { const b = document.querySelector('#skcGrid .skc-day.is-today');
             return !!b && /달 \\d+%/.test(b.getAttribute('aria-label')) && !!b.title; }"""),
           today_cell)

        # 달 넘기기
        lbl0 = st['label']
        pg.click('#skcPrev')
        pg.wait_for_timeout(400)
        s_prev = skc_state(pg)
        pg.click('#skcNext'); pg.wait_for_timeout(400)
        s_back = skc_state(pg)
        ok('B6 ‹ 이전 달 → %s · › 다음 달 → %s' % (s_prev['label'], s_back['label']),
           s_prev['label'] != lbl0 and s_back['month'] == st['month'], [lbl0, s_prev['label'], s_back['label']])
        rng = pg.evaluate("""() => { const d = window.SKY_DATA.events.map(e => e.date).sort();
          return { min: d[0].slice(0, 7), max: d[d.length - 1].slice(0, 7) }; }""")
        pg.evaluate("m => window.OneulBam.skyCal(m)", rng['min'])
        pg.wait_for_timeout(200)
        s_min = skc_state(pg)
        pg.evaluate("m => window.OneulBam.skyCal(m)", rng['max'])
        pg.wait_for_timeout(200)
        s_max = skc_state(pg)
        ok('B7 첫 달(%s) ‹ 잠김 · 끝 달(%s) › 잠김' % (rng['min'], rng['max']),
           s_min['prevDisabled'] and s_max['nextDisabled'] and not s_min['nextDisabled'] and not s_max['prevDisabled'],
           {'min': s_min, 'max': s_max})
        pg.click('#skcToday')
        pg.wait_for_timeout(400)
        s_now = skc_state(pg)
        ok('B8 「이번 달」 → %s' % s_now['label'], s_now['month'] == st['today'][:7], s_now['month'])

        # 날짜를 누르면 그 밤 22:00 · #today
        pg.evaluate("() => { const b = document.querySelector('#skcGrid .is-event'); b.scrollIntoView({block:'center'}); }")
        pg.wait_for_timeout(300)
        target = pg.evaluate("() => document.querySelector('#skcGrid .is-event').getAttribute('data-skc')")
        pg.click('#skcGrid .is-event')
        pg.wait_for_timeout(1100)
        jump = pg.evaluate("""() => ({ hash: location.hash, date: document.getElementById('dateInput').value,
          time: document.getElementById('timeInput').value,
          view: (document.querySelector('main > section[data-view].is-active') || {}).dataset.view,
          toast: document.getElementById('toast').textContent })""")
        ok('B9 일정 날짜(%s)를 누르면 #today · %s %s' % (target, jump['date'], jump['time']),
           jump['hash'] == '#today' and jump['date'] == target and jump['time'] == '22:00'
           and jump['view'] == 'today' and '계산했습니다' in jump['toast'], jump)
        pg.screenshot(path=str(SHOT / 'deploy-p390-calendar-jump.png'))

        # 레드라이트
        ctx2, pg2, errs2 = T.open_page(br, base, 'mobile.html', '#calendar', viewport=(390, 844), mobile=True)
        pg2.wait_for_timeout(2000)
        pg2.evaluate("() => document.body.classList.add('red')")
        pg2.wait_for_timeout(250)
        red = pg2.evaluate("""() => { const d = document.querySelector('#skcGrid .skc-day.t2, #skcGrid .skc-day.t1');
          const t = document.querySelector('#skcGrid .is-today');
          const sc = document.querySelector('#skcGrid .skc-sc');
          return { tier: d ? getComputedStyle(d).backgroundColor : null,
                   tierFg: sc ? getComputedStyle(sc).color : null,
                   todayBorder: t ? getComputedStyle(t).borderTopColor : null,
                   moon: getComputedStyle(document.querySelector('#skcGrid .skc-moon svg .moon-lit')).fill }; }""")
        def rgb_of(x):
            return [int(v) for v in re.findall(r'\d+', x or '')[:3]]
        rbg, rfg, rbd = rgb_of(red['tier']), rgb_of(red['tierFg']), rgb_of(red['todayBorder'])
        ok('B10 레드라이트 — 등급 칸 %s · 점수색 %s · 오늘 테두리 %s' % (red['tier'], red['tierFg'], red['todayBorder']),
           len(rbg) == 3 and rbg[0] > rbg[1] >= rbg[2] and len(rfg) == 3 and rfg[0] > rfg[1] > rfg[2]
           and '255, 106, 61' in (red['moon'] or '') and rbd == [255, 138, 92], red)
        pg2.screenshot(path=str(SHOT / 'p390-calendar-red.png'))
        ctx2.close()

        # 넓은 화면 — 격자 폭 660 이하, 넘침 없음
        ctx3, pg3, errs3 = T.open_page(br, base, 'desktop.html', '#calendar', viewport=(1280, 800), mobile=False)
        pg3.wait_for_timeout(2000)
        wide = pg3.evaluate("""() => ({ gridW: Math.round(document.getElementById('skcGrid').getBoundingClientRect().width),
          cell: Math.round(document.querySelector('#skcGrid .skc-day').getBoundingClientRect().height),
          ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
        ok('B11 데스크톱 — 격자 %dpx(≤660) · 칸 높이 %d · 넘침 %d' % (wide['gridW'], wide['cell'], wide['ov']),
           wide['gridW'] <= 660 and wide['cell'] >= 60 and wide['ov'] == 0, wide)
        pg3.screenshot(path=str(SHOT / 'deploy-d1280-calendar.png'))
        ctx3.close()
        ok('B12 달력 화면 콘솔 오류 0', not errs, errs[:3])

        # ------------------------------------------- C 기능 찾기 · 폰 키보드
        ctx4, pg4, errs4 = T.open_page(br, base, 'mobile.html', '#today', viewport=(390, 844), mobile=True)
        pg4.wait_for_timeout(2200)
        open_more(pg4, True)
        before = pg4.evaluate("""() => { const m = document.getElementById('moreMenu'), r = m.getBoundingClientRect();
          return { bottom: Math.round(r.bottom), kb: m.classList.contains('is-kb'), mb: Math.round(innerHeight) }; }""")
        ok('C1 키보드 없을 때 — 시트는 하단(아래 끝 %d / 화면 %d) · is-kb 아님'
           % (before['bottom'], before['mb']), before['bottom'] > before['mb'] - 200 and not before['kb'], before)

        pg4.fill('#siteFind', '유성우')
        pg4.wait_for_timeout(300)
        # 아이폰처럼 innerHeight 는 그대로, 보이는 높이(visualViewport)만 480 으로 줄어든 상황
        mock = pg4.evaluate("""() => { try {
            Object.defineProperty(window.visualViewport, 'height', { configurable: true, get: () => 480 });
            window.visualViewport.dispatchEvent(new Event('resize')); return true;
          } catch (e) { return String(e); } }""")
        pg4.wait_for_timeout(400)
        kb = pg4.evaluate("""() => { const m = document.getElementById('moreMenu'), r = m.getBoundingClientRect();
          const items = [...document.querySelectorAll('#siteFindList .mf-item')];
          return { kb: m.classList.contains('is-kb'), top: Math.round(r.top), bottom: Math.round(r.bottom),
                   h: Math.round(r.height), var: m.style.getPropertyValue('--kb'),
                   last: items.length ? Math.round(items[items.length - 1].getBoundingClientRect().bottom) : null,
                   view: 480, rows: items.length }; }""")
        ok('C2 키보드가 올라오면 시트를 위로 — top %d · 아래 끝 %d ≤ 480 · --kb %s'
           % (kb['top'], kb['bottom'], kb['var']),
           bool(mock) and kb['kb'] and kb['top'] <= 14 and kb['bottom'] <= 480 and kb['last'] <= 480 and kb['rows'] >= 2, kb)
        pg4.screenshot(path=str(SHOT / 'p390-find-keyboard.png'))

        pg4.click('#siteFindList .mf-item')
        pg4.wait_for_timeout(900)
        after = pg4.evaluate("""() => ({ hidden: document.getElementById('moreMenu').hidden,
          kb: document.getElementById('moreMenu').classList.contains('is-kb'),
          q: document.getElementById('siteFind').value, hash: location.hash })""")
        ok('C3 결과를 누르면 — 메뉴 닫힘 · 검색어 지움 · is-kb 해제 · %s' % after['hash'],
           after['hidden'] and not after['kb'] and after['q'] == '' and after['hash'] == '#live', after)

        open_more(pg4, True)
        pg4.fill('#siteFind', '달력'); pg4.wait_for_timeout(300)
        r_cal = pg4.evaluate("""() => ({ rows: [...document.querySelectorAll('#siteFindList .mf-item b')].map(b => b.textContent) })""")
        ok('C4 「달력」 — 첫 결과 「관측 일정 · 밤하늘 달력」', r_cal['rows'][:2] and r_cal['rows'][0] == '관측 일정 · 밤하늘 달력', r_cal)
        pg4.fill('#siteFind', '어두운 밤'); pg4.wait_for_timeout(300)
        r_dark = pg4.evaluate("""() => ({ rows: [...document.querySelectorAll('#siteFindList .mf-item b')].map(b => b.textContent) })""")
        ok('C4b 「어두운 밤」으로도 달력 찾기', '관측 일정 · 밤하늘 달력' in r_dark['rows'], r_dark)
        pg4.fill('#siteFind', '퀴즈'); pg4.wait_for_timeout(300)
        r_quiz = pg4.evaluate("""() => { const a = document.querySelector('#siteFindList .mf-item small'); return a ? a.textContent : ''; }""")
        ok('C5 퀴즈 문구 — 「%s」 (8문제 아님)' % r_quiz, '5~100문제' in r_quiz and '8문제' not in r_quiz, r_quiz)
        pg4.screenshot(path=str(SHOT / 'p390-find-calendar.png'))
        ok('C6 기능 찾기 콘솔 오류 0', not errs4, errs4[:3])
        ctx4.close()

        # ---------------------------------------------------------------- D 문구
        ctx5, pg5, errs5 = T.open_page(br, base, 'mobile.html', '#manual', viewport=(390, 844), mobile=True)
        pg5.wait_for_timeout(2200)
        man = pg5.evaluate("""() => {
          const h = document.querySelector('.mn-h');
          const head = [...document.querySelectorAll('.op-cat-head')].map(x => x.textContent.trim());
          const cal = [...document.querySelectorAll('.op-cat')].find(x => x.textContent.indexOf('천문 캘린더') >= 0);
          const heads = [...document.querySelectorAll('.mn-h')].map(x => x.textContent.trim());
          return { heads: heads, cats: head, calItems: cal ? cal.querySelectorAll('.op-item').length : 0,
                   calText: cal ? cal.textContent.replace(/\\s+/g, ' ').slice(0, 160) : '' };
        }""")
        ok('D1 조작 사전 — 「천문 캘린더」 2항목', man['calItems'] == 2 and any('달력 2' in h for h in man['heads']), man['heads'])
        ok('D2 달력 항목 문구 — 그날 밤 22시 · 관측 지수', '그날 밤 22시' in man['calText'] and '관측 지수' in man['calText'],
           man['calText'])
        cal_sub = pg5.evaluate("""() => (document.querySelector('#calendar .section-sub') || {}).textContent || ''""")
        ok('D3 캘린더 머리 안내에 「밤하늘 달력」', '밤하늘 달력' in cal_sub, cal_sub[:120])
        ok('D4 설명서 콘솔 오류 0', not errs5, errs5[:3])
        ctx5.close()

        # ------------------------------------------------------------ E 넘침·회귀
        for w, h, path, mob, tag in ((360, 800, 'mobile.html', True, 'p360'),
                                     (390, 844, 'mobile.html', True, 'p390'),
                                     (768, 1024, 'mobile.html', True, 't768'),
                                     (1024, 768, 'desktop.html', False, 't1024'),
                                     (1280, 800, 'desktop.html', False, 'd1280')):
            c, p, e = T.open_page(br, base, path, '#calendar', viewport=(w, h), mobile=mob)
            p.wait_for_timeout(1900)
            mm = p.evaluate("""() => {
              const g = document.getElementById('skcGrid');
              const cells = [...g.querySelectorAll('.skc-day')];
              const rows = {};
              cells.forEach(c => { const r = c.getBoundingClientRect(); rows[Math.round(r.top)] = (rows[Math.round(r.top)] || 0) + 1; });
              return { ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                cols: Math.max(...Object.values(rows)), rows: Object.keys(rows).length,
                gridW: Math.round(g.getBoundingClientRect().width),
                panelW: Math.round(document.getElementById('skyCalPanel').getBoundingClientRect().width),
                ev: document.querySelectorAll('#eventList .event-item').length,
                dday: document.querySelectorAll('#ddayRailCal .dd-card').length };
            }""")
            ok('[%s] 달력 넘침 %d · 한 줄 %d칸 · 격자 %d≤패널 %d · 일정 %d·D-Day %d'
               % (tag, mm['ov'], mm['cols'], mm['gridW'], mm['panelW'], mm['ev'], mm['dday']),
               mm['ov'] == 0 and mm['cols'] == 7 and mm['gridW'] <= mm['panelW'] and
               mm['ev'] >= 30 and mm['dday'] == 8, mm)
            ok('[%s] 콘솔 오류 0' % tag, not e, e[:2])
            if w in (360, 390, 1280):
                p.screenshot(path=str(SHOT / ('deploy-%s-calendar.png' % tag)))
            c.close()

        br.close()


run(BASE)
if _srv:
    _srv.shutdown()
print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
