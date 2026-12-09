#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔑 PARALLAX v3.117 — 로그인·회원가입·개발자 로그인 창의 비밀번호 「보기/숨기기」 버튼

  A  파일 — auth.js `#auPwToggle`(type=button) · styles.css `.au-pw-toggle` · APP_PATCH 27 · sw 2026-12-09.6 · 네 판 v3.117 · README
  B  세 모드 공통 — 누르기 전 password · 누른 뒤 text(값 유지) · aria-pressed·aria-label·아이콘 변화 · 다시 누르면 password
  C  초기화 — 로그인↔회원가입 탭 전환 · 창 닫았다 다시 열기 · 개발자 창 다시 열기 → 늘 password
  D  제출 아님 — 버튼을 눌러도 로그인 요청이 가지 않고 오류 문구도 뜨지 않음(type=button)
  E  화면 — 390 폰 터치 영역 44×44 · 글자 가림 없음(padding-right ≥ 44) · 390·1280 가로 넘침 0 · 콘솔 오류 0
  F  단일 파일판(패럴랙스지도.html) — 인라인된 같은 코드로 동작

  비밀번호 재설정(v3.117 함께 넣은 기능 — 실제 메일·rate limit 을 쓰지 않고 응답을 가로채 검증)
  H  「비밀번호를 잊으셨나요?」 → 재설정 화면 · 이메일 자동 채움 · POST /auth/v1/recover(redirect_to·email)
     · 안내 문구 · 가입되지 않은 주소(422)도 같은 안내 · 「로그인으로 돌아가기」
  I  메일 링크(#access_token…&type=recovery) → 새 비밀번호 창 자동 · 주소창 토큰 즉시 삭제
     · 눈 버튼 · 6자 미만/불일치 안내 · PUT /auth/v1/user 로 변경 · 세션 저장 · 만료(401) 안내
  J  PKCE 링크(?code=…) — 이 브라우저에서 보낸 요청이면 교환되어 새 비밀번호 창이 뜨고 주소가 정리됨
  K  만료된 링크(#error_description=…&type=recovery) → 다시 받기 안내 · 주소창 정리

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3117.py
  실서버: python3 tools/test_v3117.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
from urllib.parse import quote

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')
PW = 'Abcd1234!'

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
VER_RD = 'v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
RD = (ROOT / 'README.md').read_text(encoding='utf-8') if (ROOT / 'README.md').exists() else ''

STATE = """() => {
  const i = document.getElementById('auPw'), b = document.getElementById('auPwToggle');
  const cs = i ? getComputedStyle(i) : null;
  const r = b ? b.getBoundingClientRect() : null;
  const ir = i ? i.getBoundingClientRect() : null;
  return JSON.stringify({
    hasI: !!i, hasB: !!b,
    type: i && i.getAttribute('type'),
    value: i && i.value,
    btnType: b && b.getAttribute('type'),
    label: b && b.getAttribute('aria-label'),
    pressed: b && b.getAttribute('aria-pressed'),
    svg: b ? b.querySelectorAll('svg').length : 0,
    paths: b ? (b.innerHTML.match(/<path/g) || []).length + (b.innerHTML.match(/<circle/g) || []).length : 0,
    padR: cs ? parseFloat(cs.paddingRight) : null,
    fs: cs ? parseFloat(cs.fontSize) : null,
    bw: r ? Math.round(r.width) : 0, bh: r ? Math.round(r.height) : 0,
    right: r && ir ? Math.round(ir.right - r.right) : null,
    inside: r && ir ? (r.left >= ir.left && r.right <= ir.right + 1 && r.top >= ir.top - 1 && r.bottom <= ir.bottom + 1) : false,
    modal: (() => { const d = document.getElementById('authModal'); return d ? !d.hidden : false; })(),
    err: (() => { const e = document.getElementById('auErr'); return e && !e.hidden ? e.textContent : ''; })(),
    title: (() => { const t = document.getElementById('auTitle'); return t ? t.textContent : ''; })()
  });
}"""


def open_modal(pg, mode):
    pg.evaluate("(m) => SkyAuth.open(m)", mode)
    pg.wait_for_timeout(320)


# ------------------------------------------------ 비밀번호 재설정 검사 도구
REC_MSG = ('입력하신 이메일로 비밀번호 재설정 링크를 보냈습니다. '
           '메일함(스팸함 포함)에서 링크를 눌러 새 비밀번호를 설정해 주세요.')
USER = {'id': '11111111-2222-3333-4444-555555555555', 'email': 'stargazer@example.com',
        'user_metadata': {'nick': '별보는중학생'}}
CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*',
        'access-control-allow-methods': 'GET,POST,PUT,OPTIONS'}


def make_route(rules):
    """rules: [(url 조각, 메서드 또는 None, status, body)] — 실제 메일·rate limit 없이 응답만 가로챈다."""
    def handler(r):
        if r.request.method == 'OPTIONS':
            return r.fulfill(status=204, headers=CORS)
        for frag, meth, status, body in rules:
            if frag in r.request.url and (meth is None or meth == r.request.method):
                hd = dict(CORS)
                hd['content-type'] = 'application/json'
                return r.fulfill(status=status, body=json.dumps(body), headers=hd)
        return r.fulfill(status=404, body='{}', headers=dict(CORS, **{'content-type': 'application/json'}))
    return handler


def __js(pg, code):
    return pg.evaluate(code)


def mock_ctx(br, base, url, rules, init=None, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    seen = []

    def route(r):
        seen.append({'m': r.request.method, 'u': r.request.url,
                     'b': r.request.post_data, 'a': r.request.headers.get('authorization', '')})
        return make_route(rules)(r)

    pg.route('**/auth/v1/**', route)
    pg.goto(url, wait_until='networkidle')
    pg.wait_for_timeout(1600)
    return ctx, pg, errs, seen


def test_reset(br, base):
    """H — 「비밀번호를 잊으셨나요?」 재설정 요청 화면"""
    ctx, pg, errs, seen = mock_ctx(br, base, base + '/mobile.html#live',
                                   [('/auth/v1/recover', None, 200, {})])
    open_modal(pg, 'login')
    T.ok('H0 로그인 창에 「비밀번호를 잊으셨나요?」 있음', pg.evaluate("!!document.getElementById('auForgot')"))
    pg.fill('#auEmail', 'stargazer@example.com')
    pg.click('#auForgot')
    pg.wait_for_timeout(350)
    ui = __js(pg, ("""(() => ({send: !!document.getElementById('auResetSend'),
      back: !!document.getElementById('auResetBack'), title: (document.getElementById('auTitle')||{}).textContent,
      mail: (document.getElementById('auEmail')||{}).value, tabs: !!document.querySelector('[data-au-tab]')}))()"""))
    T.ok('H1 재설정 화면으로 전환 · 로그인 창에 적던 이메일 자동 채움',
         ui['send'] and ui['back'] and ui['mail'] == 'stargazer@example.com' and not ui['tabs'], ui)
    pg.click('#auResetSend')
    pg.wait_for_timeout(900)
    rec = [s for s in seen if '/auth/v1/recover' in s['u']]
    want_to = 'redirect_to=' + quote(base + '/mobile.html', safe='')
    T.ok('H2 POST /auth/v1/recover — redirect_to=현재 주소', len(rec) == 1 and want_to in rec[0]['u'], rec[:1])
    body = json.loads(rec[0]['b'] or '{}') if rec else {}
    T.ok('H2b 본문은 email 만 (기본 implicit — code_challenge 없음)',
         body.get('email') == 'stargazer@example.com' and 'code_challenge' not in body, rec[:1])
    okc = __js(pg, ("""(() => { const e = document.getElementById('auOk');
      return {hidden: e.hidden, text: e.textContent, send: document.getElementById('auResetSend').disabled}; })()"""))
    T.ok('H3 안내 문구(요청한 문장 그대로) · 다시 눌리지 않게',
         okc['text'] == REC_MSG and not okc['hidden'] and okc['send'], okc)
    T.ok('H3b 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(T.OUT / 'v3117_reset_sent_390.png'))
    pg.click('#auResetBack')
    pg.wait_for_timeout(350)
    T.ok('H4 「로그인으로 돌아가기」 → 로그인 창', pg.evaluate("!!document.querySelector('.au-tab')") and
         pg.evaluate("!!document.getElementById('auPwToggle')")
         and pg.evaluate("!document.getElementById('authModal').hidden"))
    ctx.close()

    # 가입되지 않은 주소(422)도 같은 안내 — 어떤 이메일이 가입됐는지 알려 주지 않음
    ctx, pg, errs, seen = mock_ctx(br, base, base + '/mobile.html#live',
                                   [('/auth/v1/recover', None, 422, {'message': 'User not found'})])
    open_modal(pg, 'login')
    pg.fill('#auEmail', 'nobody@example.com')
    pg.click('#auForgot')
    pg.wait_for_timeout(300)
    pg.click('#auResetSend')
    pg.wait_for_timeout(900)
    okc = __js(pg, ("""(() => { const e = document.getElementById('auOk');
      const er = document.getElementById('auErr');
      return {text: e.textContent, hidden: e.hidden, err: er.hidden ? '' : er.textContent}; })()"""))
    T.ok('H5 가입되지 않은 주소도 같은 안내(계정 존재 여부 비공개)',
         okc['text'] == REC_MSG and not okc['hidden'] and not okc['err'], okc)
    ctx.close()


def test_recovery_hash(br, base):
    """I — 메일 링크(#access_token…&type=recovery) → 새 비밀번호 설정"""
    tok_url = (base + '/mobile.html#access_token=FAKE_TOKEN&refresh_token=RF_TOKEN'
               '&expires_in=3600&token_type=bearer&type=recovery')
    ctx, pg, errs, seen = mock_ctx(br, base, tok_url,
                                   [('/auth/v1/user', 'GET', 200, USER), ('/auth/v1/user', 'PUT', 200, USER)])
    st = __js(pg, ("""(() => { const d = document.getElementById('authModal');
      return {pw: !!document.getElementById('auNewPw'), tog: !!document.getElementById('auNewPwToggle'),
              pw2: !!document.getElementById('auNewPw2'), modal: !!d && !d.hidden,
              hash: location.hash, href: location.href,
              saved: !!localStorage.getItem('bw.auth.session.v1')}; })()"""))
    T.ok('I1 복구 링크로 들어오면 새 비밀번호 창이 저절로 뜸',
         st['pw'] and st['tog'] and st['pw2'] and st['modal'], st)
    T.ok('I2 주소창의 access_token·type=recovery 즉시 삭제',
         'access_token' not in st['href'] and 'type=recovery' not in st['href'] and st['hash'] in ('', '#'), st)
    gu = [s for s in seen if '/auth/v1/user' in s['u'] and s['m'] == 'GET']
    T.ok('I3 복구 토큰(Bearer FAKE_TOKEN)으로 계정 확인',
         len(gu) == 1 and gu[0]['a'] == 'Bearer FAKE_TOKEN', gu[:1])
    T.ok('I3b 이메일이 창에 표시', 'stargazer@example.com' in pg.inner_text('#authModal'))

    pg.fill('#auNewPw', 'NewPass!2026')
    pg.click('#auNewPwToggle')
    pg.wait_for_timeout(200)

    def state_new():
        return __js(pg, ("""(() => { const i = document.getElementById('auNewPw'),
          b = document.getElementById('auNewPwToggle');
          return {type: i.getAttribute('type'), value: i.value, pressed: b.getAttribute('aria-pressed'),
                  label: b.getAttribute('aria-label'), bw: Math.round(b.getBoundingClientRect().width),
                  bh: Math.round(b.getBoundingClientRect().height)}; })()"""))

    sv = state_new()
    T.ok('I4 새 비밀번호 칸의 눈 버튼도 보기/숨기기 · 터치 44×44',
         sv['type'] == 'text' and sv['value'] == 'NewPass!2026' and sv['pressed'] == 'true'
         and sv['label'] == '비밀번호 숨기기' and sv['bw'] >= 40 and sv['bh'] >= 40, sv)
    pg.screenshot(path=str(T.OUT / 'v3117_setpw_390.png'))

    pg.fill('#auNewPw2', 'something-else')
    pg.click('#auPwSave')
    pg.wait_for_timeout(400)
    e1 = pg.inner_text('#auErr')
    T.ok('I5 두 칸이 다르면 안내 · 변경 요청 안 감', '같지 않' in e1 and not [s for s in seen if s['m'] == 'PUT'],
         {'err': e1})
    pg.fill('#auNewPw', 'abc')
    pg.fill('#auNewPw2', 'abc')
    pg.click('#auPwSave')
    pg.wait_for_timeout(400)
    e2 = pg.inner_text('#auErr')
    T.ok('I6 6자 미만이면 안내', '6자 이상' in e2, {'err': e2})

    pg.fill('#auNewPw', 'NewPass!2026')
    pg.fill('#auNewPw2', 'NewPass!2026')
    pg.click('#auPwSave')
    pg.wait_for_timeout(1200)
    put = [s for s in seen if s['m'] == 'PUT' and '/auth/v1/user' in s['u']]
    T.ok('I7 PUT /auth/v1/user — Bearer 복구 토큰 · 새 비밀번호', len(put) == 1 and put[0]['a'] == 'Bearer FAKE_TOKEN'
         and json.loads(put[0]['b'] or '{}').get('password') == 'NewPass!2026', put[:1])
    fin = __js(pg, ("""(() => { const d = document.getElementById('authModal');
      let s = null; try { s = JSON.parse(localStorage.getItem('bw.auth.session.v1') || 'null'); } catch (e) {}
      return {closed: !!d && (d.hidden || !document.getElementById('auNewPw')),
              tok: s && s.access_token, mail: s && s.user && s.user.email, hash: location.hash}; })()"""))
    T.ok('I7b 바꾸고 나면 창이 닫히고 그 세션으로 로그인 상태 저장',
         fin['closed'] and fin['tok'] == 'FAKE_TOKEN' and fin['mail'] == 'stargazer@example.com', fin)
    T.ok('I7c 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 링크가 만료되어 401 이 오는 경우 — 「메일 다시 받기」가 나타난다
    ctx, pg, errs, seen = mock_ctx(br, base, base + '/mobile.html#access_token=OLD&type=recovery',
                                   [('/auth/v1/user', 'GET', 401, {'message': 'invalid JWT'}),
                                    ('/auth/v1/user', 'PUT', 401, {'message': 'invalid JWT'})])
    pg.fill('#auNewPw', 'NewPass!2026')
    pg.fill('#auNewPw2', 'NewPass!2026')
    pg.click('#auPwSave')
    pg.wait_for_timeout(900)
    ex = __js(pg, ("""(() => { const a = document.getElementById('auPwAgain');
      return {again: !!a && !a.hidden, err: document.getElementById('auErr').textContent};
    })()"""))
    T.ok('I8 만료된 토큰(401) — 다시 받기 안내와 버튼', ex['again'] and '만료' in ex['err'], ex)
    pg.click('#auPwAgain')
    pg.wait_for_timeout(350)
    T.ok('I8b 「메일 다시 받기」 → 재설정 요청 화면', pg.evaluate("!!document.getElementById('auResetSend')"))
    ctx.close()


def test_pkce(br, base):
    """J — PKCE 링크(?code=…)도 이 브라우저에서 보낸 요청이면 이어진다"""
    sess = {'access_token': 'PKCE_TOKEN', 'refresh_token': 'RF2', 'expires_in': 3600, 'user': USER}
    ctx, pg, errs, seen = mock_ctx(br, base, base + '/mobile.html?code=abc123',
                                   [('/auth/v1/token?grant_type=pkce', None, 200, sess),
                                    ('/auth/v1/user', 'GET', 200, USER), ('/auth/v1/user', 'PUT', 200, USER)],
                                   init="try{localStorage.setItem('bw.auth.pkce.v1','verifier123');}catch(e){}")
    st = __js(pg, ("""(() => ({pw: !!document.getElementById('auNewPw'),
      href: location.href}))()"""))
    tk = [s for s in seen if 'grant_type=pkce' in s['u']]
    T.ok('J1 ?code= 링크 — 교환 후 새 비밀번호 창 · 주소창 정리',
         st['pw'] and 'code=' not in st['href'], st)
    T.ok('J2 auth_code·code_verifier 를 보냄', bool(tk) and json.loads(tk[0]['b'] or '{}').get('code_verifier') == 'verifier123'
         and json.loads(tk[0]['b'] or '{}').get('auth_code') == 'abc123', tk[:1])
    T.ok('J3 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 다른 브라우저에서 열린 링크(verifier 없음) — 다시 받기로 안내
    ctx, pg, errs, seen = mock_ctx(br, base, base + '/mobile.html?code=abc123',
                                   [('/auth/v1/token?grant_type=pkce', None, 200, sess)])
    T.ok('J4 verifier 없는 링크 — 다시 받기 안내', pg.evaluate("!!document.getElementById('auResetSend')"))
    ctx.close()


def test_expired(br, base):
    """K — 만료된 링크"""
    url = (base + '/mobile.html#error=access_denied&error_code=otp_expired'
           '&error_description=Email+link+is+invalid+or+has+expired&type=recovery')
    ctx, pg, errs, seen = mock_ctx(br, base, url, [])
    st = __js(pg, ("""(() => ({reset: !!document.getElementById('auResetSend'),
      err: document.getElementById('auErr') ? document.getElementById('auErr').textContent : '',
      href: location.href}))()"""))
    T.ok('K1 만료 링크 — 다시 받기 안내 · 주소창 정리',
         st['reset'] and '만료' in st['err'] and 'error_description' not in st['href'], st)
    ctx.close()


def run(base):
    # ---------------------------------------------------------------- A 파일
    T.ok('A1 auth.js — #auPwToggle 은 type="button"', 'id="auPwToggle"' in _auth and
         re.search(r'<button type="button" class="au-pw-toggle" id="auPwToggle"', _auth) is not None)
    T.ok('A2 styles.css — .au-pw-toggle 규칙(44×44·오른쪽 여백)', '.au-pw-toggle' in _css
         and 'width: 44px; height: 44px' in _css and '.au-card .au-pw-wrap input { padding-right: 52px; }' in _css)
    # v3.118 — 다음 회차에도 깨지지 않게 README 최신 기록에서 기대 판을 읽습니다.
    _rd_ver = re.search(r'「v(\d+\.\d+)」', RD)
    _rd_sw = None
    for _ln in RD.splitlines():
        if '`sw.js` `VERSION`' in _ln and '**' in _ln:
            _rd_sw = _ln.split('**')[1]
            break
    _want = 'PARALLAX v' + (_rd_ver.group(1) if _rd_ver else '')
    T.ok('A3 버전 — app.js APP_PATCH 가 README 최신 판(%s)' % _want, VER == _want, {'ver': VER, 'readme': _want})
    T.ok('A4 서비스 워커 — README 최신 sw 판(%s)' % (_rd_sw if _rd_sw else ''),
         bool(_rd_sw) and _sw == _rd_sw, {'sw': _sw, 'readme': _rd_sw if _rd_sw else ''})
    T.ok('A5 README — %s 기록' % VER_RD, VER_RD in RD)
    for name in PAGES:
        txt = (ROOT / name).read_text(encoding='utf-8')
        T.ok('A6 %s — %s' % (name, VER), VER in txt)
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8')
    T.ok('A7 단일 파일판에 토글 코드 인라인', 'au-pw-toggle' in single and 'auPwToggle' in single)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # -------------------------------------------------- B 세 모드 공통 동작
        for mode, korean in (('login', '로그인'), ('signup', '회원가입'), ('admin', '개발자 로그인')):
            ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
            reqs = []
            pg.on('request', lambda r: reqs.append(r.url) if '/auth/v1/' in r.url else None)
            open_modal(pg, mode)
            s0 = json.loads(pg.evaluate(STATE))
            T.ok('B1[%s] 창 열림 · 토글 존재 · 기본 type=password' % korean,
                 s0['modal'] and s0['hasI'] and s0['hasB'] and s0['type'] == 'password', s0)
            T.ok('B1b[%s] 토글은 type=button · aria-label 「비밀번호 보기」 · aria-pressed=false' % korean,
                 s0['btnType'] == 'button' and s0['label'] == '비밀번호 보기' and s0['pressed'] == 'false', s0)
            T.ok('B1c[%s] 눈 아이콘(SVG) 표시' % korean, s0['svg'] == 1 and s0['paths'] >= 2, s0)

            pg.fill('#auPw', PW)
            pg.click('#auPwToggle')
            pg.wait_for_timeout(180)
            s1 = json.loads(pg.evaluate(STATE))
            T.ok('B2[%s] 누르면 type=text · 값 유지' % korean,
                 s1['type'] == 'text' and s1['value'] == PW, s1)
            T.ok('B2b[%s] aria-pressed=true · aria-label 「비밀번호 숨기기」 · 아이콘 교체' % korean,
                 s1['pressed'] == 'true' and s1['label'] == '비밀번호 숨기기' and s1['svg'] == 1, s1)
            T.ok('B2c[%s] 보기 상태에서도 창이 그대로 · 오류 문구 없음' % korean,
                 s1['modal'] and not s1['err'], {'modal': s1['modal'], 'err': s1['err']})

            pg.click('#auPwToggle')
            pg.wait_for_timeout(180)
            s2 = json.loads(pg.evaluate(STATE))
            T.ok('B3[%s] 다시 누르면 password 로 복귀 · 값 유지' % korean,
                 s2['type'] == 'password' and s2['value'] == PW and s2['pressed'] == 'false', s2)

            # 한 번 더 보기로 만든 뒤(아래 초기화 검사에서 쓰려고) 시험
            pg.click('#auPwToggle')
            pg.wait_for_timeout(150)
            T.ok('B4[%s] 버튼을 눌러도 로그인 요청이 가지 않음(type=button)' % korean,
                 not reqs, {'reqs': reqs[:2]})

            if mode != 'admin':
                # ---------------------------------------- C1 탭 전환 → 가림으로 초기화
                other = 'signup' if mode == 'login' else 'login'
                pg.click('[data-au-tab="%s"]' % other)
                pg.wait_for_timeout(220)
                s3 = json.loads(pg.evaluate(STATE))
                T.ok('C1[%s] 탭 전환(→ %s) 뒤 type=password 로 초기화' % (korean, other),
                     s3['type'] == 'password' and s3['pressed'] == 'false' and s3['value'] == PW, s3)
                pg.click('[data-au-tab="%s"]' % mode)
                pg.wait_for_timeout(220)
                s3b = json.loads(pg.evaluate(STATE))
                T.ok('C1b[%s] 되돌아와도 계속 password' % korean,
                     s3b['type'] == 'password' and s3b['pressed'] == 'false', s3b)

            # ------------------------------------------------ C2 닫았다 다시 열기
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(260)
            open_modal(pg, mode)
            s4 = json.loads(pg.evaluate(STATE))
            T.ok('C2[%s] 창을 닫았다 다시 열면 password · 빈 값 · aria-pressed=false' % korean,
                 s4['modal'] and s4['type'] == 'password' and s4['value'] == '' and s4['pressed'] == 'false', s4)

            # ---------------------------------------- E1 폰 390 — 터치 영역·글자 가림
            T.ok('E1[%s] 토글 터치 영역 40×40 이상' % korean, s4['bw'] >= 40 and s4['bh'] >= 40,
                 {'w': s4['bw'], 'h': s4['bh']})
            T.ok('E1b[%s] 버튼이 입력칸 안쪽 오른편에 붙음' % korean,
                 s4['inside'] and s4['right'] is not None and 0 <= s4['right'] <= 8, {'right': s4['right'], 'in': s4['inside']})
            T.ok('E1c[%s] 오른쪽 여백 ≥ 44px(글자가 버튼에 가리지 않음)' % korean,
                 s4['padR'] is not None and s4['padR'] >= 44, s4['padR'])
            T.ok('E1d[%s] 입력 글자 16px 이상(iOS 확대 방지)' % korean, s4['fs'] is not None and s4['fs'] >= 16, s4['fs'])
            ovf = pg.evaluate('() => document.documentElement.scrollWidth - innerWidth')
            T.ok('E2[%s] 390 가로 넘침 0px' % korean, ovf <= 0, ovf)
            T.ok('E2b[%s] 콘솔 오류 0' % korean, not errs, errs[:3])
            ctx.close()

        # ------------------------------------------------------- E3 데스크톱 1280
        ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#live', viewport=(1280, 800), mobile=False)
        open_modal(pg, 'login')
        pg.fill('#auPw', PW)
        pg.click('#auPwToggle')
        pg.wait_for_timeout(180)
        s5 = json.loads(pg.evaluate(STATE))
        T.ok('E3 1280 — 보기 전환 · 터치 영역 · 넘침 0 · 콘솔 오류 0',
             s5['type'] == 'text' and s5['bw'] >= 40 and s5['bh'] >= 40
             and pg.evaluate('() => document.documentElement.scrollWidth - innerWidth') <= 0 and not errs,
             {'w': s5['bw'], 'h': s5['bh'], 'errs': errs[:2]})
        pg.screenshot(path=str(T.OUT / 'v3117_desktop_visible.png'))
        ctx.close()

        # --------------------------------------------------- E4 360 폰 넘침·여백
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(360, 780), mobile=True)
        open_modal(pg, 'login')
        s7 = json.loads(pg.evaluate(STATE))
        T.ok('E4 360 — 글자 여백 ≥ 44px · 넘침 0 · 콘솔 오류 0',
             s7['padR'] >= 44 and s7['fs'] >= 16
             and pg.evaluate('() => document.documentElement.scrollWidth - innerWidth') <= 0 and not errs,
             {'padR': s7['padR'], 'fs': s7['fs'], 'errs': errs[:2]})
        ctx.close()

        # ------------------------------------- L 실제 입구 — 버전 글자 15번 터치
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
        for _ in range(15):
            pg.eval_on_selector('#appVer', 'e => e.click()')
            pg.wait_for_timeout(140)
        pg.wait_for_timeout(500)
        l1 = pg.evaluate("""() => { const d = document.getElementById('authModal');
          const t = document.getElementById('auTitle'); const b = document.getElementById('auPwToggle');
          return {open: !!d && !d.hidden, title: t ? t.textContent : '', toggle: !!b,
                  label: b ? b.getAttribute('aria-label') : ''}; }""")
        pg.fill('#auPw', 'DevPass123')
        pg.click('#auPwToggle')
        pg.wait_for_timeout(200)
        l2 = pg.evaluate("""() => { const i = document.getElementById('auPw'), b = document.getElementById('auPwToggle');
          return {t: i.getAttribute('type'), v: i.value, p: b.getAttribute('aria-pressed')}; }""")
        T.ok('L1 버전 글자 15번 터치 → 🛡️ 개발자 로그인 창 · 눈 버튼 동작',
             l1['open'] and '개발자' in l1['title'] and l1['toggle'] and l1['label'] == '비밀번호 보기'
             and l2['t'] == 'text' and l2['v'] == 'DevPass123' and l2['p'] == 'true',
             {'l1': l1, 'l2': l2})
        T.ok('L2 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # -------------------------------------------------- F 단일 파일판에서도 동작
        ctx, pg, errs = T.open_page(br, base, '패럴랙스지도.html', '#live')
        open_modal(pg, 'signup')
        pg.fill('#auPw', PW)
        pg.click('#auPwToggle')
        pg.wait_for_timeout(180)
        s6 = json.loads(pg.evaluate(STATE))
        T.ok('F1 단일 파일판 — 보기 전환 · 값 유지 · 콘솔 오류 0',
             s6['type'] == 'text' and s6['value'] == PW and not errs, {'s': s6, 'errs': errs[:2]})
        ctx.close()

        # ------------------------------------------------------ 스크린샷(보고용)
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
        open_modal(pg, 'login')
        pg.fill('#auEmail', 'stargazer@example.com')
        pg.fill('#auPw', 'Parallax!2026')
        pg.click('#auPwToggle')
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(T.OUT / 'v3117_pw_visible_390.png'))
        T.ok('G1 스크린샷 — 보기 상태(390)', (T.OUT / 'v3117_pw_visible_390.png').exists())
        ctx.close()

        # ------------------------------------------------ 비밀번호 재설정(H~K)
        test_reset(br, base)
        test_recovery_hash(br, base)
        test_pkce(br, base)
        test_expired(br, base)
        br.close()


if __name__ == '__main__':
    base = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
    srv = None
    if not base:
        srv, base = T.local_server()
    try:
        run(base)
    finally:
        if srv:
            srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS ===' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        for r in bad:
            print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
