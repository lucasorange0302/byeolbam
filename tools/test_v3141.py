#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔐 PARALLAX v3.141 — 비밀번호 재설정 화면의 두 제보 수정 (2026-12-12 12시)

  ① 이전과 같은 비밀번호 → GoTrue 422 `same_password` 를 「지금 처리하지 못했습니다…」가 아니라
     「이전과 같은 비밀번호로는 바꿀 수 없습니다…」로 안내. 링크 만료·소진(401/403·
     session_not_found·invalid jwt)은 「메일 다시 받기」 버튼과 함께 안내.
  ② `#access_token` 복구 경로에서 이메일이 「로그인됩니다.mangoyellow12@naver.com」처럼
     앞 문장에 붙던 것 → 늘 다음 줄 굵은 글씨.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3141.py
  실서버: python3 tools/test_v3141.py https://parallax-kr.vercel.app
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
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3141')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
CUR = 'v3.141'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)
MAIL = 'mangoyellow12@naver.com'

SAME = (422, {'code': 'same_password', 'error_code': 'same_password',
              'msg': 'New password should be different from the old password.'})
EXPIRED = (401, {'code': 'session_not_found',
                 'message': 'Session from session_id claim in JWT does not exist'})

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('active'); }"""

REC_HASH = ('#access_token=fake-recovery-token&refresh_token=fake-refresh'
            '&expires_in=3600&token_type=bearer&type=recovery')

SUB = """() => {
  const p = document.querySelector('.au-sub');
  const b = document.getElementById('auRecMail');
  const err = document.getElementById('auErr');
  const again = document.getElementById('auPwAgain');
  const rb = b ? b.getBoundingClientRect() : null;
  const firstLineBottom = (() => {
    if (!p) return null;
    const r = document.createRange();
    r.selectNodeContents(p);
    const rects = [...r.getClientRects()];
    return rects.length ? rects[0].bottom : null;
  })();
  return {
    text: p ? p.innerText.replace(/\\s+/g, ' ').trim() : '',
    raw: p ? p.innerHTML.slice(0, 400) : '',
    mail: b ? b.textContent : null,
    mailHidden: b ? !!(b.hidden || b.offsetParent === null) : null,
    mailTop: rb ? Math.round(rb.top) : null,
    firstLineBottom: firstLineBottom == null ? null : Math.round(firstLineBottom),
    err: err && !err.hidden ? err.textContent.trim() : '',
    againHidden: again ? !!again.hidden : null,
    title: (document.getElementById('auTitle') || {}).textContent || '',
    open: !!document.querySelector('.au-card')
  };
}"""


def open_recovery(br, put, base, viewport=(390, 844), mobile=True, path='mobile.html', shot=None):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    ctx.add_init_script("try { localStorage.removeItem('bw.auth.pkce.v1'); } catch (e) {}")
    state = {'put': put, 'gets': 0, 'puts': 0}

    def handler(route):
        req = route.request
        if req.method == 'PUT':
            st, body = state['put']
            state['puts'] += 1
            route.fulfill(status=st, content_type='application/json', body=json.dumps(body))
        else:
            state['gets'] += 1
            route.fulfill(status=200, content_type='application/json', body=json.dumps(
                {'id': '11111111-1111-1111-1111-111111111111', 'email': MAIL,
                 'user_metadata': {'nick': '테스트'}}))

    ctx.route('**/auth/v1/user**', handler)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    pg.goto(base + '/' + path + REC_HASH, wait_until='domcontentloaded')
    pg.wait_for_timeout(2400)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(200)
    if shot:
        pg.screenshot(path=str(SHOT / shot))
    return ctx, pg, errs, state


# ------------------------------------------------------------------ A 소스
def test_a():
    ok('A1 errRaw 가 code·error_code 를 읽음', 'function errRaw(r)' in _auth and 'j.error_code' in _auth
       and 'j.code' in _auth, '')
    ok('A2 same_password 안내 분기', '/same_password|different from the old/' in _auth
       and '이전과 같은 비밀번호로는 바꿀 수 없습니다' in _auth, '')
    ok('A3 링크 만료 분기 · needNewLink', 'function needNewLink(r)' in _auth
       and 'session_not_found|session missing|invalid jwt|jwt expired' in _auth
       and '재설정 링크가 만료되었거나 이미 사용되었습니다' in _auth, '')
    ok('A4 저장 실패에서 needNewLink → 「메일 다시 받기」', 'if (needNewLink(r))' in _auth
       and 'if (again) again.hidden = false;' in _auth, '')
    ok('A5 이메일 자리는 늘 <br> 다음 줄 굵게', '<br><b id="auRecMail"' in _auth, _auth.count('auRecMail'))
    ok('A6 paintRecMail 이 hidden 까지 맞춤', 'el.hidden = !m;' in _auth, '')
    pat = int(re.search(r"const APP_PATCH = '(\d+)';", _app).group(1))
    # v3.142 — 판 고정 검사는 「v3.141 이상」으로 읽습니다(이후 판에서도 이 회귀 검사가 살아 있게).
    ok('A7 앱 판 v3.141 이상 (APP_PATCH ≥ 51)', pat >= 51, [pat, SW_VER])
    ok('A8 sw 캐시 2026-12-12.3 이상', SW_VER >= '2026-12-12.3', SW_VER)
    rel = int(re.search(r"const APP_RELEASE = '(\d+)';", _app).group(1))
    cur_now = 'v%d.%d' % (rel // 10, (rel % 10) * 10 + pat)
    ok('A9 네 판 모두 지금 판(v3.141 이상) 표기', all(cur_now in (ROOT / p).read_text(encoding='utf-8')
       for p in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')), cur_now)
    # v3.145 — 맨 위 절은 「그 뒤 판」이어도 됩니다(회귀는 그 아래 절에서 확인).
    ok('A10 README 맨 위 절이 v3.141 이상', _readme.lstrip().startswith('## ') and cur_now in _readme[:20000],
       _readme[:80])
    ok('A11 공지사항 맨 위가 v3.141', 0 < _noti.find('3.141') < _noti.find('3.140'), _noti[:100])


# ------------------------------------------------------------------ B 이메일 줄
def test_b(br, base):
    ctx, pg, errs, st = open_recovery(br, SAME, base, shot='p390_setpw.png')
    s = pg.evaluate(SUB)
    ok('B1 「새 비밀번호를 정해 주세요」 창이 열림', s['open'] and '새 비밀번호' in s['title'], s['title'])
    ok('B2 /auth/v1/user 로 이메일을 받아 옴', st['gets'] >= 1, st['gets'])
    ok('B3 이메일이 다음 줄에 따로(붙지 않음)', MAIL in s['text'] and '로그인됩니다.' + MAIL not in s['text'],
       s['text'][-80:])
    ok('B4 이메일이 보이고 글자 그대로', (not s['mailHidden']) and s['mail'] == MAIL,
       {'hidden': s['mailHidden'], 'mail': s['mail']})
    ok('B5 이메일 줄이 앞 문장 아래', s['mailTop'] is not None and s['firstLineBottom'] is not None
       and s['mailTop'] >= s['firstLineBottom'] - 2,
       {'mailTop': s['mailTop'], 'firstLineBot': s['firstLineBottom']})
    ok('B6 줄바꿈 구조(<br> + b#auRecMail)', '<br>' in s['raw'] and 'auRecMail' in s['raw'], s['raw'][:160])
    ok('B7 콘솔 오류 0', not errs, errs)
    ctx.close()


# ------------------------------------------------------------------ C same_password
def test_c(br, base):
    ctx, pg, errs, st = open_recovery(br, SAME, base)
    pg.fill('#auNewPw', 'mangoyellow12!')
    pg.fill('#auNewPw2', 'mangoyellow12!')
    pg.click('#auPwSave')
    pg.wait_for_timeout(800)
    s = pg.evaluate(SUB)
    ok('C1 같은 비밀번호 → 전용 안내',
       s['err'] == '이전과 같은 비밀번호로는 바꿀 수 없습니다. 다른 새 비밀번호를 적어 주세요.', s['err'])
    ok('C2 예전 「지금 처리하지 못했습니다」가 아님', '지금 처리하지 못했습니다' not in s['err'], s['err'])
    ok('C3 같은 비밀번호에는 「메일 다시 받기」를 꺼 둠', s['againHidden'] is True, s['againHidden'])
    ok('C4 창은 그대로 (다시 적을 수 있음)', s['open'] and pg.eval_on_selector('#auNewPw', 'e => !e.disabled'), '')
    pg.screenshot(path=str(SHOT / 'p390_same_password.png'))
    ok('C5 콘솔 오류 0', not errs, errs)
    ctx.close()


# ------------------------------------------------------------------ D 링크 만료
def test_d(br, base):
    ctx, pg, errs, st = open_recovery(br, EXPIRED, base)
    pg.fill('#auNewPw', 'brandnew!234')
    pg.fill('#auNewPw2', 'brandnew!234')
    pg.click('#auPwSave')
    pg.wait_for_timeout(800)
    s = pg.evaluate(SUB)
    ok('D1 만료 → 「메일 다시 받기」 안내', '메일 다시 받기' in s['err'] and '만료' in s['err'], s['err'])
    ok('D2 「메일 다시 받기」 버튼이 보임', s['againHidden'] is False, s['againHidden'])
    pg.screenshot(path=str(SHOT / 'p390_expired.png'))
    pg.click('#auPwAgain')
    pg.wait_for_timeout(600)
    t = pg.evaluate("() => (document.getElementById('auTitle')||{}).textContent || ''")
    ok('D3 버튼을 누르면 재설정 메일 창', '잊으셨나요' in t, t)
    ok('D4 재설정 창에 이메일이 채워짐', pg.eval_on_selector('#auEmail', 'e => e.value') == MAIL,
       pg.eval_on_selector('#auEmail', 'e => e.value'))
    ok('D5 콘솔 오류 0', not errs, errs)
    ctx.close()


# ------------------------------------------------------------------ E 데스크톱·넘침
def test_e(br, base):
    ctx, pg, errs, st = open_recovery(br, SAME, base, viewport=(1280, 800), mobile=False,
                                      path='desktop.html', shot='d1280_setpw.png')
    s = pg.evaluate(SUB)
    ok('E1 1280 에서도 이메일 다음 줄', MAIL in s['text'] and '로그인됩니다.' + MAIL not in s['text'],
       s['text'][-60:])
    ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ok('E2 가로 넘침 0', ov == 0, ov)
    ok('E3 콘솔 오류 0', not errs, errs)
    ctx.close()


def main():
    srv = base = None
    if not REMOTE:
        srv, base = T.local_server()
    else:
        base = BASE
    print('== 대상', base)
    test_a()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for fn in (test_b, test_c, test_d, test_e):
            try:
                fn(br, base)
            except Exception as e:                                  # noqa: BLE001
                ok(fn.__name__ + ' 실행 실패', False, type(e).__name__ + ': ' + str(e)[:300])
        br.close()
    if srv:
        srv.shutdown()
    n = len(T.RES)
    good = sum(1 for r in T.RES if r['ok'])
    print('\n== %s 결과: %d/%d 통과' % (CUR, good, n))
    return 0 if good == n else 1


if __name__ == '__main__':
    sys.exit(main())
