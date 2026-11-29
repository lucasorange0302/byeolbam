/* =========================================================================
   별너울 · /api/ask — 🤖 AI 천문 도우미의 실제 AI 답변 (v3.72)
   -------------------------------------------------------------------------
   왜 필요한가
     · v3.71 까지의 🤖 AI 천문 도우미는 사이트 안의 계산값(도감·오늘 밤 값)만
       조합해 답하는 '기본 도우미'였습니다.
     · 방문자가 API 키를 넣지 않아도 실제 AI 답변을 받게 하려고, 무료로 쓸 수
       있는 GitHub Models(GPT-4o-mini)를 이 함수가 대신 호출합니다.
       키는 Vercel 환경변수(GITHUB_MODELS_TOKEN)에만 있고 브라우저로 나가지
       않습니다.

   요청   POST /api/ask
          { "question": "오늘 밤 뭐 보면 좋아?", "context": "관측지: …" }
   응답   200 { "ok": true, "answer": "…", "left": 12, "model": "openai/gpt-4o-mini" }
          429 { "error": "limit", "left": 0 }          — IP 별 하루 15회 초과
          400 { "error": "empty" | "too-long" | "bad-json" }
          405 { "error": "method" }                    — POST 만 받습니다
          503 { "error": "no-token" | "upstream" | "empty-answer" }

   지키는 선
     · 질문 400자 · 컨텍스트 1200자로 잘라 보냅니다(과금·남용 방지).
     · IP + 한국 날짜(YYYY-MM-DD) 마다 15회. 메모리 Map 이라 함수가 새로 뜨면
       초기화됩니다(무료 한도를 지키는 용도로는 충분하고, 한도가 조금 늘어날 뿐
       남용을 막는 데는 문제가 없습니다).
     · 성공·실패 모두 캐시하지 않습니다(no-store).
   ========================================================================= */
'use strict';

const ENDPOINT = 'https://models.github.ai/inference/chat/completions';
const MODEL = 'openai/gpt-4o-mini';
const MAX_Q = 400;          // 질문 길이 상한
const MAX_CTX = 1200;       // 관측 컨텍스트 상한
const DAILY = 15;           // IP 별 하루 허용 횟수
const TIMEOUT_MS = 22000;   // 상류 응답 기다리는 시간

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

function used(req) { return HITS.get(keyOf(req)) || 0; }

/* 오래된 날짜 키는 버려 Map 이 무한정 커지지 않게 합니다. */
function prune() {
  if (HITS.size < 4000) return;
  const day = kstDay();
  for (const k of HITS.keys()) if (k.slice(-10) !== day) HITS.delete(k);
}

const SYSTEM = [
  '너는 대한민국 천체관측 사이트 "별너울"의 AI 천문 도우미다.',
  '규칙:',
  '1. 아래 [사이트 데이터]는 방문자가 지금 화면에서 보고 있는 하늘의 실제 계산값이다. 날짜·시각·위치·관측지수·구름·달·행성 수치를 우선 사용한다.',
  '2. 한국어로 친절하고 정확하게, 3~6문장으로 간결하게 답한다. 중학생도 이해할 수 있는 말로 쓴다.',
  '3. 확실하지 않거나 사이트 데이터에 없는 값은 추측하지 말고 "확인할 수 없다"고 말한다. 천문 계산은 방문자 위치와 시각에 따라 달라진다.',
  '4. 마크다운 제목(#)·표·코드블록은 쓰지 않는다. 목록이 필요하면 "- " 로 짧게 쓴다.',
  '5. 별너울의 기능(라이브 하늘 뷰, 2,500여 종 도감, 학습관, 우주 쿠키)을 안내할 수 있다.',
  '6. 위험하거나 관측과 무관한 요청(타인 비방, 불법, 개인정보)은 정중히 거절한다.'
].join('\n');

function clip(s, n) {
  const t = String(s == null ? '' : s);
  return t.length > n ? t.slice(0, n) : t;
}

function json(res, code, obj) {
  res.writeHead(code, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type'
  });
  res.end(JSON.stringify(obj));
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

async function askModel(question, ctx) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* 이미 끝남 */ } }, TIMEOUT_MS);
  try {
    const res = await fetch(ENDPOINT, {
      method: 'POST',
      headers: {
        'Authorization': 'Bearer ' + process.env.GITHUB_MODELS_TOKEN,
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      },
      body: JSON.stringify({
        model: MODEL,
        max_tokens: 700,
        temperature: 0.4,
        messages: [
          { role: 'system', content: SYSTEM + '\n\n[사이트 데이터]\n' + ctx },
          { role: 'user', content: question }
        ]
      }),
      signal: ctrl.signal
    });
    const text = await res.text();
    if (!res.ok) {
      const err = new Error('upstream-' + res.status);
      err.status = res.status;
      err.up = text.slice(0, 200);
      throw err;
    }
    let obj = null;
    try { obj = JSON.parse(text); } catch (e) { obj = null; }
    const msg = obj && obj.choices && obj.choices[0] && obj.choices[0].message;
    const answer = msg && typeof msg.content === 'string' ? msg.content.trim() : '';
    if (!answer) {
      const err = new Error('empty-answer');
      err.status = 502;
      err.up = (obj ? JSON.stringify(obj) : String(text)).slice(0, 200);
      throw err;
    }
    return answer;
  } finally {
    clearTimeout(timer);
  }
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
  if (!process.env.GITHUB_MODELS_TOKEN) {
    json(res, 503, { error: 'no-token' });
    return;
  }

  prune();
  const k = keyOf(req);
  const n = HITS.get(k) || 0;
  if (n >= DAILY) {
    json(res, 429, { error: 'limit', left: 0, daily: DAILY });
    return;
  }
  HITS.set(k, n + 1);   // 먼저 자리를 잡고, 실패하면 돌려 놓습니다(답을 못 받았는데 횟수만 잃지 않게).

  try {
    const answer = await askModel(question, ctx);
    json(res, 200, {
      ok: true,
      answer: answer,
      left: Math.max(0, DAILY - (HITS.get(k) || 1)),
      model: MODEL
    });
  } catch (e) {
    HITS.set(k, Math.max(0, (HITS.get(k) || 1) - 1));
    const code = e && e.message === 'empty-answer' ? 'empty-answer' : 'upstream';
    /* 실패 원인을 바로 알 수 있게 상류 상태·본문 첫부분을 짧게 돌려줍니다(키는 절대 넣지 않습니다). */
    json(res, 503, { error: code, status: (e && e.status) || 0, up: (e && e.up) || '',
      left: Math.max(0, DAILY - (HITS.get(k) || 0)) });
  }
};
