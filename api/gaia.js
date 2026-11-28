/* =========================================================================
   별너울 · /api/gaia — Gaia DR3 초고배율 원뿔 조회 Edge 캐시 프록시 (v3.4)
   -------------------------------------------------------------------------
   왜 필요한가
     · Gaia DR3 실시간 조회의 1순위 VizieR asu-tsv 는 CORS 를 열어 주지만
       서버가 붐빌 때 2~13초로 흔들립니다.
     · ARI Heidelberg TAP 은 빠르지만(실측 1.16초) Access-Control-Allow-Origin
       헤더가 없어 브라우저에서 직접 부를 수 없습니다.
   이 함수가 서버 쪽에서 대신 물어보고, 응답을 Vercel Edge CDN 에 하루 동안
   캐시합니다. 한 번 받은 구역은 다음 사람까지 0.1초 안에 열립니다.

   요청   GET /api/gaia?ra=83.8221&dec=-5.3911&r=0.55&max=350&lo=14&hi=20.8
   응답   { "v":1, "n":350, "src":"harvard", "stars":[[ra,dec,mag,bp_rp,id],…] }

   · 좌표는 클라이언트가 정한 격자(0.05° 등) 그대로 씁니다 — 같은 구역을
     다시 묻지 않게 하는 일은 클라이언트 캐시가 맡고, 여기서는 주소가 같으면
     캐시가 맞습니다.
   · 상류 장애는 캐시하지 않습니다(no-store) — 잠깐의 실패가 하루를 막지 않게.
   ========================================================================= */
'use strict';

const CACHE_OK = 'public, s-maxage=86400, stale-while-revalidate=604800';

/* 상류 — Heidelberg TAP 이 빠를 때가 많아 먼저 띄우고, 1.8초 안에 답이 없으면
   Harvard VizieR 도 함께 띄워 **먼저 온 정답**을 씁니다(경쟁). */
const HD_TAP = 'https://gaia.ari.uni-heidelberg.de/tap/sync';
const VIZIER = [
  'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=I/355/gaiadr3',
  'https://vizier.cds.unistra.fr/viz-bin/asu-tsv?-source=I/355/gaiadr3'
];

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

function num(v, d) {
  const n = Number(v);
  return Number.isFinite(n) ? n : d;
}

/* ---------------------------------------------------------------- 상류 조회 */
function withTimeout(ms) {
  const ctrl = new AbortController();
  const t = setTimeout(() => { try { ctrl.abort(); } catch (e) { /* 이미 끝남 */ } }, ms);
  return { signal: ctrl.signal, done: () => clearTimeout(t) };
}

function adql(ra, dec, r, max, lo, hi) {
  return "SELECT TOP " + max + " source_id, ra, dec, phot_g_mean_mag, bp_rp, parallax"
    + " FROM gaiadr3.gaia_source"
    + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',"
    + ra.toFixed(5) + ',' + dec.toFixed(5) + ',' + r.toFixed(4) + '))'
    + ' AND phot_g_mean_mag >= ' + lo.toFixed(1)
    + ' AND phot_g_mean_mag <= ' + hi.toFixed(1)
    + ' ORDER BY phot_g_mean_mag';
}

/* TAP(ADQL JSON) — Heidelberg / ESA 공통 형식 */
async function fromTap(base, ra, dec, r, max, lo, hi, ms) {
  const body = new URLSearchParams();
  body.set('REQUEST', 'doQuery');
  body.set('LANG', 'ADQL');
  body.set('FORMAT', 'json');
  body.set('QUERY', adql(ra, dec, r, max, lo, hi));
  const w = withTimeout(ms);
  try {
    const res = await fetch(base, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body.toString(),
      signal: w.signal
    });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const txt = await res.text();
    let obj;
    try { obj = JSON.parse(txt); } catch (e) { throw new Error('JSON 아님'); }
    const data = (obj && obj.data) || [];
    const out = [];
    for (let i = 0; i < data.length; i++) {
      const d = data[i];
      const id = String(d.source_id == null ? '' : d.source_id);
      const mag = Number(d.phot_g_mean_mag);
      if (!/^\d{6,}$/.test(id) || !Number.isFinite(mag)) continue;
      if (mag < lo || mag > hi) continue;
      out.push([
        Math.round(Number(d.ra) * 1e6) / 1e6,
        Math.round(Number(d.dec) * 1e6) / 1e6,
        Math.round(mag * 1e4) / 1e4,
        Number.isFinite(Number(d.bp_rp)) ? Math.round(Number(d.bp_rp) * 1e3) / 1e3 : null,
        id
      ]);
    }
    return { rows: out, src: 'heidelberg' };
  } finally {
    w.done();
  }
}

/* VizieR asu-tsv — 클라이언트가 쓰던 형식 그대로(파서 공유) */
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
    return { rows: out, src: name };
  } finally {
    w.done();
  }
}

/** 먼저 온 **정답**을 씁니다. 정답이란 파싱에 성공한 응답(별 0개도 정답)입니다.
    · 5.5초가 지나도 정렬된 답이 없으면 **정렬 없는 조회**를 하나 더 띄웁니다 —
      은하수처럼 별이 빽빽한 곳은 `-sort=Gmag` 가 10초를 넘기는데(실측 M8: 정렬 >55초,
      무정렬 8.4초), 무정렬이면 공간 인덱스 순서로 400개를 곧바로 돌려줍니다.
      등급 순서가 아니어도 클라이언트는 등급으로 알파를 정하므로 화면은 정상입니다. */
function race(ra, dec, r, max, lo, hi) {
  return new Promise((resolve) => {
    let settled = false, launched = 0, failures = 0;
    const done = (v) => { if (settled) return; settled = true; resolve(v); };
    const fail = () => { failures++; if (!settled && launched >= 4 && failures >= launched) { settled = true; resolve(null); } };
    const go = (p) => { if (settled) return; launched++; p.then(done, fail); };
    /* 1) Heidelberg — 빠를 때가 많지만 붐비면 늦습니다(8초 상한) */
    go(fromTap(HD_TAP, ra, dec, r, max, lo, hi, 8000));
    /* 2) Harvard VizieR (정렬) — CORS 문제가 없으니 서버에서는 곧바로 쓸 수 있습니다 */
    go(fromVizier(VIZIER[0], ra, dec, r, max, lo, hi, 12000, 'harvard', true));
    /* 3) 3.5초가 지나도 조용하면 CDS 미러도 함께 */
    setTimeout(() => { go(fromVizier(VIZIER[1], ra, dec, r, max, lo, hi, 10000, 'cds', true)); }, 3500);
    /* 4) 5.5초가 지나도 조용하면 정렬 없는 조회(빽빽한 은하수 구역용) */
    setTimeout(() => { go(fromVizier(VIZIER[0], ra, dec, r, max, lo, hi, 10000, 'harvard-noorder', false)); }, 5500);
  });
}

/* ------------------------------------------------------------------ 핸들러 */
module.exports = async function handler(req, res) {
  const send = (code, obj, extra) => {
    const headers = Object.assign({
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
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
  try { q = new URL(req.url, 'https://byeolneoul.vercel.app').searchParams; } catch (e) { q = {}; }
  const get = (k, d) => (q && q.get ? q.get(k) : d);

  const ra = num(get('ra'), NaN), dec = num(get('dec'), NaN);
  const r = clamp(num(get('r'), 0.7), 0.02, 1.0);
  const max = Math.round(clamp(num(get('max'), 350), 10, 400));
  const lo = clamp(num(get('lo'), 14.0), 6.0, 21.0);
  const hi = clamp(num(get('hi'), 20.8), lo + 0.1, 21.0);

  if (!Number.isFinite(ra) || !Number.isFinite(dec) || ra < 0 || ra >= 360 || dec < -90 || dec > 90) {
    send(400, { error: 'bad coordinates' }, { 'Cache-Control': 'no-store' });
    return;
  }

  try {
    const got = await race(ra, dec, r, max, lo, hi);
    if (!got) {
      send(502, { error: 'upstream', v: 1 }, { 'Cache-Control': 'no-store' });
      return;
    }
    send(200, {
      v: 1,
      ra: Math.round(ra * 1e6) / 1e6,
      dec: Math.round(dec * 1e6) / 1e6,
      r: r,
      lo: lo,
      hi: hi,
      n: got.rows.length,
      src: got.src,
      stars: got.rows
    }, {
      'Cache-Control': CACHE_OK,
      'CDN-Cache-Control': CACHE_OK,
      'Vercel-CDN-Cache-Control': CACHE_OK,
      'X-Gaia-Source': got.src
    });
  } catch (e) {
    send(502, { error: 'upstream', v: 1 }, { 'Cache-Control': 'no-store' });
  }
};
