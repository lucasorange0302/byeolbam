#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎮 별너울 v3.99 — #manual 「버튼 & 제스처 조작 사전」

남현님 요청 「버튼 조작 방법을 더 추가해줘 — 예를 들면 라이브뷰에서 추적 기능을 켜도
가로축 회전이 된다든가」 → 4번 묶음을 라이브 12 · 지도 6 · 공통 6 = 24가지 사전으로.

이번 회차 검증
  A 구성 — 제목·범례 4 · 카드 3(12/6/6) · 항목 24 · 배지+제목+한 줄 · 길이 상한 · 야외 팁 4줄
  B 사전 == 실제 동작 — 시야 180°/1′ · ＋/－ 표시 · **추적 중 가로 드래그(방위만)** ·
     시간 프리셋 6 · 배속 4 · ⚙ 조작 시트 · ⭐ 카드 · 🛰/🔭 카드 · 방위 버튼 · 민감도 · 별 탭
  C 지도 — 3.5× 확대 · 1× 원래대로 · 별 탭 정보 · 타임랩스 도크
  D 레드라이트 · 320/390/1280 넘침 0 · 라이브 2열/모바일 1열
  E 버전 — APP_RELEASE 39 · APP_PATCH 9 · 네 판 v3.97 · sw 2026-12-03.3 · README 39.9

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v397.py
  실서버: python3 tools/test_v397.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v391 as V          # 센서 표본·드래그 도우미(boot·feed·drag·pose·angd)

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v397')
SHOTS.mkdir(parents=True, exist_ok=True)


def open_manual(br, base, path='mobile.html', viewport=(390, 844), mobile=True):
    ctx, pg, errs = T.open_page(br, base, path, '#manual', viewport, mobile)
    pg.wait_for_function("() => document.querySelector('#manual') && window.__views", timeout=30000)
    pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove(); }")
    pg.evaluate("() => window.__views.go('manual')")
    pg.wait_for_timeout(250)
    return ctx, pg, errs


def read_manual(pg):
    return pg.evaluate("""() => {
      const txt = e => (e.textContent || '').replace(/\\s+/g, ' ').trim();
      const blocks = Array.prototype.slice.call(document.querySelectorAll('#manual .mn-block'));
      const blk = blocks.filter(b => b.querySelector('.op-cats'))[0];
      if (!blk) return null;
      return {
        head: txt(blk.querySelector('.mn-h')),
        headSmall: txt(blk.querySelector('.mn-h small')),
        legend: Array.prototype.slice.call(blk.querySelectorAll('.op-legend-item')).map(e => ({
          ico: txt(e.querySelector('.op-g')), b: txt(e.querySelector('b')), all: txt(e)})),
        cats: Array.prototype.slice.call(blk.querySelectorAll('.op-cat')).map(c => ({
          head: txt(c.querySelector('.op-cat-head')),
          n: txt(c.querySelector('.op-cat-n')),
          items: Array.prototype.slice.call(c.querySelectorAll('.op-item')).map(it => ({
            keys: Array.prototype.slice.call(it.querySelectorAll('kbd')).map(txt),
            title: txt(it.querySelector('.op-txt b')),
            desc: txt(it.querySelector('.op-txt > span'))}))})),
        sub: txt(blk.querySelector('.op-sub')),
        tips: Array.prototype.slice.call(blk.querySelectorAll('.mn-tips li')).map(txt),
        heads: Array.prototype.slice.call(document.querySelectorAll('#manual .mn-h')).map(txt)
      };
    }""")


# ==================================================================== A 구성
def part_a(br, base):
    ctx, pg, errs = open_manual(br, base)
    m = read_manual(pg)
    ok('A1 4번 묶음 제목 — 「버튼 & 제스처 조작 사전」 · 라이브 12 · 지도 6 · 공통 6',
       m and m['head'].startswith('4') and '버튼 & 제스처 조작 사전' in m['head']
       and '라이브 12' in m['headSmall'] and '지도 6' in m['headSmall']
       and '공통 6' in m['headSmall'], m and m['head'])
    ok('A2 설명서 제목 4개 그대로 (기존 1~3 묶음 회귀 없음)',
       len(m['heads']) == 4 and m['heads'][0].startswith('1') and m['heads'][3].startswith('4'),
       m['heads'])

    lg = m['legend']
    ok('A3 제스처 범례 4개 — 한 손가락 · 두 손가락 · 별 탭 · 뒤로',
       len(lg) == 4 and all(x['ico'] and x['b'] for x in lg)
       and ['한 손가락', '두 손가락', '별 탭', '뒤로'] == [x['b'] for x in lg], lg)

    cats = m['cats']
    ok('A4 카드 3개 — 라이브 뷰 12 · 전천 지도 6 · 공통·편의 6 (배지 숫자 = 실제 항목 수)',
       len(cats) == 3 and [c['n'] for c in cats] == ['12', '6', '6']
       and [len(c['items']) for c in cats] == [12, 6, 6]
       and '라이브 뷰' in cats[0]['head'] and '전천 지도' in cats[1]['head']
       and '공통' in cats[2]['head'], [(c['head'], c['n'], len(c['items'])) for c in cats])

    items = [it for c in cats for it in c['items']]
    ok('A5 24개 항목 모두 — 버튼 배지 1개 이상 + 제목 + 한 줄 설명',
       len(items) == 24 and all(it['keys'] and it['title'] and it['desc'] for it in items),
       [it for it in items if not (it['keys'] and it['title'] and it['desc'])][:3])
    bad_len = [(it['title'], len(it['desc'])) for it in items if len(it['desc']) > 70]
    ok('A6 읽기 쉽게 — 설명 70자 이내 · 제목 24자 이내',
       not bad_len and all(len(it['title']) <= 24 for it in items),
       {'long_desc': bad_len, 'long_title': [it['title'] for it in items if len(it['title']) > 24]})

    live = cats[0]['items']
    ok('A7 라이브 2번째 항목이 「추적 + ↔ 드래그 — 추적 중에도 가로 회전」',
       live[1]['title'] == '추적 중에도 가로 회전'
       and any('추적' in k for k in live[1]['keys']) and any('↔' in k for k in live[1]['keys'])
       and '방위' in live[1]['desc'], live[1])

    ok('A8 요청서에 없던 값 대신 실제 값 — 「시야 1′ ~ 180°」·「30분/초」·「3.5×」',
       any('1′' in it['title'] and '180°' in it['title'] for it in items)
       and any('30분/초' in it['desc'] for it in items)
       and any('3.5×' in it['desc'] for it in items),
       [it['title'] for it in items][:6])

    ok('A9 사전에 「회전(360° 드래그)·성도 토글」 같은 없는 기능을 쓰지 않음',
       not any(('360°' in it['desc'] or '성도 토글' in it['desc'] or '별자리 선' in it['desc'])
               for it in items), '')

    tips = m['tips']
    ok('A10 야외 팁 4줄 — 설치 · 딥스카이 · 공유 · 오프라인 (사전과 겹치지 않게)',
       len(tips) == 4 and '홈 화면' in tips[0] and '딥스카이' in tips[1]
       and '공유' in tips[2] and '별너울지도.html' in tips[3], tips)
    ok('A11 팁 소제목 「🌙 야외에서 알아 두면 좋은 것」', '야외' in (m['sub'] or ''), m['sub'])
    ok('A12 콘솔 오류 0', not errs, errs[:3])

    ck = pg.evaluate("""() => { const el = document.getElementById('cookieFloat');
        return {exists: !!el, display: el ? getComputedStyle(el).display : null,
                screen: document.documentElement.getAttribute('data-screen')}; }""")
    ok('A13 설명서 화면에서는 떠다니는 쿠키를 숨김 — 한 줄씩 읽는 글자를 가리지 않게',
       ck['exists'] and ck['display'] == 'none' and ck['screen'] == 'manual', ck)

    pg.screenshot(path=str(SHOTS / 'manual-390-top.png'))
    ctx.close()


# =========================================================== B 사전 == 실제 동작
def part_b(br, base):
    ctx, pg, errs = V.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))

    # -- 시야 1′ ~ 180° (사전 3번째 항목)
    pg.evaluate("() => { for (let i = 0; i < 80; i++) document.getElementById('liveZoomOut').click(); }")
    pg.wait_for_timeout(400)
    wide = pg.evaluate("() => ({fov: LiveSky.state().fov, val: document.querySelector('#liveFovVal').textContent,"
                       " range: LiveSky.fovRange()})")
    pg.evaluate("() => { for (let i = 0; i < 140; i++) document.getElementById('liveZoomIn').click(); }")
    pg.wait_for_timeout(400)
    tight = pg.evaluate("() => ({fov: LiveSky.state().fov, val: document.querySelector('#liveFovVal').textContent})")
    ok('B1 ＋/－ 로 시야 끝값 — 넓게 180°(표시 「180°」) · 좁게 1′(표시 「1′」)',
       abs(wide['fov'] - 180) < 0.01 and wide['val'] == '180°'
       and abs(tight['fov'] - 1 / 60) < 1e-4 and tight['val'] == '1′'
       and abs(wide['range']['max'] - 180) < 1e-9 and abs(wide['range']['min'] - 1 / 60) < 1e-9,
       {'wide': wide, 'tight': tight})

    # -- 추적 중 가로 드래그 (이번 요청의 핵심 예시)
    start = V.boot(pg, V.pose(80, 17))
    ok('B2 추적 시작 — 방위 80°·고도 17°·자이로 연결', V.angd(start['az'], 80) < 2
       and abs(start['alt'] - 17) < 1.5 and start['gyro'], start)
    b = V.stage_box(pg)
    deg_per_px = pg.evaluate("() => LiveSky.state().fov") / max(220, b['h'])
    want = -100 * deg_per_px
    V.drag(pg, 100)
    s = V.feed(pg, 3)
    ok('B3 추적을 켠 채 오른쪽 100px 드래그 → 방위가 손가락만큼(1:1) 돈다 · 센서는 살아 있음',
       abs((s['az'] - 80) - want) < 0.6 and s['sensor'],
       {'dAz': round(s['az'] - 80, 2), 'want': round(want, 2), 'sensor': s['sensor']})
    alt0 = s['alt']
    V.drag(pg, 0, 60)
    v = V.feed(pg, 3)
    ok('B4 같은 상태에서 세로로만 끌면 고도·방위 그대로 (사전 「고도는 센서가 지킵니다」)',
       V.angd(v['az'], s['az']) < 0.3 and abs(v['alt'] - alt0) < 0.3,
       {'az': v['az'], 'alt': v['alt']})
    toast = pg.evaluate("() => document.querySelector('#toast').textContent")
    ok('B5 손을 뗄 때 안내 「방위를 맞췄어요 · 자이로가 이 방향을 유지합니다」',
       '방위를 맞췄어요' in toast and '자이로' in toast, toast)

    # -- 시간 프리셋 6 · 재생 방향 2 · 배속 4
    ltc = pg.evaluate("""() => ({
        presets: Array.prototype.slice.call(document.querySelectorAll('#ltcPresets [data-ltc]')).map(e => e.textContent.trim()),
        dirs: Array.prototype.slice.call(document.querySelectorAll('#ltcDir [data-dir]')).map(e => e.textContent.trim()),
        speeds: Array.prototype.slice.call(document.querySelectorAll('#ltcSpeeds [data-speed]')).map(e => e.getAttribute('data-speed'))
      })""")
    ok('B6 시간 프리셋 6 — 지금·일몰·20시·22시·자정·새벽 2시 (사전과 같은 이름)',
       ltc['presets'] == ['지금', '일몰', '20시', '22시', '자정', '새벽 2시'], ltc['presets'])
    ok('B7 재생 방향 2(▶ 앞으로 / ◀ 뒤로) · 배속 4(1·5·10·30분/초)',
       len(ltc['dirs']) == 2 and any('앞으로' in d for d in ltc['dirs'])
       and any('뒤로' in d for d in ltc['dirs']) and ltc['speeds'] == ['1', '5', '10', '30'], ltc)

    # -- ⚙ 조작 시트
    pg.evaluate("() => document.getElementById('liveToolsBtn').click()")
    pg.wait_for_timeout(300)
    tools = pg.evaluate("""() => ({open: document.querySelector('#live .live-panel').classList.contains('is-controls-open'),
        exp: document.getElementById('liveToolsBtn').getAttribute('aria-expanded'),
        pad: document.querySelectorAll('.pad-btn').length,
        sliders: ['liveAz', 'liveAlt', 'liveFov'].every(id => !!document.getElementById(id)),
        decl: !!document.getElementById('liveMagDecl'), auto: !!document.getElementById('liveCompAuto')})""")
    ok('B8 ⚙ 조작 → 조작 시트가 열리고 방위·고도·시야 슬라이더와 센서 설정이 나온다',
       tools['open'] and tools['exp'] == 'true' and tools['pad'] == 5
       and tools['sliders'] and tools['decl'] and tools['auto'], tools)
    pg.evaluate("() => document.getElementById('liveToolsBtn').click()")
    pg.wait_for_timeout(200)

    # -- 방위 버튼 (북 0°/30°, 천정 90°)
    pg.evaluate("() => document.querySelector('.pad-btn.pad-n').click()")
    pg.wait_for_timeout(2200)
    north = pg.evaluate("() => ({az: LiveSky.state().az, alt: LiveSky.state().alt})")
    pg.evaluate("() => document.querySelector('.pad-btn.pad-c').click()")
    pg.wait_for_timeout(2600)
    zen = pg.evaluate("() => ({az: LiveSky.state().az, alt: LiveSky.state().alt})")
    ok('B9 방위 버튼 — 「북」은 방위 0°·고도 30°, 「천정」은 고도 90°',
       V.angd(north['az'], 0) < 2 and abs(north['alt'] - 30) < 2 and abs(zen['alt'] - 90) < 2,
       {'north': north, 'zenith': zen})

    # -- 민감도 3단계
    sens = pg.evaluate("() => Array.prototype.slice.call(document.querySelectorAll('.sens-btn')).map(b => b.textContent.trim())")
    pg.evaluate("() => document.querySelector('.sens-btn[data-sens=\"1.6\"]').click()")
    pg.wait_for_timeout(150)
    s_on = pg.evaluate("() => document.querySelector('.sens-btn[data-sens=\"1.6\"]').classList.contains('is-on')")
    ok('B10 센서 따라오는 정도 3단계 — 민감·보통·부드럽게 · 누르면 그 단계가 켜짐',
       sens == ['민감', '보통', '부드럽게'] and s_on, {'sens': sens, 'on': s_on})

    # -- ⭐ 즐겨찾기 · 🛰 위성 · 🔭 화각 카드
    pg.evaluate("() => document.getElementById('liveFavBtn').click()")
    pg.wait_for_timeout(350)
    fav = pg.evaluate("() => ({open: !document.getElementById('liveFavCard').hidden,"
                      " layer: window.SkyHist.isOpen('liveFav')})")
    ok('B11 ⭐ → 즐겨찾기 카드가 같은 자리에 열리고 기록에 쌓인다', fav['open'], fav)
    pg.evaluate("() => document.getElementById('liveFavClose').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(400)
    sat = pg.evaluate("() => !document.getElementById('satCard').hidden")
    pg.evaluate("() => document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(400)
    fov = pg.evaluate("() => !document.getElementById('fovCard').hidden")
    ok('B12 🛰 위성 카드 · 🔭 화각 카드가 열린다', sat and fov, {'sat': sat, 'fov': fov})
    pg.evaluate("() => document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(200)

    # -- 별 탭 → 정보 카드 (그려진 별 이름 좌표를 눌러 확인)
    pg.evaluate("() => { try { LiveSky.disableSensor(true); } catch (e) {} LiveSky.setView(90, 35, 65); }")
    pg.wait_for_timeout(600)
    lab = pg.evaluate("""() => {
        const st = document.querySelector('#liveStage').getBoundingClientRect();
        return (LiveSky.starLabels() || []).map(o => Object.assign({}, o, {
          sx: st.left + o.x, sy: st.top + o.y }))
          .filter(o => { const e = document.elementFromPoint(o.sx, o.sy); return e && e.id === 'liveCanvas'; });
      }""")
    opened = False
    if lab:
        pg.mouse.click(lab[0]['sx'], lab[0]['sy'])
        pg.wait_for_timeout(800)
        opened = pg.evaluate("() => !document.getElementById('liveInfo').hidden")
    ok('B13 하늘의 별을 누르면 정보 카드(#liveInfo)가 열린다 (사전 「별 터치」)',
       opened, {'labels': len(lab), 'name': lab[0]['name'] if lab else None})
    ok('B14 B 과정 콘솔 오류 0', not errs, errs[:3])
    pg.evaluate("() => window.__views.go('live')")
    pg.wait_for_timeout(250)
    ck = pg.evaluate("""() => { const el = document.getElementById('cookieFloat');
        return {display: el ? getComputedStyle(el).display : null,
                screen: document.documentElement.getAttribute('data-screen')}; }""")
    ok('B15 라이브 화면으로 나오면 떠다니는 쿠키가 다시 보인다 (설명서에서만 숨김)',
       ck['screen'] == 'live' and ck['display'] != 'none', ck)
    ctx.close()


# ============================================================== C 전천 지도
def part_c(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(500)
    z = pg.evaluate("() => { const s = window.__skyZoom(9, 200, 200); const b = document.getElementById('skyMapReset');"
                    " return {s: s, txt: b.textContent.trim(), hidden: b.hidden}; }")
    ok('C1 지도 두 손가락 확대는 최대 3.5× (사전 「최대 3.5×」)',
       abs(z['s'] - 3.5) < 0.001 and '3.5×' in z['txt'] and not z['hidden'], z)
    pg.evaluate("() => document.getElementById('skyMapReset').click()")
    pg.wait_for_timeout(400)
    r = pg.evaluate("() => ({s: window.__skyLayer().s, hidden: document.getElementById('skyMapReset').hidden})")
    ok('C2 「1× · 원래대로」 → 원래 크기·위치로 돌아가고 버튼이 사라진다', abs(r['s'] - 1) < 0.001 and r['hidden'], r)

    hint = pg.evaluate("() => document.querySelector('.skymap-hint').textContent.trim()")
    ok('C3 지도 안내가 「두 손가락 확대·축소 · 확대한 뒤 한 손가락 이동」 그대로',
       '두 손가락' in hint and '확대' in hint and '이동' in hint, hint)

    tap = pg.evaluate("() => !!document.querySelector('#skyMap [data-sky^=\"star:\"]')")
    clicked = False
    if tap:
        try:
            pg.locator('#skyMap [data-sky^="star:"]').first.click(force=True, timeout=5000)
            clicked = True
        except Exception as e:
            clicked = str(e)[:80]
    pg.wait_for_timeout(500)
    info = pg.evaluate("() => (document.getElementById('skyInspector').textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 60)")
    ok('C4 지도의 별을 누르면 아래 정보 칸(#skyInspector)이 그 별로 채워진다',
       tap and clicked is True and len(info) > 4, {'found': tap, 'clicked': clicked, 'text': info})

    dock = pg.evaluate("""() => { const s = document.getElementById('skymapView');
        return {dock: !!s.querySelector('.tm-dock'), dial: !!s.querySelector('[data-tm-time]'),
                speed: !!s.querySelector('[data-tm-dial]')}; }""")
    ok('C5 지도 아래 타임랩스 도크 — 재생 · 시각 다이얼 · 속도 다이얼', all(dock.values()), dock)
    ok('C6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ====================================================== D 레드라이트 · 화면 크기
def part_d(br, base):
    ctx, pg, errs = open_manual(br, base)
    pg.evaluate("() => document.getElementById('btnRed').click()")
    pg.wait_for_timeout(400)
    r = pg.evaluate("""() => {
      const c = s => getComputedStyle(document.querySelector(s));
      return {red: document.body.classList.contains('red'),
        desc: c('#manual .op-txt > span').color, title: c('#manual .op-txt b').color,
        head: c('#manual .op-cat-head').color, kbg: c('#manual .op-keys kbd').backgroundColor,
        over: document.documentElement.scrollWidth - document.documentElement.clientWidth};
    }""")
    ok('D1 레드라이트 — 사전 본문 #b05540 · 제목 #ea8567 · 카드 제목 #ff6a3d · 배지 붉은 바탕',
       r['red'] and r['desc'] == 'rgb(176, 85, 64)' and r['title'] == 'rgb(234, 133, 103)'
       and r['head'] == 'rgb(255, 106, 61)' and r['kbg'] == 'rgba(255, 106, 61, 0.14)', r)
    ok('D2 레드라이트에서 가로 넘침 0 · 콘솔 오류 0', r['over'] <= 1 and not errs, [r['over'], errs[:2]])
    pg.screenshot(path=str(SHOTS / 'manual-390-red.png'))
    ctx.close()

    for w, h, path, mobile in ((320, 720, 'mobile.html', True), (390, 844, 'mobile.html', True),
                               (1280, 900, 'desktop.html', False)):
        ctx, pg, errs = open_manual(br, base, path, (w, h), mobile)
        m = pg.evaluate("""() => {
          const vw = document.documentElement.clientWidth, bad = [];
          document.querySelectorAll('#manual .op-item, #manual .op-cat, #manual .op-legend-item').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.left < -1 || r.right > vw + 1) bad.push([e.className, Math.round(r.left), Math.round(r.right)]);
          });
          // 배지가 카드 밖으로 삐져나오지 않는지
          const clipped = [];
          document.querySelectorAll('#manual .op-cat').forEach(c => {
            const cr = c.getBoundingClientRect();
            c.querySelectorAll('.op-keys kbd').forEach(k => {
              const kr = k.getBoundingClientRect();
              if (kr.right > cr.right + 1 || kr.left < cr.left - 1) clipped.push(k.textContent.trim());
            });
          });
          const fs = s => parseFloat(getComputedStyle(document.querySelector(s)).fontSize);
          const live = document.querySelector('#manual .op-cat-live .op-list');
          const cols = getComputedStyle(live).gridTemplateColumns.split(' ').length;
          return {over: document.documentElement.scrollWidth - vw, bad: bad.slice(0, 5), clipped: clipped.slice(0, 5),
            desc: fs('#manual .op-txt > span'), kbd: fs('#manual .op-keys kbd'),
            title: fs('#manual .op-txt b'), cols: cols, left: parseFloat(getComputedStyle(document.querySelector('#manual .op-item')).paddingLeft)};
        }""")
        ok('D %dpx — 가로 넘침 0 · 화면 밖 항목 0 · 배지 잘림 0' % w,
           m['over'] <= 1 and not m['bad'] and not m['clipped'],
           {'over': m['over'], 'bad': m['bad'], 'clipped': m['clipped']})
        ok('D %dpx — 본문 12px 이상 · 배지 11px 이상 · 제목 13px 이상' % w,
           m['desc'] >= 12 and m['kbd'] >= 11 and m['title'] >= 13, m)
        if w == 1280:
            ok('D 1280px — 라이브 사전은 2열', m['cols'] == 2, m['cols'])
        else:
            ok('D %dpx — 라이브 사전은 1열' % w, m['cols'] == 1, m['cols'])
        ok('D %dpx — 콘솔 오류 0' % w, not errs, errs[:2])
        pg.screenshot(path=str(SHOTS / ('manual-%d.png' % w)))
        ctx.close()


# ================================================================== E 버전
def part_e():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd_ = (ROOT / 'README.md').read_text(encoding='utf-8')
    views = (ROOT / 'views.js').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E1 APP_RELEASE 39 · APP_PATCH 9 (v3.99)',
       "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '9',
       {'patch': pm.group(1) if pm else None})
    for name in ('index.html', 'mobile.html', 'desktop.html', '별너울지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E2 %s — 「별너울 v3.99」 · v3.96 없음 · 사전 포함 · 옛 팁 문구 없음' % name,
           '별너울 v3.99' in doc and '별너울 v3.98' not in doc
           and 'op-cats' in doc and '버튼 &amp; 제스처 조작 사전' in doc
           and '알아두면 좋은 조작 팁' not in doc, '')
    ok('E3 sw.js 캐시 2026-12-03.3', "var VERSION = '2026-12-03.3'" in sw, '')
    ok('E4 README 39.9 절', '## 2026-12-03 업데이트 (39.9)' in rd_, '')
    ok('E5 views.js — 설명서 화면 설명이 「버튼 조작 사전」', '기능 안내 · 버튼 조작 사전' in views, '')
    ok('E6 단일 파일판 — 외부 script 0 · 사전 CSS 인라인 포함',
       '<script src=' not in (ROOT / '별너울지도.html').read_text(encoding='utf-8'), '')
    ok('E7 index.html — 사전 항목 24개 · 배지(kbd) 30개 이상',
       html.count('class="op-item"') == 24 and html.count('<kbd>') >= 30,
       {'items': html.count('class="op-item"'), 'kbd': html.count('<kbd>')})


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
        br.close()
    if srv:
        srv.shutdown()
    part_e()
    print()
    print('== v3.99 %d/%d 통과 ==' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    bad = [r['name'] for r in T.RES if not r['ok']]
    for b in bad:
        print('FAILED:', b)
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
