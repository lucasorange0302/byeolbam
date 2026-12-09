#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔐 별너울 v3.87 — 개발자 입구 이동 · 더보기 내 계정 · 마이페이지 · ⭐ 천체 즐겨찾기

이번 회차에 바뀐 것
  ① 🛡️ 개발자 입구: 푸터 오른쪽 아래 투명 영역 → ☰ 더보기 맨 아래 「별너울 v3.88」 버전 글자
     (2초 안에 15번 · 빠른 연타 touchend/click 중복 방지 규칙은 v3.86 그대로)
  ② ☰ 더보기 안 「👤 내 계정」 — 비로그인 「로그인 · 회원가입」 / 로그인 닉네임·이메일·
     🛡️ 개발자·로그아웃
  ③ 👤 마이페이지(#mypage) — 계정 관리(닉네임 변경 PUT /auth/v1/user) · ⭐ 즐겨찾기 ·
     내 글·사진·댓글(user_id=eq.<uid>, 검토 대기 포함) · 이 기기 활동 요약
  ④ ⭐ 천체 즐겨찾기 — 계정 metadata(user_metadata.favorites)에 저장.
     도감(#modal) · 라이브 하늘 카드 · 전천 지도 인스펙터 · 전체 도감(#spaceModal)에서 토글,
     비로그인이면 안내 토스트 + 로그인 모달(로그인 뒤 그 천체를 이어서 저장)

  A 입구 이동 · B 더보기 내 계정 · C 마이페이지 · D 즐겨찾기 · E 버전/빌드 · F 넘침·오류

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v387.py
  실서버: python3 tools/test_v387.py https://parallax-kr.vercel.app
"""
import json
import math
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok

UID = '11111111-1111-4111-8111-111111111111'
EMAIL = 'lucasorange@naver.com'          # 개발자(관리자) 계정과 같은 주소
POST_ID = 'aaaaaaaa-1111-4111-8111-111111111111'
PHOTO_ID = 'bbbbbbbb-1111-4111-8111-111111111111'
CMT_ID = 'cccccccc-1111-4111-8111-111111111111'

POSTS = [{'id': POST_ID, 'created_at': '2026-12-01T01:00:00+00:00', 'category': '질문',
          'title': '내가 쓴 첫 글', 'body': '본문입니다', 'likes': 3, 'status': 'approved', 'user_id': UID},
         {'id': 'aaaaaaaa-2222-4222-8222-222222222222', 'created_at': '2026-12-01T00:30:00+00:00',
          'category': '자유', 'title': '검토 대기 글', 'body': '아직 공개 전', 'likes': 0,
          'status': 'pending', 'user_id': UID}]
PHOTOS = [{'id': PHOTO_ID, 'created_at': '2026-12-01T02:00:00+00:00', 'title': '내가 찍은 오리온',
           'target': 'M42', 'image_path': 'x.jpg', 'status': 'pending', 'user_id': UID}]
CMTS = [{'id': CMT_ID, 'created_at': '2026-12-01T03:00:00+00:00', 'post_id': POST_ID,
         'body': '내 댓글입니다', 'status': 'pending', 'user_id': UID}]

ST = {'meta': {}, 'puts': [], 'logins': 0}


def reset(state=None):
    ST['meta'] = dict((state or {}).get('meta') or {})
    ST['puts'] = []
    ST['logins'] = 0


def session(meta=None, nick='별보는중학생'):
    meta = dict(meta if meta is not None else ST['meta'])
    return {'access_token': 'test-token', 'refresh_token': 'r1', 'expires_at': 4102444800000,
            'user': {'id': UID, 'email': EMAIL, 'nick': meta.get('nick') or nick, 'meta': meta}}


def sb_handler(route):
    """Supabase 를 흉내 냅니다 — Auth(로그인·user metadata PUT)와 글·사진·댓글 목록."""
    req = route.request
    url, m = req.url, req.method
    try:
        if '/auth/v1/user' in url and m == 'PUT':
            try:
                data = json.loads(req.post_data or '{}').get('data') or {}
            except Exception:
                data = {}
            ST['meta'].update(data)
            ST['puts'].append(data)
            route.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'id': UID, 'email': EMAIL, 'user_metadata': ST['meta']}))
            return
        if '/auth/v1/token' in url:
            ST['logins'] += 1
            route.fulfill(status=200, content_type='application/json', body=json.dumps({
                'access_token': 'test-token', 'refresh_token': 'r1', 'expires_in': 3600,
                'user': {'id': UID, 'email': EMAIL, 'user_metadata': ST['meta']}}))
            return
        if '/auth/v1/logout' in url:
            route.fulfill(status=204, body='')
            return
        if '/rest/v1/board_posts' in url:
            body = POSTS
            mt = re.search(r'[?&]id=eq\.([0-9a-f-]+)', url)
            if mt:
                body = [p for p in POSTS if p['id'] == mt.group(1)]
            route.fulfill(status=200, content_type='application/json', body=json.dumps(body))
            return
        if '/rest/v1/board_comments' in url:
            route.fulfill(status=200, content_type='application/json', body=json.dumps(CMTS))
            return
        if '/rest/v1/sky_photos' in url:
            body = PHOTOS
            mt = re.search(r'[?&]id=eq\.([0-9a-f-]+)', url)
            if mt:
                body = [p for p in PHOTOS if p['id'] == mt.group(1)]
            route.fulfill(status=200, content_type='application/json', body=json.dumps(body))
            return
    except Exception:
        pass
    route.fulfill(status=200, content_type='application/json', body='[]', headers={'content-range': '*/0'})


def seed(ctx, sess=None, extra=''):
    js = ("try{localStorage.setItem('bw.welcome.seen','1');"
          "localStorage.setItem('bw.deepExt','0');")
    if sess:
        # 새로고침(D17)에도 저장 세션이 남도록 — 없을 때만 심습니다.
        js += ("if(!localStorage.getItem('bw.auth.session.v1'))"
               "localStorage.setItem('bw.auth.session.v1', %s);" % json.dumps(json.dumps(sess)))
    js += ("localStorage.setItem('ob.logs', JSON.stringify(["
           "{date:'2026-11-29',place:'오산 세마동',equip:'맨눈',result:'성공'},"
           "{date:'2026-11-30',place:'화성 오산동',equip:'쌍안경',result:'부분 성공'}]));"
           "localStorage.setItem('ob.checklist', JSON.stringify({'0-0':true,'0-1':true,'1-0':true}));"
           "localStorage.setItem('bw.quiz.best2', JSON.stringify({k1:{s:7,d:60000,t:1,n:10}}));"
           "}catch(e){}")
    ctx.add_init_script(js + extra)


def new_ctx(br, base, hash='#mypage', mobile=True, viewport=(390, 844), sess=None, extra=''):
    vp = {'width': viewport[0], 'height': viewport[1]} if mobile else {'width': 1280, 'height': 800}
    ctx = br.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, locale='ko-KR',
                         timezone_id='Asia/Seoul', user_agent=T.UA if mobile else None,
                         service_workers='block')
    seed(ctx, sess, extra)
    ctx.route('**plwiefzmfqsfsriohzpd.supabase.co/**', sb_handler)
    ctx.route('**api.open-meteo.com**', lambda r: r.fulfill(
        status=200, content_type='application/json',
        body='{"hourly":{"time":[],"cloud_cover":[],"precipitation":[]}}'))
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:240]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:240])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.on('dialog', lambda d: d.accept())
    pg.goto(base + ('/mobile.html' if mobile else '/desktop.html') + hash, wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
      const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    return ctx, pg, errs


def num(v):
    try:
        return __builtins__['float'](str(v).strip()) if isinstance(__builtins__, dict) else __builtins__.float(str(v).strip())
    except Exception:
        return 999.0


def modal_open(pg):
    return pg.evaluate("""() => { const m = document.getElementById('authModal');
        return !!m && !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40; }""")


def close_modal(pg):
    if modal_open(pg):
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(350)


def open_more(pg, mobile=True):
    """☰ 더보기 열기 — 모바일은 하단 탭, 데스크톱은 헤더 ☰ 버튼."""
    pg.evaluate("""() => { const m = document.getElementById('moreMenu');
        if (m && m.hidden) { (document.getElementById('tabMore') || document.getElementById('btnMore')).click(); } }""")
    pg.wait_for_timeout(350)
    return not pg.evaluate("() => document.getElementById('moreMenu').hidden")


def ver_taps(pg, n, gap=120, touch=True):
    """☰ 더보기 맨 아래 버전 글자를 실제로 n번 누릅니다."""
    pg.evaluate("() => { const m = document.getElementById('moreMenu'); if (m) m.scrollTop = m.scrollHeight; }")
    pg.wait_for_timeout(250)
    r = pg.evaluate("""() => { const e = document.getElementById('appVer'); const b = e.getBoundingClientRect();
        return { x: b.left + b.width / 2, y: b.top + b.height / 2, w: b.width, h: b.height }; }""")
    for _ in range(n):
        if touch:
            pg.touchscreen.tap(r['x'], r['y'])
        else:
            pg.mouse.click(r['x'], r['y'])
        pg.wait_for_timeout(gap)
    return r


# ===================================================================== A
def part_a(br, base):
    reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = new_ctx(br, base, '#today')
    ok('A1 푸터에는 더 이상 숨은 입구가 없음', pg.evaluate(
        "() => !document.getElementById('auSecret') && !document.querySelector('footer .au-secret')"), '')
    ok('A2 입구는 ☰ 더보기 맨 아래 「별너울 v3.92」 버전 글자', pg.evaluate("""() => {
        const e = document.getElementById('appVer'); if (!e) return false;
        const menu = document.getElementById('moreMenu');
        return !!menu && menu.contains(e) && e.textContent.trim() === '별너울 v3.92'
          && e.hasAttribute('data-au-secret');
      }"""), pg.evaluate("() => (document.getElementById('appVer') || {}).textContent"))
    ok('A3 버전 글자는 글자 선택이 막혀 있음 (연타 중 선택되지 않음)',
       'none' in pg.evaluate("() => getComputedStyle(document.getElementById('appVer')).userSelect"), '')
    ok('A4 더보기 메뉴가 열린다', open_more(pg), '')
    pg.wait_for_timeout(2300)                     # 앞선 시험의 횟수를 지우고 시작
    ver_taps(pg, 14)
    pg.wait_for_timeout(400)
    ok('A5 120ms×14 에서는 열리지 않음', not modal_open(pg), '')
    pg.wait_for_timeout(2300)                     # 2초가 지나면 횟수 초기화
    ver_taps(pg, 7)
    pg.wait_for_timeout(2300)
    ver_taps(pg, 7)
    pg.wait_for_timeout(400)
    ok('A6 2초가 지나면 횟수가 처음부터 (7 + 2.3초 + 7 → 닫힘)', not modal_open(pg), '')
    pg.wait_for_timeout(2300)
    ver_taps(pg, 15)
    pg.wait_for_timeout(500)
    ok('A7 120ms×15 → 🛡️ 개발자 로그인 모달이 열림', modal_open(pg)
       and '개발자 로그인' in pg.inner_text('#authModal'), '')
    ok('A8 개발자 모달은 이메일이 채워지고 회원가입 탭이 없음',
       pg.input_value('#auEmail') == EMAIL and pg.locator('#authModal [data-au-tab]').count() == 0, '')
    ok('A9 모달이 열리면 더보기 메뉴는 닫힘', pg.evaluate("() => document.getElementById('moreMenu').hidden"), '')
    close_modal(pg)
    ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
    ok('A10 390px 가로 넘침 0 · 콘솔 오류 0', ov <= 1 and not errs, {'ov': ov, 'errs': errs[:3]})
    ctx.close()

    # 데스크톱 — 헤더 ☰ 더보기의 버전 글자를 마우스로 15번
    ctx, pg, errs = new_ctx(br, base, '#today', mobile=False)
    ok('A11 데스크톱 더보기 메뉴가 열린다', open_more(pg, False), '')
    ver_taps(pg, 15, touch=False)
    pg.wait_for_timeout(500)
    ok('A12 데스크톱 마우스 120ms×15 → 열림', modal_open(pg), '')
    ok('A13 데스크톱 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 단일 파일판(별너울지도.html)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    seed(ctx)
    ctx.route('**plwiefzmfqsfsriohzpd.supabase.co/**', sb_handler)
    pg = ctx.new_page()
    errs1 = []
    pg.on('pageerror', lambda e: errs1.append(str(e)[:200]))
    pg.goto(base + '/' + urllib.parse.quote('별너울지도.html'), wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true; const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    ok('A14 단일 파일판에 마이페이지 · 버전 입구가 들어 있음',
       pg.evaluate("() => !!document.querySelector('#mypage[data-view=\"mypage\"]') && !!document.getElementById('appVer')"), '')
    # 단일 파일판은 index.html 원본이라 상단 ☰(btnMore)를 씁니다.
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(300)
    ver_taps(pg, 15)
    pg.wait_for_timeout(500)
    ok('A15 단일 파일판 15번 → 🛡️ 개발자 로그인', modal_open(pg), '')
    ok('A16 단일 파일판 콘솔 오류 0', not errs1, errs1[:3])
    ctx.close()


# ===================================================================== B
def part_b(br, base):
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#today')
    ok('B1 비로그인 더보기 — 「로그인 · 회원가입」 버튼', open_more(pg)
       and pg.locator('#moreAccount [data-au-in]').count() == 1 and '로그인' in pg.inner_text('#moreAccount'), '')
    ok('B2 더보기 「마이페이지」 안내 문구', '로그인 / 내 정보 관리' in pg.inner_text('#moreAccountNote'),
       pg.inner_text('#moreAccountNote'))
    pg.click('#moreAccount [data-au-in]')
    pg.wait_for_timeout(500)
    ok('B3 누르면 로그인 모달이 열리고 더보기는 닫힘', modal_open(pg) and pg.locator('#authModal [data-au-tab]').count() == 2
       and pg.evaluate("() => document.getElementById('moreMenu').hidden"), '')
    close_modal(pg)
    # 더보기 → 마이페이지 링크
    pg.evaluate("""() => { const m = document.getElementById('moreMenu'); if (m.hidden)
        (document.getElementById('tabMore') || document.getElementById('btnMore')).click(); }""")
    pg.wait_for_timeout(300)
    pg.click('#moreMypageLink')
    pg.wait_for_timeout(600)
    ok('B4 마이페이지 링크 → #mypage 화면 · 메뉴 닫힘',
       pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'mypage'
       and pg.is_visible('#mypage') and pg.evaluate("() => document.getElementById('moreMenu').hidden"), '')
    ok('B5 비로그인 더보기 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 로그인 상태(개발자 계정)
    reset({'meta': {'nick': '개발자'}})
    ctx, pg, errs = new_ctx(br, base, '#today', sess=session({'nick': '개발자'}))
    ok('B6 로그인 더보기 — 닉네임·이메일·🛡️ 개발자·로그아웃', open_more(pg)
       and '개발자' in pg.inner_text('#moreAccount') and EMAIL in pg.inner_text('#moreAccount')
       and pg.locator('#moreAccount .au-adm').count() == 1
       and pg.locator('#moreAccount [data-au-out]').count() == 1, pg.inner_text('#moreAccount')[:120])
    ok('B7 더보기 마이페이지 설명에 내 닉네임', '개발자' in pg.inner_text('#moreAccountNote'), pg.inner_text('#moreAccountNote'))
    pg.click('#moreAccount [data-au-out]')
    pg.wait_for_timeout(700)
    ok('B8 로그아웃 → 세션 지움 · 다시 「로그인 · 회원가입」',
       pg.evaluate("() => !window.SkyAuth.isIn()") and
       pg.evaluate("() => !localStorage.getItem('bw.auth.session.v1')") and
       pg.locator('#moreAccount [data-au-in]').count() == 1, '')
    ok('B9 로그아웃 뒤 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ===================================================================== C
def part_c(br, base):
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#mypage')
    ok('C1 비로그인 마이페이지 — 로그인 안내 카드', pg.is_visible('#mypage')
       and '로그인' in pg.inner_text('#mpAccount') and pg.locator('#mpAccount [data-au-in]').count() == 1, '')
    ok('C2 비로그인도 내 활동 요약은 보임 (관측 2건 · 체크 3개)',
       '2건' in pg.inner_text('#mpActivity') and '3개 완료' in pg.inner_text('#mpActivity'),
       pg.inner_text('#mpActivity')[:120])
    ok('C3 비로그인 즐겨찾기·내 글은 로그인 안내',
       '로그인' in pg.inner_text('#mpFavList') and '로그인' in pg.inner_text('#mpList'), '')
    ok('C4 비로그인 마이페이지 콘솔 오류 0 · 넘침 0', not errs and pg.evaluate(
        "() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)") <= 1, errs[:3])
    ctx.close()

    reset({'meta': {'nick': '별보는중학생', 'favorites': [
        {'id': 'cat:m42', 'name': '오리온 대성운', 'sub': 'M42 · 성운', 'kind': 'cat',
         'ra': 83.82, 'dec': -5.39, 'addedAt': 1}]}})
    ctx, pg, errs = new_ctx(br, base, '#mypage', sess=session({'nick': '별보는중학생'}))
    acc = pg.inner_text('#mpAccount')
    ok('C5 로그인 계정 카드 — 닉네임·이메일·역할·로그아웃',
       '별보는중학생' in acc and EMAIL in acc and '역할' in acc and '🛡️ 개발자' in acc
       and pg.locator('#mpAccount [data-au-out]').count() == 1, acc[:120])
    ok('C6 내 게시글 2개(검토 대기 포함) · ⏳ 표시',
       '내가 쓴 첫 글' in pg.inner_text('#mpList') and '검토 대기 글' in pg.inner_text('#mpList')
       and '⏳ 검토 대기 중' in pg.inner_text('#mpList'), pg.inner_text('#mpList')[:140])
    pg.click('[data-mp-tab="photos"]')
    pg.wait_for_timeout(400)
    ok('C7 사진 탭 — 내가 올린 사진 + 검토 대기', '내가 찍은 오리온' in pg.inner_text('#mpList')
       and '⏳ 검토 대기 중' in pg.inner_text('#mpList'), pg.inner_text('#mpList')[:120])
    pg.click('[data-mp-tab="comments"]')
    pg.wait_for_timeout(400)
    ok('C8 댓글 탭 — 내 댓글', '내 댓글입니다' in pg.inner_text('#mpList'), pg.inner_text('#mpList')[:120])
    # 닉네임 변경 → PUT /auth/v1/user data:{nick}
    pg.click('[data-mp-tab="posts"]')
    pg.click('#mpNickBtn')
    pg.wait_for_timeout(300)
    pg.fill('#mpNickInput', '별보는중학생2')
    pg.click('#mpNickSave')
    pg.wait_for_timeout(900)
    ok('C9 닉네임 변경 → PUT /auth/v1/user data:{nick}',
       any(p.get('nick') == '별보는중학생2' for p in ST['puts']), ST['puts'][-1] if ST['puts'] else None)
    ok('C10 닉네임이 화면·저장 세션에 바로 반영',
       '별보는중학생2' in pg.inner_text('#mpAccount')
       and pg.evaluate("() => JSON.parse(localStorage.getItem('bw.auth.session.v1')).user.nick") == '별보는중학생2', '')
    # 내 글 → 게시판 상세
    pg.click('[data-mp-post]')
    pg.wait_for_timeout(900)
    ok('C11 내 글을 누르면 게시판으로 이동해 그 글 상세가 열림',
       pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'board'
       and pg.is_visible('#bdModal') and '내가 쓴 첫 글' in pg.inner_text('#bdModal'), '')
    ok('C12 마이페이지 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ===================================================================== D
def cat_id(pg):
    return pg.evaluate("""() => { const c = document.querySelector('#catalog .obj-card[data-obj]:not([data-obj=""])');
        return c ? c.getAttribute('data-obj') : ''; }""")


def part_d(br, base):
    # ---- D1 비로그인: ☆ → 안내 토스트 + 로그인 모달, 로그인하면 이어서 저장
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#catalog')
    cid = cat_id(pg)
    pg.evaluate("(id) => window.OneulBam.openObject(id)", cid)
    pg.wait_for_timeout(600)
    ok('D1 도감 상세에 ☆ 즐겨찾기 버튼', pg.locator('#modalBody .fav-btn').count() == 1
       and '☆ 즐겨찾기' in pg.inner_text('#modalBody .fav-btn'), '')
    pg.click('#modalBody .fav-btn')
    pg.wait_for_timeout(600)
    toast = pg.inner_text('#toast') if pg.locator('#toast').count() else ''
    ok('D2 비로그인 ☆ → 「로그인하면 … 저장할 수 있어요」 안내 + 로그인 모달',
       '로그인하면 천체 즐겨찾기를 계정에 저장할 수 있어요' in toast and modal_open(pg), toast[:100])
    pg.fill('#auEmail', EMAIL)
    pg.fill('#auPw', 'test1234')
    pg.click('#auSubmit')
    pg.wait_for_timeout(1400)
    favs = [p.get('favorites') for p in ST['puts'] if 'favorites' in p]
    ok('D3 로그인을 마치면 그 천체까지 이어서 저장 (PUT data.favorites)',
       ST['logins'] >= 1 and favs and favs[-1] and favs[-1][0].get('id') == 'cat:' + cid, favs[-1] if favs else None)
    ok('D4 버튼이 ⭐ 즐겨찾기됨 으로 바뀜', '⭐ 즐겨찾기됨' in pg.inner_text('#modalBody .fav-btn'), '')
    ok('D5 비로그인 유도 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---- D2·D3 로그인 상태: 도감에서 담기/빼기, 라이브 카드, 전천 지도 인스펙터
    reset({'meta': {'nick': '별보는중학생'}})
    ctx, pg, errs = new_ctx(br, base, '#catalog', sess=session())
    cid = cat_id(pg)
    pg.evaluate("(id) => window.OneulBam.openObject(id)", cid)
    pg.wait_for_timeout(600)
    pg.click('#modalBody .fav-btn')
    pg.wait_for_timeout(700)
    f1 = [p for p in ST['puts'] if 'favorites' in p]
    ok('D6 로그인 상태 ☆ → 계정에 저장(PUT) · ⭐ 표시',
       f1 and any(x['id'] == 'cat:' + cid for x in f1[-1]['favorites'])
       and '⭐ 즐겨찾기됨' in pg.inner_text('#modalBody .fav-btn'), f1[-1] if f1 else None)
    ok('D7 저장 세션에도 즉시 반영 (새로고침해도 남음)',
       pg.evaluate("() => (JSON.parse(localStorage.getItem('bw.auth.session.v1')).user.meta || {}).favorites.length") == 1, '')
    pg.click('#modalBody .fav-btn')
    pg.wait_for_timeout(700)
    f2 = [p for p in ST['puts'] if 'favorites' in p]
    ok('D8 다시 누르면 해제 — 다시 ☆ · 계정에서 빠짐',
       f2 and not any(x['id'] == 'cat:' + cid for x in f2[-1]['favorites'])
       and '☆ 즐겨찾기' in pg.inner_text('#modalBody .fav-btn'), f2[-1] if f2 else None)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)
    # 라이브 하늘 정보 카드 (별을 눌렀을 때 열리는 카드)
    pg.evaluate("""() => { window.__views.go('live');
        window.OneulBam.skyCard({ raH: 5.59, decD: -5.39, name: '오리온 대성운', sub: '성운 · M42', mag: 4 }); }""")
    pg.wait_for_timeout(700)
    ok('D9 라이브 하늘 정보 카드에 ☆ 즐겨찾기', pg.locator('#modalBody .fav-btn').count() == 1, '')
    pg.click('#modalBody .fav-btn')
    pg.wait_for_timeout(700)
    f3 = [p for p in ST['puts'] if 'favorites' in p]
    ok('D10 라이브 카드에서 담김 — 계정에 저장', f3 and len(f3[-1]['favorites']) == 1, f3[-1] if f3 else None)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)
    # 전천 지도 인스펙터
    pg.evaluate("(id) => { window.__views.go('skymap'); window.OneulBam.showInspector('dso', id); }", cid)
    pg.wait_for_timeout(700)
    ok('D11 전천 지도 인스펙터에 ☆ 즐겨찾기 버튼', pg.locator('#skyInspector .fav-btn').count() == 1,
       pg.inner_text('#skyInspector')[:80].replace('\n', ' | '))
    pg.click('#skyInspector .fav-btn')
    pg.wait_for_timeout(700)
    f4 = [p for p in ST['puts'] if 'favorites' in p]
    ok('D12 인스펙터에서 담기/해제가 계정에 저장됨', f4 and len(f4[-1]['favorites']) in (1, 2), f4[-1] if f4 else None)
    # 마이페이지 ⭐ 목록
    pg.evaluate("() => window.__views.go('mypage')")
    pg.wait_for_timeout(700)
    txt = pg.inner_text('#mpFavList')
    ok('D13 마이페이지 ⭐ 즐겨찾기 목록에 천체 표시', '오리온 대성운' in txt or '⭐' in txt, txt[:120])
    ok('D14 각 줄에 도감 상세 · 🎯 라이브 조준 · ☆ 해제',
       pg.locator('#mpFavList [data-mp-fav-open]').count() >= 1
       and pg.locator('#mpFavList [data-mp-fav-aim]').count() >= 1
       and pg.locator('#mpFavList [data-mp-fav-del]').count() >= 1, '')
    n_before = pg.locator('#mpFavList [data-fav-row]').count()
    pg.locator('#mpFavList [data-mp-fav-aim]').first.click()
    pg.wait_for_timeout(800)
    ok('D15 🎯 라이브 조준 → 라이브 화면 + 그 천체 인스펙터',
       pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'live', '')
    pg.evaluate("() => window.__views.go('mypage')")
    pg.wait_for_timeout(500)
    pg.locator('#mpFavList [data-mp-fav-del]').first.click()
    pg.wait_for_timeout(800)
    ok('D16 ☆ 해제 → 목록에서 빠지고 계정에서도 빠짐',
       pg.locator('#mpFavList [data-fav-row]').count() == n_before - 1
       and len(ST['meta'].get('favorites') or []) == n_before - 1,
       ST['meta'].get('favorites'))
    # 새로고침 뒤 유지
    pg.reload(wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
    pg.evaluate("() => window.__views.go('mypage')")
    pg.wait_for_timeout(700)
    ok('D17 새로고침해도 로그인·즐겨찾기 유지',
       pg.evaluate("() => window.SkyAuth.isIn()")
       and pg.locator('#mpFavList [data-fav-row]').count() == n_before - 1,
       pg.inner_text('#mpFavList')[:120])
    ok('D18 로그인 즐겨찾기 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ===================================================================== E
def part_e(base):
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
    fav = (ROOT / 'favorites.js').read_text(encoding='utf-8') if (ROOT / 'favorites.js').exists() else ''
    mine = (ROOT / 'mypage.js').read_text(encoding='utf-8') if (ROOT / 'mypage.js').exists() else ''
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E1 app.js APP_RELEASE 39 · APP_PATCH 2 (v3.92)',
       "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '2',
       {'patch': pm.group(1) if pm else None})
    ok('E2 sw.js 캐시 2026-12-02.3', "var VERSION = '2026-12-02.3'" in sw, '')
    ok('E3 index.html 정적 표기 v3.92 (v3.89 없음)',
       '별너울 v3.92' in html and '별너울 v3.89' not in html, '')
    ok('E4 README 에 39.0 절', '## 2026-12-02 업데이트 (39.0)' in rd, '')
    ok('E5 auth.js — 입구는 #appVer · 푸터 #auSecret 제거',
       "getElementById('appVer')" in auth and "id = 'auSecret'" not in auth, '')
    ok('E6 favorites.js — 계정 metadata(favorites) 저장 · 비로그인 로그인 유도',
       'favorites' in fav and 'requireLogin' in fav and '로그인하면 천체 즐겨찾기를 계정에 저장할 수 있어요' in fav, '')
    ok('E7 mypage.js — 닉네임 변경(PUT) · 내 글·사진·댓글 · 즐겨찾기',
       'updateProfile({ nick' in mine and 'board_comments' in mine and 'mpFavList' in mine, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E8 %s — 마이페이지·버전 badge·즐겨찾기 포함' % label,
           'data-view="mypage"' in doc and '별너울 v3.92' in doc
           and ('window.SkyFav' in doc or 'favorites.js' in doc) and 'cookieFloatToggle' in doc, '')
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        try:
            body = urllib.request.urlopen(host + '/desktop.html', timeout=25).read().decode('utf-8', 'ignore')
        except Exception as e:
            ok('E9 %s 실서버 응답' % label, False, str(e)[:120])
            continue
        ok('E9 %s 실서버가 v3.92 · 마이페이지 서빙' % label,
           '별너울 v3.92' in body and 'data-view="mypage"' in body, host)


# ===================================================================== F
def part_f(br, base):
    for w, h, mobile, label in ((390, 844, True, '390px 모바일'), (1280, 800, False, '1280px 데스크톱')):
        reset({'meta': {'nick': '별보는중학생'}})
        ctx, pg, errs = new_ctx(br, base, '#mypage', mobile=mobile, viewport=(w, h), sess=session())
        ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        pg.evaluate("() => window.__views.go('today')")
        pg.wait_for_timeout(400)
        ov2 = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        ok('F %s — 마이페이지 가로 넘침 0 · 콘솔 오류 0' % label, ov <= 1 and ov2 <= 1 and not errs,
           {'mypage': ov, 'today': ov2, 'errs': errs[:3]})
        ctx.close()


def part_g(br, base):
    """🍪 떠다니는 쿠키 — 40px · 무중력 부유 · 벽 튕김 · 버튼 위에서 흐려짐 · 숨기기/다시 켜기."""
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#today')
    st0 = pg.evaluate("() => SpaceUI.cookieFloat()")
    op0 = pg.evaluate("() => getComputedStyle(document.querySelector('.cookie-float-btn')).opacity")
    ok('G1 쿠키는 40px · 살짝 반투명', st0['w'] == 40 and st0['h'] == 40 and num(op0) <= 0.95, {'st': st0, 'opacity': op0})
    pg.wait_for_timeout(1600)
    st1 = pg.evaluate("() => SpaceUI.cookieFloat()")
    ok('G2 저절로 떠다닌다 (1.6초에 5px 이상)', abs(st1['x'] - st0['x']) + abs(st1['y'] - st0['y']) >= 5,
       {'from': [st0['x'], st0['y']], 'to': [st1['x'], st1['y']]})
    ok('G3 움직이는 속도는 초당 14~20px', 13 <= math.hypot(st1['vx'], st1['vy']) <= 21,
       {'vx': st1['vx'], 'vy': st1['vy']})
    inside, seen = True, []
    for _ in range(8):
        pg.wait_for_timeout(450)
        s = pg.evaluate("() => SpaceUI.cookieFloat()")
        b = s['bounds']
        if not (b['left'] - 1 <= s['x'] <= b['right'] + 1 and b['top'] - 1 <= s['y'] <= b['bottom'] + 1):
            inside = False
        seen.append([s['x'], s['y']])
    ok('G4 헤더 아래 ~ 탭바 위, 좌우 끝을 벗어나지 않는다', inside, seen[:4])
    # 오른쪽 벽에 붙여 두면 다음 프레임에 왼쪽으로 튕겨 나옴
    pg.evaluate("() => { const b = SpaceUI.cookieFloat().bounds; SpaceUI.moveCookieFloat(b.right, Math.round((b.top + b.bottom) / 2)); }")
    pg.wait_for_timeout(400)
    st2 = pg.evaluate("() => SpaceUI.cookieFloat()")
    ok('G5 오른쪽 벽에 부딪히면 왼쪽으로 튕긴다 (vx < 0)', st2['vx'] < 0 and st2['x'] <= st2['bounds']['right'], st2)
    # 버튼 위로 옮기면 살짝 더 투명해짐
    box = pg.evaluate("""() => { const list = Array.prototype.slice.call(document.querySelectorAll('#today button'));
        const b = list.filter(el => { const r = el.getBoundingClientRect();
            return r.width > 60 && r.height > 20 && r.top > 120 && r.bottom < innerHeight - 90; })[0];
        if (!b) return null;
        const r = b.getBoundingClientRect();
        return { x: Math.round(r.left + r.width / 2 - 20), y: Math.round(r.top + r.height / 2 - 20) }; }""")
    pg.evaluate("(p) => { if (p) SpaceUI.moveCookieFloat(p.x, p.y); }", box)
    pg.wait_for_timeout(500)
    over = pg.evaluate("() => ({ over: document.getElementById('cookieFloat').classList.contains('is-over'), op: getComputedStyle(document.getElementById('cookieFloat')).opacity })")
    ok('G6 버튼 위를 지나면 살짝 더 투명해진다 (class is-over · opacity < 0.6)', over['over'] and num(over['op']) < 0.6, over)
    # 숨기기 — 서랍 안 버튼
    pg.evaluate("() => SpaceUI.openCookie()")
    pg.wait_for_timeout(600)
    ok('G7 쿠키 서랍에 「떠다니는 쿠키 숨기기」 버튼', pg.locator('[data-ck="float-off"]').count() == 1,
       pg.inner_text('[data-ck="float-off"]') if pg.locator('[data-ck="float-off"]').count() else '')
    pg.click('[data-ck="float-off"]')
    pg.wait_for_timeout(500)
    ok('G8 숨기기 → 즉시 사라지고 localStorage 에 기억',
       pg.evaluate("() => getComputedStyle(document.getElementById('cookieFloat')).display") == 'none'
       and pg.evaluate("() => localStorage.getItem('bw.cookie.hidden.v1')") == '1', '')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)
    pg.reload(wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
    ok('G9 새로고침해도 숨긴 채로 유지 · 더보기 스위치는 「꺼짐」',
       pg.evaluate("() => getComputedStyle(document.getElementById('cookieFloat')).display") == 'none'
       and pg.evaluate("() => (document.getElementById('cookieFloatState') || {}).textContent") == '꺼짐',
       pg.evaluate("() => (document.getElementById('cookieFloatState') || {}).textContent"))
    pg.evaluate("() => { (document.getElementById('tabMore') || document.getElementById('btnMore')).click(); }")
    pg.wait_for_timeout(400)
    ok('G10 ☰ 더보기에 「🍪 떠다니는 우주 쿠키」 켜기/끄기 스위치',
       pg.locator('#cookieFloatToggle').count() == 1
       and pg.get_attribute('#cookieFloatToggle', 'aria-checked') == 'false', '')
    pg.click('#cookieFloatToggle')
    pg.wait_for_timeout(600)
    ok('G11 스위치로 다시 켜기 → 보이고 · 켜짐 · 더보기는 열린 채',
       pg.evaluate("() => getComputedStyle(document.getElementById('cookieFloat')).display") != 'none'
       and pg.evaluate("() => localStorage.getItem('bw.cookie.hidden.v1')") == '0'
       and pg.evaluate("() => (document.getElementById('cookieFloatState') || {}).textContent") == '켜짐'
       and not pg.evaluate("() => document.getElementById('moreMenu').hidden"), '')
    ok('G12 쿠키 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # prefers-reduced-motion — 제자리에
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block',
                         reduced_motion='reduce')
    seed(ctx)
    ctx.route('**plwiefzmfqsfsriohzpd.supabase.co/**', sb_handler)
    ctx.route('**api.open-meteo.com**', lambda r: r.fulfill(status=200, content_type='application/json',
        body='{"hourly":{"time":[],"cloud_cover":[],"precipitation":[]}}'))
    pg = ctx.new_page()
    pg.goto(base + '/mobile.html#today', wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
    a = pg.evaluate("() => SpaceUI.cookieFloat()")
    pg.wait_for_timeout(1200)
    b = pg.evaluate("() => SpaceUI.cookieFloat()")
    ok('G13 prefers-reduced-motion 이면 움직이지 않는다', a['x'] == b['x'] and a['y'] == b['y'], {'a': [a['x'], a['y']], 'b': [b['x'], b['y']]})
    ctx.close()
    # 전체 쿠키 개수 문구
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#today')
    pg.evaluate("() => SpaceUI.openCookie()")
    pg.wait_for_timeout(900)
    body = pg.inner_text('#cookieDrawer')
    bad = [w for w in ('2,000개', '2000개', '개 중', '전체 2', '/ 2,000', '우주 쿠키 2') if w in body]
    ok('G14 쿠키 서랍에 전체 개수·번호가 보이지 않는다', not bad, {'bad': bad, 'body': body[:160]})
    pg.evaluate("() => { const b = document.querySelector('#cookieDrawer [data-ck=\"all\"]'); if (b) b.click(); }")
    pg.wait_for_timeout(800)
    lst = pg.inner_text('#cookieDrawer')
    bad2 = [w for w in ('2,000개', '2000개', '개 중', '/ 2,000', '보고 있는 쿠키') if w in lst]
    ok('G15 전체 모아보기에도 총량·진행 숫자가 없다', not bad2, {'bad': bad2, 'body': lst[:160]})
    ok('G16 쿠키 서랍 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def part_h(br, base):
    """확장 성도(로컬) 별 위계 — 대표 별보다 언제나 작고 어둡고, 등급이 어두울수록 단조 감소."""
    reset({})
    ctx, pg, errs = new_ctx(br, base, '#live')
    sh = pg.evaluate("""() => { const o = {};
        [5, 5.5, 6, 6.5, 7, 7.5, 8, 9, 10, 11, 12].forEach(m => { o['d' + m] = LiveSky.deepShape('local', m); });
        o.g14 = LiveSky.deepShape('gaia', 14);
        return o; }""")
    mains = [3.0, 2.1, 1.5, 1.05]                    # 대표 별 반지름(1·3·4·4.5등 이하)
    maxr = max(sh[k]['r'] for k in sh if k.startswith('d'))
    maxa = max(sh[k]['a'] for k in sh if k.startswith('d'))
    ok('H1 확장 성도 별은 모두 대표 별(4.2~6.5등 1.05px·α0.70)보다 작고 어둡다',
       maxr < min(mains) and maxa < 0.70, {'r': round(maxr, 2), 'a': round(maxa, 2)})
    seq = ['d5', 'd5.5', 'd6', 'd6.5', 'd7', 'd7.5', 'd8', 'd9', 'd10', 'd11', 'd12']
    mono = all(sh[a]['r'] >= sh[b]['r'] and sh[a]['a'] >= sh[b]['a'] for a, b in zip(seq, seq[1:]))
    ok('H2 등급이 어두워질수록 반지름·알파가 단조 감소', mono,
       [[k, round(sh[k]['r'], 2), round(sh[k]['a'], 2)] for k in ('d5', 'd7.5', 'd12')])
    ok('H3 후광은 6등보다 밝은 별에만 · 대표 별 광휘(2.2~2.8px)보다 작게',
       (sh['d5'].get('halo') or 0) <= 2.05 and (sh['d6'].get('halo') or 0) == 0 and (sh['d7.5'].get('halo') or 0) == 0,
       {'d5': sh['d5'].get('halo'), 'd6': sh['d6'].get('halo')})
    pg.evaluate("() => { const b = document.getElementById('deepExtBtn'); if (b && b.getAttribute('aria-pressed') !== 'true') b.click(); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => LiveSky.setView(180, 45, 1.2)")
    pg.wait_for_timeout(1600)
    live = pg.evaluate("() => ({ maxA: OneulBam.live.deepMaxAlpha, shown: OneulBam.live.deepShown, lim: OneulBam.live.deepLimit })")
    ok('H4 1.2° 라이브에서 그린 확장 성도 별의 최대 알파가 0.62 이하 (확장 성도 켜짐)',
       live['shown'] > 0 and live['maxA'] <= 0.62, live)
    ok('H5 확장 성도 콘솔 오류 0', not errs, errs[:3])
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
        part_d(br, base)
        part_e(base)
        part_f(br, base)
        part_g(br, base)
        part_h(br, base)
        br.close()
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.87 %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:300])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
