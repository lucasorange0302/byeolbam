/* =========================================================================
   PARALLAX · /api/ask — 🤖 AI 천문 도우미의 실제 AI 답변 (v3.72)
   -------------------------------------------------------------------------
   왜 필요한가
     · v3.71 까지의 🤖 AI 천문 도우미는 사이트 안의 계산값(도감·오늘 밤 값)만
       조합해 답하는 '기본 도우미'였습니다.
     · 방문자가 API 키를 넣지 않아도 실제 AI 답변을 받게 하려고, 무료로 쓸 수
       있는 AI를 이 함수가 대신 호출합니다. 키는 브라우저로 나가지 않습니다.

   ★ 2026-11-29 확인 — GitHub Models 는 2026-07-30 에 **완전 종료**되었습니다.
     (docs.github.com/en/github-models) 종료 후 models.github.ai 는 어떤 요청에도
     HTTP 200 · text/plain · 본문 'OK' 4바이트만 돌려줍니다. 토큰이 있어도 답이
     오지 않으므로, 1순위 제공자를 **Pollinations(키·비용 없음)**로 바꿨습니다.
     · 1순위  Pollinations  https://text.pollinations.ai/openai  (무료·키 없음)
     · 2순위  GitHub Models (환경변수 GITHUB_MODELS_TOKEN 이 있으면 시도 — 서비스가
              되살아나면 자동으로 다시 쓰입니다. 지금은 'OK' 만 와서 실패합니다.)
     · 셋 다 실패하면 503 → 클라이언트가 내장 천문 도우미로 매끄럽게 폴백합니다.

   요청   POST /api/ask
          { "question": "오늘 밤 뭐 보면 좋아?", "context": "관측지: …" }
   응답   200 { "ok": true, "answer": "…", "left": 12, "provider": "pollinations" }
          429 { "error": "limit", "left": 0 }      — 방문자 IP 별 하루 15회 초과
          400 { "error": "empty" | "bad-json" }
          405 { "error": "method" }                — POST 만 받습니다
          503 { "error": "busy" | "no-token" | "upstream" | "empty-answer" }

   지키는 선
     · 질문 400자 · 컨텍스트 1200자로 잘라 보냅니다(과금·남용 방지).
     · IP + 한국 날짜(YYYY-MM-DD) 마다 15회. 메모리 Map 이라 함수가 새로 뜨면
       초기화됩니다(무료 한도를 지키는 용도로는 충분합니다).
     · 성공·실패 모두 캐시하지 않습니다(no-store).
   ========================================================================= */
'use strict';

const POLL_URL = 'https://text.pollinations.ai/openai';
const POLL_MODEL = 'openai';
const GH_URL = 'https://models.github.ai/inference/chat/completions';
const GH_MODEL = 'openai/gpt-4o-mini';
const MAX_Q = 400;          // 질문 길이 상한
const MAX_CTX = 1200;       // 관측 컨텍스트 상한
const DAILY = 15;           // 방문자 IP 별 하루 허용 횟수
const TIMEOUT_MS = 12000;   // 제공자 한 번을 기다리는 시간
const HARD_MS = 25000;      // 두 제공자·재시도를 합쳐 기다리는 시간(함수 30초 안)

/* IP + KST 날짜 → 그날 사용 횟수. 함수 인스턴스가 살아 있는 동안만 유지됩니다. */
const HITS = new Map();

function kstDay() {
  return new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
}

function clientIp(req) {
  const xf = req.headers['x-forwarded-for'];
  const raw = (Array.isArray(xf) ? xf[0] : xf) || req.headers['x-real-ip'] || '';
  const ip = String(raw).split(',')[0].trim();
  return ip || (req.socket && req.socket.remoteAddress) || 'unknown';
}

function keyOf(req) { return clientIp(req) + '|' + kstDay(); }

/* 오래된 날짜 키는 버려 Map 이 무한정 커지지 않게 합니다. */
function prune() {
  if (HITS.size < 4000) return;
  const day = kstDay();
  for (const k of HITS.keys()) if (k.slice(-10) !== day) HITS.delete(k);
}

const SYSTEM = [
  '너는 대한민국 천체관측 사이트 "패럴랙스(PARALLAX)"의 AI 천문 도우미다.',
  '규칙:',
  '1. 아래 [사이트 데이터]는 방문자가 지금 화면에서 보고 있는 하늘의 실제 계산값이다. 날짜·시각·위치·관측지수·구름·달·행성 수치를 우선 사용한다. "지평선 아래 행성"은 지금은 보이지 않는다는 뜻이니 그렇게 밝히고, 함께 적힌 오늘 최고 고도를 알려 준다. 관측지수·구름·달·고도 같은 수치는 적힌 값을 **그대로** 인용하고, 반올림하거나 새로 계산하거나 다른 숫자로 바꾸지 않는다(예: 73/100 을 4/100 이라고 쓰지 않는다).',
  '2. 한국어로 친절하고 정확하게, 3~6문장으로 간결하게 답한다. 중학생도 이해할 수 있는 말로 쓴다.',
  '3. 확실하지 않거나 사이트 데이터에 없는 값은 추측하지 말고 "확인할 수 없다"고 말한다. 천문 계산은 방문자 위치와 시각에 따라 달라진다.',
  '4. 마크다운 제목(#)·표·코드블록은 쓰지 않는다. 목록이 필요하면 "- " 로 짧게 쓴다.',
  '5. 패럴랙스의 기능(라이브 하늘 뷰, 2,500여 종 도감, 학습관, 우주 쿠키)을 안내할 수 있다.',
  '6. 위험하거나 관측과 무관한 요청(타인 비방, 불법, 개인정보)은 정중히 거절한다.'
].join('\n');

function clip(s, n) {
  const t = String(s == null ? '' : s);
  return t.length > n ? t.slice(0, n) : t;
}

function json(res, code, obj, extra) {
  res.writeHead(code, Object.assign({
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    /* v3.118 — 다음에 언제 다시 되는지(Retry-After)를 브라우저가 읽을 수 있게 열어 둡니다. */
    'Access-Control-Expose-Headers': 'Retry-After'
  }, extra || {}));
  res.end(JSON.stringify(obj));
}

/* 다음 0시(KST)까지 남은 초 — 하루 15회 한도가 다시 채워지는 시각입니다. */
function kstMidnightLeft() {
  const now = Date.now(), k = now + 9 * 3600000;
  const next = Math.ceil(k / 86400000) * 86400000 - 9 * 3600000;
  return Math.max(1, Math.round((next - now) / 1000));
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (c) => {
      raw += c;
      if (raw.length > 8192) { reject(new Error('too-large')); req.destroy(); }
    });
    req.on('end', () => resolve(raw));
    req.on('error', reject);
  });
}

function fail(msg, status, up, retry) {
  const e = new Error(msg);
  e.status = status || 0;
  e.up = up || '';
  e.retry = Math.max(0, Math.round(Number(retry) || 0));   // 상류가 알려준 Retry-After(초)
  return e;
}

/* OpenAI 호환 응답에서 답변 문자열만 뽑습니다. */
function pickAnswer(text) {
  let obj = null;
  try { obj = JSON.parse(text); } catch (e) { obj = null; }
  const msg = obj && obj.choices && obj.choices[0] && obj.choices[0].message;
  const out = msg && typeof msg.content === 'string' ? msg.content.trim() : '';
  return { answer: out, raw: obj ? JSON.stringify(obj).slice(0, 200) : String(text).slice(0, 200) };
}

async function post(url, headers, payload, ms) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* 이미 끝남 */ } }, ms);
  try {
    const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify(payload), signal: ctrl.signal });
    const text = await res.text();
    /* v3.118 — 거절(429/402)일 때 상류가 알려준 Retry-After(초 또는 날짜)를 초로 바꿉니다. */
    let retry = 0;
    const ra = res.headers.get('retry-after');
    if (ra) {
      if (/^\s*\d+\s*$/.test(ra)) retry = Number(ra);
      else { const t = Date.parse(ra); if (t) retry = Math.round((t - Date.now()) / 1000); }
    }
    return { status: res.status, ok: res.ok, text, retry: Math.max(0, retry || 0) };
  } finally {
    clearTimeout(timer);
  }
}

/* 1순위 — Pollinations (무료·키 없음). 한국어 답변이 실제로 옵니다. */
async function askPollinations(system, question, ms) {
  const got = await post(POLL_URL, {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'User-Agent': 'parallax/3.118 (+https://parallax-kr.vercel.app)'
  }, {
    model: POLL_MODEL,
    messages: [{ role: 'system', content: system }, { role: 'user', content: question }],
    max_tokens: 700,
    temperature: 0.4,
    referrer: 'parallax'
  }, ms);
  if (got.status === 402 || got.status === 429) throw fail('busy', got.status, got.text.slice(0, 200), got.retry);
  if (!got.ok) throw fail('upstream-' + got.status, got.status, got.text.slice(0, 200));
  const picked = pickAnswer(got.text);
  if (!picked.answer) throw fail('empty-answer', 502, picked.raw);
  return picked.answer;
}

/* 2순위 — GitHub Models (2026-07-30 종료. 토큰이 있고 서비스가 되살아나면 자동 사용). */
async function askGithub(system, question, ms) {
  if (!process.env.GITHUB_MODELS_TOKEN) throw fail('no-token', 0, '');
  const got = await post(GH_URL, {
    'Authorization': 'Bearer ' + process.env.GITHUB_MODELS_TOKEN,
    'Content-Type': 'application/json',
    'Accept': 'application/json'
  }, {
    model: GH_MODEL,
    max_tokens: 700,
    temperature: 0.4,
    messages: [{ role: 'system', content: system }, { role: 'user', content: question }]
  }, ms);
  if (!got.ok) throw fail('upstream-' + got.status, got.status, got.text.slice(0, 200));
  const picked = pickAnswer(got.text);
  if (!picked.answer) throw fail('empty-answer', 502, picked.raw);
  return picked.answer;
}

async function askModel(system, question) {
  const deadline = Date.now() + HARD_MS;
  let busy = null, last = null;
  /* Pollinations → GitHub Models. 'busy'(무료 한도)는 다른 제공자도 막혀 있을 수 있으니
     그대로 다음 제공자를 시도하고, 모두 실패하면 busy 를 우선해 돌려줍니다. */
  const tries = [
    { name: 'pollinations', run: askPollinations },
    { name: 'github', run: askGithub }
  ];
  for (const t of tries) {
    /* 빈 답변·일시 오류는 한 번 더 시도합니다(무료 서비스가 가끔 빈 응답을 줍니다).
       'busy'(무료 한도)와 'no-token'은 다시 해도 같으니 곧바로 다음 제공자로 넘어갑니다. */
    for (let attempt = 0; attempt < 2; attempt++) {
      const left = deadline - Date.now();
      if (left < 1500) break;
      try {
        const answer = await t.run(system, question, Math.min(TIMEOUT_MS, left));
        return { answer: answer, provider: t.name };
      } catch (e) {
        last = e;
        if (e.message === 'busy') busy = e;
        if (e.message === 'busy' || e.message === 'no-token') break;
        if (attempt === 0) await new Promise((r) => setTimeout(r, 350));
      }
    }
  }
  throw busy || last || fail('upstream', 0, '');
}

module.exports = async function handler(req, res) {
  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Max-Age': '86400'
    });
    res.end();
    return;
  }
  /* GitHub Pages·단일 파일판처럼 서버가 없는 곳은 GET 이 옵니다.
     클라이언트는 404/405 를 보면 내장 도우미로 매끄럽게 넘어갑니다. */
  if (req.method !== 'POST') {
    json(res, 405, { error: 'method', allow: 'POST' });
    return;
  }

  let body = null;
  try {
    const raw = await readBody(req);
    body = raw ? JSON.parse(raw) : null;
  } catch (e) {
    json(res, 400, { error: e && e.message === 'too-large' ? 'too-long' : 'bad-json' });
    return;
  }
  if (!body || typeof body !== 'object') {
    json(res, 400, { error: 'bad-json' });
    return;
  }

  const question = clip(body.question != null ? body.question : body.q, MAX_Q).trim();
  const ctx = clip(body.context != null ? body.context : body.ctx, MAX_CTX).trim();
  if (!question) {
    json(res, 400, { error: 'empty' });
    return;
  }

  prune();
  const k = keyOf(req);
  const n = HITS.get(k) || 0;
  if (n >= DAILY) {
    /* 하루 15회 — 언제 다시 되는지(0시 KST까지 남은 초)를 그대로 알려 줍니다. */
    const sec = kstMidnightLeft();
    json(res, 429, { error: 'limit', left: 0, daily: DAILY, scope: 'ip', retry_after: sec, reset: '00:00 KST' },
      { 'Retry-After': String(sec) });
    return;
  }
  HITS.set(k, n + 1);   // 먼저 자리를 잡고, 실패하면 돌려 놓습니다(답을 못 받았는데 횟수만 잃지 않게).

  try {
    const got = await askModel(SYSTEM + '\n\n[사이트 데이터]\n' + ctx, question);
    json(res, 200, {
      ok: true,
      answer: got.answer,
      left: Math.max(0, DAILY - (HITS.get(k) || 1)),
      provider: got.provider
    });
  } catch (e) {
    HITS.set(k, Math.max(0, (HITS.get(k) || 1) - 1));
    const code = e && (e.message === 'empty-answer' || e.message === 'busy') ? e.message : 'upstream';
    /* 실패 원인을 바로 알 수 있게 상태·본문 첫부분을 짧게 돌려줍니다(키는 넣지 않습니다).
       v3.118 — 상류가 준 Retry-After 초가 있으면 함께 내려 브라우저가 남은 초를 그대로 보여 줍니다. */
    const retry = (e && e.retry) || 0;
    const extra = retry ? { 'Retry-After': String(retry) } : null;
    json(res, 503, { error: code, status: (e && e.status) || 0, up: (e && e.up) || '',
      retry_after: retry, scope: retry ? 'upstream' : '',
      left: Math.max(0, DAILY - (HITS.get(k) || 0)) }, extra);
  }
};
