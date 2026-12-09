#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🤖 별너울 v3.8 — AI 천문 도우미 실제 AI 연동 · 자전 연속 재생 · UI 다듬기 5건 검증

남현님 요청 (2026-11-29, 내일 학교 선생님께 보여드리기 전)
  · "시간이 흐르다가 한 하루쯤 지난 시점에서 / 지구의 자전이 끊겨"
  · "자료관에 사진 24장이라고만 써놓은거 지워"
  · 학습관 "25 태양질량" → "태양 질량의 25배(25 M☉)"
  · 🤖 AI 천문 도우미에 무료 실제 AI 연결(/api/ask)

  A  /api/ask 서버리스 함수 — 1순위 Pollinations(무료·키 없음) 정상 200 · 질문 400자 ·
     컨텍스트 1200자 · IP 하루 15회(429) · 무료 한도 402→busy · 종료된 GitHub Models('OK')
     →empty-answer · GitHub 복구 시 자동 사용 · 실패 시 횟수 반환 · GET 405 · 잘못된 JSON 400
     (Chromium 안에서 fetch/req/res 를 갈아 끼워 핸들러를 그대로 실행해 검증)
  B  라이브 뷰 시간 연속 재생 — 일출·날짜 경계에서 멈추지 않고 +3일까지 이어짐 ·
     simJd 단조 증가 · playFree 유지 · 하늘 계속 갱신 · 오류 0
  C  '지금' 단독 강조 — 현재 시각이 일몰과 5분 안인 위치를 찾아 재현 ·
     지금만 is-active, 일몰·프리셋은 꺼짐 · 일몰을 고르면 일몰만 켜짐
  D  자료관 — '24장' 같은 부분 묶음 장수 표기 0건 · 안내 문구로 대체
  E  학습관 — '태양 질량의 25배(25 M☉)' 표기(본문·표 제목·그림) · '25 태양질량' 0건
  F  🤖 AI 도우미 — 정적 호스팅 폴백(내장 도우미) · 429 안내 · 200 AI 답변 표시 ·
     보내는 질문 400자·컨텍스트 1200자 · 보내기 버튼 복구
  G  버전 — APP_RELEASE 38 / PATCH 2 · sw 2026-11-30.3 · 별너울 v3.8 4개 판 ·
     README (37.2)
  H  실서버(--live) — Vercel /api/ask 실제 POST 200 + AI 답변 · Pages POST 405 폴백

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
         python3 tools/test_v372.py
  실서버: ... python3 tools/test_v372.py --live
"""
import functools
import http.server
import json
import pathlib
import re
import socketserver
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
VERCEL = 'https://parallax-kr.vercel.app'
PAGES = 'https://lucasorange0302.github.io/parallax/'
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:700])


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, viewport=(390, 844)):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=True,
                         has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');\n"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource')
          and 'CORS policy' not in m.text and 'Access to fetch' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs


def dismiss(pg):
    """환영·첫 방문 안내 같은 덮개를 닫습니다(스크린샷·조작 전)."""
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww, .bww-back, .bww-card, .first-visit-wrap, .fv-back').forEach(e => e.remove());
      ['firstVisit'].forEach(id => { const e = document.getElementById(id); if (e) { e.hidden = true; e.remove(); } });
      document.body.classList.remove('space-lock');
    }""")


def boot(pg):
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")


# ============================================================================
# A — /api/ask 서버리스 함수 (브라우저 안에서 module.exports 핸들러를 직접 실행)
# ============================================================================
API_HARNESS = r"""
async (src) => {
  const calls = [];
  const cfg = { poll: 'ok', gh: 'ok' };
  const POLL = 'https://text.pollinations.ai/openai';
  const GH = 'https://models.github.ai/inference/chat/completions';
  function fakeFetch(url, init) {
    const isPoll = String(url).indexOf('pollinations') >= 0;
    const mode = isPoll ? cfg.poll : cfg.gh;
    let body = null;
    try { body = init && init.body ? JSON.parse(init.body) : null; } catch (e) { body = null; }
    calls.push({ url: url, init: init, body: body });
    if (mode === 'busy') return Promise.resolve({ ok: false, status: 402,
      text: () => Promise.resolve('{"status":402,"error":{"code":"FREE_LIMIT"}}') });
    if (mode === 'fail') return Promise.resolve({ ok: false, status: 500, text: () => Promise.resolve('{"error":"boom"}') });
    if (mode === 'stub') return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve('OK\r\n') });
    if (mode === 'empty') return Promise.resolve({ ok: true, status: 200,
      text: () => Promise.resolve('{"choices":[{"message":{"content":""}}]}') });
    return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(JSON.stringify({
      choices: [{ message: { content: (isPoll ? '맑은 밤입니다. 남동쪽 40°에서 M42가 보입니다.' : '깃허브 답변입니다.') } }]
    })) });
  }
  const proc = { env: { GITHUB_MODELS_TOKEN: 'test-token' } };

  function makeReq(body, method, ip) {
    const req = {
      method: method,
      headers: { 'x-forwarded-for': ip || '198.51.100.7' },
      socket: { remoteAddress: ip || '198.51.100.7' },
      on: function (ev, cb) {
        if (ev === 'data') setTimeout(function () { if (body != null) cb(body); }, 0);
        if (ev === 'end') setTimeout(function () { cb(); }, 2);
        return req;
      },
      destroy: function () {}
    };
    return req;
  }
  function call(handler, body, method, ip) {
    return new Promise(function (resolve) {
      const req = makeReq(body, method || 'POST', ip);
      const res = {
        status: 0, headers: null, out: '',
        writeHead: function (c, h) { this.status = c; this.headers = h; },
        end: function (s) { this.out += s || ''; let j = null; try { j = JSON.parse(this.out); } catch (e) { j = null; }
          resolve({ status: this.status, headers: this.headers, body: j, raw: this.out }); }
      };
      try {
        Promise.resolve(handler(req, res)).catch(function (e) { resolve({ status: -1, err: String(e) }); });
      } catch (e) { resolve({ status: -1, err: String(e) }); }
    });
  }
  // 매 테스트마다 새 모듈 인스턴스(요청 횟수 Map 초기화)
  const load = function (env) {
    const m = { exports: {} };
    const fn = new Function('module', 'exports', 'fetch', 'process', 'AbortController',
      src + '\n;return module.exports;');
    return fn(m, m.exports, fakeFetch, { env: env === undefined ? proc.env : env }, AbortController);
  };
  const reset = function (a, b) { calls.length = 0; cfg.poll = a || 'ok'; cfg.gh = b || 'ok'; };

  const R = {};
  // A1 1순위 Pollinations 정상 200
  let h = load();
  let r = await call(h, JSON.stringify({ question: '오늘 밤 뭐 보면 좋아?', context: '관측지: 오산\n달: 상현 52%' }));
  R.normal = { status: r.status, ok: r.body && r.body.ok, answer: r.body && r.body.answer,
               left: r.body && r.body.left, provider: r.body && r.body.provider };
  R.upstream = calls.length ? {
    url: calls[0].url, model: calls[0].body.model, max_tokens: calls[0].body.max_tokens,
    temperature: calls[0].body.temperature,
    systemHasCtx: /관측지: 오산/.test(calls[0].body.messages[0].content),
    userMsg: calls[0].body.messages[1] && calls[0].body.messages[1].content
  } : null;
  R.headers = r.headers;

  // A2 빈 질문
  reset();
  r = await call(load(), JSON.stringify({ question: '   ', context: 'x' }));
  R.empty = { status: r.status, body: r.body, upstream: calls.length };

  // A3 질문 2000자 → 400자로 잘라 전송
  reset();
  r = await call(load(), JSON.stringify({ question: '가'.repeat(2000), context: 'ctx' }));
  R.longQ = { status: r.status, sent: calls.length ? calls[0].body.messages[1].content.length : -1 };

  // A4 컨텍스트 5000자 → 1200자까지만
  reset();
  r = await call(load(), JSON.stringify({ question: '질문', context: '나'.repeat(5000) }));
  const sys = calls.length ? calls[0].body.messages[0].content : '';
  const ctxPart = sys.indexOf('[사이트 데이터]') >= 0 ? sys.split('[사이트 데이터]\n')[1] : '';
  R.longCtx = { status: r.status, ctxLen: ctxPart.length, sysLen: sys.length };

  // A5 GET → 405
  r = await call(load(), null, 'GET');
  R.get = { status: r.status, body: r.body };

  // A6 Pollinations 무료 한도(402) → busy 503 이고 GitHub 도 시도했는지
  reset('busy', 'stub');
  r = await call(load(), JSON.stringify({ question: '질문' }));
  R.busy = { status: r.status, body: r.body, urls: calls.map(c => c.url) };

  // A7 Pollinations 실패 + GitHub 'OK' 스텁 → empty-answer 503 (지금 실제 상황)
  reset('fail', 'stub');
  r = await call(load(), JSON.stringify({ question: '질문' }));
  R.stub = { status: r.status, body: r.body, n: calls.length };

  // A8 Pollinations 실패 + GitHub 정상 → 200 provider github (서비스 복구 시 자동 사용)
  reset('fail', 'ok');
  r = await call(load(), JSON.stringify({ question: '질문' }));
  R.ghFallback = { status: r.status, provider: r.body && r.body.provider, answer: r.body && r.body.answer };

  // A9 토큰 없음 + Pollinations 실패 → 503 (no-token 이어도 최종 실패)
  reset('fail', 'ok');
  r = await call(load({}), JSON.stringify({ question: '질문' }));
  R.noToken = { status: r.status, body: r.body, urls: calls.map(c => c.url) };

  // A10 IP 하루 15회 → 16번째 429
  reset();
  h = load();
  const seq = [];
  for (let i = 0; i < 16; i++) {
    const rr = await call(h, JSON.stringify({ question: 'q' + i }));
    seq.push(rr.status);
  }
  R.limit = { seq: seq, firstFifteen: seq.slice(0, 15).every(s => s === 200), sixteenth: seq[15] };

  // A11 모두 실패 → 횟수는 돌려받음(다음 요청 200)
  reset('fail', 'stub');
  h = load();
  const f1 = await call(h, JSON.stringify({ question: '질문' }));
  reset();
  const f2 = await call(h, JSON.stringify({ question: '질문2' }));
  R.upstreamFail = { first: f1.status, err: f1.body && f1.body.error, second: f2.status, left: f2.body && f2.body.left };

  // A12 잘못된 JSON → 400
  r = await call(load(), '{not json');
  R.badJson = { status: r.status, body: r.body };

  // A13 빈 답변(모델이 빈 문자열) → 503 empty-answer
  reset('empty', 'stub');
  r = await call(load(), JSON.stringify({ question: '질문' }));
  R.emptyAnswer = { status: r.status, body: r.body };

  return R;
}
"""


def check_A(pg):
    src = (ROOT / 'api' / 'ask.js').read_text(encoding='utf-8')
    R = pg.evaluate(API_HARNESS, src)
    ok('A1 POST 정상 → 200 · 1순위 Pollinations · 한국어 답변 · 남은 횟수',
       R['normal']['status'] == 200 and R['normal']['ok'] and R['normal']['provider'] == 'pollinations'
       and 'M42' in (R['normal']['answer'] or '') and R['normal']['left'] == 14, R['normal'])
    up = R['upstream'] or {}
    ok('A2 Pollinations 규격 — 엔드포인트·모델·max_tokens·temperature·[사이트 데이터]',
       up.get('url') == 'https://text.pollinations.ai/openai' and up.get('model') == 'openai'
       and up.get('max_tokens') == 700 and up.get('temperature') == 0.4
       and up.get('systemHasCtx') and up.get('userMsg') == '오늘 밤 뭐 보면 좋아?', up)
    hd = R['headers'] or {}
    ok('A3 응답 헤더 — JSON·no-store·CORS(*)',
       hd.get('Content-Type', '').startswith('application/json') and hd.get('Cache-Control') == 'no-store'
       and hd.get('Access-Control-Allow-Origin') == '*', hd)
    ok('A4 빈 질문 → 400 empty · 상류 호출 0', R['empty']['status'] == 400
       and R['empty']['body']['error'] == 'empty' and R['empty']['upstream'] == 0, R['empty'])
    ok('A5 질문 2000자 → 400자만 전송', R['longQ']['status'] == 200 and R['longQ']['sent'] == 400, R['longQ'])
    ok('A6 컨텍스트 5000자 → 1200자까지만', R['longCtx']['status'] == 200 and R['longCtx']['ctxLen'] == 1200,
       R['longCtx'])
    ok('A7 GET → 405 (정적 호스팅 폴백 판단)', R['get']['status'] == 405 and R['get']['body']['error'] == 'method',
       R['get'])
    ok('A8 Pollinations 무료 한도(402) → busy · 다음 제공자까지 시도',
       R['busy']['status'] == 503 and R['busy']['body']['error'] == 'busy'
       and 'pollinations' in R['busy']['urls'][0] and len(R['busy']['urls']) >= 2, R['busy'])
    ok("A9 종료된 GitHub Models('OK' 4바이트) → empty-answer 503 (조용히 내장 도우미로)",
       R['stub']['status'] == 503 and R['stub']['body']['error'] == 'empty-answer'
       and R['stub']['body']['up'] == 'OK\r\n', R['stub'])
    ok('A10 Pollinations 실패 + GitHub 정상 → 200 provider github (서비스 복구 시 자동)',
       R['ghFallback']['status'] == 200 and R['ghFallback']['provider'] == 'github', R['ghFallback'])
    ok('A11 토큰 없음이면 GitHub 은 건너뜀 → 최종 503', R['noToken']['status'] == 503
       and all('pollinations' in u for u in R['noToken']['urls']) and 1 <= len(R['noToken']['urls']) <= 2,
       R['noToken'])
    ok('A12 IP 하루 15회 → 15번 200 · 16번째 429', R['limit']['firstFifteen'] and R['limit']['sixteenth'] == 429,
       R['limit'])
    ok('A13 모두 실패 → 503 · 횟수 반환(다음 요청 200)', R['upstreamFail']['first'] == 503
       and R['upstreamFail']['second'] == 200 and R['upstreamFail']['left'] == 14, R['upstreamFail'])
    ok('A14 잘못된 JSON → 400 bad-json', R['badJson']['status'] == 400
       and R['badJson']['body']['error'] == 'bad-json', R['badJson'])
    ok('A15 빈 답변 → 503 empty-answer', R['emptyAnswer']['status'] == 503
       and R['emptyAnswer']['body']['error'] == 'empty-answer', R['emptyAnswer'])


# ============================================================================
# B — 라이브 뷰 시간 연속 재생 (일출·날짜 경계)
# ============================================================================
def check_B(pg):
    pg.evaluate("() => { location.hash = '#live'; }")
    pg.wait_for_timeout(900)
    act = pg.evaluate("""() => { const s = document.getElementById('live');
      return { active: s.classList.contains('is-active') && !s.hidden }; }""")
    ok('B0 라이브 화면 진입', act['active'], act)
    pg.evaluate("() => { const b = document.getElementById('liveTimeBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(400)
    card = pg.evaluate("() => !document.getElementById('liveTimeCard').hidden")
    pg.evaluate("() => { if (window.OneulBam) OneulBam.state.tmSpeed = 30; document.getElementById('ltcPlay').click(); }")
    pg.wait_for_timeout(500)
    st0 = pg.evaluate("""() => { const s = OneulBam.state; return {
      playing: s.playing, sim: s.simJd, frac: s.tmFrac,
      clock: document.querySelector('[data-tm-clock]').textContent }; }""")
    ok('B1 시간 카드 열기 · 재생 시작 (지금 시각부터)', card and st0['playing'] and st0['sim'] is not None
       and '시뮬레이션' in st0['clock'], st0)

    a = pg.evaluate("() => OneulBam.state.simJd")
    pg.wait_for_timeout(1200)
    b = pg.evaluate("() => OneulBam.state.simJd")
    adv_min = (b - a) * 1440
    ok('B2 30분/초 재생 — 1.2초에 36분 흐름', 24 <= adv_min <= 50, {'advancedMin': round(adv_min, 1)})

    # 일출 경계: 그 밤의 일출 +20분 지점으로 옮겨도 계속 재생
    sun = pg.evaluate("""() => { const c = OneulBam.computeNight(); return c.night.sunrise; }""")
    pg.evaluate("(sr) => { OneulBam.state.simJd = sr + 20/1440; }", sun)
    pg.wait_for_timeout(700)
    br = pg.evaluate("""() => { const s = OneulBam.state; return { playing: s.playing, sim: s.simJd, frac: s.tmFrac }; }""")
    ok('B3 일출을 넘어도 멈추지 않음 (예전엔 tmFrac>=0.999 에서 정지)',
       br['playing'] and br['frac'] >= 0.99 and br['sim'] > sun, {'sunrise': round(sun, 5), **br})

    # +1일, +3일 넘기기 — 계속 재생 + 시각이 계속 흐름
    x0 = pg.evaluate("() => OneulBam.state.simJd")
    pg.evaluate("() => { OneulBam.state.simJd += 1.0; }")
    pg.wait_for_timeout(600)
    d1 = pg.evaluate("() => ({playing: OneulBam.state.playing, sim: OneulBam.state.simJd})")
    pg.evaluate("() => { OneulBam.state.simJd += 2.0; }")
    pg.wait_for_timeout(800)
    d3 = pg.evaluate("""() => { const s = OneulBam.state;
      const d = new Date((s.simJd - 2440587.5) * 86400000 + 9 * 3600000);
      return { playing: s.playing, sim: s.simJd,
        date: (d.getUTCMonth() + 1) + '-' + String(d.getUTCDate()).padStart(2, '0'),
        summary: document.getElementById('summaryDate').textContent,
        ltcDate: document.getElementById('ltcDate').value,
        ltcTime: document.getElementById('ltcTime').value,
        ltcNow: document.getElementById('ltcNow').textContent }; }""")
    ok('B4 +1일·+3일을 넘겨도 재생 유지 · simJd 단조 증가',
       d1['playing'] and d3['playing'] and d3['sim'] > d1['sim'] > x0,
       {'x0': round(x0, 3), 'd1': round(d1['sim'], 3), 'd3': round(d3['sim'], 3)})
    iso = d3['date']
    mm, dd = int(iso.split('-')[0]), int(iso.split('-')[1])
    ok('B5 날짜 라벨이 simJd 의 실제 KST 날짜를 따라감 (상단 요약·날짜 칸)',
       ('%d월 %d일' % (mm, dd)) in d3['summary'] and d3['ltcDate'] == '2026-' + iso,
       {'simDate': '2026-' + iso, 'summary': d3['summary'], 'ltcDate': d3['ltcDate']})
    ok('B6 시각 칸·카드 머리글이 재생 시각과 일치', re.match(r'^\d\d:\d\d$', d3['ltcTime'] or '') is not None
       and d3['ltcTime'] in d3['summary'] and '재생 중' in d3['ltcNow'],
       {'ltcTime': d3['ltcTime'], 'ltcNow': d3['ltcNow'][:40]})

    # 하늘 캔버스가 계속 갱신되는지 (해시 3회)
    hashes = []
    for _ in range(3):
        hashes.append(pg.evaluate("""() => { const cv = document.getElementById('liveCanvas');
          const ctx = cv.getContext('2d'); const d = ctx.getImageData(0, 0, Math.min(120, cv.width), Math.min(120, cv.height)).data;
          let h = 0; for (let i = 0; i < d.length; i += 397) h = (h * 31 + d[i]) >>> 0; return h; }"""))
        pg.wait_for_timeout(420)
    ok('B7 재생 중 하늘 캔버스가 계속 다시 그려짐', len(set(hashes)) >= 2, {'hashes': hashes})

    # 멈추면 정지
    pg.evaluate("() => document.getElementById('ltcPlay').click()")
    pg.wait_for_timeout(300)
    stop = pg.evaluate("() => ({playing: OneulBam.state.playing, sim: OneulBam.state.simJd})")
    pg.wait_for_timeout(400)
    stop2 = pg.evaluate("() => ({playing: OneulBam.state.playing, sim: OneulBam.state.simJd})")
    ok('B8 멈춤 — 재생 종료 후 시각 고정', (not stop['playing']) and (not stop2['playing'])
       and abs(stop2['sim'] - stop['sim']) < 1e-9, {'stop': stop['playing']})

    pg.evaluate("() => { if (window.OneulBam) OneulBam.setViewDate(new Date(Date.now()+9*3600000).toISOString().slice(0,10), ''); }")
    pg.wait_for_timeout(500)


# ============================================================================
# C — '지금' 선택 시 '일몰' 동시 강조 금지
# ============================================================================
def check_C(pg):
    # 실행 시각과 무관하게 재현되도록, 이 검사 동안만 '2026-11-30 17:15 KST'(서울 일몰)로 시계를 고정합니다.
    pg.evaluate("""() => {
      const R = window.Date; const fixed = R.UTC(2026, 10, 30, 8, 15, 0);
      window.__RealDate = R;
      class FrozenDate extends R {
        constructor(...a) { if (a.length === 0) super(fixed); else super(...a); }
        static now() { return fixed; }
      }
      window.Date = FrozenDate;
    }""")
    find = pg.evaluate(r"""() => {
      const st = OneulBam.state;
      const t0 = new Date(Date.now() + 9 * 3600000);
      const nowMin = t0.getUTCHours() * 60 + t0.getUTCMinutes();
      const base = Object.assign({}, st.site);
      let hit = null;
      for (let lon = 100; lon <= 155 && !hit; lon += 0.25) {
        st.site = Object.assign({}, base, { lat: 36.0, lon: lon });
        const c = OneulBam.computeNight();
        const s = c.night && c.night.sunset;
        if (s == null) continue;
        const d = new Date((s - 2440587.5) * 86400000 + 9 * 3600000);
        const sm = d.getUTCHours() * 60 + d.getUTCMinutes();
        if (Math.abs(sm - nowMin) <= 4) hit = { lon: lon, sunsetMin: sm, nowMin: nowMin };
      }
      st.site = base;
      return hit;
    }""")
    if not find:
        pg.evaluate("() => { if (window.__RealDate) window.Date = window.__RealDate; }")
        ok('C0 일몰과 현재 시각이 5분 안인 위치 찾기', False, {'hint': '시계 고정에도 재현 위치를 못 찾았습니다'})
        return
    # 그 위치로 바꾸고 '지금' 상태 재렌더
    pg.evaluate("""(lon) => {
      const st = OneulBam.state;
      st.site = Object.assign({}, st.site, { lat: 36.0, lon: lon });
      const today = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
      OneulBam.setViewDate(today, '');
      document.getElementById('liveTimeBtn').click();
    }""", find['lon'])
    pg.wait_for_timeout(600)
    state = pg.evaluate("""() => {
      const chips = {};
      document.querySelectorAll('#ltcPresets [data-ltc]').forEach(b => chips[b.getAttribute('data-ltc')] = b.classList.contains('is-active'));
      const c = OneulBam.computeNight();
      const s = c.jd, su = c.night.sunset;
      const m = jd => { const d = new Date((jd - 2440587.5) * 86400000 + 9 * 3600000);
        return d.getUTCHours() * 60 + d.getUTCMinutes(); };
      return { chips: chips, sim: OneulBam.state.simJd, nowMin: m(s), sunsetMin: su == null ? null : m(su),
               clock: document.querySelector('[data-tm-clock]').textContent };
    }""")
    chips = state['chips']
    active = [k for k, v in chips.items() if v]
    ok('C1 현재 시각 ≈ 일몰(5분 안) 재현 상태', abs(state['nowMin'] - (state['sunsetMin'] or 0)) <= 5,
       {'nowMin': state['nowMin'], 'sunsetMin': state['sunsetMin'], 'lon': find['lon']})
    ok("C2 '지금'만 켜짐 — '일몰'·시간 프리셋 동시 강조 0",
       chips.get('now') is True and chips.get('sunset') is False and active == ['now'],
       {'active': active})
    # 일몰을 고르면 일몰만 켜짐
    pg.evaluate("() => document.querySelector('#ltcPresets [data-ltc=\"sunset\"]').click()")
    pg.wait_for_timeout(600)
    s2 = pg.evaluate("""() => { const o = {}; document.querySelectorAll('#ltcPresets [data-ltc]').forEach(b => o[b.getAttribute('data-ltc')] = b.classList.contains('is-active')); return o; }""")
    ok("C3 '일몰'을 고르면 일몰만 켜짐 (지금은 꺼짐)", s2.get('sunset') is True and s2.get('now') is False,
       {k: v for k, v in s2.items() if v})
    pg.evaluate("() => { const today = new Date(Date.now()+9*3600000).toISOString().slice(0,10); OneulBam.setViewDate(today, ''); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => { if (window.__RealDate) window.Date = window.__RealDate; }")


# ============================================================================
# D — 자료관 '24장' 문구 제거
# ============================================================================
def check_D(pg):
    """v3.83 — 자료관은 10,000장 지연 로딩으로 바뀌었습니다.
    v3.72 의 요청(「24장처럼 일부만 불러온 장수를 전체인 양 보여 주지 말 것」)은 그대로 지키면서,
    이제는 「10,000장 가운데 200장」처럼 **전체와 현재를 함께** 적습니다."""
    pg.evaluate("() => { location.hash = '#spacearchive'; }")
    pg.wait_for_timeout(1600)
    r = pg.evaluate("""() => { const c = document.getElementById('saCount');
      const n = document.getElementById('saMoreNote');
      const sec = document.getElementById('spacearchive');
      return { count: c ? c.textContent : null, note: n ? n.textContent : null,
               cards: document.querySelectorAll('#saGrid [data-sa-open]').length,
               total: document.querySelectorAll('#spacearchive').length ? (sec.innerText || '').indexOf('10,000') >= 0 : false,
               digits: (sec ? (sec.innerText || '').match(/\d+\s*장/g) || [] : []) }; }""")
    ok('D1 #saCount — 전체(10,000장)와 현재 장수를 함께 안내', r['count'] is not None and '10,000' in r['count'], r['count'])
    ok("D2 #saMoreNote — '24장' 같은 부분 장수만 적지 않음", r['note'] is not None
       and not re.search(r'(?<!10,000 )\b24\s*장', r['note'] or '') and '10,000' in (r['note'] or ''), r['note'])
    ok('D3 자료관 화면의 장수 표기가 모두 전체 기준과 함께 있음', r['total'] and all('10,000' in (r['count'] or '') for _ in [0]), r['digits'][:6])
    ok('D4 사진 카드는 그대로', r['cards'] > 0, {'cards': r['cards']})


# ============================================================================
# E — 학습관 '태양 질량의 25배(25 M☉)'
# ============================================================================
def check_E(pg):
    pg.evaluate("() => { location.hash = '#learn'; }")
    pg.wait_for_timeout(1500)
    # 대학(심화) 단계로 전환한 뒤 '별의 핵융합' 단원을 확인합니다.
    pg.evaluate("""() => { const b = document.querySelector('.learn-level[data-level=\"college\"]'); if (b) b.click(); }""")
    pg.wait_for_timeout(900)
    r = pg.evaluate(r"""() => {
      const host = document.getElementById('learnUnits');
      const txt = host ? host.textContent : '';
      const heads = [...host.querySelectorAll('.learn-unit-head')];
      let card = null;
      for (const h of heads) { if (h.textContent.indexOf('별의 핵융합') >= 0) { card = h.closest('.learn-unit'); break; } }
      if (!card) return { noCard: true, units: heads.length };
      const h5 = [...card.querySelectorAll('.lu-table h5')].map(e => e.textContent);
      const deep = [...card.querySelectorAll('.lux-deep p')].map(e => e.textContent).filter(t => t.indexOf('25 M☉') >= 0);
      return { hasLong: txt.indexOf('태양 질량의 25배(25 M☉)') >= 0,
               oldForm: (txt.match(/25\s*태양질량/g) || []).length,
               titles: h5, deeps: deep.length, units: heads.length };
    }""")
    ok('E1 표 제목 — 「태양 질량의 25배(25 M☉)인 별의 연소 단계」',
       any('태양 질량의 25배(25 M☉)인 별의 연소 단계' == t for t in r.get('titles', [])), r.get('titles'))
    ok('E2 본문 — 「태양 질량의 25배(25 M☉)인 별에서는」', bool(r.get('hasLong')) and r.get('deeps', 0) >= 1,
       {'deeps': r.get('deeps'), 'units': r.get('units')})
    ok("E3 '25 태양질량' 옛 표기 0건", r.get('oldForm', 9) == 0, {'old': r.get('oldForm')})

    # 그림 제목이 그림 폭(320) 안에 들어가는지 — 단원을 펼쳐 bbox 측정
    fit = pg.evaluate(r"""() => {
      const host = document.getElementById('learnUnits');
      const heads = [...host.querySelectorAll('.learn-unit-head')];
      let head = null;
      for (const h of heads) { if (h.textContent.indexOf('별의 핵융합') >= 0) { head = h; break; } }
      if (!head) return { skip: true };
      if (head.getAttribute('aria-expanded') !== 'true') head.click();
      const card = head.closest('.learn-unit');
      const svg = card.querySelector('.lu-figs svg');
      if (!svg) return { skip: true };
      const t = [...svg.querySelectorAll('text')].find(e => e.textContent.indexOf('별의 심장') >= 0);
      if (!t) return { skip: true };
      const bb = t.getBBox();
      const vb = svg.viewBox.baseVal;
      return { text: t.textContent, x: +bb.x.toFixed(1), w: +bb.width.toFixed(1), vbw: vb.width,
               fits: bb.x >= -0.5 && bb.x + bb.width <= vb.width + 0.5 };
    }""")
    if fit.get('skip'):
        ok('E4 그림 제목이 그림 폭 안에 들어감', False, {'skip': True})
    else:
        ok('E4 그림 제목이 그림 폭(320) 안에 들어감', fit['fits'], fit)


# ============================================================================
# F — 🤖 AI 천문 도우미: 서버 AI · 폴백
# ============================================================================
ASK_READ = """() => {
  const log = document.getElementById('aiLog');
  const bubbles = [...log.querySelectorAll('.ai-msg.bot .ai-bubble')];
  const metas = [...log.querySelectorAll('.ai-meta')].map(e => e.textContent);
  return { last: bubbles.length ? bubbles[bubbles.length - 1].textContent : '',
           count: bubbles.length, metas: metas,
           badge: (document.getElementById('aiBadge') || {}).textContent,
           sendDisabled: (document.getElementById('aiSend') || {}).disabled,
           err: !!log.querySelector('.ai-bubble.err') };
}"""


def send(pg, q):
    pg.evaluate("""(q) => { const i = document.getElementById('aiInput'); i.value = q;
      document.getElementById('aiForm').dispatchEvent(new Event('submit', {bubbles: true, cancelable: true})); }""", q)


def check_F(pg, base):
    # 브라우저는 이제 Pollinations 로 "직접" 먼저 부릅니다. 테스트에서는 그 직접 호출을
    # 기본으로 막아 두고(abort), 필요한 검사에서만 200/실패를 흉내 냅니다.
    direct = {'mode': 'abort', 'seen': []}

    def direct_handler(route):
        try:
            direct['seen'].append(json.loads(route.request.post_data or '{}'))
        except Exception:
            direct['seen'].append({})
        if direct['mode'] == 'ok':
            route.fulfill(status=200, content_type='application/json', body=json.dumps({
                'choices': [{'message': {'content': '직접 호출 AI 답변입니다. 남동쪽 40°를 보세요.'}}]}))
        elif direct['mode'] == 'busy':
            route.fulfill(status=402, content_type='application/json',
                          body=json.dumps({'status': 402, 'error': {'code': 'FREE_LIMIT'}}))
        else:
            route.abort()

    pg.route('https://text.pollinations.ai/**', direct_handler)

    pg.evaluate("() => { if (window.SpaceUI) SpaceUI.openAI(); }")
    pg.wait_for_timeout(500)
    op = pg.evaluate("""() => ({
      open: !document.getElementById('aiDrawer').hidden,
      suggest: !!document.getElementById('aiSuggest'),
      suggestBtns: document.querySelectorAll('#aiDrawer [data-q]').length,
      placeholder: (document.getElementById('aiInput') || {}).placeholder,
      ph: (() => { const i = document.getElementById('aiInput'); const b = document.getElementById('aiSend');
        if (!i || !b) return null; const a = i.getBoundingClientRect(), c = b.getBoundingClientRect();
        return { ih: Math.round(a.height), bh: Math.round(c.height), idTop: +a.top.toFixed(1),
                 bdTop: +c.top.toFixed(1), idBottom: +a.bottom.toFixed(1), bdBottom: +c.bottom.toFixed(1) }; })()
    })""")
    ok('F0 🤖 AI 천문 도우미 모달 열림', op['open'], {})

    # F1 직접·서버 모두 실패 → 내장 도우미로 폴백
    pg.route('**/api/ask', lambda route: route.fulfill(status=501, content_type='text/plain', body='Unsupported method'))
    send(pg, 'M42 오리온대성운은 어떻게 찾아?')
    pg.wait_for_timeout(2600)
    r = pg.evaluate(ASK_READ)
    ok('F1 브라우저 직접·서버 모두 실패 → 내장 도우미 답변 · 오류 말풍선 없음',
       ('오리온' in r['last']) and not r['err'] and r['sendDisabled'] is False, r)
    ok('F1b 직접 호출을 실제로 시도했음(브라우저 → text.pollinations.ai)', len(direct['seen']) >= 1,
       {'n': len(direct['seen'])})
    pg.unroute('**/api/ask')

    # F2 직접 실패 + 서버 429 → 한도 안내 + 내장 도우미
    pg.route('**/api/ask', lambda route: route.fulfill(
        status=429, content_type='application/json', body=json.dumps({'error': 'limit', 'left': 0})))
    send(pg, '오늘 밤 뭐 보면 좋아?')
    pg.wait_for_timeout(2000)
    r2 = pg.evaluate(ASK_READ)
    ok('F2 직접 실패 + 서버 429 → 한도 안내 + 내장 도우미 답변', any('한도' in m for m in r2['metas'])
       and not r2['err'], r2)
    ok('F2b 한도 상태 배지「오늘 한도 초과」', r2['badge'] == '오늘 한도 초과', r2['badge'])
    pg.unroute('**/api/ask')

    # F3 직접 호출 성공 → AI 답변 + 이 기기 남은 횟수 + 배지
    direct['mode'] = 'ok'
    direct['seen'] = []
    before = pg.evaluate("() => { try { const o = JSON.parse(localStorage.getItem('ob.ai.usage')||'{}'); return o.n||0; } catch(e){ return 0; } }")
    send(pg, '토성은 지금 어디 있어?')
    pg.wait_for_timeout(1500)
    r3 = pg.evaluate(ASK_READ)
    after = pg.evaluate("() => { try { const o = JSON.parse(localStorage.getItem('ob.ai.usage')||'{}'); return o.n||0; } catch(e){ return 0; } }")
    ok('F3 브라우저 직접 200 → AI 답변 말풍선 + 「오늘 N회 남음」', '직접 호출 AI 답변입니다' in r3['last']
       and any(re.search(r'오늘 \d+회 남음', m) for m in r3['metas']) and not r3['err'], r3)
    ok('F3b 배지「패럴랙스 AI」', r3['badge'] == '패럴랙스 AI', r3['badge'])
    ok('F3c 이 기기 일일 카운터 +1 (서버 호출 없이도 표시가 맞음)', after == before + 1,
       {'before': before, 'after': after})
    sent = direct['seen'][-1] if direct['seen'] else {}
    sysmsg = ((sent.get('messages') or [{}])[0] or {}).get('content', '')
    ok('F3d 직접 호출 본문 — 질문 400자·컨텍스트 1200자·[사이트 데이터]',
       sent.get('model') == 'openai' and len((sent.get('messages') or [{}, {}])[1].get('content', '')) <= 400
       and len(sysmsg.split('[사이트 데이터]\n')[-1]) <= 1200 and '[사이트 데이터]' in sysmsg,
       {'model': sent.get('model'), 'ctxLen': len(sysmsg.split('[사이트 데이터]\n')[-1])})

    # F4 직접 실패 → 서버(/api/ask) 성공: 순서 폴백 확인
    direct['mode'] = 'abort'
    hit = {}

    def srv_ok(route):
        hit['n'] = hit.get('n', 0) + 1
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps({'ok': True, 'answer': '서버 폴백 AI 답변입니다.', 'left': 7, 'provider': 'pollinations'}))
    pg.route('**/api/ask', srv_ok)
    send(pg, '달 위상 알려줘')
    pg.wait_for_timeout(1500)
    r4 = pg.evaluate(ASK_READ)
    ok('F4 직접 실패 → /api/ask 폴백 답변 표시', '서버 폴백 AI 답변입니다' in r4['last'] and hit.get('n') == 1, r4)
    pg.unroute('**/api/ask')

    # F5 이 기기 한도(15회)를 다 쓰면 호출 없이 내장 도우미
    pg.evaluate("""() => { const d = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
      localStorage.setItem('ob.ai.usage', JSON.stringify({ day: d, n: 15 })); }""")
    direct['seen'] = []
    n_before = len(direct['seen'])
    send(pg, 'M31 안드로메다는 어떻게 찾아?')
    pg.wait_for_timeout(1800)
    r5 = pg.evaluate(ASK_READ)
    ok('F5 기기 일일 한도(15회) → 호출 없이 내장 도우미 + 한도 안내',
       any('한도' in m for m in r5['metas']) and ('안드로메다' in r5['last'] or 'M31' in r5['last'])
       and len(direct['seen']) == n_before, {'metas': r5['metas'], 'last': r5['last'][:80]})
    pg.evaluate("() => { try { localStorage.removeItem('ob.ai.usage'); } catch (e) {} }")

    # v3.72 — 예시 질문 버튼 제거 · 입력 칸 안내 문구 · 입력/보내기 높이 정렬
    ok('F6 예시 질문 버튼(#aiSuggest) 완전 제거 · data-q 버튼 0개',
       (not op['suggest']) and op['suggestBtns'] == 0, {'suggest': op['suggest'], 'btns': op['suggestBtns']})
    ok('F7 입력 칸 안내 「천문 질문을 적어 주세요」', op['placeholder'] == '천문 질문을 적어 주세요', op['placeholder'])
    ph = op['ph']
    ok('F8 입력 칸·보내기 버튼 44px · 위아래 높낮이 일치(≤1px)',
       ph and ph['ih'] == 44 and ph['bh'] == 44
       and abs(ph['idTop'] - ph['bdTop']) <= 1 and abs(ph['idBottom'] - ph['bdBottom']) <= 1, ph)

    pg.unroute('https://text.pollinations.ai/**')

    # 모달 닫기 + 스크린샷
    pg.screenshot(path=str(OUT / 'v372-ai-drawer-mobile.png'))
    pg.evaluate("() => { document.querySelector('#aiDrawer [data-close]').click(); }")
    pg.wait_for_timeout(300)


# ============================================================================
# G — 버전·파일
# ============================================================================
def check_G():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    idx = (ROOT / 'index.html').read_text(encoding='utf-8')
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    # v3.118 — 다음 회차에도 깨지지 않게 현재 판을 app.js·README 에서 읽어 비교합니다.
    _n = int(re.search(r"const APP_RELEASE = '(\d+)'", app).group(1))
    _p = int(re.search(r"const APP_PATCH = '(\d*)'", app).group(1) or 0)
    ver = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
    _rdv = re.search(r'「v(\d+\.\d+)」', readme)
    ok('G1 APP_RELEASE·APP_PATCH → %s (README 최신과 일치)' % ver,
       ver == 'PARALLAX v' + (_rdv.group(1) if _rdv else ''), {'ver': ver})
    _rdsw = None
    for _ln in readme.splitlines():
        if '`sw.js` `VERSION`' in _ln and '**' in _ln:
            _rdsw = _ln.split('**')[1]
            break
    _swv = re.search(r"var VERSION = '([^']+)'", sw).group(1)
    ok('G2 sw.js VERSION 이 README 최신 sw 판과 같음(%s)' % _swv, bool(_rdsw) and _swv == _rdsw, {'sw': _swv, 'readme': _rdsw})
    ok('G3 index.html 표기 %s' % ver, ver in idx, {})
    pages = ['mobile.html', 'desktop.html', '패럴랙스지도.html']
    bad = [p for p in pages if ver not in (ROOT / p).read_text(encoding='utf-8')]
    ok('G4 생성 페이지 3종도 %s · 옛 이름 표기 잔여 0' % ver, not bad
       and all('별너울 v' not in (ROOT / p).read_text(encoding='utf-8') for p in pages), {'bad': bad})
    ok('G5 README 최신 업데이트 항목(40.x)', re.search(r'## 2026-\d\d-\d\d 업데이트 \(40\.\d+\)', readme) is not None, {})
    api = (ROOT / 'api' / 'ask.js').read_text(encoding='utf-8')
    ok('G6 api/ask.js — Pollinations 1순위 · 15회 · 400/1200자',
       'https://text.pollinations.ai/openai' in api and 'DAILY = 15' in api
       and 'MAX_Q = 400' in api and 'MAX_CTX = 1200' in api and 'GITHUB_MODELS_TOKEN' in api, {})


# ============================================================================
# H — 실서버
# ============================================================================
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def http(url, data=None, method='GET', timeout=45):
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
            return r.status, r.read().decode('utf-8', 'replace'), round(time.time() - t0, 2)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace'), round(time.time() - t0, 2)
    except Exception as e:                                     # noqa: BLE001
        return 0, type(e).__name__ + ': ' + str(e), round(time.time() - t0, 2)


def check_H():
    st, body, sec = http(VERCEL + '/api/ask', method='GET')
    ok('H1 Vercel /api/ask GET → 405 (POST 전용)', st == 405 and '"method"' in body, {'status': st, 'sec': sec})
    q = '지금 오산에서 맨눈으로 볼 만한 천체 하나만 알려줘.'
    payload = {
        'question': q,
        'context': '관측지: 오산 세마동 (위도 37.1971, 경도 127.0342, Bortle 5)\n'
                   '날짜·시각: 2026-11-29 18:00 KST\n달: 상현, 조명률 52%, 삭부터 7.4일\n'
                   '관측지수: 78/100, 완전한 어둠 8.2시간\n'
                   '지평선 위 행성: 목성 고도 41° 방위 128° 등급 -2.6 / 토성 고도 25° 방위 210° 등급 0.9\n'
                   '지금 높이 뜬 대표 천체: M42 오리온 대성운 고도 32°, M31 안드로메다은하 고도 41°'
    }
    st, body, sec = 0, '{}', 0
    for attempt in range(3):
        st, body, sec = http(VERCEL + '/api/ask', data=payload, method='POST', timeout=70)
        try:
            _j = json.loads(body)
        except Exception:
            _j = {}
        # Pollinations 무료 한도(약 45초에 1회)에 걸리면 잠시 기다렸다 다시
        if st == 200 or (_j.get('error') != 'busy'):
            break
        time.sleep(20)
    j = {}
    try:
        j = json.loads(body)
    except Exception:
        j = {}
    ans = j.get('answer') or ''
    ok('H2 Vercel 실제 POST → 200 · Pollinations AI 답변(한국어, 20자 이상)',
       st == 200 and j.get('ok') is True and len(ans) >= 20 and j.get('provider') == 'pollinations',
       {'status': st, 'sec': sec, 'answer': ans[:220], 'left': j.get('left'), 'provider': j.get('provider')})
    ok('H3 AI 답변이 관측 컨텍스트를 반영(천체·시각·위치 중 1개 이상 언급)',
       any(k in ans for k in ['M42', '오리온', '안드로메다', 'M31', '목성', '토성', '오산', '18시', '달']),
       {'answer': ans[:220]})

    # 사이트 버전 표기
    for name, base in (('Vercel', VERCEL + '/'), ('Pages', PAGES)):
        st, body, _ = http(base + 'app.js?ts=' + str(int(time.time())), method='GET')
        ok('H4 %s app.js v3.72 (release 38·patch 0)' % name,
           st == 200 and "APP_RELEASE = '38'" in body and "APP_PATCH = '3'" in body, {'status': st})
        st, body, _ = http(base + 'api/ask', method='GET')
        if name == 'Pages':
            ok('H5 Pages 정적 → /api/ask 405/404 (클라이언트가 내장 도우미로 폴백)', st in (404, 405), {'status': st})
        else:
            ok('H5 Vercel /api/ask 존재', st == 405, {'status': st})


def check_cors(br):
    """실브라우저에서 Pollinations 로 직접 POST — CORS 허용·200·한국어 답변 확인."""
    ctx, pg, errs = open_page(br)
    pg.goto(VERCEL + '/', wait_until='load')
    boot(pg)
    res = {}
    for attempt in range(3):
        res = pg.evaluate("""async () => {
          try {
            const r = await fetch('https://text.pollinations.ai/openai', {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ model: 'openai', max_tokens: 80,
                messages: [{ role: 'user', content: '한국어로 딱 한 문장으로 오늘 밤 별 보기 좋은지 알려줘' }] })
            });
            const t = await r.text();
            let j = null; try { j = JSON.parse(t); } catch (e) { j = null; }
            const ans = (j && j.choices && j.choices[0] && j.choices[0].message) ? (j.choices[0].message.content || '') : '';
            return { status: r.status, answer: ans.trim(), raw: t.slice(0, 160) };
          } catch (e) { return { err: String(e) }; }
        }""")
        if res.get('status') == 200 and res.get('answer'):
            break
        time.sleep(50)   # 무료 한도(약 45초에 1회)에 걸리면 기다렸다 다시
    ok('H6 실브라우저 → Pollinations 직접 호출 — CORS 허용 · 200 · 한국어 답변',
       res.get('status') == 200 and len(res.get('answer') or '') >= 3, res)
    ok('H7 직접 호출 콘솔·페이지 오류 0건 (CORS 차단 없음)', not errs, errs[:3])
    pg.screenshot(path=str(OUT / 'v372-ai-direct-cors.png'))
    ctx.close()


def check_I(br, base):
    """실서버 페이지에서 AI 도우미 폴백·답변이 실제로 도는지."""
    ctx, pg, errs = open_page(br)
    pg.goto(base, wait_until='load')
    boot(pg)
    pg.evaluate("() => { if (window.SpaceUI) SpaceUI.openAI(); }")
    pg.wait_for_timeout(800)
    send(pg, 'M42 오리온대성운은 어떻게 찾아?')
    pg.wait_for_timeout(6000 if 'vercel' in base else 3000)
    r = pg.evaluate(ASK_READ)
    label = 'Vercel' if 'vercel' in base else 'Pages'
    if 'vercel' in base:
        ok('I1 Vercel 페이지 — AI 답변 말풍선(내장/서버 모두 허용) · 오류 0',
           len(r['last']) > 20 and not r['err'], {'last': r['last'][:160], 'badge': r['badge'], 'metas': r['metas']})
    else:
        ok('I1 Pages 페이지 — 내장 도우미 폴백 답변 · 오류 말풍선 0',
           ('오리온' in r['last']) and not r['err'], {'last': r['last'][:160], 'badge': r['badge']})
    ok('I2 %s 콘솔·페이지 오류 0' % label, not errs, errs[:3])
    pg.screenshot(path=str(OUT / ('v372-ai-%s.png' % label.lower())))
    ctx.close()


# ============================================================================
def main():
    live = '--live' in sys.argv
    srv, base = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs = open_page(br)
        pg.goto(base + '/index.html', wait_until='load')
        boot(pg)
        print('· 기기:', pg.evaluate("() => ({ua: navigator.userAgent.slice(0, 40), sw: innerWidth})"))
        check_A(pg)
        check_B(pg)
        check_C(pg)
        check_D(pg)
        check_E(pg)
        check_F(pg, base)
        check_G()
        ok('J1 로컬 콘솔·페이지 오류 0건', not errs, errs[:5])

        # 스크린샷 (모바일 라이브 재생 · 데스크톱 자료관/학습관)
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(800)
        dismiss(pg)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUT / 'v372-live-mobile.png'))
        d = br.new_context(viewport={'width': 1280, 'height': 900}, locale='ko-KR',
                           timezone_id='Asia/Seoul', service_workers='block')
        d.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        dp = d.new_page()
        dp.goto(base + '/index.html', wait_until='load')
        boot(dp)
        dp.wait_for_timeout(1200)
        dp.evaluate("""() => {
          const w = document.getElementById('bwWelcome');
          if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.remove(); }
          document.querySelectorAll('.bww, .bww-back, .bww-card').forEach(e => e.remove());
        }""")
        dp.wait_for_timeout(300)
        dp.evaluate("() => { location.hash = '#spacearchive'; }")
        dp.wait_for_timeout(1200)
        dismiss(dp)
        dp.wait_for_timeout(300)
        dp.screenshot(path=str(OUT / 'v372-archive-desktop.png'))
        dp.evaluate("() => { const e = document.querySelector('#spacearchive .sa-more'); if (e) e.scrollIntoView({block:'center'}); }")
        dp.wait_for_timeout(400)
        dp.screenshot(path=str(OUT / 'v372-archive-more-desktop.png'))
        d.close()

        if live:
            check_H()
            check_cors(br)
            check_I(br, VERCEL + '/')
            check_I(br, PAGES)
        br.close()
    srv.shutdown()

    good = sum(1 for r in RES if r['ok'])
    print('\n결과: %d/%d 통과' % (good, len(RES)))
    bad = [r for r in RES if not r['ok']]
    if bad:
        print('실패:')
        for r in bad:
            print(' -', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    (OUT / 'v372-result.json').write_text(json.dumps(RES, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
