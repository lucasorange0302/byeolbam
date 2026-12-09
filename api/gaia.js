/* =========================================================================
   PARALLAX · /api/gaia — Gaia 초고배율 원뿔 조회 Edge 캐시 프록시 (v3.98 · DR4 → DR3)
   -------------------------------------------------------------------------
   왜 필요한가
     · Gaia DR4(`gaiadr4.gaia_source`)가 2026-12-02 공개됐습니다. 원뿔 조회는
       브라우저가 직접 부를 수 없거나(CORS 없음) 붐빌 때 2~13초로 흔들립니다.
     · ARI Heidelberg TAP 은 빠르지만(실측 1.16초) Access-Control-Allow-Origin
       헤더가 없어 브라우저에서 직접 부를 수 없습니다.
   이 함수가 서버 쪽에서 대신 물어보고, 응답을 Vercel Edge CDN 에 하루 동안
   캐시합니다. 한 번 받은 구역은 다음 사람까지 0.1초 안에 열립니다.

   v3.98 — DR4 를 먼저, 안 되면 DR3 로 자동 폴백
     · DR4 공개 직후라 ESA TAP 은 대기열이 차 있으면 HTTP 429 를 곧바로 주고
       (익명 사용자 큐 50건 초과), 미러(Heidelberg)도 붐빕니다. 그래서
       ① DR4(ESA TAP + Heidelberg TAP)를 먼저 띄우고
       ② DR3(Heidelberg TAP + Harvard/CDS VizieR)를 0.7초 뒤부터 겹쳐 띄워
          **DR4 가 답하면 DR4**, DR4 가 없으면 **먼저 온 DR3** 를 씁니다.
       DR4 가 늦게 와도(폴백 응답을 보낸 뒤) 절대 DR4 를 DR3 로 적지 않습니다 —
       응답의 `rel` 은 실제로 답한 카탈로그를 그대로 따릅니다.
     · 429·"그런 표 없음" 은 그 경로를 잠시 쉬게 합니다(연타로 대기열을 더
       채우지 않게). 잠금은 인스턴스 안에서만 유지되고 최대 20분입니다.

   요청   GET /api/gaia?ra=83.8221&dec=-5.3911&r=0.55&max=350&lo=14&hi=20.8
   응답   { "v":1, "rel":"DR4"|"DR3", "n":350, "src":"esa-dr4", "stars":[[ra,dec,mag,bp_rp,id],…] }
          응답 헤더 `X-Gaia-Release: DR4|DR3` · `X-Gaia-Source: <상류 이름>`

   · 좌표는 클라이언트가 정한 격자(0.05° 등) 그대로 씁니다 — 같은 구역을
     다시 묻지 않게 하는 일은 클라이언트 캐시가 맡고, 여기서는 주소가 같으면
     캐시가 맞습니다(클라이언트가 `rv=` 로 판을 구분해 보냅니다).
   · 상류 장애는 캐시하지 않습니다(no-store) — 잠깐의 실패가 하루를 막지 않게.

   v3.118 — 진단·오류 안내·빈 결과 캐시 정리
     · `&diag=1` 을 붙이면 어느 상류가 언제(ms)·어떤 상태로 답했는지 `diag` 에 담아 줍니다
       (진단 응답은 캐시하지 않습니다 — 개발자 창 「API 연결 점검」에서만 씁니다).
     · 상류 전멸 502 에 `detail`(사람이 읽는 이유)과 `Retry-After: 20` 을 붙였습니다.
     · 별이 0개인 정상 응답은 하루가 아니라 1시간만 캐시합니다 — 상류가 잠깐 빈 답을 준
       구역을 하루 동안 빈 하늘로 굳히지 않게.
     · 좌표 오류 400 에 어느 값이 틀렸는지(`field`)를 적습니다.

   v3.104 — 폴백(DR3) 응답의 캐시를 10분으로 줄였습니다
     · DR4 원뿔 조회는 등급 순 정렬(ORDER BY phot_g_mean_mag) 때문에 무거워,
       2026-12-06 실측에서 TOP 400 은 Heidelberg 40초 초과·ESA 7.8초였습니다.
       그동안 Harvard VizieR DR3 가 먼저 답해 `rel:DR3` 로 응답하는 일이 흔했고,
       그 응답이 s-maxage=86400 으로 CDN 에 하루 박혔습니다.
     · 이제 DR4 만 하루, DR3 폴백은 10분(swr 1시간) 캐시 → 잠시 느렸던 구역도
       다음 조회에서 DR4 를 다시 시도합니다. 응답 본문·`rel` 표기는 그대로입니다.
   ========================================================================= */
'use strict';

const CACHE_OK = 'public, s-maxage=86400, stale-while-revalidate=604800';
/* 별 0개 — 정상일 수도 있지만 상류가 잠깐 빈 답을 준 것일 수도 있어 1시간만 굳힙니다. */
const CACHE_EMPTY = 'public, s-maxage=3600, stale-while-revalidate=86400';
/* v3.104 — DR3 폴백은 하루 동안 굳히지 않습니다. 상류가 몇 초 느린 순간에 DR3 가 답하면
   그 구역은 24시간 DR3 로 남아, DR4 가 회복된 뒤에도 방문자는 계속 DR3 를 봤습니다.
   폴백만 10분 캐시 → 다음 조회에서 DR4 를 다시 시도합니다. */
const CACHE_DR3 = 'public, s-maxage=600, stale-while-revalidate=3600';

/* --------------------------------------------------------------- 상류 목록 */
const ESA_TAP = 'https://gea.esac.esa.int/tap-server/tap/sync';
const HD_TAP = 'https://gaia.ari.uni-heidelberg.de/tap/sync';

/* DR4 — ESA(본진)와 ARI Heidelberg(미러). 표 이름·컬럼 이름은 DR3 와 같습니다
   (DR4 데이터 모델 25.1.1: source_id · ra · dec · phot_g_mean_mag · bp_rp · parallax). */
const DR4_JOBS = [
  { id: 'esa-dr4', url: ESA_TAP, ms: 6000 },
  { id: 'heidelberg-dr4', url: HD_TAP, ms: 6500 }
];
/* DR3 — 지금까지 쓰던 경로 그대로(폴백). */
const DR3_HD = { id: 'heidelberg', url: HD_TAP, ms: 8000 };
const VIZIER = [
  'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=I/355/gaiadr3',
  'https://vizier.cds.unistra.fr/viz-bin/asu-tsv?-source=I/355/gaiadr3'
];

/* DR4 를 기다려 주는 시간 — DR3 정답이 온 뒤 이만큼은 DR4 를 한 번 더 봅니다.
   (DR4 가 답하면 언제나 DR4 를 씁니다. 이 시간이 지나면 DR3 로 응답합니다.) */
const DR4_GRACE = 900;
/* DR3 겹치기 — DR4 가 죽어 있어도 체감 대기가 늘지 않게 0.7초 뒤부터 띄웁니다. */
const DR3_HEDGE = 700;
/* 전체 상한 — 클라이언트는 11초에 끊습니다. 그 전에 반드시 답이나 502 를 냅니다. */
const HARD_MS = 9000;

/* 쉼표 — 429(대기열 초과)·표 없음. 인스턴스가 살아 있는 동안만 유지됩니다. */
const COOL = Object.create(null);
const COOL_429 = 90 * 1000;
const COOL_NOTABLE = 20 * 60 * 1000;
function cooled(id) { return (COOL[id] || 0) > Date.now(); }
function coolFor(id, ms) { if (ms > (COOL[id] || 0) - Date.now()) COOL[id] = Date.now() + ms; }

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

function num(v, d) {
  const n = Number(v);
  return Number.isFinite(n) ? n : d;
}

/* ---------------------------------------------------------------- 상류 조회 */
function withTimeout(ms) {
  const ctrl = new AbortController();
  const t = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* 이미 끝남 */ } }, ms);
  return { signal: ctrl.signal, done: () => clearTimeout(t), abort: () => { try { ctrl.abort(); } catch (e) { } } };
}

function adql(rel, ra, dec, r, max, lo, hi) {
  const table = rel === 'DR4' ? 'gaiadr4.gaia_source' : 'gaiadr3.gaia_source';
  return 'SELECT TOP ' + max + ' source_id, ra, dec, phot_g_mean_mag, bp_rp, parallax'
    + ' FROM ' + table
    + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',"
    + ra.toFixed(5) + ',' + dec.toFixed(5) + ',' + r.toFixed(4) + '))'
    + ' AND phot_g_mean_mag >= ' + lo.toFixed(1)
    + ' AND phot_g_mean_mag <= ' + hi.toFixed(1)
    + ' ORDER BY phot_g_mean_mag';
}

/** TAP 오류 본문에서 "이 표가 없다"를 알아봅니다 — 있으면 그 경로를 오래 쉽니다. */
function looksNoTable(txt) {
  const s = String(txt || '');
  return /gaiadr4|gaiadr3/i.test(s) && /not\s*found|does\s*not\s*exist|unknown\s+table|invalid\s+table|no\s+such\s+table|schema/i.test(s);
}

/* TAP 응답 → 별 배열 — **CSV 우선**(source_id 19자리 정수 정밀도 보존),
   JSON 으로만 답하는 서비스도 있어 둘 다 받습니다. */
function parseTapCsv(txt, lo, hi) {
  const lines = String(txt || '').split(/\r?\n/);
  const out = [];
  let i = 0;
  if (lines.length && /source_id/i.test(lines[0])) i = 1;      // 헤더줄
  const unq = (s) => String(s == null ? '' : s).trim().replace(/^"|"$/g, '');
  for (; i < lines.length; i++) {
    const ln = lines[i];
    if (!ln || ln.charAt(0) === '#') continue;
    const f = ln.split(',');
    if (f.length < 5) continue;
    const id = unq(f[0]);
    const mag = Number(unq(f[3]));
    if (!/^\d{6,}$/.test(id) || !Number.isFinite(mag)) continue;
    if (mag < lo || mag > hi) continue;
    const ra = Number(unq(f[1])), dec = Number(unq(f[2]));
    if (!Number.isFinite(ra) || !Number.isFinite(dec)) continue;
    const bpRaw = unq(f[4]);
    const bp = bpRaw === '' ? NaN : Number(bpRaw);
    out.push([
      Math.round(ra * 1e6) / 1e6,
      Math.round(dec * 1e6) / 1e6,
      Math.round(mag * 1e4) / 1e4,
      Number.isFinite(bp) ? Math.round(bp * 1e3) / 1e3 : null,
      id
    ]);
  }
  return out;
}

/** TAP(ADQL `data` 행) — 행 배열·객체 행 둘 다. source_id 가 JSON 숫자면 2^53 을 넘어
    마지막 자리가 뭉개지므로(19자리) 원래는 CSV 로 받습니다. */
function parseTapJson(obj, lo, hi) {
  const meta = (obj && obj.metadata) || [];
  const col = {};
  for (let i = 0; i < meta.length; i++) if (meta[i] && meta[i].name != null) col[meta[i].name] = i;
  const ix = (name, dflt) => (col[name] == null ? dflt : col[name]);
  const iId = ix('source_id', 0), iRa = ix('ra', 1), iDec = ix('dec', 2),
    iMag = ix('phot_g_mean_mag', 3), iBp = ix('bp_rp', 4);
  const picks = (d, name, i) => (Array.isArray(d) ? d[i] : d[name]);
  const data = (obj && obj.data) || [];
  const out = [];
  for (let i = 0; i < data.length; i++) {
    const d = data[i];
    if (!d) continue;
    const rawId = picks(d, 'source_id', iId);
    const id = String(rawId == null ? '' : rawId);
    const rawMag = picks(d, 'phot_g_mean_mag', iMag);
    const mag = rawMag == null ? NaN : Number(rawMag);
    if (!/^\d{6,}$/.test(id) || !Number.isFinite(mag)) continue;
    if (mag < lo || mag > hi) continue;
    const rawBp = picks(d, 'bp_rp', iBp);
    const bp = rawBp == null ? NaN : Number(rawBp);
    out.push([
      Math.round(Number(picks(d, 'ra', iRa)) * 1e6) / 1e6,
      Math.round(Number(picks(d, 'dec', iDec)) * 1e6) / 1e6,
      Math.round(mag * 1e4) / 1e4,
      Number.isFinite(bp) ? Math.round(bp * 1e3) / 1e3 : null,
      id
    ]);
  }
  return out;
}

/* TAP(ADQL) — Heidelberg / ESA 공통. FORMAT=csv 로 받아 source_id 를 글자 그대로 보존합니다. */
async function fromTap(job, rel, ra, dec, r, max, lo, hi, signal) {
  const body = new URLSearchParams();
  body.set('REQUEST', 'doQuery');
  body.set('LANG', 'ADQL');
  body.set('FORMAT', 'csv');
  body.set('QUERY', adql(rel, ra, dec, r, max, lo, hi));
  const res = await fetch(job.url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: body.toString(),
    signal: signal
  });
  if (!res.ok) {
    let txt = '';
    try { txt = String(await res.text()).slice(0, 600); } catch (e) { /* 본문 없음 */ }
    const err = new Error('HTTP ' + res.status);
    err.status = res.status;
    err.body = txt;
    throw err;
  }
  const txt = await res.text();
  const t = txt.trim();
  let rows;
  if (t.charAt(0) === '{') {                 // CSV 를 무시하고 JSON 으로 답한 서비스
    let obj;
    try { obj = JSON.parse(txt); } catch (e) { throw new Error('JSON 아님'); }
    rows = parseTapJson(obj, lo, hi);
  } else if (/^\s*</.test(t)) {
    throw new Error('TAP HTML 응답');
  } else {
    rows = parseTapCsv(txt, lo, hi);
  }
  return { rows: rows, src: job.id, rel: rel };
}

/* VizieR asu-tsv — DR3 전용. 클라이언트가 쓰던 형식 그대로(파서 공유) */
function vizierUrl(base, ra, dec, r, max, lo, hi, sort) {
  return base
    + '&-c=' + encodeURIComponent(ra.toFixed(6) + ' ' + dec.toFixed(6))
    + '&-c.rd=' + r.toFixed(4)
    + '&-out=Source,RA_ICRS,DE_ICRS,Gmag,BP-RP,Plx'
    + '&-out.max=' + max
    + '&Gmag=' + lo.toFixed(1) + '..' + hi.toFixed(1)
    + '&-out.form=%7C'
    + (sort === false ? '' : '&-sort=Gmag');
}

async function fromVizier(base, ra, dec, r, max, lo, hi, ms, name, sort) {
  const w = withTimeout(ms);
  try {
    const res = await fetch(vizierUrl(base, ra, dec, r, max, lo, hi, sort), {
      headers: { 'Accept': 'text/plain' },
      signal: w.signal
    });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const txt = await res.text();
    if (/^\s*</.test(txt) || /<html[\s>]/i.test(txt.slice(0, 600))) throw new Error('VizieR HTML 응답');
    const lines = String(txt).split(/\r?\n/);
    const out = [];
    let head = false;
    for (let i = 0; i < lines.length; i++) {
      const ln = lines[i];
      if (!ln || ln.charAt(0) === '#') continue;
      if (!head) {
        if (ln.indexOf('Source') === 0 && ln.indexOf('|') > 0) head = true;
        continue;
      }
      if (/^[-|\s]+$/.test(ln)) continue;
      const f = ln.split('|');
      if (f.length < 4) continue;
      const id = (f[0] || '').trim();
      if (!/^\d{6,}$/.test(id)) continue;
      const ra1 = parseFloat(f[1]), dec1 = parseFloat(f[2]), mag = parseFloat(f[3]);
      if (!Number.isFinite(ra1) || !Number.isFinite(dec1) || !Number.isFinite(mag)) continue;
      if (mag < lo || mag > hi) continue;
      const bp = parseFloat(f[4]);
      out.push([
        Math.round(ra1 * 1e6) / 1e6,
        Math.round(dec1 * 1e6) / 1e6,
        Math.round(mag * 1e4) / 1e4,
        Number.isFinite(bp) ? Math.round(bp * 1e3) / 1e3 : null,
        id
      ]);
    }
    if (!head) throw new Error('VizieR TSV 헤더 없음');
    return { rows: out, src: name, rel: 'DR3' };
  } finally {
    w.done();
  }
}

/** DR4 먼저, DR3 겹치기 — **DR4 가 답하면 DR4**. DR4 가 없으면 먼저 온 DR3.
    · DR3 정답이 오면 DR4_GRACE(0.9초)만큼 DR4 를 더 기다린 뒤 응답합니다.
      그 사이 DR4 가 오면 DR4 를 씁니다(늦게라도 진짜 DR4 를 DR4 로 적기 위해).
    · 429 는 그 상류를 90초, "그런 표 없음"은 20분 쉽니다.
    · HARD_MS 가 지나면 지금까지의 DR3 정답(없으면 null)으로 끝냅니다. */
function race(ra, dec, r, max, lo, hi, trace) {
  return new Promise((resolve) => {
    let settled = false, dr3 = null, launched = 0, pending = 0;
    const ctrls = [];
    const timers = [];
    let graceTimer = null, capTimer = null;
    const t0 = Date.now();
    /* v3.118 — 진단용 흔적. trace 배열을 넘겼을 때만 쌓습니다(일반 응답은 그대로). */
    const mark = (id, ok, status) => { if (trace) trace.push({ id: id, ok: !!ok, status: status || 0, ms: Date.now() - t0 }); };

    const finish = (v) => {
      if (settled) return;
      settled = true;
      clearTimeout(graceTimer); clearTimeout(capTimer);
      for (let i = 0; i < timers.length; i++) clearTimeout(timers[i]);
      for (let i = 0; i < ctrls.length; i++) ctrls[i].abort();   // 남은 요청은 끊습니다
      resolve(v);
    };
    const giveUpIfIdle = () => {
      if (!settled && !dr3 && pending === 0 && launched >= 4) finish(null);
    };
    const takeDr3 = (v) => {
      if (settled || dr3) return;
      dr3 = v;
      graceTimer = setTimeout(() => finish(dr3), DR4_GRACE);
    };
    const takeDr4 = (v) => finish(v);

    const tapJob = (job, rel, onOk) => {
      if (settled || cooled(job.id)) return;
      launched++; pending++;
      const w = withTimeout(job.ms);
      ctrls.push(w);
      fromTap(job, rel, ra, dec, r, max, lo, hi, w.signal)
        .then((v) => { pending--; w.done(); mark(job.id, true, 200); onOk(v); },
          (e) => {
            pending--; w.done();
            const st = e && e.status;
            mark(job.id, false, st);
            if (st === 429) coolFor(job.id, COOL_429);
            else if (st && looksNoTable(e.body)) coolFor(job.id, COOL_NOTABLE);
            giveUpIfIdle();
          });
    };
    const vizJob = (base, name, sort, ms, atMs) => {
      const run = () => {
        if (settled) return;
        launched++; pending++;
        fromVizier(base, ra, dec, r, max, lo, hi, ms, name, sort)
          .then((v) => { pending--; mark(name, true, 200); takeDr3(v); giveUpIfIdle(); },
            (e) => { pending--; mark(name, false, (e && e.status) || 0); giveUpIfIdle(); });
      };
      if (atMs == null) run(); else timers.push(setTimeout(run, atMs));
    };

    capTimer = setTimeout(() => finish(dr3), HARD_MS);

    /* ① DR4 — ESA · Heidelberg 을 곧바로 함께 */
    for (let i = 0; i < DR4_JOBS.length; i++) {
      const job = DR4_JOBS[i];
      if (!cooled(job.id)) tapJob(job, 'DR4', takeDr4);
    }
    /* ② DR3 — 0.7초 뒤 Heidelberg, 1초 뒤 Harvard(정렬), 3.5초 CDS, 5.5초 무정렬 */
    const hd3 = setTimeout(() => tapJob(DR3_HD, 'DR3', takeDr3), DR3_HEDGE);
    timers.push(hd3);
    vizJob(VIZIER[0], 'harvard', true, 12000, 1000);
    vizJob(VIZIER[1], 'cds', true, 10000, 3500);
    vizJob(VIZIER[0], 'harvard-noorder', false, 10000, 5500);
  });
}

/* ------------------------------------------------------------------ 핸들러 */
module.exports = async function handler(req, res) {
  const send = (code, obj, extra) => {
    const headers = Object.assign({
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Expose-Headers': 'X-Gaia-Release, X-Gaia-Source, X-Gaia-Error, Retry-After',
      'Content-Type': 'application/json; charset=utf-8'
    }, extra || {});
    res.writeHead(code, headers);
    res.end(JSON.stringify(obj));
  };

  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Expose-Headers': 'X-Gaia-Release, X-Gaia-Source, X-Gaia-Error, Retry-After',
      'Access-Control-Max-Age': '86400'
    });
    res.end();
    return;
  }
  if (req.method !== 'GET') {
    send(405, { error: 'method' }, { 'Cache-Control': 'no-store' });
    return;
  }

  let q = {};
  try { q = new URL(req.url, 'https://parallax-kr.vercel.app').searchParams; } catch (e) { q = {}; }
  const get = (k, d) => (q && q.get ? q.get(k) : d);
  /* v3.118 — 진단 모드(&diag=1)는 개발자 창에서만 씁니다. 응답에 상류별 시간을 담고
     CDN 캐시에는 남기지 않습니다. */
  const diag = get('diag', '') === '1';

  const ra = num(get('ra'), NaN), dec = num(get('dec'), NaN);
  const r = clamp(num(get('r'), 0.7), 0.02, 1.0);
  const max = Math.round(clamp(num(get('max'), 350), 10, 400));
  const lo = clamp(num(get('lo'), 14.0), 6.0, 21.0);
  const hi = clamp(num(get('hi'), 20.8), lo + 0.1, 21.0);

  const badField = !Number.isFinite(ra) ? 'ra'
    : (ra < 0 || ra >= 360) ? 'ra'
      : !Number.isFinite(dec) ? 'dec'
        : (dec < -90 || dec > 90) ? 'dec' : '';
  if (badField) {
    send(400, {
      error: 'bad coordinates', field: badField,
      detail: badField === 'ra' ? '적경(ra)은 0 이상 360 미만의 도 단위입니다.' : '적위(dec)는 -90 이상 90 이하의 도 단위입니다.'
    }, { 'Cache-Control': 'no-store' });
    return;
  }

  const trace = diag ? [] : null;
  try {
    const got = await race(ra, dec, r, max, lo, hi, trace);
    if (!got) {
      const allCool = DR4_JOBS.every(function (j) { return cooled(j.id); }) && cooled(DR3_HD.id);
      send(502, {
        error: 'upstream', v: 1,
        detail: allCool
          ? '상류가 대기열 초과로 잠시 쉬는 중입니다. 1~2분 뒤 다시 시도해 주세요.'
          : 'Gaia ESA·Heidelberg·VizieR 어느 곳도 제때 답하지 않았습니다. 잠시 뒤 다시 시도해 주세요.',
        retry_after: 20,
        diag: diag ? trace : undefined
      }, { 'Cache-Control': 'no-store', 'Retry-After': '20', 'X-Gaia-Error': 'upstream' });
      return;
    }
    const rel = got.rel === 'DR4' ? 'DR4' : 'DR3';
    const n = got.rows.length;
    const cache = n === 0 ? CACHE_EMPTY : (rel === 'DR4' ? CACHE_OK : CACHE_DR3);
    send(200, {
      v: 1,
      rel: rel,
      ra: Math.round(ra * 1e6) / 1e6,
      dec: Math.round(dec * 1e6) / 1e6,
      r: r,
      lo: lo,
      hi: hi,
      n: n,
      src: got.src,
      stars: got.rows,
      diag: diag ? { trace: trace, ms: 0 } : undefined
    }, {
      'Cache-Control': diag ? 'no-store' : cache,
      'CDN-Cache-Control': diag ? 'no-store' : cache,
      'Vercel-CDN-Cache-Control': diag ? 'no-store' : cache,
      'X-Gaia-Release': rel,
      'X-Gaia-Source': got.src
    });
  } catch (e) {
    send(502, {
      error: 'upstream', v: 1,
      detail: '조회 중 오류가 났습니다. 잠시 뒤 다시 시도해 주세요.',
      diag: diag ? trace : undefined
    }, { 'Cache-Control': 'no-store', 'Retry-After': '20' });
  }
};

/* 검증용 — 테스트가 상류 쉼표를 초기화할 수 있게 합니다(서비스 동작에는 영향 없음). */
module.exports.__cool = COOL;
module.exports.__adql = adql;
