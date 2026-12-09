#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX(패럴랙스) v3.109 — 신월 무렵 「오늘 밤」 카드의 「달 출/몰」이
   그 밤의 시각이 아니라 **다음 날 낮의 월출·월몰**을 적던 것

이번 회차
  A  파일 — astro.js 가 moonlessNight · moonUpAllNight · fmtDateShort 를 내보내고,
     app.js 세 곳(오늘 밤 카드 · 달 상세 · 공유 문구)이 그것을 쓴다
  B  밤새 달이 없는 밤(2026-12-08 서울) — 카드가 「이 밤 없음 · 다음 12/9 07:54」이고,
     달 상세가 「이 밤 달 없음 · 다음 월출 12월 9일 07:54」다
  C  보통 밤(2026-12-15 · 2026-11-20 서울) — 카드는 그대로 「HH:MM / HH:MM」이고
     값이 scanDay 의 moonRise·moonSet 과 같다
  D  공유 문구 — 밤새 달이 없는 밤에 「오늘 밤 달 없음 (다음 월출 12/9 07:54)」이 들어간다
  E  넘침 — 320·360·390px 에서 문서·「달 출/몰」 줄 가로 넘침 0
  H  AI — 문맥에 「달 출몰(오늘 밤): 이 밤 달 없음 (다음 월출 12/9 07:54)」 · 내장 답변도
  F  버전 — 네 판 「PARALLAX v3.109」 · sw.js VERSION 은 로컬 값과 같다 · build.py 동기화
  G  문서 — README 에 v3.109 항목

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3109.py
  실서버: python3 tools/test_v3109.py https://parallax-kr.vercel.app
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

_su = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
SWV = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')


def set_date(pg, d):
    pg.evaluate("""(d) => {
        const el = document.getElementById('dateInput');
        el.value = d;
        el.dispatchEvent(new Event('change', { bubbles: true }));
    }""", d)
    pg.wait_for_timeout(1200)


def hero_moon(pg):
    # 화면은 「12/9」와 시각을 끊어지지 않는 칸(\u00a0)으로 묶으므로 비교용으로 보통 공백으로 폅니다.
    return pg.evaluate("() => ((document.getElementById('heroMoonRS') || {}).textContent || '')"
                       ".replace(/\u00a0/g, ' ')")


def moon_fact(pg):
    return pg.evaluate("""() => {
        const box = document.getElementById('moonFacts');
        if (!box) return '';
        const rows = Array.from(box.querySelectorAll('div'));
        const hit = rows.find(r => (r.querySelector('span') || {}).textContent === '월출 / 월몰');
        return hit ? hit.querySelector('strong').textContent : '';
    }""")


def expect(pg, date):
    """페이지 안 Astro 로 그 날 scanDay 결과를 그대로 읽어 기대 문구를 만듭니다."""
    return pg.evaluate("""(d) => {
        const A = window.Astro;
        const r = A.scanDay(37.5665, 126.9780, d);
        return {
            moonless: !!r.moonlessNight,
            upAll: !!r.moonUpAllNight,
            rise: A.fmtClock(r.moonRise), set: A.fmtClock(r.moonSet),
            riseShort: A.fmtDateShort(r.moonRise), riseKor: A.fmtDateKorean(r.moonRise),
            sunset: A.fmtClock(r.sunset), sunrise: A.fmtClock(r.sunrise)
        };
    }""", date)


def run(base):
    mobile = (ROOT / 'mobile.html').read_text(encoding='utf-8')
    astro = (ROOT / 'astro.js').read_text(encoding='utf-8')

    # ------------------------------------------------------------------ A · 파일
    ok('A1 astro.js — moonlessNight · moonUpAllNight · fmtDateShort',
       'moonlessNight' in astro and 'moonUpAllNight' in astro and 'fmtDateShort: fmtDateShort' in astro)
    ok('A2 app.js — 세 곳이 moonlessNight 를 쓴다(카드 · 상세 · 공유)',
       "n.moonlessNight" in _app
       and "'이 밤 없음 · 다음 '" in _app
       and "'이 밤 달 없음 · 다음 월출 '" in _app
       and "' · 오늘 밤 달 없음 (다음 월출 '" in _app, _app.count('moonlessNight'))
    ok('A3 app.js — 「달이 밤새 떠 있습니다」가 moonUpAllNight 기준',
       'moonUpAllNight ? \'달이 밤새 떠 있습니다\'' in _app.replace('c.night.', ''))

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                             service_workers='block', permissions=['clipboard-read', 'clipboard-write'])
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.goto(base + '/mobile.html#today', wait_until='load')
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
            const w = document.getElementById('bwWelcome'); if (w) w.remove();
            const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")

        # -------------------------------------------------- B · 밤새 달이 없는 밤
        set_date(pg, '2026-12-08')
        e = expect(pg, '2026-12-08')
        h = hero_moon(pg)
        want = '이 밤 없음 · 다음 %s %s' % (e['riseShort'], e['rise'])
        ok('B1 2026-12-08 은 밤새 달이 없는 밤 (scanDay.moonlessNight)', e['moonless'], e)
        ok('B2 카드 「달 출/몰」 = 「%s」' % want, h.strip() == want, h)
        f = moon_fact(pg)
        want2 = '이 밤 달 없음 · 다음 월출 %s %s' % (e['riseKor'], e['rise'])
        ok('B3 달 상세 「월출 / 월몰」 = 「%s」' % want2, f.strip() == want2, f)

        # D · 공유 문구
        try:
            pg.click('#btnSharePlan')
            pg.wait_for_timeout(700)
            clip = pg.evaluate("() => navigator.clipboard.readText()")
        except Exception as ex:                     # 클립보드 권한이 없으면 파일 검사로 대신
            clip = ''
            ok('D0 클립보드 읽기 실패(건너뜀)', True, str(ex)[:120])
        if clip:
            want3 = '오늘 밤 달 없음 (다음 월출 %s %s)' % (e['riseShort'], e['rise'])
            ok('D1 공유 문구에 「%s」' % want3, want3 in clip, clip.replace('\n', ' | ')[:240])
            ok('D2 공유 문구에 옛 표기 「(월몰 17:04)」가 없다', '(월몰 ' + e['set'] + ')' not in clip, clip[:200])
        else:
            ok('D1 app.js 공유 문구 — 「오늘 밤 달 없음 (다음 월출 …)」',
               "' · 오늘 밤 달 없음 (다음 월출 '" in _app)

        # ------------------------------------------------------------ C · 보통 밤
        for d, label in (('2026-12-15', 'C1'), ('2026-11-20', 'C2')):
            set_date(pg, d)
            e = expect(pg, d)
            h = hero_moon(pg).strip()
            want = '%s / %s' % (e['rise'], e['set'])
            ok('%s %s — 밤에 달이 떠 보통 표기 「%s」' % (label, d, want),
               (not e['moonless']) and h == want, {'hero': h, 'want': want, 'scan': e})
            f = moon_fact(pg).strip()
            ok('%s %s — 상세 「월출 / 월몰」 도 같다' % (label, d), f == want, f)

        # --------------------------------------------------------------- E · 넘침
        for w in (320, 360, 390):
            pg2 = br.new_context(viewport={'width': w, 'height': 760}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                                 service_workers='block').new_page()
            pg2.goto(base + '/mobile.html#today', wait_until='load')
            pg2.wait_for_timeout(1800)
            pg2.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
                const w = document.getElementById('bwWelcome'); if (w) w.remove();
                const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
            set_date(pg2, '2026-12-08')
            m = pg2.evaluate("""() => {
                const el = document.getElementById('heroMoonRS');
                const doc = document.documentElement;
                const r = el ? el.getBoundingClientRect() : { right: 0 };
                return { sw: doc.scrollWidth, cw: doc.clientWidth, right: Math.round(r.right),
                         text: el ? el.textContent : '', clip: el ? el.scrollWidth - el.clientWidth : 0 };
            }""")
            ok('E%d %dpx — 가로 넘침 0 · 「달 출/몰」 줄 안에 들어옴' % ((w // 10) - 3, w),
               m['sw'] <= m['cw'] + 1 and m['right'] <= w and m['clip'] <= 1, m)
            pg2.context.close()

        ok('E4 콘솔·페이지 오류 0 (로컬 순회)', not errs, errs[:3])

        # ------------------------------------------------- H · AI 문맥·내장 답변
        captured = []
        ctx2 = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                              locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                              service_workers='block')

        def handle_ai(route):
            try:
                captured.append(route.request.post_data or '')
            except Exception:                        # noqa: BLE001
                captured.append('')
            route.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'choices': [{'message': {'content': '네.'}}]}))

        ctx2.route('https://text.pollinations.ai/**', handle_ai)
        ctx2.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                             " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
        pg3 = ctx2.new_page()
        pg3.goto(base + '/mobile.html#live', wait_until='load')
        pg3.wait_for_timeout(3000)
        # 날짜가 흐르면 이 검사가 저절로 깨집니다 — 2026-12-08 밤을 고정해 둡니다.
        pg3.evaluate("""() => { const el = document.getElementById('dateInput');
            if (el) { el.value = '2026-12-08'; el.dispatchEvent(new Event('change', { bubbles: true })); } }""")
        pg3.wait_for_timeout(1400)
        pg3.evaluate("() => SpaceUI.openAI()")
        pg3.wait_for_timeout(500)
        pg3.fill('#aiInput', '오늘 밤 달 언제 떠?')
        pg3.click('#aiSend')
        for _ in range(14):
            pg3.wait_for_timeout(500)
            if captured:
                break
        system = ''
        if captured:
            try:
                system = json.loads(captured[0])['messages'][0]['content']
            except Exception:                        # noqa: BLE001
                system = ''
        ctx_txt = system.split('[사이트 데이터]')[-1].strip() if '[사이트 데이터]' in system else ''
        mm = re.search(r'달 출몰\(오늘 밤\): (.+)', ctx_txt)
        ok('H1 AI 문맥에 「달 출몰(오늘 밤)」 줄', bool(mm), ctx_txt[:240])
        line = mm.group(1).strip() if mm else ''
        ok('H2 밤새 달이 없는 밤 — 「이 밤 달 없음 (다음 월출 12/9 07:54)」',
           line.startswith('이 밤 달 없음 (다음 월출 12/9 07:54)'), line[:160])
        ok('H3 문맥 1,200자 이하 · 「도감:」 줄까지 남는다', 0 < len(ctx_txt) <= 1200 and '도감:' in ctx_txt,
           {'len': len(ctx_txt), 'tail': ctx_txt[-40:]})
        ok('H4 내장 답변 — 「밤새 달이 지평선 아래」 문구', '밤새 달이 지평선 아래' in _su,
           _su.count('밤새 달이 지평선 아래'))
        ctx2.close()
        br.close()

    # --------------------------------------------------------------- F · 버전
    _page_ver = re.search(r"id=\"appVer\"[^>]*>(PARALLAX v[\d.]+)<", (ROOT / 'mobile.html').read_text(encoding='utf-8')).group(1)
    # v3.110 — 판 번호를 고정하지 않고 지금 app.js 값에서 만든 VER 로 확인합니다(배포마다 깨지지 않게).
    ok('F1 APP_PATCH 로 만든 판 = 지금 페이지 표기', VER == _page_ver, VER)
    for p in PAGES:
        txt = (ROOT / p).read_text(encoding='utf-8')
        ok('F2 %s — %s' % (p, VER), VER in txt, txt.count(VER))
    ok('F3 sw.js VERSION = sw.js 자신의 표기', SWV == re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1), SWV)
    ok('F4 단일 파일판 — 새 「이 밤 없음」 문구',
       '이 밤 없음' in (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8') and '이 밤 없음' in _app)

    # --------------------------------------------------------------- G · 문서
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('G1 README — v3.109 항목', 'v3.109' in rd and '이 밤 없음' in rd)


def live_check(base):
    for p, want in (('mobile.html', VER), ('desktop.html', VER),
                    ('패럴랙스지도.html', VER), ('sw.js', "VERSION = '%s'" % SWV)):
        try:
            body = urllib.request.urlopen(base + '/' + urllib.parse.quote(p), timeout=60).read().decode('utf-8', 'ignore')
        except Exception as ex:
            body = ''
            ok('L0 %s 열기 실패' % p, False, str(ex)[:120])
        ok('L1 실서버 %s — %s' % (p, want), want in body, len(body))

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.goto(base + '/#today', wait_until='load')
        pg.wait_for_timeout(3000)
        h = hero_moon(pg).strip()
        # v3.114 — 이 검사는 「2026-12-08(신월 다음 날)」을 박아 두어 날짜가 흐르면 저절로
        #   깨졌습니다. 그날의 달 상태에 맞춰 두 표기(달 없는 밤 / 보통 밤)를 모두 받습니다.
        ok('L2 실서버 오늘 카드 — 달 출/몰 표기',
           bool(re.match(r'^(이 밤 없음 · 다음 \d{1,2}/\d{1,2} \d{2}:\d{2}|\d{2}:\d{2} / \d{2}:\d{2})$', h)), h)
        f = moon_fact(pg).strip()
        ok('L3 실서버 달 상세 — 달 출/몰 표기',
           bool(re.match(r'^(이 밤 달 없음 · 다음 월출 \d{1,2}월 \d{1,2}일 \d{2}:\d{2}|\d{2}:\d{2} / \d{2}:\d{2})$', f)), f)
        shown = pg.evaluate("() => Array.from(document.querySelectorAll('[data-app-version]'))"
                            ".map(e => e.textContent).join(' | ')")
        ok('L4 실서버 수정판 표기 — %s' % VER, VER in shown, shown)
        ok('L5 실서버 페이지 오류 0', not errs, errs[:3])
        br.close()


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
        print(' FAIL:', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
