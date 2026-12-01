#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔐 별너울 v3.85 — 로그인 · 본인 글 수정/삭제 · 개발자(관리자) 모드

  A  비로그인 전체 이용 — 게시판·사진첩 읽기/검색, 배지, 콘솔 오류 0
  B  글쓰기 클릭 → 로그인 모달 → 바로 회원가입 → 원래 글쓰기 흐름 이어짐
     (+ INSERT 가 Authorization: Bearer <access_token> 으로 나가는지)
  C  본인 글 수정(PATCH)·삭제(DELETE) — 남의 글에는 버튼이 없음
  D  댓글 쓰기·수정·삭제 (내 댓글만 버튼 · 남의 댓글은 버튼 없음)
  E  사진 올리기(로그인 필요) → 정보 수정 → 삭제(Storage 파일까지)
  F  로그인하면 사용자 피드백 회신 이메일 자동 채움
  J  사전 검토 — 새 글은 pending, 올린 사람·개발자만 보고, 개발자 승인 뒤 전체 공개
  G  푸터 글자 없는 영역 15번(2초 이내) → 🛡️ 개발자 로그인
     · 개발자 계정이면 타인 글·댓글·사진 삭제 버튼 + 🛡️ 배지
     · 14번에서는 열리지 않음 · 일반 계정에는 타인 글 삭제 버튼 없음
  H  390px — 가로 넘침 0 · 쿠키 서랍 「전체 쿠키 모아보기」 한 줄
  I  버전 — APP_PATCH 5 · sw 2026-12-01.4 · 네 판 「v3.85」 · README 38.5

Supabase(Auth·REST·Storage) 요청은 **전부 이 파일 안에서 가로채 모의 응답**합니다.
실서버 DB에는 어떤 계정·글도 남기지 않습니다.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/test_v385.py
"""
import json
import pathlib
import re
import sys
import threading
import urllib.parse
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok

SB_HOST = 'plwiefzmfqsfsriohzpd.supabase.co'
ADMIN_EMAIL = 'lucasorange@naver.com'
ADMIN_PW = 'adminpw123'
USER = {'id': '11111111-1111-4111-8111-111111111111', 'email': 'byeol@test.com', 'pw': 'pw1234', 'nick': '별보미'}
USER2 = {'id': '33333333-3333-4333-8333-333333333333', 'email': 'other@test.com', 'pw': 'pw1234', 'nick': '다른사람'}
ADMIN = {'id': '22222222-2222-4222-8222-222222222222', 'email': ADMIN_EMAIL, 'pw': ADMIN_PW, 'nick': '개발자'}


# ---------------------------------------------------------------- 모의 서버
class Mock:
    def __init__(self):
        self.lock = threading.Lock()
        self.users = {u['email']: u for u in (USER, USER2, ADMIN)}
        self.tokens = {}          # access_token -> email
        self.posts = []
        self.comments = []
        self.photos = []
        self.calls = []           # (method, path, auth, body)
        self.seq = 0

    def nid(self):
        self.seq += 1
        return str(uuid.UUID(int=self.seq + 1000))

    def who(self, headers):
        a = (headers or {}).get('authorization') or ''
        if a.lower().startswith('bearer '):
            return self.tokens.get(a[7:].strip())
        return None

    def seed(self):
        now = '2026-12-01T00:10:00+00:00'
        self.posts = [
            {'id': 'p-other', 'created_at': now, 'category': '관측후기', 'title': '다른 사람의 관측 후기',
             'body': '어젯밤 오리온을 봤습니다.', 'nick': '다른사람', 'likes': 2, 'user_id': USER2['id'],
             'status': 'approved'},
            {'id': 'p-old', 'created_at': '2026-11-30T12:00:00+00:00', 'category': '자유', 'title': '게시판 첫 글',
             'body': '반갑습니다.', 'nick': '별너울', 'likes': 0, 'user_id': None, 'status': 'approved'},
        ]
        self.comments = [
            {'id': 'c-other', 'post_id': 'p-other', 'created_at': now, 'nick': '다른사람', 'body': '저도 봤어요!',
             'user_id': USER2['id']},
        ]
        self.photos = [
            {'id': 'ph-other', 'created_at': now, 'title': '다른 사람 사진', 'target': '달', 'shot_date': '2026-11-30',
             'shot_time': '22:00', 'place': '서울', 'gear': '폰', 'nick': '다른사람', 'memo': '달',
             'image_path': 'other.jpg', 'w': 800, 'h': 600, 'user_id': USER2['id'], 'status': 'approved'},
        ]


MOCK = Mock()


def cors():
    return {
        'content-type': 'application/json; charset=utf-8',
        'access-control-allow-origin': '*',
        'access-control-allow-headers': '*',
        'access-control-allow-methods': 'GET,POST,PATCH,DELETE,OPTIONS',
        'access-control-expose-headers': '*',
    }


def send(route, data, status=200):
    route.fulfill(status=status, headers=cors(), body=json.dumps(data, ensure_ascii=False))


def token_for(email):
    t = 'tok-' + email.split('@')[0] + '-' + str(uuid.uuid4())[:8]
    with MOCK.lock:
        MOCK.tokens[t] = email
    return t


def session(user):
    return {
        'access_token': token_for(user['email']),
        'token_type': 'bearer',
        'expires_in': 3600,
        'expires_at': 9999999999,
        'refresh_token': 'rt-' + user['email'],
        'user': {'id': user['id'], 'email': user['email'], 'aud': 'authenticated',
                 'user_metadata': {'nick': user['nick']}},
    }


def handler(route, request):
    url = urllib.parse.urlparse(request.url)
    path = url.path
    q = urllib.parse.parse_qs(url.query)
    headers = request.headers or {}
    body = None
    try:
        body = json.loads(request.post_data or 'null')
    except Exception:
        body = None
    method = request.method.upper()

    if method == 'OPTIONS':
        route.fulfill(status=204, headers=cors(), body='')
        return

    with MOCK.lock:
        MOCK.calls.append((method, path + ('?' + url.query if url.query else ''), headers.get('authorization', ''), body))

    # ---------------------------------------------------------------- Auth
    if path == '/auth/v1/signup':
        email = (body or {}).get('email', '')
        pw = (body or {}).get('password', '')
        if not email or len(pw) < 6:
            send(route, {'code': 'weak_password', 'msg': 'Password should be at least 6 characters'}, 422)
            return
        if email in MOCK.users:
            send(route, {'code': 'user_already_exists', 'msg': 'User already registered'}, 422)
            return
        u = {'id': str(uuid.uuid4()), 'email': email, 'pw': pw,
             'nick': ((body or {}).get('data') or {}).get('nick') or email.split('@')[0]}
        MOCK.users[email] = u
        send(route, session(u), 200)
        return

    if path == '/auth/v1/token' and q.get('grant_type') == ['password']:
        email = (body or {}).get('email', '')
        pw = (body or {}).get('password', '')
        u = MOCK.users.get(email)
        if not u or u['pw'] != pw:
            send(route, {'error_code': 'invalid_credentials', 'msg': 'Invalid login credentials'}, 400)
            return
        send(route, session(u), 200)
        return

    if path == '/auth/v1/token' and q.get('grant_type') == ['refresh_token']:
        rt = (body or {}).get('refresh_token', '')
        email = rt[3:] if rt.startswith('rt-') else ''
        u = MOCK.users.get(email)
        if not u:
            send(route, {'error': 'invalid_grant'}, 400)
            return
        send(route, session(u), 200)
        return

    if path == '/auth/v1/logout':
        send(route, {}, 204)
        return

    # ---------------------------------------------------------------- REST
    me = MOCK.who(headers)

    if path == '/storage/v1/object/sky-photos/' or path.startswith('/storage/v1/object/sky-photos/'):
        key = path.rsplit('/', 1)[-1]
        if method == 'POST':
            if not me:
                route.fulfill(status=403, headers=cors(), body=json.dumps({'message': 'new row violates row-level security policy'}))
                return
            send(route, {'Key': 'sky-photos/' + key, 'Id': str(uuid.uuid4())}, 200)
            return
        if method == 'DELETE':
            owner = None
            for ph in MOCK.photos:
                if ph.get('image_path') == key:
                    owner = ph.get('user_id')
            if not me:
                route.fulfill(status=403, headers=cors(), body='{}')
                return
            if me != ADMIN_EMAIL and owner != MOCK.users[me]['id']:
                route.fulfill(status=403, headers=cors(), body=json.dumps({'message': 'not owner'}))
                return
            send(route, {}, 200)
            return
        send(route, {}, 404)
        return

    if path == '/rest/v1/rpc/like_board_post':
        pid = (body or {}).get('p_id')
        for p in MOCK.posts:
            if p['id'] == pid:
                p['likes'] = int(p.get('likes') or 0) + 1
                send(route, p['likes'], 200)
                return
        send(route, 0, 200)
        return

    if path == '/rest/v1/board_posts':
        if method == 'GET':
            rows = list(MOCK.posts)
            if 'category' in q:
                rows = [r for r in rows if r['category'] == q['category'][0].replace('eq.', '')]
            if 'offset' in q:
                off = int(q['offset'][0] or 0)
                rows = rows[off:]
            send(route, rows)
            return
        if method == 'POST':
            if not me:
                route.fulfill(status=401, headers=cors(), body=json.dumps({'message': 'new row violates row-level security policy'}))
                return
            row = dict(body or {})
            row['id'] = 'p-' + MOCK.nid()
            row['created_at'] = '2026-12-01T08:20:00+00:00'
            row['likes'] = 0
            row['user_id'] = MOCK.users[me]['id']
            MOCK.posts.insert(0, row)
            send(route, [row], 201)
            return
        if method in ('PATCH', 'DELETE'):
            pid = (q.get('id', ['eq.'])[0]).replace('eq.', '')
            hit = [p for p in MOCK.posts if p['id'] == pid]
            if not hit:
                send(route, [], 200)
                return
            p = hit[0]
            if not me or (me != ADMIN_EMAIL and p.get('user_id') != MOCK.users[me]['id']):
                route.fulfill(status=403, headers=cors(), body=json.dumps({'message': 'no permission'}))
                return
            if method == 'PATCH':
                for k in ('title', 'body', 'category', 'nick', 'status'):
                    if k in (body or {}):
                        p[k] = body[k]
                send(route, [p], 200)
            else:
                MOCK.posts = [x for x in MOCK.posts if x['id'] != pid]
                send(route, [], 204)
            return

    if path == '/rest/v1/board_comments':
        if method == 'GET':
            pid = (q.get('post_id', ['eq.'])[0]).replace('eq.', '')
            send(route, [c for c in MOCK.comments if c['post_id'] == pid])
            return
        if method == 'POST':
            if not me:
                route.fulfill(status=401, headers=cors(), body=json.dumps({'message': 'rls'}))
                return
            row = dict(body or {})
            row['id'] = 'c-' + MOCK.nid()
            row['created_at'] = '2026-12-01T08:25:00+00:00'
            row['user_id'] = MOCK.users[me]['id']
            MOCK.comments.append(row)
            send(route, [row], 201)
            return
        if method in ('PATCH', 'DELETE'):
            cid = (q.get('id', ['eq.'])[0]).replace('eq.', '')
            hit = [c for c in MOCK.comments if c['id'] == cid]
            if not hit:
                send(route, [], 200)
                return
            c = hit[0]
            if not me or (me != ADMIN_EMAIL and c.get('user_id') != MOCK.users[me]['id']):
                route.fulfill(status=403, headers=cors(), body=json.dumps({'message': 'no permission'}))
                return
            if method == 'PATCH':
                c['body'] = (body or {}).get('body', c['body'])
                send(route, [c], 200)
            else:
                MOCK.comments = [x for x in MOCK.comments if x['id'] != cid]
                send(route, [], 204)
            return

    if path == '/rest/v1/sky_photos':
        if method == 'GET':
            send(route, list(MOCK.photos))
            return
        if method == 'POST':
            if not me:
                route.fulfill(status=401, headers=cors(), body=json.dumps({'message': 'rls'}))
                return
            row = dict(body or {})
            row['created_at'] = '2026-12-01T08:30:00+00:00'
            row['user_id'] = MOCK.users[me]['id']
            MOCK.photos.insert(0, row)
            send(route, [row], 201)
            return
        if method in ('PATCH', 'DELETE'):
            pid = (q.get('id', ['eq.'])[0]).replace('eq.', '')
            hit = [p for p in MOCK.photos if p['id'] == pid]
            if not hit:
                send(route, [], 200)
                return
            p = hit[0]
            if not me or (me != ADMIN_EMAIL and p.get('user_id') != MOCK.users[me]['id']):
                route.fulfill(status=403, headers=cors(), body=json.dumps({'message': 'no permission'}))
                return
            if method == 'PATCH':
                for k, v in (body or {}).items():
                    p[k] = v
                send(route, [p], 200)
            else:
                MOCK.photos = [x for x in MOCK.photos if x['id'] != pid]
                send(route, [], 204)
            return

    route.fulfill(status=404, headers=cors(), body='{}')


# ------------------------------------------------------------------- 도우미
def ctx_page(br, base, hash_='#board', w=390, h=844):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    def dispatch(route, request):
        u = str(request.url)
        if SB_HOST in u:
            handler(route, request)
        else:
            route.continue_()
    ctx.route('**/*', dispatch)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.on('dialog', lambda d: d.accept())
    pg.goto(base + '/mobile.html' + hash_, wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
        const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    return ctx, pg, errs


def login(pg, email, pw):
    pg.wait_for_selector('#authModal:not([hidden])', timeout=6000)
    pg.fill('#auEmail', email)
    pg.fill('#auPw', pw)
    pg.click('#auSubmit')
    pg.wait_for_timeout(900)


def store(pg):
    return pg.evaluate("() => { try { return JSON.parse(localStorage.getItem('bw.auth.session.v1')||'null'); } catch(e){ return null; } }")


def reset_mock():
    MOCK.tokens.clear()
    MOCK.calls.clear()
    MOCK.users = {u['email']: dict(u) for u in (USER, USER2, ADMIN)}
    MOCK.seed()


# ----------------------------------------------------------------------- A
def test_guest(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    txt = pg.inner_text('#bdList')
    ok('A1 비로그인 — 게시판 글 목록이 그대로 보임', '다른 사람의 관측 후기' in txt and '게시판 첫 글' in txt, txt[:120])
    ok('A2 비로그인 — 로그인·회원가입 버튼과 안내 배지', pg.is_visible('#board [data-au-in]') and
       '로그인 없이' in pg.inner_text('#board .au-bar'), pg.inner_text('#board .au-bar'))
    ok('A3 비로그인 — 글 카드에는 수정/삭제 버튼이 없음', pg.locator('#bdList [data-bd-edit]').count() == 0, '')
    pg.evaluate("() => { location.hash = '#mysky'; }")
    pg.wait_for_timeout(700)
    ok('A4 비로그인 — 내가 찍은 하늘 사진도 보임', pg.locator('#msGrid .ms-card').count() >= 1,
       pg.inner_text('#msCount')[:80])
    mine_txt = pg.inner_text('#mysky .au-bar')
    ok('A5 비로그인 — 사진첩에도 로그인 버튼 배지', pg.is_visible('#mysky [data-au-in]'), mine_txt)
    ok('A6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- B
def test_signup_and_post(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    pg.click('#bdNew')
    pg.wait_for_selector('#authModal:not([hidden])', timeout=5000)
    ok('B1 「새 글 쓰기」 → 로그인 모달', '글을 쓰려면 로그인이 필요합니다' in pg.inner_text('#authModal'),
       pg.inner_text('#auTitle'))
    ok('B2 글쓰기 폼은 아직 열리지 않음', pg.is_hidden('#bdForm'), '')
    pg.evaluate("() => document.querySelector('[data-au-tab=\"signup\"]').click()")
    pg.wait_for_timeout(250)
    ok('B3 「바로 회원가입」 탭 → 닉네임 칸이 나타남', pg.is_visible('#auNick') and '가입하고 시작하기' in pg.inner_text('#auSubmit'), '')
    pg.fill('#auEmail', 'newbie@test.com')
    pg.fill('#auPw', 'pw1234')
    pg.fill('#auNick', '새별')
    pg.click('#auSubmit')
    pg.wait_for_timeout(1000)
    s = store(pg)
    ok('B4 가입 즉시 로그인 — 세션이 localStorage 에 저장됨',
       bool(s and s.get('access_token') and s.get('user', {}).get('email') == 'newbie@test.com'), s and list(s.keys()))
    ok('B5 가입 뒤 원래 하던 「새 글 쓰기」 흐름이 이어짐', pg.is_visible('#bdForm'), '')
    ok('B6 글쓰기 폼에 내 닉네임이 채워짐', pg.input_value('#bdNick') == '새별', pg.input_value('#bdNick'))
    pg.fill('#bdTtl', '테스트 관측 후기')
    pg.fill('#bdTxt', '모의 서버에만 저장되는 글이에요.')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(1000)
    posts = [c for c in MOCK.calls if c[0] == 'POST' and c[1].startswith('/rest/v1/board_posts')]
    ok('B7 글 올리기 요청에 Authorization: Bearer <access_token> 이 붙음',
       bool(posts) and posts[-1][2].startswith('Bearer tok-'), posts[-1][2] if posts else 'no call')
    ok('B8 올린 글이 목록에 나타나고 「내 글」 표시', '테스트 관측 후기' in pg.inner_text('#bdList') and
       '내 글' in pg.inner_text('#bdList'), pg.inner_text('#bdList')[:120])
    ok('B9 로그인 뒤 배지에 닉네임·이메일·로그아웃', '새별' in pg.inner_text('#board .au-bar') and
       pg.is_visible('#board [data-au-out]'), pg.inner_text('#board .au-bar'))
    ok('B10 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- C
def test_edit_delete_post(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    pg.click('#bdNew')
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_selector('#bdForm:not([hidden])', timeout=5000)
    pg.fill('#bdTtl', '고칠 글')
    pg.fill('#bdTxt', '처음 내용')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(900)
    pid = MOCK.posts[0]['id']
    # 내 글 열기
    pg.click('#bdList .bd-post')
    pg.wait_for_timeout(500)
    ok('C1 내 글 상세에 수정·삭제 버튼', pg.is_visible('#bdModal [data-bd-edit]') and pg.is_visible('#bdModal [data-bd-del]'), '')
    pg.click('#bdModal [data-bd-edit]')
    pg.wait_for_timeout(400)
    ok('C2 수정 폼에 원래 내용이 채워짐', pg.input_value('#bdTtl') == '고칠 글' and pg.input_value('#bdTxt') == '처음 내용',
       pg.input_value('#bdTtl'))
    pg.fill('#bdTtl', '고친 글 제목')
    pg.fill('#bdTxt', '고친 내용입니다')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(1000)
    patch = [c for c in MOCK.calls if c[0] == 'PATCH' and c[1].startswith('/rest/v1/board_posts')]
    ok('C3 수정이 PATCH 로 나가고 Bearer 토큰이 붙음', bool(patch) and patch[-1][2].startswith('Bearer '), patch[-1][2] if patch else '')
    ok('C4 수정 결과가 화면과 서버에 반영', '고친 글 제목' in pg.inner_text('#bdList')
       and any(p['id'] == pid and p['title'] == '고친 글 제목' for p in MOCK.posts), pg.inner_text('#bdList')[:100])
    # 남의 글에는 버튼 없음
    pg.evaluate("() => { document.querySelector('#bdModal [data-bd-close]').click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('다른 사람의 관측 후기') >= 0); c.click(); }""")
    pg.wait_for_timeout(600)
    ok('C5 남의 글에는 수정·삭제 버튼 없음', pg.locator('#bdModal [data-bd-del]').count() == 0, '')
    # 내 글 삭제
    pg.evaluate("() => { document.querySelector('#bdModal [data-bd-close]').click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('고친 글 제목') >= 0); c.click(); }""")
    pg.wait_for_timeout(500)
    pg.click('#bdModal [data-bd-del]')       # confirm 자동 수락
    pg.wait_for_timeout(900)
    dele = [c for c in MOCK.calls if c[0] == 'DELETE' and c[1].startswith('/rest/v1/board_posts')]
    ok('C6 삭제가 DELETE 로 나가고 목록에서 사라짐', bool(dele) and '고친 글 제목' not in pg.inner_text('#bdList')
       and not any(p['id'] == pid for p in MOCK.posts), [c[1] for c in dele])
    ok('C7 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- D
def test_comments(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    # 내 글 하나 만들기
    pg.click('#bdNew')
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_selector('#bdForm:not([hidden])', timeout=5000)
    pg.fill('#bdTtl', '댓글 실험 글')
    pg.fill('#bdTxt', '댓글 테스트')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(900)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('댓글 실험 글') >= 0); c.click(); }""")
    pg.wait_for_timeout(700)
    ok('D1 남의 댓글에는 수정·삭제 버튼 없음', pg.locator('#bdModal [data-cmt-id="c-other"] [data-bd-cedit]').count() == 0, '')
    pg.fill('#bdCmtBody', '첫 댓글입니다')
    pg.click('#bdModal [data-bd-cmt]')
    pg.wait_for_timeout(900)
    ok('D2 댓글 등록 — 화면에 나타남', '첫 댓글입니다' in pg.inner_text('#bdComments'), pg.inner_text('#bdComments')[:120])
    ok('D3 내 댓글에만 수정·삭제 버튼', pg.locator('#bdComments [data-bd-cedit]').count() == 1, '')
    pg.click('#bdComments [data-bd-cedit]')
    pg.wait_for_timeout(300)
    pg.fill('#bdCmtEdit', '고친 댓글')
    pg.click('#bdComments [data-bd-csave]')
    pg.wait_for_timeout(900)
    ok('D4 댓글 수정 반영', '고친 댓글' in pg.inner_text('#bdComments'), pg.inner_text('#bdComments')[:120])
    pg.click('#bdComments [data-bd-cdel]')
    pg.wait_for_timeout(900)
    ok('D5 댓글 삭제 반영', '고친 댓글' not in pg.inner_text('#bdComments')
       and not any(c.get('body') == '고친 댓글' for c in MOCK.comments), pg.inner_text('#bdComments')[:120])
    ok('D6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- E
def test_photo(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#mysky')
    pg.evaluate("() => document.querySelector('[data-ms-new]').click()")
    pg.wait_for_selector('#authModal:not([hidden])', timeout=5000)
    ok('E1 사진 올리기 → 로그인 모달', '로그인' in pg.inner_text('#auTitle'), pg.inner_text('#auTitle'))
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_selector('#msForm:not([hidden])', timeout=6000)
    ok('E2 로그인 뒤 사진 올리기 폼이 이어서 열림', pg.is_visible('#msTitle'), '')
    pg.set_input_files('#msFile', str(ROOT / 'assets' / 'mysky' / 'sample-moon.jpg'))
    pg.wait_for_timeout(1800)
    pg.fill('#msTitle', '내가 찍은 달')
    pg.fill('#msTarget', '달')
    pg.fill('#msPlace', '오산')
    pg.click('#msSubmit')
    pg.wait_for_timeout(2500)
    up = [c for c in MOCK.calls if c[0] == 'POST' and c[1].startswith('/storage/v1/object/sky-photos')]
    row = [c for c in MOCK.calls if c[0] == 'POST' and c[1].startswith('/rest/v1/sky_photos')]
    ok('E3 Storage 업로드·표 저장 모두 Bearer 토큰으로 나감',
       bool(up) and bool(row) and up[-1][2].startswith('Bearer ') and row[-1][2].startswith('Bearer '),
       {'storage': up[-1][2] if up else '', 'row': row[-1][2] if row else ''})
    ok('E4 올린 사진이 카드로 보이고 「내 사진」 표시', '내가 찍은 달' in pg.inner_text('#msGrid')
       and '내 사진' in pg.inner_text('#msGrid'), pg.inner_text('#msCount')[:80])
    # 수정
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#msGrid .ms-card')]
        .find(e => e.textContent.indexOf('내가 찍은 달') >= 0); c.click(); }""")
    pg.wait_for_timeout(600)
    ok('E5 내 사진 상세에 수정·삭제 버튼', pg.is_visible('#msModal [data-ms-edit]') and pg.is_visible('#msModal [data-ms-del]'), '')
    pg.click('#msModal [data-ms-edit]')
    pg.wait_for_timeout(500)
    pg.fill('#msTitle', '고친 달 사진')
    pg.click('#msSubmit')
    pg.wait_for_timeout(1200)
    ok('E6 사진 정보 수정이 반영됨', '고친 달 사진' in pg.inner_text('#msGrid'), pg.inner_text('#msCount')[:80])
    # 삭제
    pg.wait_for_timeout(400)
    if pg.is_hidden('#msModal'):
        pg.evaluate("""() => { const c = [...document.querySelectorAll('#msGrid .ms-card')]
            .find(e => e.textContent.indexOf('고친 달 사진') >= 0); c.click(); }""")
        pg.wait_for_timeout(600)
    pg.click('#msModal [data-ms-del]')
    pg.wait_for_timeout(1200)
    dst = [c for c in MOCK.calls if c[0] == 'DELETE' and c[1].startswith('/storage/v1/object/sky-photos')]
    dr = [c for c in MOCK.calls if c[0] == 'DELETE' and c[1].startswith('/rest/v1/sky_photos')]
    ok('E7 삭제가 Storage 파일과 표 모두 지움', bool(dst) and bool(dr), {'storage': len(dst), 'row': len(dr)})
    ok('E8 사진이 목록에서 사라짐', '고친 달 사진' not in pg.inner_text('#msGrid'), pg.inner_text('#msCount')[:80])
    ok('E9 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- F
def test_feedback(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    pg.click('#bdNew')
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_timeout(600)
    pg.evaluate("() => { const f = document.getElementById('bdForm'); if (f) f.hidden = true, f.innerHTML=''; }")
    pg.evaluate("() => window.Feedback.open()")
    pg.wait_for_selector('#feedbackDrawer:not([hidden])', timeout=5000)
    try:
        pg.wait_for_function("() => { const i = document.getElementById('fbContact'); return !!i && i.value.length > 3; }", timeout=4000)
    except Exception:
        pass
    val = pg.input_value('#fbContact')
    ok('F1 로그인하면 피드백 회신 이메일이 자동으로 채워짐', val == USER['email'], val)
    ok('F2 안내 문구도 함께 표시', pg.is_visible('#fbContactNote') and '별보미' in pg.inner_text('#fbContactNote'),
       pg.inner_text('#fbContactNote')[:100])
    pg.fill('#fbContact', '')
    ok('F3 사용자가 지우면 빈 칸으로 둘 수 있음', pg.input_value('#fbContact') == '', '')
    ok('F4 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------------------------------- G
def tap_secret(pg, n, gap=180):
    # v3.87 — 개발자 입구는 ☰ 더보기 맨 아래 「별너울 v3.8x」 버전 글자입니다.
    for _ in range(n):
        pg.eval_on_selector('#appVer', 'e => e.click()')
        pg.wait_for_timeout(gap)


def test_admin(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    ok('G1 푸터에는 더 이상 숨은 입구가 없음', pg.evaluate(
        "() => !document.getElementById('auSecret') && !document.querySelector('footer .au-secret')"), '')
    bad = pg.evaluate("""() => { const e = document.getElementById('appVer');
        const menu = document.getElementById('moreMenu');
        return { text: e ? e.textContent.trim() : '', inMenu: !!(e && menu && menu.contains(e)),
                 secret: !!(e && e.hasAttribute('data-au-secret')) }; }""")
    ok('G2 입구는 ☰ 더보기 맨 아래 버전 글자 (v3.87)',
       bad['inMenu'] and bad['secret'] and bad['text'].startswith('별너울 v3.'), bad)
    tap_secret(pg, 14)
    ok('G3 14번 누를 때는 개발자 로그인이 열리지 않음', pg.is_hidden('#authModal'), '')
    pg.wait_for_timeout(2300)     # 2초가 지나면 횟수가 처음부터
    tap_secret(pg, 10)
    ok('G4 2초가 지나면 횟수가 초기화됨 (10+10 이어도 닫힘)', pg.is_hidden('#authModal'), '')
    tap_secret(pg, 4)
    ok('G5 14번까지는 그대로 닫혀 있음', pg.is_hidden('#authModal'), '')
    tap_secret(pg, 1)
    pg.wait_for_selector('#authModal:not([hidden])', timeout=4000)
    ok('G6 2초 안에 15번 연속 → 🛡️ 개발자 로그인 모달', '개발자 로그인' in pg.inner_text('#authModal'),
       pg.inner_text('#auTitle'))
    ok('G7 개발자 모달은 이메일이 미리 채워지고 회원가입 탭이 없음',
       pg.input_value('#auEmail') == ADMIN_EMAIL and pg.locator('#authModal [data-au-tab]').count() == 0,
       pg.input_value('#auEmail'))
    pg.fill('#auPw', ADMIN_PW)
    pg.click('#auSubmit')
    pg.wait_for_timeout(1200)
    ok('G8 개발자 계정 로그인 성공', bool(pg.evaluate("() => window.SkyAuth.isAdmin()")), '')
    ok('G9 🛡️ 개발자 배지 — 게시판·사진첩·상단 헤더',
       pg.locator('#board .au-adm').count() == 1 and pg.locator('#mysky .au-adm').count() == 1
       and pg.is_visible('#auAdminFlag'), {
           'board': pg.locator('#board .au-adm').count(),
           'mysky': pg.locator('#mysky .au-adm').count(),
           'flag': pg.locator('#auAdminFlag').count()})
    # 다른 사람 글
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('다른 사람의 관측 후기') >= 0); c.click(); }""")
    pg.wait_for_timeout(700)
    ok('G10 개발자는 다른 사람 글에도 수정·삭제 버튼', pg.is_visible('#bdModal [data-bd-edit]')
       and pg.is_visible('#bdModal [data-bd-del]'), '')
    ok('G11 다른 사람 댓글에도 수정·삭제 버튼', pg.locator('#bdModal [data-cmt-id="c-other"] [data-bd-cdel]').count() == 1, '')
    pg.click('#bdModal [data-bd-del]')
    pg.wait_for_timeout(1000)
    ok('G12 개발자가 다른 사람 글 삭제 — 실제로 지워짐',
       not any(p['id'] == 'p-other' for p in MOCK.posts) and '다른 사람의 관측 후기' not in pg.inner_text('#bdList'), '')
    # 다른 사람 사진
    pg.evaluate("() => { location.hash = '#mysky'; }")
    pg.wait_for_timeout(800)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#msGrid .ms-card')]
        .find(e => e.textContent.indexOf('다른 사람 사진') >= 0); c.click(); }""")
    pg.wait_for_timeout(700)
    ok('G13 개발자는 다른 사람 사진도 삭제 버튼', pg.is_visible('#msModal [data-ms-del]'), '')
    pg.click('#msModal [data-ms-del]')
    pg.wait_for_timeout(1200)
    ok('G14 개발자가 다른 사람 사진 삭제 — Storage·표 모두 지움',
       not any(p['id'] == 'ph-other' for p in MOCK.photos)
       and any(c[0] == 'DELETE' and c[1].startswith('/storage/v1/object/sky-photos') for c in MOCK.calls), '')
    ok('G15 개발자 모드 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 일반 계정으로는 타인 글 삭제 버튼이 없어야 함
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    pg.click('#bdNew')
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_timeout(500)
    ok('G16 일반 계정에는 개발자 배지가 없음', pg.locator('#auAdminFlag').count() == 0
       and pg.locator('#board .au-adm').count() == 0, '')
    pg.evaluate("() => { const f = document.getElementById('bdForm'); if (f) { f.hidden = true; f.innerHTML=''; } }")
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('다른 사람의 관측 후기') >= 0); c.click(); }""")
    pg.wait_for_timeout(600)
    ok('G17 일반 계정에는 타인 글 삭제·수정 버튼이 없음', pg.locator('#bdModal [data-bd-del]').count() == 0
       and pg.locator('#bdModal [data-bd-edit]').count() == 0, '')
    ctx.close()


# ----------------------------------------------------------------------- H
def test_layout(br, base):
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    overflow = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    ok('H1 390px 게시판 가로 넘침 0', overflow <= 0, overflow)
    pg.click('#bdNew')
    pg.wait_for_selector('#authModal:not([hidden])', timeout=5000)
    ow = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    ok('H2 390px 로그인 모달 가로 넘침 0', ow <= 0, ow)
    ok('H3 로그인 모달 카드가 화면 안에 들어옴', pg.evaluate(
        "() => { const b = document.querySelector('#authModal .au-card').getBoundingClientRect();"
        " return b.width <= window.innerWidth && b.height <= window.innerHeight; }"), '')
    pg.evaluate("() => window.SkyAuth.close()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.querySelector('#cookieFloat .cookie-float-btn').click()")
    pg.wait_for_timeout(1200)
    btn = pg.evaluate("""() => { const b = document.querySelector('#cookieDrawer .sd-foot [data-ck="all"]');
        if (!b) return null; const r = b.getBoundingClientRect();
        const cs = getComputedStyle(b);
        return {w: Math.round(r.width), h: Math.round(r.height), ws: cs.whiteSpace,
                scrollH: b.scrollHeight, text: b.textContent}; }""")
    ok('H4 390px 「전체 쿠키 모아보기」가 한 줄 (두 줄로 접히지 않음)',
       bool(btn) and btn['h'] <= 42 and btn['w'] >= 110, btn)
    of2 = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    ok('H5 390px 쿠키 서랍 열어도 가로 넘침 0', of2 <= 0, of2)
    ok('H6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()



# ----------------------------------------------------------------------- J
def test_moderation(br, base):
    """사전 검토 — 올리면 pending, 올린 사람과 개발자만 보고, 개발자 승인 뒤 전체 공개."""
    reset_mock()
    ctx, pg, errs = ctx_page(br, base, '#board')
    pg.click('#bdNew')
    login(pg, USER['email'], USER['pw'])
    pg.wait_for_selector('#bdForm:not([hidden])', timeout=5000)
    pg.fill('#bdTtl', '승인 흐름 글')
    pg.fill('#bdTxt', '아직 공개 전이어야 합니다.')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(1000)
    post = [c for c in MOCK.calls if c[0] == 'POST' and c[1].startswith('/rest/v1/board_posts')]
    body = (post[-1][3] if post else {}) or {}
    ok('J1 새 글은 status=pending 으로 저장됨', body.get('status') == 'pending'
       and any(p.get('title') == '승인 흐름 글' and p.get('status') == 'pending' for p in MOCK.posts),
       {'body': body.get('status'), 'db': [p.get('status') for p in MOCK.posts][:3]})
    ok('J2 등록 안내 — “검토 후(최대 5분 이내) 전체 공개됩니다”',
       '검토 후' in (pg.text_content('#toast') or ''), pg.text_content('#toast'))
    ok('J3 올린 사람에게는 「검토 대기 중」으로 보임', '검토 대기 중' in pg.inner_text('#bdList'),
       pg.inner_text('#bdList')[:120])
    ctx.close()

    # 비로그인 방문자에게는 보이지 않음
    ctx2, pg2, errs2 = ctx_page(br, base, '#board')
    ok('J4 다른 사람(비로그인)에게는 승인 흐름 글이 보이지 않음',
       '승인 흐름 글' not in pg2.inner_text('#bdList') and '다른 사람의 관측 후기' in pg2.inner_text('#bdList'),
       pg2.inner_text('#bdList')[:120])
    ctx2.close()

    # 개발자 — 승인 대기 목록 + 승인
    ctx3, pg3, errs3 = ctx_page(br, base, '#board')
    tap_secret(pg3, 15)
    pg3.wait_for_selector('#authModal:not([hidden])', timeout=5000)
    pg3.fill('#auPw', ADMIN_PW)
    pg3.click('#auSubmit')
    pg3.wait_for_timeout(1200)
    ok('J5 개발자는 승인 흐름 글을 ⏳ 승인 대기로 봄', '승인 흐름 글' in pg3.inner_text('#bdList')
       and '승인 대기' in pg3.inner_text('#bdList'), pg3.inner_text('#bdList')[:140])
    pg3.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
        .find(e => e.textContent.indexOf('승인 흐름 글') >= 0); c.click(); }""")
    pg3.wait_for_timeout(600)
    ok('J6 상세에 [✅ 승인] 버튼', pg3.is_visible('#bdModal [data-bd-approve]'), '')
    pg3.click('#bdModal [data-bd-approve]')
    pg3.wait_for_timeout(1100)
    ok('J7 승인 PATCH(status=approved) 후 대기 배지가 사라짐',
       any(p.get('title') == '승인 흐름 글' and p.get('status') == 'approved' for p in MOCK.posts)
       and '승인 대기' not in pg3.inner_text('#bdList'), pg3.inner_text('#bdList')[:120])
    pg3.evaluate("() => { document.querySelector('#bdModal [data-bd-close]').click(); }")
    pg3.wait_for_timeout(300)
    ok('J8 개발자 콘솔 오류 0', not errs3, errs3[:3])
    ctx3.close()

    # 승인 뒤에는 모두에게 공개
    ctx4, pg4, errs4 = ctx_page(br, base, '#board')
    ok('J9 승인 뒤 비로그인 방문자에게도 보임', '승인 흐름 글' in pg4.inner_text('#bdList')
       and '검토 대기' not in pg4.inner_text('#bdList'), pg4.inner_text('#bdList')[:140])
    ctx4.close()

    # 사진도 같은 흐름
    reset_mock()
    ctx5, pg5, errs5 = ctx_page(br, base, '#mysky')
    pg5.evaluate("() => document.querySelector('[data-ms-new]').click()")
    login(pg5, USER['email'], USER['pw'])
    pg5.wait_for_selector('#msForm:not([hidden])', timeout=6000)
    pg5.set_input_files('#msFile', str(ROOT / 'assets' / 'mysky' / 'sample-orion.jpg'))
    pg5.wait_for_timeout(1800)
    pg5.fill('#msTitle', '검토 대기 사진')
    pg5.fill('#msTarget', 'M42')
    pg5.fill('#msPlace', '오산')
    pg5.click('#msSubmit')
    pg5.wait_for_timeout(2600)
    ok('J10 사진도 status=pending 으로 올라감', any(p.get('title') == '검토 대기 사진' and p.get('status') == 'pending'
       for p in MOCK.photos), [p.get('status') for p in MOCK.photos][:3])
    ok('J11 사진 카드에 검토 대기 표시', '검토 대기' in pg5.inner_text('#msGrid'), pg5.inner_text('#msCount')[:80])
    ctx5.close()
    ctx6, pg6, errs6 = ctx_page(br, base, '#mysky')
    ok('J12 다른 사람에게는 검토 대기 사진이 보이지 않음', '검토 대기 사진' not in pg6.inner_text('#msGrid'), '')
    ctx6.close()

    # 개발자가 사진을 승인하면 전체 공개
    ctx7, pg7, errs7 = ctx_page(br, base, '#mysky')
    tap_secret(pg7, 15)
    pg7.wait_for_selector('#authModal:not([hidden])', timeout=5000)
    pg7.fill('#auPw', ADMIN_PW)
    pg7.click('#auSubmit')
    pg7.wait_for_timeout(1300)
    ok('J13 개발자에게는 검토 대기 사진이 ⏳ 승인 대기로 보임', '검토 대기 사진' in pg7.inner_text('#msGrid')
       and '승인 대기' in pg7.inner_text('#msGrid'), pg7.inner_text('#msCount')[:80])
    pg7.evaluate("""() => { const c = [...document.querySelectorAll('#msGrid .ms-card')]
        .find(e => e.textContent.indexOf('검토 대기 사진') >= 0); c.click(); }""")
    pg7.wait_for_timeout(700)
    ok('J14 사진 상세에 [✅ 승인] 버튼', pg7.is_visible('#msModal [data-ms-approve]'), '')
    pg7.click('#msModal [data-ms-approve]')
    pg7.wait_for_timeout(1300)
    ok('J15 사진 승인 PATCH — status approved 로 바뀜',
       any(p.get('title') == '검토 대기 사진' and p.get('status') == 'approved' for p in MOCK.photos),
       [p.get('status') for p in MOCK.photos][:3])
    ok('J16 개발자 화면에서 승인 배지가 사라짐', '승인 대기' not in pg7.inner_text('#msCount'), pg7.inner_text('#msCount')[:80])
    ctx7.close()
    ctx8, pg8, errs8 = ctx_page(br, base, '#mysky')
    ok('J17 승인 뒤에는 비로그인 방문자에게도 사진이 보임', '검토 대기 사진' in pg8.inner_text('#msGrid'), '')
    ctx8.close()


# ----------------------------------------------------------------------- I
def test_version():
    # v3.86 부터는 세부 수정판 번호가 올라가므로 '5 이상'으로 확인합니다(동작 변경 없음).
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    rel = re.search(r"const APP_RELEASE = '(\d+)'", app)
    ok('I1 APP_RELEASE 39 이상 (v3.85 이후 계속 올라감)',
       bool(rel) and int(rel.group(1)) >= 39, {'release': rel.group(1) if rel else None,
                                               'patch': pm.group(1) if pm else None})
    ok('I2 sw.js VERSION 2026-12-0x.x · auth.js 가 코어 캐시에 포함',
       re.search(r"var VERSION = '2026-12-\d+\.\d+'", sw) is not None and "'./auth.js'" in sw, '')
    pages = ['index.html', 'mobile.html', 'desktop.html', '별너울지도.html']
    bad = [f for f in pages if not re.search(r'별너울 v3\.(8[5-9]|9\d)', (ROOT / f).read_text(encoding='utf-8'))]
    ok('I3 네 판 모두 「별너울 v3.85 이후」', not bad, {'bad': bad})
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('I4 README 에 38.5 절(v3.85) 기록이 남아 있음', '38.5' in rd and 'v3.85' in rd, '')
    auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
    ok('I5 auth.js — 개발자 이메일은 코드에 있고 비밀번호는 없음',
       'lucasorange@naver.com' in auth and 'adminpw' not in auth.lower(), '')
    for f in ['index.html', 'mobile.html', 'desktop.html']:
        ok('I6 %s 에 auth.js 스크립트 포함' % f, 'src="auth.js"' in (ROOT / f).read_text(encoding='utf-8'), '')


def main():
    srv, base = T.local_server()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for fn in [test_guest, test_signup_and_post, test_edit_delete_post, test_comments,
                       test_photo, test_feedback, test_admin, test_moderation, test_layout]:
                try:
                    fn(br, base)
                except Exception as e:
                    ok(fn.__name__ + ' 실행', False, repr(e)[:300])
            br.close()
    finally:
        srv.shutdown()
    test_version()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.85 결과: %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:260])


if __name__ == '__main__':
    main()
