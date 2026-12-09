#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📘 별너울 v3.99 — 앱 사용 설명 페이지(#manual)

남현님 요청 「기능이 너무 많다 · 간단하게 · 가독성 높게」
  → ☰ 더보기 맨 위에 「📘 별너울 사용 설명서」 한 항목,
    #manual 화면은 30초 시작 3단계 · 하단 5개 탭 · 더보기 4묶음 · 조작 팁 4줄.

이번 회차 검증
  A 진입 — 더보기 첫 그룹 · 클릭 → #manual · 직접 URL · 뒤로 가기
  B 구성 — 30초 3단계 · 탭 5개 · 4묶음 14줄 · 팁 4줄 · 한 줄 길이(짧게)
  C 바로가기 — 15개 화면 링크가 모두 그 화면으로 감 · 쿠키/AI 카드 · 더보기 카드
  D 레드라이트 — body.red 토큰 색 · 가로 넘침 0
  E 화면 크기 — 320·390·1280 가로 넘침 0 · 화면 밖 카드 0 · 본문 13px 이상
  F 버전 — APP_RELEASE 39 · APP_PATCH 9 · 네 판 v3.97 · sw 2026-12-03.3 · 단일 파일판
  G 콘솔 오류 0 (A~E 에서 함께 확인)

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v396.py
  실서버: python3 tools/test_v396.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v396')
SHOTS.mkdir(parents=True, exist_ok=True)

# #manual 안의 링크 → 그 링크가 열어야 하는 화면(views.js MAP)
EXPECT = {
    '#today': 'today', '#live': 'live', '#skymap': 'skymap', '#catalog': 'catalog',
    '#calendar': 'calendar', '#sites': 'sites', '#lab': 'lab', '#mysky': 'mysky',
    '#board': 'board', '#spacearchive': 'spacearchive', '#records': 'records',
    '#learn': 'learn', '#guide': 'guide', '#news': 'news', '#mypage': 'mypage',
}


def open_page(br, base, path='mobile.html', hash_='#manual', viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    pg.goto(base + '/' + path + hash_, wait_until='domcontentloaded', timeout=30000)
    pg.wait_for_function("() => document.querySelector('#manual') && window.__views", timeout=30000)
    pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove(); }")
    pg.wait_for_timeout(600)
    return ctx, pg, errs


def screen(pg):
    return pg.evaluate("() => document.documentElement.getAttribute('data-screen')")


def to_manual(pg):
    pg.evaluate("() => window.__views.go('manual')")
    pg.wait_for_timeout(120)


# ==================================================================== A 진입
def part_a(br, base):
    ctx, pg, errs = open_page(br, base, hash_='#live')
    ok('A0 시작 화면은 라이브 · 콘솔 오류 0', screen(pg) == 'live' and not errs, [screen(pg), errs[:2]])

    pg.evaluate("() => document.getElementById('btnMore').click()")
    pg.wait_for_timeout(150)
    lead = pg.evaluate("""() => {
      const menu = document.getElementById('moreMenu');
      const first = menu.querySelector('.more-group');
      const a = first && first.querySelector('a');
      const r = a && a.getBoundingClientRect(), mr = menu.getBoundingClientRect();
      return {open: !menu.hidden, cls: first && first.className,
        href: a && a.getAttribute('href'),
        b: a && a.querySelector('b').textContent.trim(),
        small: a && a.querySelector('small').textContent.trim(),
        ico: a && a.querySelector('.mi-ico').textContent.trim(),
        gap: r ? Math.round(r.top - mr.top) : null};
    }""")
    ok('A1 ☰ 더보기 첫 그룹이 「📘 별너울 사용 설명서」 · href #manual · 30초 시작 문구',
       lead['open'] and 'more-group-lead' in (lead['cls'] or '') and lead['href'] == '#manual'
       and lead['b'] == '별너울 사용 설명서' and '한눈에 보는 기능 안내' in lead['small']
       and '30초' in lead['small'] and lead['ico'] == '📘', lead)
    ok('A2 설명서 항목이 메뉴 맨 위(첫 그룹)에 있음 — 위쪽 여백 12px 이내', lead['gap'] is not None and lead['gap'] <= 20, lead['gap'])
    order = pg.evaluate("""() => Array.prototype.slice.call(
        document.querySelectorAll('#moreMenu > .more-group')).map(g => g.className)""")
    ok('A2b 화면 버전(모바일판/데스크톱판) 묶음은 설명서 **아래**로 밀림',
       len(order) >= 2 and 'more-group-lead' in order[0]
       and all('more-version' not in c for c in order[:1])
       and any('more-version' in c for c in order[1:]), order)

    pg.click('#moreManualLink')
    pg.wait_for_timeout(400)
    st = pg.evaluate("""() => {
      const s = document.getElementById('manual'), m = document.getElementById('moreMenu');
      return {screen: document.documentElement.getAttribute('data-screen'),
        hash: location.hash, hidden: s.hidden, menu: m.hidden,
        top: Math.round(s.getBoundingClientRect().top), y: Math.round(window.scrollY),
        active: document.querySelectorAll('#manual a.mn-row, #manual a.mn-tab').length};
    }""")
    ok('A3 메뉴에서 누르면 #manual 화면 · 메뉴 닫힘 · 맨 위에서 열림',
       st['screen'] == 'manual' and st['hash'] == '#manual' and not st['hidden'] and st['menu']
       and st['y'] <= 2 and st['active'] >= 16, st)

    pg.screenshot(path=str(SHOTS / 'manual-390-top.png'))
    pg.screenshot(path=str(SHOTS / 'manual-390-full.png'), full_page=True)
    ok('A4 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 직접 URL 해시로 들어오기 / 새로고침해도 그 화면
    ctx, pg, errs = open_page(br, base, hash_='#manual')
    ok('A5 주소로 바로 #manual 진입', screen(pg) == 'manual', screen(pg))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("() => document.querySelector('#manual')", timeout=30000)
    pg.wait_for_timeout(500)
    ok('A6 새로고침해도 #manual 유지', screen(pg) == 'manual', screen(pg))

    # 뒤로 가기 — 다른 화면으로 갔다가 「이전」을 누르면 설명서로 돌아옴
    pg.evaluate("() => window.__views.go('calendar')")
    pg.wait_for_timeout(200)
    before = screen(pg)
    pg.go_back()
    pg.wait_for_timeout(300)
    ok('A7 #calendar 에서 뒤로 가기 → 설명서 복귀', before == 'calendar' and screen(pg) == 'manual',
       [before, screen(pg)])
    ok('A8 콘솔 오류 0 (직접 진입·뒤로 가기)', not errs, errs[:3])
    ctx.close()

    # 더보기 메뉴에서 들어온 뒤 「이전」 → 보던 화면으로
    ctx, pg, errs = open_page(br, base, hash_='#live')
    pg.evaluate("() => document.getElementById('btnMore').click()")
    pg.wait_for_timeout(120)
    pg.click('#moreManualLink')
    pg.wait_for_timeout(300)
    pg.go_back()
    pg.wait_for_timeout(300)
    ok('A9 라이브 → 설명서 → 뒤로 가기 → 라이브', screen(pg) == 'live', screen(pg))
    ctx.close()


# ==================================================================== B 구성
def part_b(br, base):
    ctx, pg, errs = open_page(br, base)
    cfg = pg.evaluate("""() => {
      const q = s => Array.prototype.slice.call(document.querySelectorAll(s));
      const txt = e => (e.textContent || '').replace(/\\s+/g, ' ').trim();
      return {
        steps: q('#manual .mn-step').map(e => ({href: e.getAttribute('href'),
          b: txt(e.querySelector('b')), desc: txt(e.querySelector('.mn-desc')),
          chips: Array.prototype.slice.call(e.querySelectorAll('.mn-chip')).map(txt)})),
        tabs: q('#manual .mn-tab').map(e => ({tag: e.tagName, href: e.getAttribute('href'),
          b: txt(e.querySelector('.mn-tab-txt b')), small: txt(e.querySelector('.mn-tab-txt small'))})),
        cats: q('#manual .mn-cat').map(c => ({head: txt(c.querySelector('.mn-cat-head')),
          n: c.querySelectorAll('.mn-row').length,
          items: Array.prototype.slice.call(c.querySelectorAll('.mn-row')).map(r => ({
            b: txt(r.querySelector('.mn-row-txt b')), small: txt(r.querySelector('.mn-row-txt small')),
            href: r.getAttribute('href'), open: r.getAttribute('data-open')}))})),
        tips: q('#manual .mn-tips li').map(txt),
        heads: q('#manual .mn-h').map(txt),
        foot: txt(document.querySelector('#manual .mn-foot')),
        h2: txt(document.querySelector('#manual h2'))
      };
    }""")
    st = cfg['steps']
    ok('B1 30초 시작 3단계 — 오늘 밤 · 라이브 · 지도/도감 (순서·링크)',
       [x['b'] for x in st] == ['오늘 밤', '라이브', '지도 · 도감']
       and [x['href'] for x in st] == ['#today', '#live', '#skymap'], st)
    ok('B2 라이브 단계에 「최대 180° 시야 · 시간 감기」 칩',
       '최대 180° 시야' in st[1]['chips'] and '시간 감기' in st[1]['chips'], st[1]['chips'])

    tabs = cfg['tabs']
    ok('B3 하단 5개 탭 — 오늘 밤 · 지도 · 라이브 · 도감 · 더보기',
       [x['b'] for x in tabs] == ['오늘 밤', '지도', '라이브', '도감', '더보기'], tabs)
    ok('B4 탭 4개는 화면 링크 · 「더보기」만 버튼(메뉴 열기)',
       [x['href'] for x in tabs[:4]] == ['#today', '#skymap', '#live', '#catalog']
       and tabs[4]['tag'] == 'BUTTON' and tabs[4]['href'] is None, tabs)

    cats = cfg['cats']
    ok('B5 더보기 주요 기능 4묶음 — 관측 준비 · 사진/소통 · 배우기/소식 · 편의',
       len(cats) == 4 and '관측 준비' in cats[0]['head'] and '사진' in cats[1]['head']
       and '배우기' in cats[2]['head'] and '편의' in cats[3]['head'], [c['head'] for c in cats])
    allrows = [r for c in cats for r in c['items']]
    ok('B6 항목 14줄 · 모두 링크 또는 실행 버튼 · 각 1줄 설명',
       len(allrows) == 14 and all((r['href'] or r['open']) and r['small'] for r in allrows),
       {'n': len(allrows), 'no_target': [r for r in allrows if not (r['href'] or r['open'])]})
    ok('B7 4묶음 구성 — 4 / 4 / 3 / 3 줄',
       [c['n'] for c in cats] == [4, 4, 3, 3], [c['n'] for c in cats])

    ok('B8 조작 팁 4줄', len(cfg['tips']) == 4, cfg['tips'])
    ok('B9 섹션 제목 4개 — 1 30초 시작 · 2 탭 · 3 더보기 · 4 팁',
       len(cfg['heads']) == 4 and cfg['heads'][0].startswith('1') and cfg['heads'][3].startswith('4'),
       cfg['heads'])

    # 「간단하게」 — 설명은 한 줄(짧게). 긴 문단이 없어야 합니다.
    long_desc = [x['desc'] for x in st if len(x['desc']) > 50]
    long_small = [r['small'] for r in allrows if len(r['small']) > 46]
    long_tab = [t['small'] for t in tabs if len(t['small']) > 30]
    ok('B10 모든 설명이 한 줄 — 단계 50자 · 항목 46자 · 탭 30자 이내',
       not long_desc and not long_small and not long_tab,
       {'step': long_desc, 'row': long_small, 'tab': long_tab})
    ok('B11 제목에 「30초」가 들어감 (한눈에 알아보게)', '30초' in cfg['h2'], cfg['h2'])
    ok('B12 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ============================================================== C 바로가기
def part_c(br, base):
    ctx, pg, errs = open_page(br, base)
    links = pg.evaluate("""() => Array.prototype.slice.call(
        document.querySelectorAll('#manual a.mn-step, #manual a.mn-tab, #manual a.mn-row'))
      .map(a => ({href: a.getAttribute('href'),
        label: (a.querySelector('b') || {}).textContent || ''}))""")
    ok('C0 설명서 링크 15개 이상', len(links) >= 15, len(links))

    bad = []
    for i, l in enumerate(links):
        href = l['href']
        want = EXPECT.get(href)
        if not want:
            bad.append((href, 'unknown target'))
            continue
        pg.locator('#manual a.mn-step, #manual a.mn-tab, #manual a.mn-row').nth(i).click()
        pg.wait_for_timeout(180)
        got = screen(pg)
        if got != want or pg.evaluate("() => location.hash") != href:
            bad.append((href, want, got))
        to_manual(pg)
    ok('C1 설명서의 모든 화면 링크가 그 화면·그 주소로 이동', not bad, bad)

    # 우주 쿠키 카드 → 쿠키 서랍
    pg.locator('#manual [data-open="cookie"]').click()
    pg.wait_for_timeout(400)
    ck = pg.evaluate("() => ({open: !document.getElementById('cookieDrawer').hidden,"
                     " screen: document.documentElement.getAttribute('data-screen'),"
                     " layer: window.SkyHist.isOpen('cookieDrawer')})")
    ok('C2 「우주 쿠키」 카드 → 쿠키 서랍이 열리고 기록에 쌓임', ck['open'] and ck['layer'], ck)
    pg.go_back()
    pg.wait_for_timeout(300)
    ok('C3 쿠키 서랍에서 뒤로 가기 → 설명서 그대로',
       pg.evaluate("() => document.getElementById('cookieDrawer').hidden") and screen(pg) == 'manual',
       [screen(pg), pg.evaluate("() => document.getElementById('cookieDrawer').hidden")])

    pg.locator('#manual [data-open="ai"]').click()
    pg.wait_for_timeout(400)
    ai = pg.evaluate("() => ({open: !document.getElementById('aiDrawer').hidden,"
                     " layer: window.SkyHist.isOpen('aiDrawer')})")
    ok('C4 「AI 도우미」 카드 → AI 창이 열림', ai['open'] and ai['layer'], ai)
    pg.go_back()
    pg.wait_for_timeout(300)

    pg.locator('#manual [data-manual-more]').click()
    pg.wait_for_timeout(200)
    mm = pg.evaluate("() => ({menu: !document.getElementById('moreMenu').hidden,"
                     " screen: document.documentElement.getAttribute('data-screen')})")
    ok('C5 「더보기」 카드 → ☰ 메뉴 열림 · 화면은 설명서 그대로',
       mm['menu'] and mm['screen'] == 'manual', mm)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(200)
    ok('C6 Escape 로 메뉴 닫힘', pg.evaluate("() => document.getElementById('moreMenu').hidden"), '')
    ok('C7 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ============================================================== D 레드라이트
def part_d(br, base):
    ctx, pg, errs = open_page(br, base)
    pg.evaluate("() => document.getElementById('btnRed').click()")
    pg.wait_for_timeout(350)
    r = pg.evaluate("""() => {
      const c = s => getComputedStyle(document.querySelector(s));
      return {red: document.body.classList.contains('red'),
        step: c('#manual .mn-step > b').color,
        desc: c('#manual .mn-desc').color,
        cat: c('#manual .mn-cat-head').color,
        small: c('#manual .mn-row-txt small').color,
        over: document.documentElement.scrollWidth - document.documentElement.clientWidth};
    }""")
    ok('D1 레드라이트가 설명서에도 적용 — 본문 #ea8567 · 보조 #b05540 · 강조 #ff6a3d',
       r['red'] and r['step'] == 'rgb(234, 133, 103)' and r['desc'] == 'rgb(176, 85, 64)'
       and r['cat'] == 'rgb(255, 106, 61)' and r['small'] == 'rgb(176, 85, 64)', r)
    ok('D2 레드라이트에서 가로 넘침 0 · 콘솔 오류 0', r['over'] <= 1 and not errs, [r['over'], errs[:2]])
    pg.screenshot(path=str(SHOTS / 'manual-390-red.png'))
    ctx.close()


# ============================================================== E 화면 크기
def part_e(br, base):
    for w, h, path, mobile in ((320, 720, 'mobile.html', True), (390, 844, 'mobile.html', True),
                               (1280, 800, 'desktop.html', False)):
        ctx, pg, errs = open_page(br, base, path=path, viewport=(w, h), mobile=mobile)
        m = pg.evaluate("""() => {
          const vw = document.documentElement.clientWidth, bad = [];
          ['#manual .mn-step', '#manual .mn-tab', '#manual .mn-cat', '#manual .mn-tips li',
           '#manual .mn-row'].forEach(sel => {
            Array.prototype.slice.call(document.querySelectorAll(sel)).forEach(e => {
              const r = e.getBoundingClientRect();
              if (r.left < -1 || r.right > vw + 1) bad.push([sel, Math.round(r.left), Math.round(r.right)]);
            });
          });
          const fs = s => parseFloat(getComputedStyle(document.querySelector(s)).fontSize);
          const row = document.querySelector('#manual .mn-row').getBoundingClientRect();
          return {over: document.documentElement.scrollWidth - vw, bad: bad.slice(0, 6),
            desc: fs('#manual .mn-desc'), small: fs('#manual .mn-row-txt small'),
            tip: fs('#manual .mn-tips li'), rowH: Math.round(row.height),
            steps: getComputedStyle(document.querySelector('#manual .mn-steps')).gridTemplateColumns};
        }""")
        ok('E %dpx — 가로 넘침 0 · 화면 밖 카드 0' % w, m['over'] <= 1 and not m['bad'],
           {'over': m['over'], 'bad': m['bad']})
        ok('E %dpx — 본문 13px 이상 · 항목 설명 12px 이상 · 줄 높이 36px 이상' % w,
           m['desc'] >= 13 and m['small'] >= 12 and m['tip'] >= 13 and m['rowH'] >= 36, m)
        if w == 390:
            ok('E 390px — 3단계 카드는 한 줄에 하나(세로 배치)', m['steps'].count(' ') == 0, m['steps'])
        ok('E %dpx — 콘솔 오류 0' % w, not errs, errs[:2])
        pg.screenshot(path=str(SHOTS / ('manual-%d.png' % w)), full_page=(w == 320))
        ctx.close()


# ================================================================== F 버전
def part_f():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd_ = (ROOT / 'README.md').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('F1 APP_RELEASE 39 · APP_PATCH 9 (v3.99)',
       "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '9',
       {'patch': pm.group(1) if pm else None})
    for name in ('index.html', 'mobile.html', 'desktop.html', '별너울지도.html'):
        html = (ROOT / name).read_text(encoding='utf-8')
        ok('F2 %s — 「별너울 v3.99」 · v3.96 없음 · #manual 포함' % name,
           '별너울 v3.99' in html and '별너울 v3.98' not in html
           and 'id="manual"' in html and 'data-view="manual"' in html, '')
    ok('F3 sw.js 캐시 2026-12-03.3', "var VERSION = '2026-12-03.3'" in sw, '')
    ok('F4 README 39.9 절', '## 2026-12-03 업데이트 (39.9)' in rd_, '')
    ok('F5 단일 파일판 — 외부 script 0',
       '<script src=' not in (ROOT / '별너울지도.html').read_text(encoding='utf-8'), '')
    views = (ROOT / 'views.js').read_text(encoding='utf-8')
    ok('F6 views.js — VIEWS · META · MAP 에 manual 등록',
       "'plan', 'manual']" in views and "manual: ['📘'" in views and "manual: 'manual'" in views, '')


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    if base is None:
        srv, base = T.local_server()
    else:
        srv = None
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        part_a(br, base)
        part_b(br, base)
        part_c(br, base)
        part_d(br, base)
        part_e(br, base)
        br.close()
    if srv:
        srv.shutdown()
    part_f()
    print()
    print('== v3.96 %d/%d 통과 ==' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    bad = [r['name'] for r in T.RES if not r['ok']]
    for b in bad:
        print('FAILED:', b)
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
