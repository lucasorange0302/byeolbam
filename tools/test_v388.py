#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⭐ 별너울 v3.88 — 라이브 하늘 즐겨찾기 목록·조준 · 브라우저 「이전」으로 창 닫기

이번 회차
  ① ⭐ 라이브 하늘 안의 즐겨찾기 (#liveFavBtn · #liveFavCard · live-fav.js)
     비로그인 안내 → 로그인 → 목록 · 🎯 조준(해·달·행성은 **지금 위치**) · ☆ 해제 ·
     좌표 없는 항목 잠금 · 다른 카드와 하나만 열림 · 390/320px 넘침 0
  ② ⬅️ 브라우저 「이전(뒤로 가기)」 — hist.js(SkyHist) 로 사이트 전체 통합
     쿠키 · 피드백 · AI · 전체 도감 · 도감 상세 · 로그인 · 게시판(상세/글쓰기) ·
     내 사진(상세/올리기) · 뉴스 · 라이브 카드 5종 · ☰ 더보기 → go_back() 으로 닫힘 +
     보던 화면 유지.  ✕ 로 직접 닫으면 기록이 남지 않음(뒤로 가기 두 번 없음).

  A 즐겨찾기 · B 뒤로 가기(창별) · C 기록 위생 · D 버전 · E 넘침·오류

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v388.py
  실서버: python3 tools/test_v388.py https://parallax-kr.vercel.app
"""
import json
import math
import pathlib
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v387 as V
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok

PNG = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'

FAV_M42 = {'id': 'cat:m42', 'name': '오리온 대성운', 'sub': '성운 · M42', 'kind': 'cat',
           'ra': 83.8, 'dec': -5.4, 'addedAt': 1}
FAV_JUP = {'id': 'planet:jupiter', 'name': '목성', 'sub': '행성 · 시지름 45″', 'kind': 'planet',
           'ra': 10.0, 'dec': 10.0, 'addedAt': 2}
FAV_NONE = {'id': 'star:무좌표별', 'name': '좌표없는별', 'sub': '항성', 'kind': 'star',
            'ra': None, 'dec': None, 'addedAt': 3}
FAVS3 = [FAV_JUP, FAV_NONE, FAV_M42]


def sess(favs=None, nick='별보는중학생'):
    return V.session({'nick': nick, 'favorites': list(favs or [])})


def layer(pg, key):
    return pg.evaluate("(k) => window.SkyHist.isOpen(k)", key)


def status(pg):
    return pg.evaluate("() => window.SkyHist.status()")


def view(pg):
    return pg.evaluate("() => document.documentElement.getAttribute('data-screen')")


def angdiff(a, b):
    d = abs((a - b + 180) % 360 - 180)
    return d


# ===================================================================== A
def part_a(br, base):
    # ---- A1~A3 비로그인 — 버튼 · 카드 · 안내
    V.reset({})
    ctx, pg, errs = V.new_ctx(br, base, '#live')
    b = pg.evaluate("""() => { const b = document.getElementById('liveFavBtn'); if (!b) return null;
        return { tag: b.tagName, cls: b.className, press: b.getAttribute('aria-pressed'),
          exp: b.getAttribute('aria-expanded'), ctl: b.getAttribute('aria-controls'),
          title: b.title, txt: b.textContent.trim(),
          zoom: !!b.closest('.live-zoom') }; }""")
    ok('A1 .live-zoom 안에 ⭐ #liveFavBtn (aria-pressed=false · aria-expanded=false · aria-controls=liveFavCard)',
       b and b['tag'] == 'BUTTON' and 'live-zbtn' in b['cls'] and 'live-tool' in b['cls']
       and b['press'] == 'false' and b['exp'] == 'false' and b['ctl'] == 'liveFavCard'
       and '즐겨찾기' in b['title'] and b['zoom'], b)
    pg.click('#liveFavBtn')
    pg.wait_for_timeout(500)
    st = pg.evaluate("""() => { const c = document.getElementById('liveFavCard'); const b = document.getElementById('liveFavBtn');
        const r = c.getBoundingClientRect();
        return { hidden: c.hidden, open: window.SkyLiveFav.status().open, exp: b.getAttribute('aria-expanded'),
          press: b.getAttribute('aria-pressed'), box: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
          w: innerWidth, h: innerHeight }; }""")
    ok('A2 ⭐ 누르면 카드가 열린다 (aria-expanded=true · 화면 안)',
       (not st['hidden']) and st['open'] and st['exp'] == 'true' and st['press'] == 'true'
       and st['box'][2] > 100 and st['box'][3] > 40
       and st['box'][0] >= 0 and st['box'][0] + st['box'][2] <= st['w'] + 1
       and st['box'][1] + st['box'][3] <= st['h'] + 1, st)
    txt = pg.inner_text('#liveFavBody')
    ok('A3 비로그인 — 안내 문구 + 「로그인 · 회원가입」',
       '로그인하면 저장한 천체 즐겨찾기를 바로 불러와 조준할 수 있어요' in txt
       and pg.locator('#liveFavBody [data-lf-login]').count() == 1, txt[:120])

    # ---- A4~A6 로그인 — 중첩 창 · 뒤로 가기(로그인 창만 닫힘) · 목록 갱신
    pg.click('#liveFavBody [data-lf-login]')
    pg.wait_for_timeout(600)
    ok('A4 「로그인 · 회원가입」 → 로그인 모달 (카드 위에 겹쳐 열림)',
       V.modal_open(pg) and layer(pg, 'authModal') and layer(pg, 'liveFavCard')
       and len(status(pg)['layers']) == 2, status(pg))
    pg.go_back()
    pg.wait_for_timeout(700)
    st = pg.evaluate("""() => ({ auth: document.getElementById('authModal').hidden,
        card: document.getElementById('liveFavCard').hidden })""")
    ok('A5 뒤로 가기 → 로그인 창만 닫히고 즐겨찾기 카드는 그대로 · 보던 화면 유지',
       st['auth'] and not st['card'] and view(pg) == 'live' and layer(pg, 'liveFavCard'), st)
    pg.click('#liveFavBody [data-lf-login]')
    pg.wait_for_timeout(500)
    pg.fill('#auEmail', V.EMAIL)
    pg.fill('#auPw', 'test1234')
    pg.click('#auSubmit')
    pg.wait_for_timeout(1500)
    txt = pg.inner_text('#liveFavBody')
    ok('A6 로그인을 마치면 카드가 목록으로 — 0개 안내 + 도감 이동 버튼',
       pg.evaluate("() => window.SkyAuth.isIn()") and '아직 즐겨찾기한 천체가 없습니다' in txt
       and pg.locator('#liveFavBody [data-lf-goto]').count() == 1
       and not pg.evaluate("() => document.getElementById('liveFavCard').hidden"), txt[:140])

    # ---- A7~A8 도감에서 담기 → 카드에 줄 표시 → ☆ 해제
    cid = pg.evaluate("""() => { const c = document.querySelector('#catalog .obj-card[data-obj]:not([data-obj=""])');
        return c ? c.getAttribute('data-obj') : ''; }""")
    pg.evaluate("(id) => window.OneulBam.openObject(id)", cid)
    pg.wait_for_timeout(600)
    pg.click('#modalBody .fav-btn')
    pg.wait_for_timeout(800)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(600)
    row = pg.evaluate("""() => { const r = document.querySelector('#liveFavBody .lf-row');
        return r ? { txt: r.innerText.replace(/\\n/g, ' | '), aim: !!r.querySelector('[data-lf-aim]'),
          del: !!r.querySelector('[data-lf-del]'), n: document.querySelectorAll('#liveFavBody .lf-row').length } : null; }""")
    ok('A7 도감에서 담으면 카드에 바로 줄이 생긴다 (이름 · 🎯 조준 · ☆ 해제)',
       row and row['n'] == 1 and row['aim'] and row['del'] and '🎯 조준' in row['txt'] and '☆ 해제' in row['txt'], row)
    pg.click('#liveFavBody [data-lf-del]')
    pg.wait_for_timeout(900)
    left = pg.evaluate("""() => ({ rows: document.querySelectorAll('#liveFavBody .lf-row').length,
        favs: (JSON.parse(localStorage.getItem('bw.auth.session.v1')).user.meta.favorites || []).length,
        put: (window.SkyFav.list() || []).length })""")
    ok('A8 ☆ 해제 → 목록에서 빠지고 계정에서도 빠진다', left['rows'] == 0 and left['favs'] == 0 and left['put'] == 0, left)
    ok('A9 비로그인·로그인 즐겨찾기 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---- A10~A15 로그인 + 즐겨찾기 3개 — 줄 구성 · 조준(정지/행성) · 잠금
    V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(FAVS3)}})
    ctx, pg, errs = V.new_ctx(br, base, '#live', sess=sess(FAVS3))
    pg.click('#liveFavBtn')
    pg.wait_for_timeout(600)
    rows = pg.evaluate("""() => Array.prototype.map.call(document.querySelectorAll('#liveFavBody .lf-row'), function (r) {
        const a = r.querySelector('[data-lf-aim]');
        return { id: r.getAttribute('data-lf-row'), txt: r.innerText.replace(/\\n/g, ' | '),
          dis: a ? a.disabled : null }; })""")
    ok('A10 로그인 목록 — 3줄 · 이름/분류 · 🎯 조준 · ☆ 해제',
       len(rows) == 3 and all('🎯 조준' in r['txt'] and '☆ 해제' in r['txt'] for r in rows)
       and rows[0]['txt'].startswith('목성') and '행성' in rows[0]['txt'], rows)
    ok('A11 좌표가 없는 항목은 🎯 조준이 잠긴다', rows[1]['dis'] is True and rows[2]['dis'] is False,
       [r['dis'] for r in rows])
    # 정지 천체 조준
    pg.click('#liveFavBody [data-lf-aim="%s"]' % FAV_M42['id'])
    pg.wait_for_timeout(900)
    st = pg.evaluate("""() => ({ card: document.getElementById('liveFavCard').hidden,
        guide: !document.getElementById('liveGuide').hidden,
        bar: !document.getElementById('liveGuideBar').hidden,
        beacon: !!document.getElementById('liveGuideBeacon'),
        name: document.getElementById('liveGuideName').textContent,
        exp: document.getElementById('liveFavBtn').getAttribute('aria-expanded') })""")
    ok('A12 🎯 조준(정지 천체) → 유도 화살표가 켜지고 카드가 닫힌다 · 보던 화면 유지',
       st['card'] and st['guide'] and st['bar'] and st['beacon'] and '오리온' in st['name']
       and st['exp'] == 'false' and view(pg) == 'live' and not layer(pg, 'liveFavCard'), st)
    # 행성 — 저장 좌표가 아니라 지금 위치로
    exp = pg.evaluate("""() => { const B = window.OneulBam, st = B.state, A = window.Astro;
        const c = st.last || B.computeNight();
        const s = A.equatorialToHorizontal(10 / 15, 10, st.site.lat, st.site.lon, c.jd);
        const k = B.savedMovingKey({ kind: 'planet', id: 'planet:jupiter' });
        const p = A.planetPos(k, c.jd);
        const l = A.equatorialToHorizontal(p.raH, p.decD, st.site.lat, st.site.lon, c.jd);
        return { saved: [s.az, s.alt], live: [l.az, l.alt], key: k, raH: p.raH, decD: p.decD }; }""")
    pg.evaluate("() => window.SkyLiveFav.open()")
    pg.wait_for_timeout(400)
    pg.click('#liveFavBody [data-lf-aim="%s"]' % FAV_JUP['id'])
    pg.wait_for_timeout(900)
    got = pg.evaluate("""() => ({ az: window.OneulBam.live.targetAz, alt: window.OneulBam.live.targetAlt,
        name: document.getElementById('liveGuideName').textContent })""")
    d_live = math.hypot(angdiff(got['az'], exp['live'][0]), got['alt'] - exp['live'][1])
    d_saved = math.hypot(angdiff(got['az'], exp['saved'][0]), got['alt'] - exp['saved'][1])
    ok('A13 🎯 조준(행성) — 저장 당시 좌표가 아니라 **지금 라이브 뷰 시각의 위치**로',
       exp['key'] == 'jupiter' and d_live < 2.0 and d_saved > 10.0 and '목성' in got['name'],
       {'live_deg': round(d_live, 2), 'saved_deg': round(d_saved, 2), 'got': got,
        'live': exp['live'], 'saved': exp['saved']})
    # 같은 자리 카드 — 하나만 (카드가 열려 있으면 도구 열이 카드에 가리므로 JS 로 누릅니다)
    pg.evaluate("() => document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(600)
    pg.evaluate("() => document.getElementById('liveFavBtn').click()")
    pg.wait_for_timeout(600)
    one = pg.evaluate("""() => ({ fov: document.getElementById('fovCard').hidden,
        sat: document.getElementById('satCard').hidden, time: document.getElementById('liveTimeCard').hidden,
        fav: document.getElementById('liveFavCard').hidden })""")
    ok('A14 ⭐ 를 열면 같은 자리의 화각·위성·시각 카드는 닫힌다',
       one['fov'] and one['sat'] and one['time'] and not one['fav'], one)
    pg.evaluate("() => document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(700)
    two = pg.evaluate("""() => ({ fav: document.getElementById('liveFavCard').hidden,
        sat: document.getElementById('satCard').hidden })""")
    ok('A15 반대로 위성 카드를 열면 ⭐ 카드는 닫힌다', two['fav'] and not two['sat'], two)
    ok('A16 즐겨찾기 3개 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---- A17 목록이 많을 때 — 카드 안에서만 스크롤(390px)
    many = [{'id': 'cat:m%d' % i, 'name': '천체 %d번' % i, 'sub': '성운 · 테스트', 'kind': 'cat',
             'ra': 10 + i, 'dec': 5, 'addedAt': i} for i in range(24)]
    V.reset({'meta': {'nick': '별보는중학생', 'favorites': many}})
    ctx, pg, errs = V.new_ctx(br, base, '#live', sess=sess(many))
    pg.click('#liveFavBtn')
    pg.wait_for_timeout(700)
    sc = pg.evaluate("""() => { const c = document.getElementById('liveFavCard'), b = document.getElementById('liveFavBody');
        const r = c.getBoundingClientRect();
        return { n: b.querySelectorAll('.lf-row').length, sh: b.scrollHeight, ch: b.clientHeight,
          ov: getComputedStyle(b).overflowY, cardH: Math.round(r.height), cardBottom: Math.round(r.bottom),
          vh: innerHeight, docOv: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth) }; }""")
    ok('A17 24개 목록 — 카드 안에서만 스크롤 · 화면 밖으로 넘치지 않음 (390px)',
       sc['n'] == 24 and sc['sh'] > sc['ch'] + 40 and sc['ov'] in ('auto', 'scroll')
       and sc['cardBottom'] <= sc['vh'] + 1 and sc['docOv'] <= 1, sc)
    ok('A18 24개 목록 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---- A19 320px — 확대 열에 ⭐ 를 더해도 가로 넘침 0
    V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(FAVS3)}})
    ctx, pg, errs = V.new_ctx(br, base, '#live', viewport=(320, 568), sess=sess(FAVS3))
    pg.click('#liveFavBtn')
    pg.wait_for_timeout(700)
    sc = pg.evaluate("""() => { const c = document.getElementById('liveFavCard'); const r = c.getBoundingClientRect();
        const z = document.querySelector('.live-zoom').getBoundingClientRect();
        return { docOv: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
          cardRight: Math.round(r.right), vw: innerWidth, cardBottom: Math.round(r.bottom), vh: innerHeight,
          zoomH: Math.round(z.height) }; }""")
    ok('A19 320×568 — ⭐ 카드·확대 열이 화면을 넘지 않음 · 콘솔 오류 0',
       sc['docOv'] <= 1 and sc['cardRight'] <= sc['vw'] + 1 and sc['cardBottom'] <= sc['vh'] + 1 and not errs, sc)
    ctx.close()


# ===================================================================== B
OVERLAYS = [
    ('B1', '우주 쿠키', '#today', "() => window.SpaceUI.openCookie()",
     "() => document.getElementById('cookieDrawer').hidden", 'cookieDrawer'),
    ('B2', '사용자 피드백', '#today', "() => window.Feedback.open()",
     "() => document.getElementById('feedbackDrawer').hidden", 'feedbackDrawer'),
    ('B3', 'AI 천문 도우미', '#today', "() => window.SpaceUI.openAI()",
     "() => document.getElementById('aiDrawer').hidden", 'aiDrawer'),
    ('B4', '전체 도감 라이트박스', '#today', "() => window.SpaceUI.openCatalogObject('NGC7000')",
     "() => document.getElementById('spaceModal').hidden", 'spaceModal'),
    ('B5', '로그인 모달', '#today', "() => window.SkyAuth.open('login', '시험')",
     "() => document.getElementById('authModal').hidden", 'authModal'),
    ('B6', '☰ 더보기 메뉴', '#today', "() => document.getElementById('btnMore').click()",
     "() => document.getElementById('moreMenu').hidden", 'moreMenu'),
    ('B7', '라이브 ⭐ 즐겨찾기 카드', '#live', "() => document.getElementById('liveFavBtn').click()",
     "() => document.getElementById('liveFavCard').hidden", 'liveFavCard'),
    ('B8', '라이브 🛰 위성 카드', '#live', "() => document.getElementById('liveSatBtn').click()",
     "() => document.getElementById('satCard').hidden", 'satCard'),
    ('B9', '라이브 🔭 화각 카드', '#live', "() => document.getElementById('liveFovBtn').click()",
     "() => document.getElementById('fovCard').hidden", 'fovCard'),
    ('B10', '라이브 🕒 하늘 시각 카드', '#live', "() => document.getElementById('liveTimeBtn').click()",
     "() => document.getElementById('liveTimeCard').hidden", 'liveTimeCard'),
    ('B11', '라이브 ⚙ 조작 시트', '#live', "() => document.getElementById('liveToolsBtn').click()",
     "() => !document.querySelector('#live .live-panel').classList.contains('is-controls-open')", 'liveControls'),
]


def part_b(br, base):
    V.reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = V.new_ctx(br, base, '#today', sess=sess())
    for tag, label, hash, opener, hidden_js, key in OVERLAYS:
        pg.evaluate("() => window.__views.show('%s')" % hash.strip('#'))
        pg.wait_for_timeout(300)
        pg.evaluate(opener)
        pg.wait_for_timeout(650)
        was = pg.evaluate(hidden_js)
        opened = layer(pg, key)
        before = view(pg)
        pg.go_back()
        pg.wait_for_timeout(750)
        now = pg.evaluate(hidden_js)
        after = view(pg)
        ok('%s %s — 열림 → 뒤로 가기 → 닫힘 · 보던 화면(%s) 유지' % (tag, label, before),
           was is False and opened and now is True and after == before and not layer(pg, key),
           {'opened': was, 'closed': now, 'view': [before, after], 'st': status(pg)})
    ctx.close()

    # 게시판 상세 → 글쓰기 / 내 사진 상세 → 올리기 (로그인 필요)
    V.reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = V.new_ctx(br, base, '#board', sess=sess())
    pg.evaluate("() => window.ShareBoard.reload()")
    pg.wait_for_timeout(900)
    pg.evaluate("(id) => window.ShareBoard.open(id)", V.POST_ID)
    pg.wait_for_timeout(800)
    ok('B12 공유 게시판 — 글 상세가 열린다', not pg.evaluate(
        "() => document.getElementById('bdModal').hidden") and layer(pg, 'bdModal'), status(pg))
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('B13 게시판 글 상세 → 뒤로 가기 → 닫힘 · 보던 화면 유지',
       pg.evaluate("() => document.getElementById('bdModal').hidden") and view(pg) == 'board', status(pg))
    pg.evaluate("() => window.ShareBoard.form()")
    pg.wait_for_timeout(700)
    ok('B14 게시판 글쓰기 창이 열린다', not pg.evaluate(
        "() => document.getElementById('bdForm').hidden"), status(pg))
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('B15 게시판 글쓰기 → 뒤로 가기 → 닫힘 · 보던 화면 유지',
       pg.evaluate("() => document.getElementById('bdForm').hidden") and view(pg) == 'board', status(pg))
    # 내가 찍은 하늘 — 공유 사진(모의 목록) 상세
    pg.evaluate("() => window.__views.go('mysky')")
    pg.wait_for_timeout(1400)
    pg.evaluate("(id) => window.SkyBoard.open('sb-' + id)", V.PHOTO_ID)
    pg.wait_for_timeout(900)
    opened = not pg.evaluate("() => document.getElementById('msModal').hidden")
    pg.go_back() if opened else None
    pg.wait_for_timeout(750)
    ok('B16 내 사진 상세 → 뒤로 가기 → 닫힘 · 보던 화면 유지',
       opened and pg.evaluate("() => document.getElementById('msModal').hidden") and view(pg) == 'mysky',
       {'opened': opened, 'st': status(pg)})
    pg.evaluate("() => window.SkyBoard.form()")
    pg.wait_for_timeout(800)
    ok('B17 내 사진 올리기 창이 열린다', not pg.evaluate(
        "() => document.getElementById('msForm').hidden"), status(pg))
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('B18 내 사진 올리기 → 뒤로 가기 → 닫힘 · 보던 화면 유지',
       pg.evaluate("() => document.getElementById('msForm').hidden") and view(pg) == 'mysky', status(pg))
    # 뉴스 상세
    pg.evaluate("() => window.__views.go('news')")
    pg.wait_for_timeout(500)
    pg.evaluate("""() => window.NewsUI.open({ title: '시험 기사', summary: '요약입니다', url: 'https://example.com',
        site: 'NASA', date: '2026-12-01', cat: 'astro' })""")
    pg.wait_for_timeout(700)
    ok('B19 뉴스 기사 상세가 열린다', not pg.evaluate(
        "() => document.getElementById('newsModal').hidden"), status(pg))
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('B20 뉴스 상세 → 뒤로 가기 → 닫힘 · 보던 화면 유지',
       pg.evaluate("() => document.getElementById('newsModal').hidden") and view(pg) == 'news', status(pg))
    # 전천 지도 인스펙터
    pg.evaluate("() => window.__views.show('skymap')")
    pg.wait_for_timeout(800)
    cid2 = pg.evaluate("""() => { const c = document.querySelector('#catalog .obj-card[data-obj]:not([data-obj=\"\"])');
        return c ? c.getAttribute('data-obj') : ''; }""")
    pg.evaluate("(id) => window.OneulBam.showInspector('dso', id)", cid2)
    pg.wait_for_timeout(700)
    ok('B22 전천 지도 인스펙터가 열린다', pg.evaluate(
        "() => (document.getElementById('skyInspector') || {}).innerHTML.length > 100")
       and layer(pg, 'skyInspector'), status(pg))
    pg.go_back()
    pg.wait_for_timeout(800)
    ok('B23 인스펙터 → 뒤로 가기 → 닫힘 · 보던 화면(전천 지도) 유지',
       pg.evaluate("() => (document.getElementById('skyInspector') || {}).innerHTML.length < 10")
       and view(pg) == 'skymap', status(pg))
    ok('B21 창 닫기 전수 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== C
def part_c(br, base):
    V.reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = V.new_ctx(br, base, '#today', sess=sess())

    # C1 ✕ 로 닫으면 기록 칸이 남지 않는다 — 뒤로 가기가 두 번 필요 없음
    pg.evaluate("() => window.SpaceUI.openCookie()")
    pg.wait_for_timeout(600)
    pg.click('#cookieDrawer .sd-close')
    pg.wait_for_timeout(700)
    st = status(pg)
    ok('C1 쿠키 ✕ 닫기 → 쌓았던 기록 칸이 정리됨 (pushed 0 · history.state 에 __bwLayer 없음)',
       st['pushed'] == 0 and not st['layers'] and not (st['state'] or {}).get('__bwLayer'),
       st)
    st0 = status(pg)['state']
    pg.go_back()
    pg.wait_for_timeout(700)
    st1 = status(pg)['state']
    ok('C2 그 뒤 뒤로 가기 한 번이면 기록이 실제로 한 칸 넘어간다 (창 때문에 한 번을 잃지 않음)',
       st0 != st1 and not (st1 or {}).get('__bwLayer'), {'before': st0, 'after': st1, 'st': status(pg)})
    pg.go_forward()
    pg.wait_for_timeout(700)

    # C3 ☰ 더보기 → 쿠키 : 기록은 한 칸만 (닫고 열어도 쌓이지 않음)
    pg.evaluate("() => window.__views.go('today')")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('btnMore').click()")
    pg.wait_for_timeout(400)
    pg.click('#moreMenu [data-open="cookie"]')
    pg.wait_for_timeout(700)
    st = status(pg)
    ok('C3 ☰ 더보기 → 쿠키 — 기록 한 칸만 (layers=[cookieDrawer] · pushed 1)',
       st['layers'] == ['cookieDrawer'] and st['pushed'] == 1
       and not pg.evaluate("() => document.getElementById('cookieDrawer').hidden"), st)
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('C4 그 상태에서 뒤로 가기 → 쿠키가 닫히고 보던 화면 유지',
       pg.evaluate("() => document.getElementById('cookieDrawer').hidden") and view(pg) == 'today', status(pg))

    # C5 위성 → 화각 : 기록은 한 칸
    pg.evaluate("() => window.__views.go('live')")
    pg.wait_for_timeout(500)
    pg.evaluate("() => document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(700)
    pg.evaluate("() => document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(700)
    st = status(pg)
    ok('C5 위성 카드 → 화각 카드 — 기록은 한 칸만 (layers=[fovCard] · pushed 1)',
       st['layers'] == ['fovCard'] and st['pushed'] == 1
       and pg.evaluate("() => document.getElementById('satCard').hidden"), st)
    pg.go_back()
    pg.wait_for_timeout(750)
    ok('C6 뒤로 가기 → 화각 카드가 닫히고 화면 유지',
       pg.evaluate("() => document.getElementById('fovCard').hidden") and view(pg) == 'live', status(pg))

    # C7 창이 열린 채 탭을 옮기면 창은 닫히고 기록은 새 화면이 이어받는다
    pg.click('#liveFavBtn')
    pg.wait_for_timeout(600)
    pg.evaluate("() => window.__views.go('today')")
    pg.wait_for_timeout(700)
    st = status(pg)
    ok('C7 창이 열린 채 화면(탭)을 옮기면 창은 닫히고, 기록은 새 화면이 이어받음',
       pg.evaluate("() => document.getElementById('liveFavCard').hidden") and view(pg) == 'today'
       and st['pushed'] == 0, st)
    pg.go_back()
    pg.wait_for_timeout(700)
    ok('C8 그 뒤 뒤로 가기 한 번이면 이전 화면(라이브)으로 — 창 때문에 두 번 누르지 않음',
       view(pg) == 'live', {'view': view(pg), 'st': status(pg)})
    # C10 쿠키 서랍 — 전체 목록에서 항목을 고르면 결과(ckResult)가 바로 열린다
    v0 = view(pg)
    pg.evaluate("() => window.SpaceUI.openCookie()")
    pg.wait_for_timeout(1200)
    pg.evaluate("() => { const b = document.querySelector('#cookieDrawer [data-ck=\"all\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(900)
    n_items = pg.evaluate("() => document.querySelectorAll('#cookieDrawer .ck-item').length")
    pg.evaluate("() => { const b = document.querySelector('#cookieDrawer .ck-item'); if (b) b.click(); }")
    pg.wait_for_timeout(1300)
    res = pg.evaluate("""() => { const r = document.getElementById('ckResult');
        return { on: !!r && !r.hidden, txt: r ? r.innerText.slice(0, 80).replace(/\\n/g, ' | ') : '',
          hist: history.state }; }""")
    ok('C10 쿠키 전체 목록에서 항목을 고르면 결과(ckResult)가 바로 열린다',
       n_items > 0 and res['on'], {'items': n_items, 'res': res})
    pg.go_back()
    pg.wait_for_timeout(800)
    ok('C11 그 상태에서 뒤로 가기 → 쿠키 서랍이 닫힘 · 보던 화면 유지',
       pg.evaluate("() => document.getElementById('cookieDrawer').hidden") and view(pg) == v0, status(pg))
    ok('C9 기록 위생 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== D
def part_d(base):
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    hist = (ROOT / 'hist.js').read_text(encoding='utf-8') if (ROOT / 'hist.js').exists() else ''
    lf = (ROOT / 'live-fav.js').read_text(encoding='utf-8') if (ROOT / 'live-fav.js').exists() else ''
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('D1 app.js APP_RELEASE 39 · APP_PATCH 3 (v3.93)',
       "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '3',
       {'patch': pm.group(1) if pm else None})
    ok('D2 sw.js 캐시 2026-12-02.4', "var VERSION = '2026-12-02.4'" in sw, '')
    ok('D3 index.html 정적 표기 v3.92 (v3.89 없음)',
       '별너울 v3.93' in html and '별너울 v3.89' not in html, '')
    ok('D4 README 에 39.0 절', '## 2026-12-02 업데이트 (39.0)' in rd, '')
    ok('D5 hist.js — SkyHist open/dismiss/onPop + views.js 가 화면 전환보다 먼저 호출',
       'SkyHist' in hist and 'function onPop' in hist and 'SkyHist.onPop' in
       (ROOT / 'views.js').read_text(encoding='utf-8'), '')
    ok('D6 live-fav.js — #liveFavBtn · #liveFavCard · savedAim · SkyFav.onChange',
       'liveFavBtn' in lf and 'liveFavCard' in lf and 'savedAim' in lf and 'onChange' in lf, '')
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')
    ok('D7a 요약 카드·계산 결과 카드·명소 카드는 눌러도 움찔하지 않음 (:active 금지)',
       '.summary-card:active' not in css and '.result-card:active' not in css
       and '.site-card:active' not in css
       and '.obj-card:active' in css and '.news-card:active' in css, '')
    ok('D7 app.js — aimSaved/savedAimable 공개 · 도감 상세·더보기·시각 카드 기록',
       'aimSaved: savedAim' in app and 'savedAimable: savedAimable' in app
       and "SkyHist.open('modal'" in app and "SkyHist.open('moreMenu'" in app
       and "SkyHist.open('liveTimeCard'" in app, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('D8 %s — v3.89 · ⭐ 버튼/카드 · SkyHist 포함' % label,
           '별너울 v3.93' in doc and 'id="liveFavBtn"' in doc and 'id="liveFavCard"' in doc
           and ('window.SkyHist' in doc or 'hist.js' in doc), '')
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        try:
            body = urllib.request.urlopen(host + '/desktop.html', timeout=25).read().decode('utf-8', 'ignore')
        except Exception as e:
            ok('D9 %s 실서버 응답' % label, False, str(e)[:120])
            continue
        ok('D9 %s 실서버가 v3.89 · ⭐ 카드 서빙' % label,
           '별너울 v3.93' in body and 'id="liveFavBtn"' in body, host)


# ===================================================================== E
def part_e(br, base):
    V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(FAVS3)}})
    for w, h, mobile, label in ((390, 844, True, '390×844 모바일'), (1280, 800, False, '1280×800 데스크톱')):
        ctx, pg, errs = V.new_ctx(br, base, '#live', mobile=mobile, viewport=(w, h), sess=sess(FAVS3))
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(700)
        st = pg.evaluate("""() => { const c = document.getElementById('liveFavCard'); const r = c.getBoundingClientRect();
            return { docOv: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
              cardOv: Math.max(0, c.scrollWidth - c.clientWidth),
              rows: document.querySelectorAll('#liveFavBody .lf-row').length,
              inView: r.left >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 }; }""")
        pg.go_back()
        pg.wait_for_timeout(600)
        closed = pg.evaluate("() => document.getElementById('liveFavCard').hidden")
        ok('E %s — ⭐ 카드 넘침 0 · 뒤로 가기로 닫힘 · 콘솔 오류 0' % label,
           st['docOv'] <= 1 and st['cardOv'] <= 1 and st['rows'] == 3 and st['inView']
           and closed and not errs, {'st': st, 'closed': closed, 'errs': errs[:3]})
        ctx.close()

    # E-2 요약 카드(.summary-card) 빈 곳을 눌러도 움찔하지 않는다 (IMG_2637)
    V.reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = V.new_ctx(br, base, '#today', mobile=False, sess=sess())
    box = pg.evaluate("""() => { const c = document.getElementById('heroSummary'); const r = c.getBoundingClientRect();
        return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + Math.min(18, r.height / 2)), w: Math.round(r.width) }; }""")
    pg.mouse.move(box['x'], box['y'])
    pg.mouse.down()
    pg.wait_for_timeout(250)
    pressed = pg.evaluate("""() => { const c = document.getElementById('heroSummary'); const s = getComputedStyle(c);
        return { tf: s.transform, op: s.opacity }; }""")
    pg.mouse.up()
    pg.wait_for_timeout(200)
    ok('E2 요약 카드(오늘 밤)를 눌러도 팝(눌림) 효과가 없다 — transform none · opacity 1',
       pressed['tf'] in ('none', 'matrix(1, 0, 0, 1, 0, 0)') and abs(float(pressed['op']) - 1) < 0.01,
       {'pressed': pressed, 'box': box})
    # 누를 수 있는 카드(도감)는 그대로 눌림 효과가 있다
    pg.evaluate("() => window.__views.go('catalog')")
    pg.wait_for_timeout(600)
    cb = pg.evaluate("""() => { const c = document.querySelector('#catalog .obj-card[data-obj]'); if (!c) return null;
        c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect();
        return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + 14) }; }""")
    if cb:
        pg.mouse.move(cb['x'], cb['y'])
        pg.mouse.down()
        pg.wait_for_timeout(250)
        tf = pg.evaluate("() => getComputedStyle(document.querySelector('#catalog .obj-card[data-obj]')).transform")
        pg.mouse.up()
        pg.wait_for_timeout(200)
        ok('E3 누를 수 있는 카드(도감)는 눌림 효과가 남아 있다', tf not in ('none', 'matrix(1, 0, 0, 1, 0, 0)'), tf)
    ok('E4 눌림 효과 점검 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    srv = base = None
    if only:
        base = only.rstrip('/')
    else:
        srv, base = T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        part_a(br, base)
        part_b(br, base)
        part_c(br, base)
        part_e(br, base)
        br.close()
    part_d(base)
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.88 %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:400])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
