#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.130 — 2026-12-11 02시 야간 대규모 업데이트

  A  판·캐시 — v3.130 · sw 2026-12-11.2 · 네 판 + 단일 파일판 · 공지사항 자료
  B  🔎 기능 찾기 — ☰ 더보기 맨 위 한 칸: 이름·설명·동의어로 화면·기능·바로 실행을 찾고,
     누르면 그 화면으로 이동 · 결과 없을 때 사용 설명서 길 · 찾는 중 목차 접힘 · 키보드
  C  공지사항 — 내부 제보 번호(#19371)·첨부 이름(IMG_…)·사용자 이름이 요점에 없음 ·
     v3.130 이 맨 위 · 카드 수가 자료 수와 같음 · 펼침·검색 회귀
  D  문구 — 조작 사전의 오래된 설명 2건(「곱라」·지도 다이얼) 수정 · 설명서 안내 한 줄
  E  넘침·콘솔 오류 (360·390·768·1280 · 더보기 + 공지사항 + 설명서)

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3130.py
  실서버: python3 tools/test_v3130.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3130')
SHOT.mkdir(parents=True, exist_ok=True)

V130 = (3, 130)


def ver_of(text):
    m = re.search(r'v(\d+)\.(\d+)', text or '')
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def open_more(pg, mob):
    """☰ 더보기 열기 — 폰은 하단 탭 「더보기」, 데스크톱은 머리말 ☰."""
    pg.click('#tabMore' if mob else '#btnMore')
    pg.wait_for_timeout(450)


def find(pg, q):
    pg.fill('#siteFind', q)
    pg.wait_for_timeout(260)
    return pg.evaluate("""() => ({
      note: document.getElementById('siteFindNote').textContent,
      rows: [...document.querySelectorAll('#siteFindList .mf-item')].map(a => ({
        t: a.querySelector('b').textContent, s: a.querySelector('small').textContent,
        act: !!a.querySelector('.mf-tag') })),
      finding: document.getElementById('moreMenu').classList.contains('is-finding'),
      listHidden: document.getElementById('siteFindList').hidden })""")


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])

        # ---------------------------------------------------------------- A 판
        src_app = (ROOT / 'app.js').read_text(encoding='utf-8')
        rel = int(re.search(r"const APP_RELEASE = '(\d+)'", src_app).group(1))
        pat = int(re.search(r"const APP_PATCH = '(\d*)'", src_app).group(1) or 0)
        app_ver = (rel // 10, (rel % 10) * 10 + pat)
        ok('A1 app.js 판 — v%d.%d (v3.130 이상)' % app_ver, app_ver >= V130, [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        swv = (re.search(r"VERSION = '([^']+)'", sw) or [None, ''])[1]
        ok('A2 sw.js 캐시 — %s (2026-12-11.2 이상)' % swv, swv >= '2026-12-11.2', swv)
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            lab = re.findall(r'PARALLAX v3\.\d+', src)
            # 단일 파일판에는 옛 안내 문구("v3.8 이상")도 함께 인라인되어 있어 가장 큰 값으로 봅니다.
            ok('A3 %s — v3.130 표기' % page, bool(lab) and max(ver_of(x) for x in lab) >= V130,
               sorted(set(lab))[-3:])
        single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
        ok('A4 단일 파일판에 기능 찾기 포함', 'window.SkyFind' in single and 'id="siteFind"' in single,
           {'skyfind': 'window.SkyFind' in single})

        src_nd = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
        ndata = json.loads(src_nd.split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
        items = ndata['items']
        ok('A5 공지사항 자료 — %d회 · 맨 위 v%s' % (len(items), items[0]['v']),
           int((items[0]['v'] or '3.0').split('.')[1]) >= 130 and len(items) >= 102, [items[0]['v'], items[0]['date']])

        # -------------------------------------------------------- B 기능 찾기
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#today', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(2400)
        open_more(pg, True)
        b0 = pg.evaluate("""() => {
          const i = document.getElementById('siteFind');
          const b = document.querySelector('#moreMenu .more-find').getBoundingClientRect();
          return { vis: !!(i && i.offsetParent), ph: i.placeholder, label: i.getAttribute('aria-label'),
                   w: Math.round(b.width), menuW: Math.round(document.getElementById('moreMenu').getBoundingClientRect().width),
                   tabExp: document.getElementById('tabMore').getAttribute('aria-expanded') };
        }""")
        ok('B1 ☰ 더보기 맨 위 「기능 찾기」 칸 — 폭 %d/%d · 탭 aria-expanded %s'
           % (b0['w'], b0['menuW'], b0['tabExp']),
           b0['vis'] and '기능 찾기' in b0['ph'] and b0['w'] <= b0['menuW'] and b0['tabExp'] == 'true', b0)
        pg.screenshot(path=str(SHOT / 'p390-more-find.png'))

        r1 = find(pg, '구름')
        names = [r['t'] for r in r1['rows']]
        ok('B2 「구름」 — %d건 · 첫 결과 「%s」' % (len(names), names[0] if names else '—'),
           len(names) >= 2 and names[0] == '오늘 밤' and '오늘 밤' in names and '관측 명소 34곳' in names
           and r1['note'].startswith(str(len(names))), r1)
        ok('B2b 찾는 중에는 목차를 접고 결과만', r1['finding'] and not r1['listHidden'], r1)

        pg.click('#siteFindList .mf-item')
        pg.wait_for_timeout(900)
        nav = pg.evaluate("""() => ({ hash: location.hash,
          view: (document.querySelector('main > section[data-view].is-active') || {}).getAttribute
            ? document.querySelector('main > section[data-view].is-active').getAttribute('data-view') : null,
          menu: document.getElementById('moreMenu').hidden,
          q: document.getElementById('siteFind').value })""")
        ok('B3 결과를 누르면 그 화면(#today)으로 · 메뉴 닫힘 · 검색어 지움',
           nav['hash'] == '#today' and nav['view'] == 'today' and nav['menu'] is True and nav['q'] == '', nav)

        open_more(pg, True)
        r2 = find(pg, '명소')
        pg.click('#siteFindList .mf-item')
        pg.wait_for_timeout(900)
        nav2 = pg.evaluate("""() => ({ hash: location.hash,
          view: document.querySelector('main > section[data-view].is-active').getAttribute('data-view'),
          sites: document.getElementById('sites').classList.contains('is-active') })""")
        ok('B4 「명소」 → 관측 명소 화면(%s)' % nav2['view'],
           nav2['hash'] == '#sites' and nav2['sites'], [r2['rows'][:2], nav2])

        open_more(pg, True)
        find(pg, '퀴즈')
        pg.keyboard.press('Enter')
        pg.wait_for_timeout(1100)
        qz = pg.evaluate("""() => { const t = document.querySelector('.cat-tab[data-cat-tab="quiz"]');
          return { hash: location.hash, tab: !!(t && t.classList.contains('is-active')),
                   panel: !document.getElementById('panelQuiz').hidden,
                   menu: document.getElementById('moreMenu').hidden }; }""")
        ok('B5 「퀴즈」 + Enter → 도감의 퀴즈 탭이 열림', qz['hash'] == '#catalog' and qz['tab']
           and qz['panel'] and qz['menu'], qz)

        open_more(pg, True)
        r3 = find(pg, 'ㄱㄴㄷ없는기능')
        link = pg.evaluate("() => { const a = document.querySelector('#siteFindNote a'); return a ? a.getAttribute('href') : null; }")
        ok('B6 없는 말 — 안내 + 사용 설명서 길', not r3['rows'] and r3['listHidden']
           and '없습니다' in r3['note'] and link == '#manual', [r3, link])

        # 동의어·영문·여러 낱말
        syn = {}
        for q in ('날씨', 'ISS', '사진', '레드'):
            syn[q] = [r['t'] for r in find(pg, q)['rows']]
        ok('B7 동의어·영문으로도 찾힘 — ' + ' · '.join('%s→%s' % (k, v[0] if v else '—') for k, v in syn.items()),
           syn['날씨'] and syn['날씨'][0] == '오늘 밤' and '위성 통과 (ISS)' in syn['ISS']
           and syn['사진'] and syn['레드'] and syn['레드'][0] == '레드라이트 모드', syn)

        # 바로 실행 — 레드라이트
        pg.evaluate("() => { document.getElementById('siteFind').value = ''; }")
        r4 = find(pg, '레드')
        pg.click('#siteFindList .mf-item')
        pg.wait_for_timeout(700)
        red = pg.evaluate("() => ({ red: document.body.classList.contains('red'), menu: document.getElementById('moreMenu').hidden })")
        ok('B8 「레드」 바로 실행 — 레드라이트 켜짐 · 메뉴 닫힘', r4['rows'] and r4['rows'][0]['act'] and red['red'] and red['menu'],
           [r4['rows'][:1], red])
        pg.screenshot(path=str(SHOT / 'p390-more-find-red.png'))
        pg.evaluate("() => document.getElementById('btnRed').click()")
        pg.wait_for_timeout(400)

        # 기능 목록 — 해시가 실제 화면·절을 가리키는지
        idx = pg.evaluate("""() => (window.SkyFind ? window.SkyFind.features.map(f => ({t: f.t, h: f.h || '', a: f.a || ''})) : [])""")
        views = pg.evaluate("() => [...document.querySelectorAll('main > section[data-view]')].map(s => s.getAttribute('data-view'))")
        bad = [f['t'] for f in idx if f['h'] and not f['h'].replace('#', '') in views
               and not pg.evaluate("(h) => !!document.getElementById(h)", f['h'].replace('#', ''))]
        ok('B9 기능 목록 %d개 — 없는 화면을 가리키는 항목 %s' % (len(idx), bad or '없음'),
           len(idx) >= 28 and not bad, bad[:5])
        ok('B9b 화면 19개가 모두 목록에 있음', len(views) >= 19 and all(
            any(f['h'] == '#' + v for f in idx) for v in views), views)
        ok('B10 폰 기능 찾기 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # 데스크톱 · 태블릿 — 넘침·위치
        for (w, h, path, mob, tag) in [(1280, 800, 'desktop.html', False, 'd1280'),
                                       (1024, 768, 'desktop.html', False, 'd1024'),
                                       (768, 1024, 'mobile.html', True, 't768'),
                                       (360, 800, 'mobile.html', True, 'p360')]:
            ctx, pg, errs = T.open_page(br, base, path, '#today', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(2300)
            open_more(pg, mob)
            find(pg, '성운')
            m = pg.evaluate("""() => {
              const menu = document.getElementById('moreMenu');
              const r = menu.getBoundingClientRect();
              const de = document.documentElement;
              const items = [...document.querySelectorAll('#siteFindList .mf-item')];
              return { ov: de.scrollWidth - de.clientWidth,
                       top: Math.round(r.top), bottom: Math.round(r.bottom), vh: innerHeight,
                       inView: r.top >= 0 && r.bottom <= innerHeight + 1,
                       rows: items.length,
                       rowOver: items.filter(a => a.getBoundingClientRect().right > r.right + 1).length,
                       hiddenGroups: [...menu.querySelectorAll(':scope > .more-group')]
                         .every(g => getComputedStyle(g).display === 'none') };
            }""")
            ok('B11 [%s] 찾기 — 결과 %d · 화면 안(%d~%d/%d) · 넘침 %d · 목차 접힘 %s'
               % (tag, m['rows'], m['top'], m['bottom'], m['vh'], m['ov'], m['hiddenGroups']),
               m['rows'] >= 1 and m['inView'] and m['ov'] == 0 and m['rowOver'] == 0
               and m['hiddenGroups'] and not errs, {'m': m, 'errs': errs[:2]})
            if tag in ('d1280', 'p360'):
                pg.screenshot(path=str(SHOT / ('%s-more-find.png' % tag)))
            ctx.close()

        # -------------------------------------------------------- C 공지사항
        for (w, h, path, mob, tag) in [(390, 844, 'mobile.html', True, 'p390'),
                                       (1280, 800, 'desktop.html', False, 'd1280'),
                                       (360, 800, 'mobile.html', True, 'p360'),
                                       (768, 1024, 'mobile.html', True, 't768')]:
            ctx, pg, errs = T.open_page(br, base, path, '#notices', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(2400)
            st = pg.evaluate("""() => {
              const cards = [...document.querySelectorAll('#ntList .nt-card')];
              const first = cards[0];
              const de = document.documentElement;
              const text = document.getElementById('ntList').textContent;
              return { cards: cards.length,
                       ver: first && first.querySelector('.nt-ver') ? first.querySelector('.nt-ver').textContent : null,
                       badge: first && first.querySelector('.nt-badge') ? first.querySelector('.nt-badge').textContent : null,
                       latest: first ? first.classList.contains('is-latest') : false,
                       ov: de.scrollWidth - de.clientWidth,
                       num: (text.match(/#\d{3,}|IMG_\d+|남현님|관리자 제보/g) || []).slice(0, 4),
                       nan: (document.body.innerText.match(/NaN|undefined|Infinity/g) || []).slice(0, 3) };
            }""")
            ok('C1 [%s] 공지사항 카드 %d장 · 맨 위 %s · 「%s」' % (tag, st['cards'], st['ver'], st['badge']),
               st['cards'] == len(items) and int((st['ver'] or 'v3.0').split('.')[1]) >= 130 and st['badge'] == '최신' and st['latest'], st)
            ok('C2 [%s] 카드 요점에 내부 번호·이름 %s · 넘침 %d · 콘솔 오류 0'
               % (tag, st['num'] or '없음', st['ov']),
               not st['num'] and st['ov'] == 0 and not st['nan'] and not errs, {'st': st, 'errs': errs[:2]})
            if tag in ('p390', 'd1280'):
                pg.screenshot(path=str(SHOT / ('%s-notices.png' % tag)))

            # 펼침 · 검색 회귀 — 「자세히」 버튼이 있는 카드를 찾아 씁니다(v3.132: 맨 위 두 장은 요점 2줄이라 버튼이 없을 수 있음)
            idx = pg.evaluate("""() => { const c = [...document.querySelectorAll('#ntList .nt-card')];
              return c.findIndex(x => x.querySelector('.nt-more')); }""")
            pg.evaluate("i => document.querySelectorAll('#ntList .nt-card')[i].click()", idx)
            pg.wait_for_timeout(350)
            o1 = pg.evaluate("""i => ({ open: document.querySelectorAll('#ntList .nt-card.is-open').length,
              pts: document.querySelectorAll('#ntList .nt-card')[i].querySelectorAll('.nt-pts li').length,
              more: document.querySelectorAll('#ntList .nt-card')[i].querySelector('.nt-more').getAttribute('aria-expanded'),
              radius: getComputedStyle(document.querySelectorAll('#ntList .nt-card')[i].querySelector('.nt-more')).borderRadius })""", idx)
            pg.evaluate("i => document.querySelectorAll('#ntList .nt-card')[i].click()", idx + 1)
            pg.wait_for_timeout(350)
            o2 = pg.evaluate("() => document.querySelectorAll('#ntList .nt-card.is-open').length")
            ok('C3 [%s] 카드 펼침(%d번째 · 요점 %d줄) · 한 번에 하나 · 「자세히」 버튼 마감 %s'
               % (tag, idx, o1['pts'], o1['radius']),
               idx >= 0 and o1['pts'] >= 3 and o1['more'] == 'true' and o1['open'] == 1 and o2 == 1
               and o1['radius'].startswith('999'), [o1, o2])
            pg.fill('#ntQuery', '기능 찾기')
            pg.wait_for_timeout(500)
            sr = pg.evaluate("""() => ({ n: document.querySelectorAll('#ntList .nt-card').length,
              first: [...document.querySelectorAll('#ntList .nt-card .nt-title')].map(e => e.textContent)[0] || '',
              stats: document.getElementById('ntStats').textContent })""")
            ok('C4 [%s] 검색 「기능 찾기」 — %d건 · 첫 결과 %s' % (tag, sr['n'], sr['first'][:24] or '—'),
               sr['n'] >= 1 and '기능 찾기' in sr['first'], sr)
            pg.screenshot(path=str(SHOT / ('%s-notices-search.png' % tag)))
            ctx.close()

        # ------------------------------------------------------------- D 문구
        src = (ROOT / 'index.html').read_text(encoding='utf-8')
        ok('D1 조작 사전 — 「곱라」 0건 · 고른 표현', '곱라' not in src and '골라 보여 줍니다' in src, '')
        ok('D2 지도 다이얼 설명 — 24시간으로 고침', '밤새 시각 이동' not in src
           and '시각 다이얼 = 하루 24시간' in src and '0시~24시' in src, '')
        ok('D3 설명서 — 기능 찾기 안내 한 줄', 'more-find' in src and 'mn-find-tip' in src
           and '☰ 더보기 맨 위 「기능 찾기」' in src, '')

        # 찾기 결과 없음 → 설명서로 (실제 이동)
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#today', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(2300)
        open_more(pg, True)
        find(pg, 'ㅁㄴㅇㄹ없음')
        pg.click('#siteFindNote a')
        pg.wait_for_timeout(900)
        mv = pg.evaluate("""() => ({ hash: location.hash,
          view: document.querySelector('main > section[data-view].is-active').getAttribute('data-view') })""")
        ok('D4 결과 없음 → 「사용 설명서」 링크가 설명서 화면으로', mv['hash'] == '#manual' and mv['view'] == 'manual', mv)
        pg.screenshot(path=str(SHOT / 'p390-find-empty.png'))

        # ---------------------------------------------- E 넘침·콘솔 (설명서·첫 화면)
        pg.evaluate("() => { document.getElementById('appVer'); window.scrollTo(0, document.querySelector('.mn-find-tip').getBoundingClientRect().top + scrollY - 120); }")
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(SHOT / 'p390-manual-tip.png'))
        ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ok('E1 설명서 — 가로 넘침 %d · 콘솔 오류 0' % ov, ov == 0 and not errs, errs[:2])
        ctx.close()

        br.close()
    if _srv:
        _srv.shutdown()


run(BASE)
print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
sys.exit(0 if all(r['ok'] for r in T.RES) else 1)
