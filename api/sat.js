/* =========================================================================
   api/sat.js — 🛰️ 인공위성 TLE 프록시 (v3.8)
   -------------------------------------------------------------------------
   왜 필요한가
     · CelesTrak(https://celestrak.org/NORAD/elements/gp.php)은 Access-Control-
       Allow-Origin 헤더를 주지 않아 **브라우저에서 직접 부를 수 없습니다.**
       (서버에서 curl 로는 정상 200 · text/plain)
     · 그래서 이 함수가 서버 쪽에서 대신 받아, CORS 를 열어 돌려줍니다.
       Vercel 판·GitHub Pages 판·단일 파일판이 모두 이 주소를 같은 방식으로 씁니다.
   요청   GET /api/sat            (5기 TLE)
          GET /api/sat?norad=25544 (한 기만)
   응답   200 { "v":1, "updated":"2026-11-30T08:40:00Z", "src":"celestrak",
                "sats":[{"norad":"25544","name":"ISS (ZARYA)","l1":"1 25544U …","l2":"2 25544 …"}] }
          502 { "error":"upstream" }   — 상류 장애. 클라이언트는 내장 TLE 로 폴백합니다.
   캐시   Vercel CDN 6시간(s-maxage). TLE 는 하루에도 여러 번 갱신되지만,
          ISS 위치 오차는 6시간에 수 km 수준이라 "지금 어디" 표시에는 충분합니다.
   ========================================================================= */
'use strict';

const CATS = ['25544', '48274', '20580', '53807', '33591'];
const CACHE_OK = 'public, s-maxage=21600, stale-while-revalidate=86400';
const TIMEOUT_MS = 9000;

async function tle(cat) {
  const url = 'https://celestrak.org/NORAD/elements/gp.php?CATNR=' + encodeURIComponent(cat) + '&FORMAT=tle';
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), TIMEOUT_MS);
  try {
    const r = await fetch(url, { signal: ac.signal, headers: { 'User-Agent': 'byeolneoul/3.8 (+https://byeolneoul.vercel.app)' } });
    if (!r.ok) return null;
    const txt = (await r.text()).trim().split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    // 3줄(이름·1줄·2줄) 또는 2줄(1줄·2줄) 모두 받습니다.
    const l1 = txt.find((s) => s.startsWith('1 '));
    const l2 = txt.find((s) => s.startsWith('2 '));
    const name = txt.find((s) => !s.startsWith('1 ') && !s.startsWith('2 ')) || '';
    if (!l1 || !l2) return null;
    return { norad: cat, name: name.trim(), l1, l2 };
  } catch (e) {
    return null;
  } finally {
    clearTimeout(t);
  }
}

module.exports = async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
  if (req.method === 'OPTIONS') { res.status(204).end(); return; }
  const one = String((req.query && req.query.norad) || '').replace(/\D/g, '').slice(0, 6);
  const list = one ? [one] : CATS;
  const out = await Promise.all(list.map(tle));
  const sats = out.filter(Boolean);
  if (!sats.length) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(502).json({ error: 'upstream' });
    return;
  }
  res.setHeader('Cache-Control', CACHE_OK);
  res.status(200).json({ v: 1, updated: new Date().toISOString(), src: 'celestrak', sats });
};
