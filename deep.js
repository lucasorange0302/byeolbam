/* =========================================================================
   패럴랙스 · 딥스카이 확장 (하이브리드 카탈로그)                    2026-11-28
   -------------------------------------------------------------------------
   한 개의 스위치(DeepSky.on)로 두 단계를 함께 켜고 끕니다.

   2026-11-29 (v3.4) — 초고배율 체감 0초
     · `/api/gaia` (Vercel Serverless → Edge 캐시) 를 1순위로 씁니다. Heidelberg TAP 은
       빠르지만 CORS 가 없어 브라우저가 직접 못 부르던 것을 서버가 대신 부르고,
       `s-maxage=86400` 으로 CDN 에 하루 캐시합니다(두 번째 사람은 0.1초).
     · 1.2° < fov ≤ 3.5° 로 보는 동안 시선 중앙(r 0.75°)만 조용히 미리 받아 둡니다.
       1.2° 아래로 들어가면 네트워크 대기 없이 그 캐시로 바로 그립니다.
     · 받은 구역은 Cache API(영구 저장소)에도 담아, 앱을 새로고침해도 0ms 로 복원합니다.

   1단계 · 로컬 확장 성도 (지연 로딩 타일)
     assets/data/deep/manifest.json  +  d-<RA칸>-<적위띠>.json (144칸)
     HYG v4.1 원본에서 5.0~12.0등급 별 11만 6천여 개. 현재 화면(적경·적위 반경)에
     걸치는 타일만 fetch 합니다. 오프라인·PWA 에서도 한 번 받은 타일은 다시
     쓰이므로 확대할수록 부드러워집니다.
     이름이 없는 별은 실제 카탈로그 번호(HIP/HD/HR/HYG)로 보여 줍니다.

   2단계 · Gaia 실시간 조회 (초고배율)
     서버 프록시 `/api/gaia` 가 **DR4(gaiadr4.gaia_source)를 먼저** 묻고, DR4 가 막혀
     있으면(429 대기열 초과·미러 지연) **DR3(gaiadr3.gaia_source)로 자동 폴백**해
     응답합니다. 응답의 `rel`(DR4/DR3)이 실제로 답한 카탈로그이고, 화면 표기도 그 값을
     따릅니다 — 폴백 데이터를 DR4 라고 적지 않습니다.
     12~15등 전천 타일(로컬 gaia14 · HF g15)은 2026-12-03 Gaia DR4 공개본에서 다시 뽑아
     만들었으므로 늘 DR4 입니다(타일 별 source_id 도 DR4 번호).
     CORS 를 허용하는 VizieR asu-tsv(I/355/gaiadr3)를 직접 부르는 길도 그대로 남겨 두었고,
     그것이 실패하면 ESA Gaia TAP(ADQL, JSON) → ARI Heidelberg TAP 순서로 넘어갑니다.
     디바운스 420ms · 이전 요청 AbortController 취소 · 구역 LRU 캐시(20) ·
     실패하면 조용히 로컬 타일만 남깁니다(앱은 멈추지 않습니다).

   2026-11-29 (.21) — 축소할 때 가운데 작은 원만 남던 문제와 조회 지연
     · 넓은 배경 원뿔(r 5°·11.5~15등)을 fov ≤ 12°에서 미리 받아 둡니다(warmGaia).
     · 지금 화면을 **완전히 덮는** 캐시가 있으면 네트워크 없이 0ms로 그 캐시를 씁니다.
     · 1순위 VizieR 미러가 1.2초 조용하면 2순위도 병렬로 띄워 먼저 답한 쪽을 씁니다.

   2026-12-03 (v3.99) — 12~15등 전천 타일을 Gaia DR4 공개본에서 다시 만들었습니다
     · 로컬 `assets/data/gaia14/` 288칸 150만(원천 1,371만의 균일 표본) · HF `g15/` 3,405칸 1,993만
       별 모두 DR4 `source_id` 이고, 타일 별 표기도 `Gaia DR4 …` 로 바뀝니다.

   2026-11-29 (v3.5) — 14.0~15.0등 Gaia DR3 타일 2,006만 별을 12~14등과 실시간 사이에 잇습니다
     · Hugging Face 공개 저장소(`lucasorange0302/byeolneoul-gaia` 의 `g15/`) 타일 3,405칸(428MB)을
       시야에 걸치는 칸만 받습니다. 칸 크기가 7.5°~0.94° 로 달라, **반경 3.6° 이하**에서만 씁니다.
     · 12~14등(로컬 `assets/data/gaia14`) → 14~15등(HF `g15`) → 15등 이상(`/api/gaia` 실시간)이
       한 카탈로그처럼 이어지도록, 실시간 조회의 등급 하한을 **15.0** 으로 올리고(타일이 없으면 14.0)
       같은 `source_id` 는 한 번만 그립니다.
     · `decode14()` 는 `doc.mo`(이 층은 14)를 읽어 등급 기준을 파일에서 정합니다.

   2026-12-09 (v3.118) — 조회 순서를 한 길로 정리했습니다
     · `/api/gaia`(서버 DR4 → DR3)가 유일한 1순위입니다. 예전에는 1.2초만 조용해도
       브라우저가 VizieR(DR3)를 병렬로 띄워, 서버가 곧 DR4 로 답할 구역도 DR3 로 그렸습니다.
     · 브라우저 직접 조회(VizieR asu-tsv DR3 → Heidelberg TAP DR3)는 서버가 실패(502·
       타임아웃)했거나 /api 가 없는 판(GitHub Pages 오프라인 등)에서만 쓰는 **마지막 수단**입니다.
     · 표기(`rel`)는 언제나 실제로 답한 카탈로그를 따르고, 직접 조회는 `endpoint` 에
       어느 상류였는지를 남깁니다.

   OFF 이면 위 세 단계의 네트워크 요청을 **한 건도** 보내지 않습니다.
   ========================================================================= */
(function () {
  'use strict';

  var KEY = 'bw.deepExt';
  var on = true;
  try { on = localStorage.getItem(KEY) !== '0'; } catch (e) { /* 사생활 보호 모드 */ }

  var TILE_DIR = 'assets/data/deep/';
  /* 타일 데이터 판 — 파일 이름이 예전(72칸) 판과 겹치므로(d-00-00.json …) 주소에
     판 번호를 붙여 브라우저 HTTP 디스크 캐시·서비스 워커 캐시가 옛 타일을
     돌려주지 못하게 합니다. 타일을 새로 만들면 이 값을 올리세요. */
  var TILE_VER = '20261128.18';
  var TILE_Q = '?v=' + TILE_VER;
  /* 🌌 12~14등 Gaia DR4 전천 타일 — 2026-12-03(v3.99) DR4 판으로 다시 만들었습니다.
     24 × 12 = 288칸(15°×15°), 12.0 < G ≤ 14.0 의 별 150만 개(원천 1,371만 개의 균일 표본)를
     미리 담아 두고 화면에 걸치는 칸만 받습니다. 이 아래(14등보다 어두운 별)만 실시간 Gaia 조회가 맡습니다. */
  var TILE14_DIR = 'assets/data/gaia14/';
  var TILE14_VER = '20261203.01';
  var TILE14_Q = '?v=' + TILE14_VER;
  /* 🌌 14~15등 Gaia DR4 전천 타일 — 2026-12-03(v3.99). Hugging Face 공개 저장소에서
     시야에 걸치는 칸만 받습니다(HF CDN 이 CORS 를 열어 두고 오래 캐시합니다). */
  var TILE15_DIR = 'https://huggingface.co/datasets/lucasorange0302/byeolneoul-gaia/resolve/main/g15/';
  var TILE15_VER = '20261203.01';   // 타일을 새로 만들면 올리기
  var TILE15_Q = '?v=' + TILE15_VER;
  var TILE15_MAG = 15;              // 이 층의 한계 등급
  var TILE15_RMAX = 3.6;            // 이 반경(도) 이하에서만 14~15등 타일을 받습니다(데스크톱 576×324 카드 3° = 3.54°)
  var TILE15_MAXREQ = 6;            // 한 번에 새로 요청할 칸 수(칸당 11KB~298KB)
  var TILE15_HELD = 32;             // 메모리에 들고 있을 칸 수(LRU — 지금 시야의 칸은 지킵니다)
  var TILE15_COOL = 60000;          // 목록을 못 받았을 때 다시 시도하기까지(ms)
  var TILE_MAG = 12;           // 1단계 타일 한계 등급(HYG 5~12등, 11만 6천여 개)
  var TILE14_MAG = 14;         // 2단계 타일 한계 등급(Gaia DR4 12~14등, 약 150만 개)
  var LIVE_LOCAL_FOV = 60;     // 라이브 뷰: 이 시야(도) 이하에서 로컬 타일을 그립니다
  /* 2026-11-29(v3.2) — 실시간 Gaia 는 **1.2° 이하 초고배율 전용**으로 좁혔습니다.
     예전 20°(그리고 넓은 배경 원뿔 12°)에서는 7~8초 걸리는 넓은 원뿔 조회가 2°~12°
     구간의 대기 시간을 만들었습니다. 그 구간은 이제 12~14등 로컬 타일이 0초로 채웁니다. */
  var LIVE_GAIA_FOV = 1.2;     // 라이브 뷰: 이 시야 이하에서만 Gaia 실시간 조회
  var SKY_LOCAL_ZOOM = 1.5;    // 전천 지도: 이 배율 이상에서 로컬 타일
  var SKY_GAIA_ZOOM = 3.2;     // 전천 지도: 이 배율 이상에서 Gaia
  var GAIA_MAX = 400;          // 한 번에 받을 별 수(좁은 원뿔)
  var GAIA_MAX_WIDE = 900;     // (옛 넓은 원뿔 상한 — v3.2 부터는 쓰지 않습니다)
  var GAIA_R_MAX = 0.7;        // 조회 반경 상한(도) — 1.2° 시야에서 화면 네 귀통이를 덮는 각반경
  var GAIA_HEDGE_MS = 1200;    // 1순위 VizieR 미러가 이만큼 조용하면 2순위도 병렬로
  var GAIA_WARM_FOV = 0;       // 넓은 배경 원뿔 예열 폐지(v3.2) — 0 이면 절대 부르지 않습니다
  var GAIA_WARM_R = 5.0;       // 배경 원뿔 반경(도)
  var GAIA_WARM_MAG = 15.0;    // 배경 원뿔 등급 상한(11.5~15.0등)
  var GAIA_WARM_MAX = 900;
  var GAIA_WARM_DEBOUNCE = 700;
  var GAIA_COVER_MIN = 0.55;   // 지금 목록 반경이 화면 반경의 이보다 작으면 '가운데 섬'
  var GAIA_TRIED_MS = 120000;  // 실패한 구역은 2분 쉼
  /* 실시간 조회는 타일 **아래**만 맡습니다 — 15.0등(14~15등 타일이 있으면) 또는
     14.0등(타일을 못 받았을 때)부터 20.8등(실관측 한계)까지. */
  var GAIA_MAG_MIN = 14.0, GAIA_MAG_MAX = 20.8;   // Gaia DR3 실관측 한계(20.7등)까지
  var GAIA_DEBOUNCE = 420;
  /* VizieR 원뿔 조회는 서버가 붐빔 때 2~13초로 흔들립니다(2026-11-28 09~13초 실측).
     9초로 끊으면 느린 날에 “응답 없음”이 다시 뜨므로 15초까지 기다립니다 —
     기다리는 동안에는 지난 목록을 그대로 보여 주고(gi.stale), 실패한 서버는 60초 쉼니다. */
  var GAIA_TIMEOUT = 15000;
  var EP_KEY = 'bw.gaia.ep.v2';   // 어떤 Gaia 서버가 이 기기에서 실제로 응답했는지 기억(60초)
  var TILE_MAX = 36;           // 메모리에 들고 있을 타일 수(LRU)
  var GAIA_MAX_CACHE = 20;

  /* ---------------------------------------------- v3.4 · Edge 캐시 프록시
     `/api/gaia` — 서버가 Heidelberg TAP(빠름·CORS 없음)과 Harvard VizieR 을 경쟁시켜
     답하고, Vercel Edge CDN 에 하루 캐시합니다. GitHub Pages 처럼 /api 가 없는 곳에서는
     대표 주소(parallax-kr.vercel.app)의 같은 함수를 부릅니다(함수가 CORS 를 열어 둡니다). */
  var API_GAIA = '/api/gaia';
  var API_GAIA_REMOTE = 'https://parallax-kr.vercel.app/api/gaia';
  var GAIA_API_TIMEOUT = 11000;     // 이 시간 안에 답이 없으면 VizieR 로 넘어갑니다(은하수 빽빽한 곳은 상류가 6~9초)
  var GAIA_API_COOLDOWN = 300000;   // 실패한 뒤 5분은 이 경로를 건너뜁니다(404·오프라인)
  /* v3.98 — 서버가 Gaia DR4 → DR3 순으로 답합니다. 응답에 이 판 번호를 함께 보내
     CDN 이 v3.97 이전(DR3 만) 응답을 하루 동안 물고 있지 않게 합니다.
     v3.104 — 서버가 DR3 폴백을 10분만 캐시하도록 바뀌었고, 예전 주소(rv=398)에
     박혀 있던 DR3 응답을 건너뛰도록 판 번호를 올렸습니다(응답 본문 형식은 같음). */
  var GAIA_API_VER = '3118';
  /* 시야 중앙 예열 — 1.2° < fov ≤ 3.5° 에서만, 시선 중앙 반경 0.75° 한 건.
     (세로 폰 0.8° 는 화면 귀통이까지 r 0.49, 가로 1280px 데스크톱은 r 0.68 — 둘 다 덮도록
      0.75 로 잡았습니다. 앱의 실시간 조회 상한 0.7 보다 조금 넉넉합니다.) */
  var PRE_FOV_MAX = 3.5;
  var PRE_R = 0.75;
  var PRE_MAX = 400;              // 앱이 같은 반경에서 받는 상한과 같게
  var PRE_GRID = 0.05;              // 중심을 0.05° 격자로 맞춰 같은 구역은 같은 주소가 되게
  var PRE_DEBOUNCE = 450;
  var PRE_DROP = 0.35;              // 예열 중 시선이 이만큼 떠나면 요청을 끊습니다
  /* 영구 캐시(Cache API) — 새로고침해도 한 번 본 구역은 0ms */
  var DISK_IDX = 'bw.gaia.disk.v1';
  /* 영구 캐시(Cache API) 이름 — 옛 이름(별너울) 시절 이름을 그대로 둡니다.
     이름을 바꾸면 이미 받아 둔 사용자의 구역 캐시가 통째로 사라져 다시 조회합니다.
     화면에 보이지 않는 내부 저장소 이름이라 리브랜딩 대상에서 뺐습니다. */
  var DISK_CACHE = 'byeolneoul-gaia-v1';
  var DISK_MAX = 40;                // 보관 구역 수(약 30KB × 40 ≈ 1.2MB 상한)
  var DISK_HYDRATE = 18;            // 시작할 때 메모리로 되살릴 구역 수(최근 것)

  /* VizieR asu-tsv 미러 — Access-Control-Allow-Origin: * 가 확인된 곳만.
     (2026-11-29 확인: vizier.cds.unistra.fr 의 /viz-bin/asu-tsv 는 404 — 서비스가 옮겨갔고
      CORS 헤더도 없어 콘솔에 오류만 남깁니다. 그래서 Harvard 하나만 씁니다.) */
  var VIZIER = [
    'https://vizier.cfa.harvard.edu'
  ];
  /* v3.73 — ESA(gea.esac.esa.int) TAP 은 브라우저 요청에 Access-Control-Allow-Origin 을
     주지 않아(2026-11-30 확인) 성공할 수 없고, 콘솔에 CORS 오류만 남깁니다. 목록에서 뺐습니다.
     Heidelberg TAP 은 CORS 가 열려 있어 그대로 씁니다. */
  var TAP = [
    { url: 'https://gaia.ari.uni-heidelberg.de/tap/sync', kind: 'json', table: 'gaiadr3.gaia_source' }
  ];

  var manifest = null, manifestP = null, manifestErr = null;
  var tiles = {};              // key -> {ra0,ra1,d0,d1,s:[]}
  var tileState = {};          // key -> 'loading' | 'error'
  var tileOrder = [];          // LRU
  /* 12~14등 타일 층 — 위 1단계와 같은 방식이되 파일 형식이 다릅니다(base64 16바이트). */
  var m14 = null, m14p = null, m14err = null;
  var tiles14 = {}, state14 = {}, order14 = [];
  /* 14~15등 타일 층 — 파일 형식은 12~14등과 같고(base64 16바이트), 등급 기준만 `doc.mo`=14. */
  var m15 = null, m15p = null, m15err = null, m15failAt = 0;
  var tiles15 = {}, state15 = {}, order15 = [], keep15 = {};
  var gaiaCache = {};          // key -> {list, ra, dec, r, mag, at, endpoint}
  var gaiaOrder = [];
  var gaiaTried = {};          // key -> 마지막 시도 시각(실패 쿨다운)
  /* 넓은 배경 원뿔 예열 상태 — 화면용 gi 와 분리해, 예열이 지금 보이는 목록을 건드리지 않게. */
  var warm = { timer: null, ctrl: null, busy: false, ra: 0, dec: 0, at: 0, ok: 0 };
  var gi = { key: null, ctrl: null, timer: null, list: [], ra: 0, dec: 0, r: 0, at: 0, endpoint: '', rel: '', busy: false, err: null, stale: false };
  var pre = { timer: null, ctrl: null, busy: false, ra: 0, dec: 0, at: 0, n: 0 };
  var apiState = { ok: 0, fail: 0, down: 0, lastErr: null, rel: '' };
  var disk = { ready: null, done: false, ok: false, restored: 0, saved: 0, err: null, counted: 0 };
  var stats = { tileReq: 0, tileOk: 0, tileErr: 0, tile15Req: 0, tile15Ok: 0, tile15Err: 0, stars15: 0, gaiaReq: 0, gaiaOk: 0, gaiaFail: 0, stars: 0, stars14: 0, lastEndpoint: '', lastErr: null, gaiaHit: 0, gaiaCover: 0, warmReq: 0, warmOk: 0, preReq: 0, preOk: 0, preSkip: 0, apiReq: 0, apiOk: 0 };
  var subs = [];

  var RAD = Math.PI / 180;

  function mod(a, n) { return ((a % n) + n) % n; }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }

  /* ---------------------------------------------------------------- 구독 */
  /** @param why 'gaia' 이면 앱이 디바운스 없이 바로 한 프레임 다시 그립니다. */
  function emit(why) {
    for (var i = 0; i < subs.length; i++) { try { subs[i](on, why); } catch (e) { /* 화면 하나가 실패해도 나머지는 */ } }
  }

  /* --------------------------------------------------------------- 상태 */
  function set(next, silent) {
    var want = !!next;
    if (want === on) { if (!silent) emit(); return on; }
    on = want;
    try { localStorage.setItem(KEY, on ? '1' : '0'); } catch (e) { /* 저장이 막혀도 이번 세션은 적용 */ }
    if (!on) {
      /* OFF — 진행 중인 요청을 즉시 끊고, 메모리 캐시는 그대로 두되 그리지 않습니다. */
      abortGaia();
      clearTimeout(gi.timer); gi.timer = null; gi.key = null;
      gi.list = []; gi.stale = false;
    }
    if (!silent) emit();
    return on;
  }
  function toggle() { return set(!on); }

  /* ------------------------------------------------------- 로컬 타일 I/O */
  function loadManifest() {
    if (manifest) return Promise.resolve(manifest);
    if (manifestP) return manifestP;
    manifestP = fetch(TILE_DIR + 'manifest.json' + TILE_Q, { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('manifest ' + r.status); return r.json(); })
      .then(function (m) { manifest = m; manifestErr = null; return m; })
      .catch(function (e) { manifestP = null; manifestErr = String(e && e.message || e); stats.lastErr = manifestErr; throw e; });
    return manifestP;
  }

  /** 타일 사각형과 (ra, dec) 사이의 대략적인 최단 각거리(도). */
  function tileDist(t, raDeg, decDeg) {
    var decNear = clamp(decDeg, t.d0, t.d1);
    var dDec = Math.abs(decNear - decDeg);
    var dRa = 180;
    for (var k = -1; k <= 1; k++) {
      var ra = raDeg + k * 360;
      if (ra >= t.ra0 && ra <= t.ra1) { dRa = 0; break; }
      dRa = Math.min(dRa, Math.min(Math.abs(ra - t.ra0), Math.abs(ra - t.ra1)));
    }
    var dRaArc = dRa * Math.cos(((decNear + decDeg) / 2) * RAD);
    return Math.sqrt(dRaArc * dRaArc + dDec * dDec);
  }

  function tilesNear(raDeg, decDeg, radiusDeg, man) {
    var m = man || manifest;
    if (!m) return [];
    var out = [];
    for (var i = 0; i < m.tiles.length; i++) {
      var t = m.tiles[i];
      /* 적위만으로 이미 반경 밖인 칸은 건너뜁니다 — 3,405칸 목록을 프레임마다 도는 비용을 줄입니다. */
      if (decDeg < t.d0 - radiusDeg || decDeg > t.d1 + radiusDeg) continue;
      if (tileDist(t, raDeg, decDeg) <= radiusDeg) out.push(t);
    }
    return out;
  }

  /* ---------------------------------------------- 12~14등 타일 (Gaia DR4)
     파일: {k,ra0,ra1,d0,d1,n,enc:'b16',s:'<base64>'}
     별 하나 16바이트 — ra(3, 0.0001°) dec(3, +90° 뒤 0.0001°) mag(1, 0.01등)
     bp_rp(1, 0.02등·255=색없음) source_id(8, uint64 LE). */
  function loadManifest14() {
    if (m14) return Promise.resolve(m14);
    if (m14p) return m14p;
    m14p = fetch(TILE14_DIR + 'manifest.json' + TILE14_Q, { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('manifest14 ' + r.status); return r.json(); })
      .then(function (m) { m14 = m; m14err = null; tileRelOf(m); return m; })
      .catch(function (e) { m14p = null; m14err = String(e && e.message || e); throw e; });
    return m14p;
  }

  /* uint64 → 십진 문자열 (BigInt 없이 — 옛 사파리도 됨) */
  function u64str(str, o) {
    var lo = (str.charCodeAt(o) | (str.charCodeAt(o + 1) << 8) |
      (str.charCodeAt(o + 2) << 16) | (str.charCodeAt(o + 3) << 24)) >>> 0;
    var hi = (str.charCodeAt(o + 4) | (str.charCodeAt(o + 5) << 8) |
      (str.charCodeAt(o + 6) << 16) | (str.charCodeAt(o + 7) << 24)) >>> 0;
    if (!hi) return String(lo);
    /* 2^32 를 곱해 더하는 대신, 16비트 림브 네 개로 10 진 자릿수를 만듭니다. */
    var limb = [lo & 0xFFFF, (lo >>> 16) & 0xFFFF, hi & 0xFFFF, (hi >>> 16) & 0xFFFF];
    var digits = [];
    for (;;) {
      var rem = 0, zero = true;
      for (var i = limb.length - 1; i >= 0; i--) {
        var cur = (rem << 16) + limb[i];
        limb[i] = Math.floor(cur / 10000);
        rem = cur % 10000;
        if (limb[i]) zero = false;
      }
      digits.push(('000' + rem).slice(-4));
      if (zero) break;
    }
    var s = String(parseInt(digits.pop(), 10));
    while (digits.length) s += digits.pop();
    return s;
  }

  /* v3.99 — 타일 이름표의 판은 **목록 파일**이 알려 줍니다(`source: "Gaia DR4 …"`).
     그래야 타일을 DR3 판으로 되돌려도 화면이 거짓 표기하지 않습니다. */
  function tileRelOf(man) {
    if (!man) return 'DR4';
    if (man._rel) return man._rel;
    man._rel = String(man.source || '').indexOf('DR4') >= 0 ? 'DR4'
      : String(man.source || '').indexOf('DR3') >= 0 ? 'DR3' : 'DR4';
    return man._rel;
  }

  function decode14(doc, rel) {
    if (doc._s) return doc._s;
    rel = rel || doc.rel || 'DR4';
    var mo = doc.mo == null ? 12 : Number(doc.mo);   // 이 층의 등급 기준(12~14등은 12, 14~15등은 14)
    var str = atob(String(doc.s || '')), n = (str.length / 16) | 0, out = new Array(n);
    for (var i = 0; i < n; i++) {
      var o = i * 16;
      var ra = (str.charCodeAt(o) | (str.charCodeAt(o + 1) << 8) | (str.charCodeAt(o + 2) << 16)) / 10000;
      var dc = ((str.charCodeAt(o + 3) | (str.charCodeAt(o + 4) << 8) | (str.charCodeAt(o + 5) << 16)) / 10000) - 90;
      var mg = mo + str.charCodeAt(o + 6) / 100;
      var b = str.charCodeAt(o + 7);
      var id = u64str(str, o + 8);
      out[i] = [ra, dc, mg, b === 255 ? null : b / 50 - 1, 'Gaia ' + rel + ' ' + id, 'g:' + id, id];
    }
    doc._s = out;
    return out;
  }

  function loadTile14(key) {
    if (tiles14[key] || state14[key] === 'loading') return;
    state14[key] = 'loading';
    stats.tileReq++;
    fetch(TILE14_DIR + key + '.json' + TILE14_Q, { cache: 'default' })
      .then(function (r) { if (!r.ok) throw new Error(key + ' ' + r.status); return r.json(); })
      .then(function (doc) {
        doc.rel = tileRelOf(m14);
        doc.s = decode14(doc, doc.rel);
        tiles14[key] = doc;
        stats.tileOk++;
        stats.stars += doc.s.length;
        stats.stars14 += doc.s.length;
        order14.push(key);
        while (order14.length > TILE_MAX) {
          var old = order14.shift();
          if (old !== key) { delete tiles14[old]; delete state14[old]; }
        }
        delete state14[key];
        emit();
      })
      .catch(function (e) {
        state14[key] = 'error';
        stats.tileErr++;
        stats.lastErr = String(e && e.message || e);
        emit();
      });
  }

  /** 12~14등 층을 확보합니다(요청 등급 한계가 12.2등을 넘을 때만). */
  function ensure14(raDeg, decDeg, radiusDeg) {
    if (!m14) {
      loadManifest14().then(function () { ensure14(raDeg, decDeg, radiusDeg); }).catch(function () { });
      return;
    }
    var need = tilesNear(raDeg, decDeg, radiusDeg, m14).filter(function (t) {
      return !tiles14[t.k] && state14[t.k] !== 'loading';
    });
    for (var i = 0; i < need.length && i < 8; i++) loadTile14(need[i].k);
  }

  /* ------------------------------------------------ 14~15등 타일 (HF · Gaia DR4)
     파일: {k,lv,ra0,ra1,d0,d1,n,mo:14,enc:'b16',s:'<base64>'} — 별 하나 16바이트 형식은
     12~14등과 같습니다. 칸이 7.5°~0.94° 로 달라 한 번에 100KB~300KB 씩 옵니다(중간값 109KB).
     목록(manifest.json)은 318KB 라 **필요할 때 한 번만** 받습니다. */
  function liveMagMin() {
    if (!m15) return GAIA_MAG_MIN;
    /* 목록은 받았는데 타일이 세 번 넘게 실패하고 한 칸도 못 받았으면 네트워크·차단으로 보고,
       14~15등을 다시 실시간 조회가 맡습니다(빈 구간이 생기지 않게). */
    if (stats.tile15Err >= 3 && !stats.tile15Ok) return GAIA_MAG_MIN;
    return TILE15_MAG;
  }

  function loadManifest15() {
    if (m15) return Promise.resolve(m15);
    if (m15p) return m15p;
    if (m15failAt && Date.now() - m15failAt < TILE15_COOL) return Promise.reject(new Error('manifest15 cool'));
    m15p = fetch(TILE15_DIR + 'manifest.json' + TILE15_Q, { cache: 'default' })
      .then(function (r) { if (!r.ok) throw new Error('manifest15 ' + r.status); return r.json(); })
      .then(function (m) {
        if (!m || !m.tiles || !m.tiles.length) throw new Error('manifest15 형식 아님');
        m15 = m; m15err = null; m15failAt = 0; tileRelOf(m);
        return m;
      })
      .catch(function (e) {
        m15p = null; m15failAt = Date.now();
        m15err = String(e && e.message || e);
        throw e;
      });
    return m15p;
  }

  function loadTile15(key) {
    if (tiles15[key] || state15[key] === 'loading') return;
    if (!on) return;
    state15[key] = 'loading';
    stats.tile15Req++;
    fetch(TILE15_DIR + key + '.json' + TILE15_Q, { cache: 'default' })
      .then(function (r) { if (!r.ok) throw new Error(key + ' ' + r.status); return r.json(); })
      .then(function (doc) {
        doc.rel = tileRelOf(m15);
        doc.s = decode14(doc, doc.rel);
        tiles15[key] = doc;
        stats.tile15Ok++;
        stats.stars15 += doc.s.length;
        order15.push(key);
        evict15(key);
        delete state15[key];
        emit();
      })
      .catch(function (e) {
        state15[key] = 'error';
        stats.tile15Err++;
        stats.lastErr = String(e && e.message || e);
        emit();
      });
  }

  /** 메모리 상한을 넘으면 **지금 시야에 걸치지 않는** 칸부터 놓습니다(가까운 칸이 먼저 밀려나지 않게). */
  function evict15(cur) {
    while (order15.length > TILE15_HELD) {
      var idx = -1;
      for (var i = 0; i < order15.length; i++) {
        if (order15[i] !== cur && !keep15[order15[i]]) { idx = i; break; }
      }
      if (idx < 0) break;                    // 지금 시야가 상한을 다 채웠으면 그대로 둡니다
      var old = order15.splice(idx, 1)[0];
      delete tiles15[old]; delete state15[old];
    }
  }

  /** 14~15등 층 — 시야가 좁을 때(반경 3° 이하)만, 화면에 걸치는 칸을 가까운 것부터. */
  function ensure15(raDeg, decDeg, radiusDeg) {
    if (!on || radiusDeg > TILE15_RMAX) return;
    if (!m15) {
      if (m15p) return;
      loadManifest15().then(function () { ensure15(raDeg, decDeg, radiusDeg); }).catch(function () { });
      return;
    }
    var near = tilesNear(raDeg, decDeg, radiusDeg, m15);
    keep15 = {};
    for (var n = 0; n < near.length; n++) keep15[near[n].k] = 1;
    var need = [];
    for (var i = 0; i < near.length; i++) {
      var t = near[i];
      if (!tiles15[t.k] && state15[t.k] !== 'loading') { t._d = tileDist(t, raDeg, decDeg); need.push(t); }
    }
    need.sort(function (a, b) { return a._d - b._d; });
    for (var j = 0; j < need.length && j < TILE15_MAXREQ; j++) loadTile15(need[j].k);
  }

  function loadTile(key) {
    if (tiles[key] || tileState[key] === 'loading') return;
    tileState[key] = 'loading';
    stats.tileReq++;
    fetch(TILE_DIR + key + '.json' + TILE_Q, { cache: 'default' })
      .then(function (r) { if (!r.ok) throw new Error(key + ' ' + r.status); return r.json(); })
      .then(function (doc) {
        tiles[key] = doc;
        stats.tileOk++;
        stats.stars += doc.n || doc.s.length;
        tileOrder.push(key);
        while (tileOrder.length > TILE_MAX) {
          var old = tileOrder.shift();
          if (old !== key) { delete tiles[old]; delete tileState[old]; }
        }
        delete tileState[key];
        emit();
      })
      .catch(function (e) {
        tileState[key] = 'error';
        stats.tileErr++;
        stats.lastErr = String(e && e.message || e);
        emit();
      });
  }

  /**
   * 화면에 걸치는 타일을 확보합니다. 이미 받은 타일은 건드리지 않습니다.
   * @param {number} [magLimit] 지금 그리는 한계 등급 — 12.2등을 넘을 때만 12~14등 층을 받습니다.
   * @returns {number} 새로 요청한 타일 수
   */
  function ensure(raDeg, decDeg, radiusDeg, magLimit) {
    if (!on) return 0;
    var known = manifest ? tilesNear(raDeg, decDeg, radiusDeg) : [];
    var need = known.filter(function (t) { return !tiles[t.k] && tileState[t.k] !== 'loading'; });
    if (!manifest) {
      loadManifest().then(function () { ensure(raDeg, decDeg, radiusDeg, magLimit); }).catch(function () { /* 조용히 */ });
      return 0;
    }
    var n = 0;
    for (var i = 0; i < need.length && i < 8; i++) { loadTile(need[i].k); n++; }
    if (magLimit == null || magLimit > TILE_MAG + 0.2) ensure14(raDeg, decDeg, radiusDeg);
    /* 14~15등 — 12~14등 타일이 모자라기 시작할 때(한계 14.05등 이상)만, 좁은 시야에서. */
    if (magLimit == null || magLimit > TILE14_MAG + 0.05) ensure15(raDeg, decDeg, radiusDeg);
    return n;
  }

  /** 타일의 짧은 카탈로그 토큰 → 사람이 읽는 이름 (H12345 → HIP 12345).
      이름(고유명·바이어/플램스티드)이 없는 별의 제목으로 씁니다. */
  function catalogName(tok) {
    if (!tok) return '';
    var t = String(tok);
    var head = t.charAt(0);
    var num = t.slice(1);
    if (head === 'H') return 'HIP ' + num;
    if (head === 'D') return 'HD ' + num;
    if (head === 'R') return 'HR ' + num;
    if (head === 'Y') return 'HYG ' + num;
    return t;
  }

  /** 지금 받아 둔 타일에서 (ra, dec) 반경 안의 별 — 등급 오름차순 */
  function starsIn(raDeg, decDeg, radiusDeg, magLimit) {
    if (!on) return [];
    var lim = magLimit == null ? TILE15_MAG : magLimit;
    var out = [];
    var near = manifest ? tilesNear(raDeg, decDeg, radiusDeg) : [];
    for (var i = 0; i < near.length; i++) {
      var doc = tiles[near[i].k];
      if (!doc) continue;
      var cosD = Math.cos(decDeg * RAD);
      for (var j = 0; j < doc.s.length; j++) {
        var s = doc.s[j];
        if (s[2] > lim) continue;
        var dRa = mod(s[0] - raDeg + 180, 360) - 180;
        var dDec = s[1] - decDeg;
        if (Math.abs(dDec) > radiusDeg) continue;
        if (Math.abs(dRa) * cosD > radiusDeg) continue;
        var a = dRa * cosD;
        if (a * a + dDec * dDec > radiusDeg * radiusDeg) continue;
        out.push({ ra: s[0], dec: s[1], mag: s[2], ci: s[3],
                   name: s[4] || catalogName(s[5]) || '확장 성도 별', cat: s[5] || '', tile: near[i].k,
                   rel: doc.rel });
      }
    }
    /* 12~14등 층 — 이 층의 별만 화면에 그릴 때 'Gaia DR4' 로 열리게 id 를 함께 넘깁니다. */
    if (lim > TILE_MAG + 0.2 && m14) {
      var near2 = tilesNear(raDeg, decDeg, radiusDeg, m14);
      for (var k = 0; k < near2.length; k++) {
        var doc2 = tiles14[near2[k].k];
        if (!doc2 || !doc2.s) continue;
        var cos2 = Math.cos(decDeg * RAD);
        for (var q = 0; q < doc2.s.length; q++) {
          var t = doc2.s[q];
          if (t[2] > lim) continue;
          var gRa = mod(t[0] - raDeg + 180, 360) - 180;
          var gDec = t[1] - decDeg;
          if (Math.abs(gDec) > radiusDeg) continue;
          if (Math.abs(gRa) * cos2 > radiusDeg) continue;
          var ax = gRa * cos2;
          if (ax * ax + gDec * gDec > radiusDeg * radiusDeg) continue;
          out.push({ ra: t[0], dec: t[1], mag: t[2], ci: t[3], name: t[4], cat: t[5],
                     id: t[6], tile: near2[k].k, gaia: true, rel: doc2.rel });
        }
      }
    }
    /* 14~15등 층(HF 타일) — 12~14등 층과 같은 좌표에 별이 있을 수 있으므로(등급 경계 14.00)
       `source_id` 로 한 번만 담습니다. */
    if (lim > TILE14_MAG + 0.05 && m15 && radiusDeg <= TILE15_RMAX) {
      var seen = Object.create(null);
      for (var z = 0; z < out.length; z++) { if (out[z].id) seen[out[z].id] = 1; }
      var near5 = tilesNear(raDeg, decDeg, radiusDeg, m15);
      for (var k5 = 0; k5 < near5.length; k5++) {
        var doc5 = tiles15[near5[k5].k];
        if (!doc5 || !doc5.s) continue;
        var cos5 = Math.cos(decDeg * RAD);
        for (var q5 = 0; q5 < doc5.s.length; q5++) {
          var t5 = doc5.s[q5];
          if (t5[2] > lim) continue;
          if (seen[t5[6]]) continue;
          var hRa = mod(t5[0] - raDeg + 180, 360) - 180;
          var hDec = t5[1] - decDeg;
          if (Math.abs(hDec) > radiusDeg) continue;
          if (Math.abs(hRa) * cos5 > radiusDeg) continue;
          var bx = hRa * cos5;
          if (bx * bx + hDec * hDec > radiusDeg * radiusDeg) continue;
          out.push({ ra: t5[0], dec: t5[1], mag: t5[2], ci: t5[3], name: t5[4], cat: t5[5],
                     id: t5[6], tile: near5[k5].k, gaia: true });
        }
      }
    }
    out.sort(function (a, b) { return a.mag - b.mag; });
    return out;
  }

  /* ------------------------------------------------------------ Gaia I/O */
  /** 조회 구역 키 — 반경이 작을수록 중심을 더 촘촘히 나눔니다(1′ 시야에서 화면을 조금
      밀어도 새 별을 받아 오도록). 반경은 toFixed(2) — 0.03° 가 0.0 으로 뭉개지지 않게. */
  function gaiaKey(raDeg, decDeg, rDeg) {
    var step = rDeg >= 0.5 ? 0.25 : rDeg >= 0.12 ? 0.05 : 0.01;
    var q = function (v) { return (Math.round(v / step) * step).toFixed(3); };
    return q(raDeg) + '|' + q(decDeg) + '|' + rDeg.toFixed(2);
  }

  /** 두 좌표 사이 각거리(도) */
  function angDeg(ra1, dec1, ra2, dec2) {
    var c = Math.sin(dec1 * RAD) * Math.sin(dec2 * RAD) +
      Math.cos(dec1 * RAD) * Math.cos(dec2 * RAD) * Math.cos((ra1 - ra2) * RAD);
    return Math.acos(clamp(c, -1, 1)) / RAD;
  }

  function abortGaia() {
    if (gi.ctrl) { try { gi.ctrl.abort(); } catch (e) { /* 이미 끝난 요청 */ } gi.ctrl = null; }
  }

  /* ---------------------------------------------- Gaia 서버 기억(CORS) */
  function loadEp() { try { return JSON.parse(localStorage.getItem(EP_KEY) || '{}'); } catch (e) { return {}; } }
  function saveEp(o) { try { localStorage.setItem(EP_KEY, JSON.stringify(o)); } catch (e) { /* 저장 불가 */ } }
  function epUsable(name) {
    var e = loadEp()[name];
    if (!e || e.ok) return true;
    /* 실패는 60초만 기억합니다. 예전 6시간은 너무 길어, 사용자가 화면을 움직여
       요청이 취소(AbortError)된 것만으로도 정상 서버가 반나절 동안 빠졌습니다. */
    return (Date.now() - e.t) > 60 * 1000;
  }
  function epMark(name, ok) {
    if (!ok && typeof navigator !== 'undefined' && navigator.onLine === false) return;   // 오프라인은 기억하지 않음
    var o = loadEp(); o[name] = { ok: !!ok, t: Date.now() }; saveEp(o);
  }

  /** 한 요청에 시간 제한을 겁니다. 바깥 신호(구역 이동·OFF)가 끊기면 즉시 취소됩니다. */
  function withTimeout(url, opts, sig) {
    var ctrl = new AbortController();
    if (sig) {
      if (sig.aborted) { try { ctrl.abort(); } catch (e) {} }
      else sig.addEventListener('abort', function () { try { ctrl.abort(); } catch (e) {} });
    }
    var t = setTimeout(function () { try { ctrl.abort(); } catch (e) {} }, GAIA_TIMEOUT);
    var o = { signal: ctrl.signal, cache: 'no-store', mode: 'cors', credentials: 'omit' };
    if (opts) for (var k in opts) o[k] = opts[k];
    return {
      ctrl: ctrl,
      done: fetch(url, o).then(function (r) { clearTimeout(t); return r; }, function (e) { clearTimeout(t); throw e; })
    };
  }

  /* ---------------------------------------------- /api/gaia (Edge 캐시 프록시)
     같은 서버리스 함수가 실서버(Vercel)와 GitHub Pages 양쪽에서 쓰이게 주소를 고릅니다. */
  function apiBase() {
    try {
      if (typeof location === 'undefined') return null;
      if (location.protocol !== 'http:' && location.protocol !== 'https:') return null;
      if (/github\.io$/i.test(location.hostname || '')) return API_GAIA_REMOTE;
      return API_GAIA;
    } catch (e) { return null; }
  }
  function apiUsable() {
    if (!apiBase()) return false;
    return !(apiState.down && Date.now() - apiState.down < GAIA_API_COOLDOWN);
  }
  function apiUrl(raDeg, decDeg, rDeg, max, magMax, magMin) {
    var b = apiBase();
    if (!b) return null;
    var lo = magMin == null ? GAIA_MAG_MIN : magMin;
    var hi = clamp(magMax == null ? GAIA_MAG_MAX : magMax, lo + 0.1, GAIA_MAG_MAX);
    return b + '?ra=' + raDeg.toFixed(4) + '&dec=' + decDeg.toFixed(4)
      + '&r=' + rDeg.toFixed(3) + '&max=' + (max || GAIA_MAX)
      + '&lo=' + lo.toFixed(1) + '&hi=' + hi.toFixed(1)
      + '&rv=' + GAIA_API_VER;
  }

  /** Edge 프록시 원뿔 조회 — null 이면 이 경로를 못 쓴다는 뜻(폴백 신호). */
  function apiCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax) {
    var url = apiUrl(raDeg, decDeg, rDeg, max, magMax, magMin);
    if (!url) return Promise.resolve(null);
    var lo = magMin == null ? GAIA_MAG_MIN : magMin;
    var hi = magMax == null ? GAIA_MAG_MAX : magMax;
    stats.apiReq++;
    var w = withTimeout(url, { cache: 'default' }, sig);
    var hard = setTimeout(function () { try { w.ctrl.abort(); } catch (e) {} }, GAIA_API_TIMEOUT);
    return w.done.then(function (r) {
      clearTimeout(hard);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (doc) {
      if (!doc || !doc.stars) throw new Error('API 형식 아님');
      /* v3.98 — 서버가 실제로 답한 카탈로그를 그대로 따릅니다. `rel` 이 없는 응답은
         v3.97 이전 서버(= DR3 만)이므로 DR3 입니다. DR3 폴백 데이터를 DR4 로 적지 않습니다. */
      var rel = doc.rel === 'DR4' ? 'DR4' : 'DR3';
      var rows = [];
      for (var i = 0; i < doc.stars.length; i++) {
        var a = doc.stars[i];
        if (!a) continue;
        var mag = Number(a[2]);
        if (!isFinite(mag) || mag < lo || mag > hi) continue;
        var ra = Number(a[0]), dec = Number(a[1]);
        if (!isFinite(ra) || !isFinite(dec)) continue;
        rows.push({
          id: String(a[4]), ra: ra, dec: dec, mag: mag,
          bp_rp: a[3] == null || !isFinite(Number(a[3])) ? null : Number(a[3]),
          plx: null, src: 'edge', rel: rel
        });
      }
      apiState.ok++;
      apiState.rel = rel;
      stats.apiOk++;
      return { rows: rows, endpoint: 'edge', rel: rel };
    }).then(null, function (e) {
      clearTimeout(hard);
      apiState.fail++;
      apiState.lastErr = String(e && e.message || e);
      if (!(sig && sig.aborted)) apiState.down = Date.now();    // 5분 쉼
      return null;
    });
  }

  /* ---------------------------------------------- 영구 캐시 (Cache API)
     메모리 LRU(20)는 새로고침하면 사라집니다. 받은 원뿔을 Cache API 에
     담아 두고, 시작할 때 최근 것부터 메모리로 되살려 0ms 로 그립니다. */
  function diskSupported() {
    try {
      return typeof caches !== 'undefined' && !!caches.open &&
        (location.protocol === 'http:' || location.protocol === 'https:');
    } catch (e) { return false; }
  }
  function diskIndexRead() {
    try { var a = JSON.parse(localStorage.getItem(DISK_IDX) || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; }
  }
  function diskIndexWrite(a) { try { localStorage.setItem(DISK_IDX, JSON.stringify(a)); } catch (e) { /* 저장 불가 */ } }
  function diskName(key) { return location.origin + '/__bw_gaia__/' + encodeURIComponent(key); }
  function diskPack(list) {
    var out = new Array(list.length);
    for (var i = 0; i < list.length; i++) {
      var s = list[i];
      out[i] = [Math.round(s.ra * 1e6) / 1e6, Math.round(s.dec * 1e6) / 1e6, s.mag, s.bp_rp, s.plx, s.id,
        s.rel === 'DR4' ? 'DR4' : 'DR3'];
    }
    return out;
  }
  function diskUnpack(arr) {
    var out = [];
    if (!arr) return out;
    for (var i = 0; i < arr.length; i++) {
      var a = arr[i];
      if (!a || a.length < 6) continue;
      out.push({
        id: String(a[5]), ra: Number(a[0]), dec: Number(a[1]), mag: Number(a[2]),
        bp_rp: a[3] == null ? null : Number(a[3]), plx: a[4] == null ? null : Number(a[4]),
        src: 'disk', rel: a[6] === 'DR4' ? 'DR4' : 'DR3'   // v3.98 이전 저장분(7번째 값 없음)은 DR3
      });
    }
    return out;
  }

  /** 시작 시 한 번 — 최근 구역을 메모리로 되살립니다(실패해도 앱은 그대로 돕니다). */
  function diskInit() {
    if (disk.ready) return disk.ready;
    disk.ready = new Promise(function (resolve) {
      if (!diskSupported()) { disk.done = true; resolve(false); return; }
      caches.open(DISK_CACHE).then(function (cache) {
        var idx = diskIndexRead().slice(-DISK_HYDRATE);    // 오래된 것 → 최신 순으로 넣어야 최신이 남습니다
        var chain = Promise.resolve();
        idx.forEach(function (e) {
          chain = chain.then(function () {
            return cache.match(diskName(e.k)).then(function (res) {
              if (!res) return null;
              return res.json().then(function (doc) {
                if (!doc || !doc.s || !doc.s.length) return null;
                var list = diskUnpack(doc.s);
                if (!list.length) return null;
                putCache(e.k, list, doc.ra, doc.dec, doc.r, 'disk', doc.mag, doc.lo, true);
                disk.restored++;
                stats.gaiaHit++;
                return null;
              });
            });
          }).then(null, function () { /* 한 구역이 깨져도 나머지는 */ });
        });
        return chain.then(function () { disk.done = true; disk.ok = true; resolve(true); });
      }).then(null, function (e) {
        disk.err = String(e && (e.message || e));
        disk.done = true;
        resolve(false);
      });
    });
    return disk.ready;
  }

  function diskSave(key, c) {
    if (!disk.ok || !c || !c.list || !c.list.length) return;
    var idx = diskIndexRead();
    idx = idx.filter(function (e) { return e.k !== key; });
    idx.push({
      k: key, ra: c.ra, dec: c.dec, r: c.r, mag: (c.mag == null ? GAIA_MAG_MAX : c.mag),
      lo: (c.lo == null ? GAIA_MAG_MIN : c.lo),
      n: c.list.length, at: Date.now()
    });
    while (idx.length > DISK_MAX) {
      var drop = idx.shift();
      try { caches.open(DISK_CACHE).then(function (cc) { return cc.delete(diskName(drop.k)); }).then(null, function () {}); } catch (e) { /* 무시 */ }
    }
    diskIndexWrite(idx);
    var body = JSON.stringify({ v: 1, ra: c.ra, dec: c.dec, r: c.r, mag: (c.mag == null ? GAIA_MAG_MAX : c.mag), lo: (c.lo == null ? GAIA_MAG_MIN : c.lo), s: diskPack(c.list) });
    try {
      caches.open(DISK_CACHE).then(function (cache) {
        return cache.put(diskName(key), new Response(body, { headers: { 'Content-Type': 'application/json' } }));
      }).then(function () { disk.saved++; }, function (e) { disk.err = String(e && (e.message || e)); });
    } catch (e) { disk.err = String(e && (e.message || e)); }
  }

  /* VizieR asu-tsv 원뿔 조회 주소.
     · `-c=` 는 중심 좌표(적경 적위, 도)
     · `-c.rd=` 는 **반경(도)** — 예전 코드의 `-c.rs=` 는 **반경(각분)** 이라
       0.35도 자리에 0.35각분(≈0.0058도)을 물어 보고 있었고, 그래서 늘 0건이 왔습니다.
     · `-sort=Gmag` — -out.max 에 걸릴 때 밝은 별부터 받습니다(화면에 보이는 별이 됩니다). */
  function vizierUrl(base, raDeg, decDeg, rDeg, max, magMin, magMax) {
    const lo = magMin == null ? GAIA_MAG_MIN : magMin;
    const hi = magMax == null ? GAIA_MAG_MAX : magMax;
    return base + '/viz-bin/asu-tsv?-source=I/355/gaiadr3'
      + '&-c=' + encodeURIComponent(raDeg.toFixed(6) + ' ' + decDeg.toFixed(6))
      + '&-c.rd=' + rDeg.toFixed(4)
      + '&-out=Source,RA_ICRS,DE_ICRS,Gmag,BP-RP,Plx'
      + '&-out.max=' + max
      + '&Gmag=' + lo.toFixed(1) + '..' + hi.toFixed(1)
      + '&-out.form=%7C'
      + '&-sort=Gmag';
  }

  /** VizieR asu-tsv 응답 → [{id, ra, dec, mag, bp_rp, plx}]
      점검·차단 HTML 이 HTTP 200 으로 오는 경우가 있어, 표(헤더)가 아니면 **예외**를 던져
      다음 서버로 넘어가게 합니다(0건과 구별). */
  function parseVizier(text, magMin, magMax) {
    const lo = magMin == null ? GAIA_MAG_MIN : magMin;
    const hi = magMax == null ? GAIA_MAG_MAX : magMax;
    var src = String(text || '');
    if (/^\s*</.test(src) || /<html[\s>]/i.test(src.slice(0, 600))) throw new Error('VizieR HTML 응답');
    var lines = src.split(/\r?\n/);
    var rows = [], head = null;
    for (var i = 0; i < lines.length; i++) {
      var ln = lines[i];
      if (!ln || ln.charAt(0) === '#') continue;
      if (!head) {
        if (ln.indexOf('Source') === 0 && ln.indexOf('|') > 0) { head = ln.split('|'); }
        continue;
      }
      if (/^[-|\s]+$/.test(ln)) continue;                 // 단위·구분선
      var f = ln.split('|');
      if (f.length < 4) continue;
      var id = (f[0] || '').trim();
      if (!/^\d{6,}$/.test(id)) continue;
      var ra = parseFloat(f[1]), dec = parseFloat(f[2]), mag = parseFloat(f[3]);
      if (!isFinite(ra) || !isFinite(dec) || !isFinite(mag)) continue;
      if (mag < lo || mag > hi) continue;
      rows.push({
        id: id, ra: ra, dec: dec, mag: mag,
        bp_rp: isFinite(parseFloat(f[4])) ? parseFloat(f[4]) : null,
        plx: isFinite(parseFloat(f[5])) ? parseFloat(f[5]) : null,
        src: 'vizier', rel: 'DR3'          // VizieR I/355 = DR3 전용 경로
      });
    }
    if (!head) throw new Error('VizieR TSV 헤더 없음');
    return rows;
  }

  /** TAP CSV 응답 → 같은 모양. `source_id` 19자리 정수를 글자 그대로 보존합니다
      (JSON 숫자로 받으면 2^53 을 넘어 끝자리가 뭉개집니다). */
  function parseTapCsv(text, magMin, magMax) {
    const lo = magMin == null ? GAIA_MAG_MIN : magMin;
    const hi = magMax == null ? GAIA_MAG_MAX : magMax;
    var lines = String(text || '').split(/\r?\n/);
    var out = [], i = 0;
    if (lines.length && /source_id/i.test(lines[0])) i = 1;
    function unq(s) { return String(s == null ? '' : s).trim().replace(/^"|"$/g, ''); }
    for (; i < lines.length; i++) {
      var ln = lines[i];
      if (!ln || ln.charAt(0) === '#') continue;
      var f = ln.split(',');
      if (f.length < 5) continue;
      var id = unq(f[0]), mag = Number(unq(f[3]));
      if (!/^\d{6,}$/.test(id) || !isFinite(mag)) continue;
      if (mag < lo || mag > hi) continue;
      var ra = Number(unq(f[1])), dec = Number(unq(f[2]));
      if (!isFinite(ra) || !isFinite(dec)) continue;
      var bpRaw = unq(f[4]), bp = bpRaw === '' ? NaN : Number(bpRaw);
      out.push({
        id: id, ra: ra, dec: dec, mag: mag,
        bp_rp: isFinite(bp) ? bp : null, plx: null,
        src: 'tap', rel: 'DR3'
      });
    }
    return out;
  }

  /** TAP(ADQL) JSON 응답 → 같은 모양(CSV 를 무시하고 JSON 으로 답하는 서비스용)
      Gaia TAP 의 FORMAT=json 은 `data` 가 **행 배열의 배열**이고 열 순서는 `metadata` 에 있습니다.
      (v3.98 이전엔 d.source_id 처럼 객체로 읽어 0건이 되었습니다 — 배열·객체 둘 다 받게 고쳤습니다.) */
  function parseTapJson(obj, magMin, magMax) {
    const lo = magMin == null ? GAIA_MAG_MIN : magMin;
    const hi = magMax == null ? GAIA_MAG_MAX : magMax;
    var out = [];
    var meta = (obj && obj.metadata) || [];
    var col = {};
    for (var c = 0; c < meta.length; c++) if (meta[c] && meta[c].name != null) col[meta[c].name] = c;
    function ix(name, dflt) { return col[name] == null ? dflt : col[name]; }
    var iId = ix('source_id', 0), iRa = ix('ra', 1), iDec = ix('dec', 2),
      iMag = ix('phot_g_mean_mag', 3), iBp = ix('bp_rp', 4), iPlx = ix('parallax', 5);
    var data = (obj && obj.data) || [];
    for (var i = 0; i < data.length; i++) {
      var d = data[i];
      if (!d) continue;
      var v = function (name, j) { return Array.isArray(d) ? d[j] : d[name]; };
      var id = String(v('source_id', iId) == null ? '' : v('source_id', iId));
      var mag = Number(v('phot_g_mean_mag', iMag));
      if (!/^\d{6,}$/.test(id) || !isFinite(mag)) continue;
      if (mag < lo || mag > hi) continue;
      var bp = Number(v('bp_rp', iBp)), plx = Number(v('parallax', iPlx));
      if (v('bp_rp', iBp) == null) bp = NaN;
      out.push({
        id: id, ra: Number(v('ra', iRa)), dec: Number(v('dec', iDec)), mag: mag,
        bp_rp: isFinite(bp) ? bp : null,
        plx: isFinite(plx) ? plx : null,
        src: 'tap', rel: 'DR3'              // 클라이언트 직접 TAP 은 gaiadr3 만 조회
      });
    }
    return out;
  }

  function adql(raDeg, decDeg, rDeg, max, byId, magMin, magMax) {
    const lo = magMin == null ? GAIA_MAG_MIN : magMin;
    const hi = magMax == null ? GAIA_MAG_MAX : magMax;
    if (byId) {
      return "SELECT TOP 1 source_id, ra, dec, phot_g_mean_mag, bp_rp, parallax FROM gaiadr3.gaia_source WHERE source_id = " + byId;
    }
    return "SELECT TOP " + max + " source_id, ra, dec, phot_g_mean_mag, bp_rp, parallax FROM gaiadr3.gaia_source"
      + " WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS'," + raDeg.toFixed(5) + ',' + decDeg.toFixed(5) + ',' + rDeg.toFixed(4) + '))'
      + " AND phot_g_mean_mag BETWEEN " + lo + ' AND ' + hi
      + " ORDER BY phot_g_mean_mag";
  }

  function tapBody(query) {
    var b = new URLSearchParams();
    b.set('REQUEST', 'doQuery');
    b.set('LANG', 'ADQL');
    b.set('FORMAT', 'csv');     // source_id 정밀도 보존(TAP JSON 숫자는 끝자리가 뭉개짐)
    b.set('QUERY', query);
    return b.toString();
  }

  /** 바깥 신호(구역 이동·OFF)에 이어지는 요청별 취소기 — 경쟁에서 진 요청만 따로 끊습니다. */
  function linkCtrl(sig) {
    var c = new AbortController();
    if (sig) {
      if (sig.aborted) { try { c.abort(); } catch (e) { } }
      else sig.addEventListener('abort', function () { try { c.abort(); } catch (e) { } });
    }
    return c;
  }

  /** VizieR 미러 경쟁 조회 — 1순위가 GAIA_HEDGE_MS 안에 답하지 않으면 2순위도 병렬로
      띄우고, 먼저 성공한 응답을 씁니다(진 요청은 즉시 끊습니다).
      서버가 붐벼 2~13초로 흔들리는 날 느린 미러를 기다리지 않게 하는 것이 목적입니다.
      @returns {Promise<{rows,endpoint}|null>} null = 시도해 볼 미러가 없음 */
  function vizCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax) {
    var list = [];
    VIZIER.forEach(function (base) {
      var name = base.replace(/^https?:\/\//, '');
      if (!epUsable(name)) return;
      list.push({ name: name, url: vizierUrl(base, raDeg, decDeg, rDeg, max, magMin, magMax) });
    });
    if (!list.length) return Promise.resolve(null);
    return new Promise(function (resolve) {
      var i = 0, started = 0, failed = 0, done = false, timer = null;
      var ctrls = [];
      function settle(res) {
        if (done) return;
        done = true;
        if (timer) { clearTimeout(timer); timer = null; }
        resolve(res);
      }
      function launch() {
        if (done || i >= list.length) return;
        var job = list[i++];
        started++;
        var link = linkCtrl(sig);
        ctrls.push(link);
        var w = withTimeout(job.url, null, link.signal);
        w.done
          .then(function (r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.text();
          })
          .then(function (txt) { return parseVizier(txt, magMin, magMax); })
          .then(function (rows) {
            if (done) return;
            epMark(job.name, true);
            done = true;
            if (timer) { clearTimeout(timer); timer = null; }
            /* 이긴 요청 빼고는 모두 끊습니다 — 같은 구역을 두 번 받지 않게. */
            for (var k = 0; k < ctrls.length; k++) {
              if (ctrls[k] !== link) { try { ctrls[k].abort(); } catch (e) { } }
            }
            resolve({ rows: rows, endpoint: job.name, rel: 'DR3' });
          }, function (err) {
            if (done) return;
            failed++;
            /* 사용자가 화면을 움직여 끊었거나(sig) 시간 초과로 끊긴 요청은 서버 탓이 아닙니다. */
            if (!(sig && sig.aborted) && !(err && (err.name === 'AbortError' || err.code === 20))) epMark(job.name, false);
            if (failed >= started && i >= list.length) settle(null);
            else launch();
          });
        /* 아직 시도하지 않은 미러가 있으면 1.2초 뒤에도 조용할 때 병렬로 띄웁니다. */
        if (i < list.length) timer = setTimeout(function () { timer = null; launch(); }, GAIA_HEDGE_MS);
      }
      launch();
    });
  }

  /** TAP(ESA → ARI Heidelberg) 순차 조회 — VizieR 미러가 모두 실패했을 때만. */
  function tapCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax) {
    var i = 0;
    function next() {
      if (i >= TAP.length) return Promise.resolve({ rows: [], endpoint: '' });
      var t = TAP[i++];
      var name = t.url.replace(/^https?:\/\//, '');
      if (!epUsable(name)) return next();
      var w = withTimeout(t.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: tapBody(adql(raDeg, decDeg, rDeg, max, false, magMin, magMax))
      }, sig);
      return w.done.then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      }).then(function (txt) {
        var t = String(txt || '').trim();
        if (t.charAt(0) === '{') {
          var obj;
          try { obj = JSON.parse(txt); } catch (e) { throw new Error('JSON 아님'); }
          return parseTapJson(obj, magMin, magMax);
        }
        if (t.charAt(0) === '<') throw new Error('TAP HTML 응답');
        return parseTapCsv(txt, magMin, magMax);
      }).then(function (rows) {
        epMark(name, true);
        return { rows: rows, endpoint: name, rel: 'DR3' };
      }, function (err) {
        if (sig && sig.aborted) return { rows: [], endpoint: '' };
        if (!(err && (err.name === 'AbortError' || err.code === 20))) epMark(name, false);
        return next();
      });
    }
    return next();
  }

  /** 직접 조회 — 마지막 수단. VizieR asu-tsv 미러(DR3) 경쟁 → Heidelberg TAP(DR3) 순차.
      /api/gaia 가 아예 없거나(GitHub Pages·오프라인 캐시 없음) 실패했을 때만 부릅니다. */
  function directCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax) {
    return vizCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax).then(function (v) {
      if (v) return v;
      if (sig && sig.aborted) return { rows: [], endpoint: '' };
      return tapCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax);
    }, function () { return { rows: [], endpoint: '' }; });
  }

  /** 한 구역을 실제로 조회합니다 — **서버(/api/gaia)가 DR4 를 먼저 묻고 DR3 로 폴백**하는
      한 길을 우선하고, 그 길이 실패했을 때만 브라우저 직접 조회(DR3)로 내려갑니다.
      v3.118 — 예전에는 1.2초만 조용해도 VizieR(DR3)를 병렬로 띄워, 서버가 곧 DR4 로 답할
      구역에서도 화면이 먼저 도착한 DR3 를 그렸습니다. 이제 DR3 직접 조회는 서버 응답이
      실패(502·타임아웃)했을 때만 시작합니다 — 화면의 「Gaia DR4」 표기가 실제 데이터와
      어긋나지 않게 하기 위해서입니다. 서버 자신도 9초 안에 DR3 로 답하므로 대기는 한정됩니다.
      @returns {Promise<{rows,endpoint,rel}|null>} */
  function queryCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax) {
    if (!apiUsable()) {
      if (!directUsable()) return Promise.resolve({ rows: [], endpoint: '' });
      return directCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax);
    }
    return apiCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax).then(function (res) {
      if (res) return res;
      if (sig && sig.aborted) return { rows: [], endpoint: '' };
      if (!directUsable()) return { rows: [], endpoint: '' };
      return directCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax);
    }, function () {
      if (!directUsable()) return { rows: [], endpoint: '' };
      return directCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax);
    });
  }

  /** 직접 조회 경로를 지금 써도 되는가 — 두 상류가 모두 이 기기에서 실패로 표시됐으면 건너뜁니다. */
  function directUsable() {
    for (var i = 0; i < VIZIER.length; i++) {
      if (epUsable(VIZIER[i].replace(/^https?:\/\//, ''))) return true;
    }
    for (var j = 0; j < TAP.length; j++) {
      if (epUsable(TAP[j].url.replace(/^https?:\/\//, ''))) return true;
    }
    return false;
  }

  /** 원뿔 반경에 맞는 한 번의 최대 별 수 — 좁게 볼수록 화면에 촘촘히 깔리도록 넉넉히. */
  function gaiaMaxFor(rDeg) {
    if (rDeg <= 0.8) return GAIA_MAX;            // 1° 이하 — 400
    if (rDeg <= 1.6) return 600;
    return GAIA_MAX_WIDE;                        // 2° 이상 — 900
  }

  /** 캐시에 원뿔 하나 저장(LRU 20) · 받은 것은 영구 캐시(Cache API)에도 담아 둡니다.
      @param noDisk true 면 영구 저장을 생건합니다(되살리는 중인 항목을 다시 쓰지 않게). */
  function putCache(key, rows, ra, dec, r, endpoint, magMax, magMin, noDisk) {
    if (!rows || !rows.length) return;
    var rel = rows[0].rel === 'DR4' ? 'DR4' : 'DR3';
    gaiaCache[key] = {
      list: rows, ra: ra, dec: dec, r: r, mag: magMax == null ? GAIA_MAG_MAX : magMax,
      lo: magMin == null ? GAIA_MAG_MIN : magMin,
      at: Date.now(), endpoint: endpoint, rel: rel
    };
    gaiaOrder.push(key);
    while (gaiaOrder.length > GAIA_MAX_CACHE) {
      var old = gaiaOrder.shift();
      if (old !== key) delete gaiaCache[old];
    }
    if (!noDisk && endpoint !== 'disk') diskSave(key, gaiaCache[key]);
  }

  /** 지금 화면(중심 ↔ 반경 rDeg 원)을 **완전히 덮는** 캐시 중 가장 작은 것(가장 촘촘한 것).
      @param minR 이보다 좁은 캐시는 후보에서 뺍니다(지금보다 좁은 것으로 바꾸지 않게). */
  function findCover(raDeg, decDeg, rDeg, magMax, minR, magMin) {
    var hi = magMax == null ? GAIA_MAG_MAX : magMax;
    var lo = magMin == null ? GAIA_MAG_MIN : magMin;
    var best = null;
    for (var key in gaiaCache) {
      var c = gaiaCache[key];
      if (!c || !c.list || !c.list.length) continue;
      if ((c.mag == null ? GAIA_MAG_MAX : c.mag) < hi - 0.05) continue;   // 등급 상한이 모자람
      if ((c.lo == null ? GAIA_MAG_MIN : c.lo) > lo + 1e-6) continue;        // 등급 하한이 더 밝아 모자람
      if (c.r + 1e-6 < rDeg) continue;                                    // 반경이 요청보다 좁음
      if (minR && c.r < minR - 1e-6) continue;
      if (angDeg(c.ra, c.dec, raDeg, decDeg) + rDeg > c.r * 0.98) continue; // 다 덮지 못함
      if (!best || c.r < best.r) best = c;
    }
    return best;
  }

  /** 캐시 하나를 화면 목록으로 올립니다(0ms — 네트워크 없음). */
  function adopt(c) {
    if (!c || !c.list || !c.list.length) return false;
    gi.list = c.list; gi.ra = c.ra; gi.dec = c.dec; gi.r = c.r;
    gi.at = c.at; gi.endpoint = c.endpoint; gi.err = null; gi.stale = false;
    gi.rel = c.rel === 'DR4' ? 'DR4' : (c.list[0] && c.list[0].rel === 'DR4' ? 'DR4' : 'DR3');
    return true;
  }

  /** 디바운스된 Gaia 조회 — 같은 구역은 다시 묻지 않고, 이전 요청은 취소합니다.
      · 요청 반경은 화면 네 귀통이를 덮는 각반경입니다(세로 폰에서 fov의 약 0.55배).
      · 화면을 덮는 캐시가 이미 있으면 네트워크 없이 0ms로 그 캐시를 씁니다.
      · 축소 직후처럼 지금 목록이 화면보다 좁으면, 더 넓은 캐시를 먼저 깔아
        가운데 작은 원형 섬이 남지 않게 합니다(그 사이 넓은 원뿔을 새로 조회). */
  function ensureGaia(raDeg, decDeg, rDeg, magMax) {
    if (!on) return;
    if (!disk.ready) diskInit();          // 새로고침 뒤 첫 확대 — 영구 캐시부터 되살립니다
    var r = clamp(rDeg, 0.02, GAIA_R_MAX);   // 1′ 시야에서도 이 반경을 넘지 않습니다(v3.2: 0.7°)
    var lo = liveMagMin();               // 14~15등 타일이 있으면 15.0, 없으면 14.0
    var hi = clamp(magMax == null ? GAIA_MAG_MAX : magMax, 13.8, GAIA_MAG_MAX);
    /* 타일이 맡는 구간 위 **첫 띠(0.25등)** 를 함께 받아 둡니다 — 지금 화면에는 아직
       한계 등급 아래라 그려지지 않지만, 조금 더 확대했을 때 네트워크 대기가 없습니다. */
    if (hi < lo + 0.25) hi = Math.min(GAIA_MAG_MAX, lo + 0.25);
    var key = gaiaKey(raDeg, decDeg, r) + '|' + lo.toFixed(1) + '-' + hi.toFixed(1);

    /* ① 축소 직후 — 지금 그리는 원뿔이 화면을 못 덮으면, 덮는 더 넓은 캐시를 먼저 깝니다.
       (조회가 끝날 때까지 가운데 작은 원만 떠 있는 '섬'을 없앱니다) */
    if (gi.list.length && gi.r > 0 && gi.r < r * GAIA_COVER_MIN) {
      var cv = findCover(raDeg, decDeg, r, hi, gi.r * 1.05, lo);
      if (cv && adopt(cv)) { stats.gaiaCover++; emit('gaia'); }
    }

    if (gi.key === key) {
      if (gi.busy) return;                                   // 이미 이 구역을 조회 중
      if (gi.list.length && !gi.stale) return;               // 이미 이 구역을 그리는 중
      var tried = gaiaTried[key];
      if (tried && Date.now() - tried < GAIA_TRIED_MS) return;   // 방금 실패한 구역
    } else {
      /* 이미 받아 둔 구역이면 **먼저** 그 캐시로 돌아갑니다 — 축소→확대를 오가도
         0ms 로 그려지고, 지난 시야의 원뿔이 그대로 남지 않습니다. */
      var hit = gaiaCache[key];
      if (hit) {
        gi.key = key;
        adopt(hit);
        stats.gaiaHit++;
        emit('gaia');
        return;
      }
      /* 같은 구역은 성공·실패와 상관없이 한 번만 묻습니다(실패하면 조용히 로컬 타일만). */
      var last = gaiaTried[key];
      if (last && Date.now() - last < GAIA_TRIED_MS) return;
      gi.key = key;
    }

    /* ② 지금 보여 줄 넓은 캐시가 있으면 즉시 깔고(0ms), 별 수가 충분하면 요청을 아낍니다. */
    var cov = findCover(raDeg, decDeg, r, hi, gi.r * 1.05, lo);
    if (cov && adopt(cov)) stats.gaiaCover++;
    var target = gaiaMaxFor(r);
    var expect = cov ? cov.list.length * (r * r) / (cov.r * cov.r) : 0;
    if (cov && expect >= target * 0.62) return;              // 이 캐시로 충분히 촘촘합니다

    clearTimeout(gi.timer);
    gi.timer = setTimeout(function () { runGaia(key, raDeg, decDeg, r, hi, lo); }, GAIA_DEBOUNCE);
  }

  function runGaia(key, raDeg, decDeg, rDeg, magMax, magMin) {
    if (!on || gi.key !== key) return;
    /* 복원·예열이 디바운스 사이에 끝나 캐시에 들어왔으면 네트워크 없이 그대로 씁니다. */
    var ready = gaiaCache[key];
    if (ready) {
      gi.ctrl = null; gi.busy = false;
      adopt(ready); stats.gaiaHit++; emit('gaia');
      return;
    }
    abortGaia();
    var ctrl = new AbortController();
    gi.ctrl = ctrl;
    gi.busy = true; gi.err = null;
    stats.gaiaReq++;
    queryCone(raDeg, decDeg, rDeg, gaiaMaxFor(rDeg), ctrl.signal, magMin, magMax).then(function (res) {
      if (gi.key !== key) return;                 // 그 사이 다른 구역으로 이동
      gi.ctrl = null;
      gi.busy = false;
      gaiaTried[key] = Date.now();
      if (res.rows.length) {
        stats.gaiaOk++;
        stats.lastEndpoint = res.endpoint;
        gi.list = res.rows; gi.ra = raDeg; gi.dec = decDeg; gi.r = rDeg; gi.at = Date.now();
        gi.endpoint = res.endpoint; gi.stale = false;
        gi.rel = res.rel === 'DR4' ? 'DR4' : 'DR3';
        putCache(key, res.rows, raDeg, decDeg, rDeg, res.endpoint, magMax, magMin);
      } else {
        stats.gaiaFail++;
        gi.at = Date.now(); gi.endpoint = '';
        /* 새 구역에서 0건·실패가 왔더라도, 지난 목록이 지금 중심에서 2° 안이면 그대로
           그립니다 — 확대·이동 중에 별이 갑자기 사라지지 않게. */
        if (gi.list.length && angDeg(gi.ra, gi.dec, raDeg, decDeg) <= 2) {
          gi.stale = true;                  // 지난 구역 목록을 보여 주는 중(잠시 뒤 다시 묻습니다)
        } else {
          gi.list = []; gi.stale = false;
        }
        gi.err = 'Gaia 응답 없음';
        stats.lastErr = 'Gaia 응답 없음';
      }
      /* 응답이 도착하면 바로 한 프레임 다시 그립니다(앱이 70ms 디바운스를 거치지 않게). */
      emit('gaia');
    });
  }

  /* ------------------------------------------------- 시선 중앙 예열 (v3.4)
     1.2° < fov ≤ 3.5° 로 보는 동안 시선 중앙(r 0.75°)만 조용히 한 건 미리 받아 둡니다.
     · 디바운스 450ms — 드래그·이동 중에는 타이머가 계속 미뤄져 나가지 않습니다.
     · 이미 받은/덮는 캐시가 있으면 아무것도 보내지 않습니다.
     · 예열 중 시선이 0.35° 넘게 떠나면 진행 중인 요청을 끊습니다.
     · 실패는 조용합니다 — 1.2° 아래에서 정상 조회가 다시 시도합니다. */
  function preKey(raDeg, decDeg) {
    return 'pre|' + raDeg.toFixed(2) + '|' + decDeg.toFixed(2) + '|' + GAIA_MAG_MAX.toFixed(1);
  }
  function preloadGaia(raDeg, decDeg) {
    if (!on) return false;
    var ra = Math.round(raDeg / PRE_GRID) * PRE_GRID;
    var dec = Math.round(decDeg / PRE_GRID) * PRE_GRID;
    if (dec > 89.5 || dec < -89.5) return false;          // 극점은 각거리 계산이 불안정합니다
    if (disk.ready && !disk.done) { return false; }         // 복원 중 — 끝나면 앱이 다시 부릅니다
    var key = preKey(ra, dec);
    if (gaiaCache[key]) { stats.preSkip++; return false; }
    /* 이미 이 자리를 덮는 캐시가 있으면 예열할 필요가 없습니다. */
    if (findCover(ra, dec, PRE_R * 0.8, GAIA_MAG_MAX, PRE_R * 0.8, GAIA_MAG_MIN)) { stats.preSkip++; return false; }
    if (pre.busy && angDeg(pre.ra, pre.dec, ra, dec) < PRE_GRID) return false;   // 같은 곳을 받는 중
    clearTimeout(pre.timer);
    /* 시선이 이미 떠났으면 진행 중인 예열은 의미가 없습니다. */
    if (pre.ctrl && angDeg(pre.ra, pre.dec, ra, dec) > PRE_DROP) {
      try { pre.ctrl.abort(); } catch (e) { /* 이미 끝남 */ }
      pre.ctrl = null; pre.busy = false;
    }
    pre.timer = setTimeout(function () {
      pre.timer = null;
      runPreload(ra, dec, key);
    }, PRE_DEBOUNCE);
    return true;
  }

  function runPreload(raDeg, decDeg, key) {
    if (!on) return;
    if (gaiaCache[key]) { stats.preSkip++; return; }
    if (pre.ctrl) { try { pre.ctrl.abort(); } catch (e) { } }
    var ctrl = new AbortController();
    pre.ctrl = ctrl; pre.busy = true;
    pre.ra = raDeg; pre.dec = decDeg;
    stats.preReq++;
    /* 예열은 급하지 않으니 Edge 캐시 응답을 3초까지 기다립니다(그 사이 VizieR 로 새지 않게).
       그래야 다음 사람·다음 확대가 CDN 히트(0.05초)가 됩니다. 실패하면 한 번만 다시 시도합니다. */
    queryCone(raDeg, decDeg, PRE_R, PRE_MAX, ctrl.signal, GAIA_MAG_MIN, GAIA_MAG_MAX, 3000).then(function (res) {
      if (pre.ctrl === ctrl) { pre.ctrl = null; pre.busy = false; }
      if (!on) return;
      if (!res || !res.rows.length) {
        if ((pre.tries || 0) < 1) {
          pre.tries = (pre.tries || 0) + 1;
          pre.timer = setTimeout(function () { pre.timer = null; runPreload(raDeg, decDeg, key); }, 1800);
        }
        return;
      }
      pre.tries = 0;
      stats.preOk++;
      pre.ok = (pre.ok || 0) + 1; pre.at = Date.now(); pre.n = res.rows.length;
      putCache(key, res.rows, raDeg, decDeg, PRE_R, res.endpoint, GAIA_MAG_MAX, GAIA_MAG_MIN);
      emit('gaia');                    // 다음 프레임에 준비된 캐시를 씁니다
    }).then(null, function () { if (pre.ctrl === ctrl) { pre.ctrl = null; pre.busy = false; } });
  }

  /* ------------------------------------------------- 넓은 배경 원뿔 예열
     fov ≤ 12°로 들어오면 r 5°·11.5~15등 원뿔을 미리 받아 둡니다. 3°~10°로 축소했을 때
     (a) 화면을 곧바로 채울 배경이 있고 (b) 화면을 다 덮는 캐시라 조회 없이도 그립니다.
     화면용 gi 와 분리된 요청이라 지금 보이는 목록을 건드리지 않습니다. */
  function warmGaia(raDeg, decDeg) {
    if (!on) return false;
    /* 이미 지금 중심 주변을 넓게 덮는 캐시가 있으면 예열이 필요 없습니다. */
    if (findCover(raDeg, decDeg, GAIA_WARM_R * 0.72, GAIA_WARM_MAG, GAIA_WARM_R * 0.72, 11.5)) return false;
    if (warm.timer) return false;                                    // 이미 예약됨
    if (warm.busy && angDeg(warm.ra, warm.dec, raDeg, decDeg) < 2) return false;   // 근처를 받는 중
    warm.timer = setTimeout(function () {
      warm.timer = null;
      runWarm(raDeg, decDeg);
    }, GAIA_WARM_DEBOUNCE);
    return true;
  }

  function runWarm(raDeg, decDeg) {
    if (!on) return;
    var key = gaiaKey(raDeg, decDeg, GAIA_WARM_R) + '|' + GAIA_WARM_MAG.toFixed(1);
    if (gaiaCache[key]) return;
    if (warm.ctrl) { try { warm.ctrl.abort(); } catch (e) { } }
    var ctrl = new AbortController();
    warm.ctrl = ctrl; warm.busy = true; warm.ra = raDeg; warm.dec = decDeg;
    stats.warmReq++;
    queryCone(raDeg, decDeg, GAIA_WARM_R, GAIA_WARM_MAX, ctrl.signal, 11.5, GAIA_WARM_MAG).then(function (res) {
      if (warm.ctrl === ctrl) { warm.ctrl = null; warm.busy = false; }
      if (!on || !res.rows.length) return;
      stats.warmOk++;
      warm.ok++; warm.at = Date.now();
      putCache(key, res.rows, raDeg, decDeg, GAIA_WARM_R, res.endpoint, GAIA_WARM_MAG, 11.5);
      emit('gaia');                          // 앱이 다음 프레임에 넓은 배경을 깔 수 있게
    });
  }

  /** Gaia DR3 ID 하나 조회 — 확장 도감 검색용 */
  function gaiaById(id) {
    if (!on) return Promise.resolve({ rows: [], endpoint: '' });
    var clean = String(id).replace(/[^0-9]/g, '');
    if (!/^\d{6,}$/.test(clean)) return Promise.resolve({ rows: [], endpoint: '' });
    stats.gaiaReq++;
    /* v3.107 — ID 조회는 **등급으로 거르지 않습니다**. 예전에는 파서의 기본 등급 범위
       (14.0~20.8등, 원뿔 조회용 한계)가 그대로 걸려서, 14등보다 밝은 별은 카탈로그에
       멀쩡히 있어도 "찾지 못했습니다"로 답했습니다. 예: 입력칸 예시 3209521209381041024
       (G 13.82등)는 실제 DR3 별인데도 늘 없다고 나왔습니다. */
    var BY_ID_LO = 0, BY_ID_HI = 30;
    var jobs = VIZIER.filter(function (base) { return epUsable(base.replace(/^https?:\/\//, '')); }).map(function (base) {
      return function () {
        var url = base + '/viz-bin/asu-tsv?-source=I/355/gaiadr3'
          + '&-out=Source,RA_ICRS,DE_ICRS,Gmag,BP-RP,Plx&-out.form=%7C&Source=' + clean;
        var w = withTimeout(url);
        return w.done.then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
          .then(function (txt) { return parseVizier(txt, BY_ID_LO, BY_ID_HI); });
      };
    });
    TAP.forEach(function (t) {
      if (!epUsable(t.url.replace(/^https?:\/\//, ''))) return;
      jobs.push(function () {
        var w = withTimeout(t.url, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: tapBody(adql(0, 0, 0, 1, clean)) });
        return w.done.then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
          .then(function (txt) {
            var t = String(txt || '').trim();
            if (t.charAt(0) === '{') return parseTapJson(JSON.parse(txt), BY_ID_LO, BY_ID_HI);
            if (t.charAt(0) === '<') throw new Error('TAP HTML 응답');
            return parseTapCsv(txt, BY_ID_LO, BY_ID_HI);
          });
      });
    });
    var i = 0;
    function next() {
      if (i >= jobs.length) return Promise.resolve({ rows: [], endpoint: '' });
      var job = jobs[i++];
      return job().then(function (rows) { return { rows: rows, endpoint: 'id', rel: 'DR3' }; }, function () { return next(); });
    }
    return next();
  }

  function gaiaStars() { return on ? (gi.list || []) : []; }
  function gaiaMeta() { return { ra: gi.ra, dec: gi.dec, r: gi.r, at: gi.at, endpoint: gi.endpoint, rel: gi.rel, apiRel: apiState.rel, busy: gi.busy, err: gi.err, stale: gi.stale, n: (gi.list || []).length }; }
  /* --------------------------------------------------------- 이름 색인 */
  var namesP = null, namesDoc = null;
  function loadNames() {
    if (namesDoc) return Promise.resolve(namesDoc);
    if (namesP) return namesP;
    if (!on) return Promise.resolve(null);
    namesP = fetch(TILE_DIR + 'names.json' + TILE_Q, { cache: 'default' })
      .then(function (r) { if (!r.ok) throw new Error('names ' + r.status); return r.json(); })
      .then(function (d) { namesDoc = d; return d; })
      .catch(function () { namesP = null; return null; });
    return namesP;
  }

  function searchNames(q, limit) {
    var n = String(q || '').toLowerCase().replace(/\s+/g, '');
    if (n.length < 2) return Promise.resolve([]);
    return loadNames().then(function (d) {
      if (!d) return [];
      var out = [];
      for (var i = 0; i < d.items.length; i++) {
        var it = d.items[i];
        if (String(it.n).toLowerCase().replace(/\s+/g, '').indexOf(n) >= 0) out.push(it);
        if (out.length >= (limit || 12)) break;
      }
      return out;
    });
  }

  /* ------------------------------------------------------------- 공개 API */
  /* 새로고침 뒤 첫 확대가 0ms 가 되도록, 시작하자마자 영구 캐시 복원을 걸어 둡니다. */
  try { setTimeout(diskInit, 250); } catch (e) { /* 구형 브라우저 */ }

  window.DeepSky = {
    on: function () { return on; },
    set: set,
    toggle: toggle,
    subscribe: function (fn) { subs.push(fn); try { fn(on); } catch (e) {} },
    ensure: ensure,
    starsIn: starsIn,
    catalogName: catalogName,
    ensureGaia: ensureGaia,
    /* v3.4 — 시선 중앙 예열(1.2° < fov ≤ 3.5°) · 영구 캐시 상태 */
    preloadGaia: preloadGaia,
    disk: function () {
      return { done: disk.done, ok: disk.ok, restored: disk.restored, saved: disk.saved, err: disk.err, entries: diskIndexRead().length };
    },
    api: function () {
      return { base: apiBase(), ok: apiState.ok, fail: apiState.fail, down: apiState.down, err: apiState.lastErr };
    },
    clearDisk: function () {
      try { localStorage.removeItem(DISK_IDX); } catch (e) { /* 무시 */ }
      try {
        if (diskSupported()) caches.delete(DISK_CACHE);
      } catch (e) { /* 무시 */ }
    },
    /* 넓은 배경 원뿔 예열 — fov ≤ thresholds.warmGaiaFov 에서 앱이 부릅니다. */
    warmGaia: warmGaia,
    /* 검증용 — 캐시에 든 원뿔 목록(반경·별 수·등급 상한) */
    gaiaCaches: function () {
      var out = [];
      for (var k in gaiaCache) {
        var c = gaiaCache[k];
        if (c && c.list) out.push({ r: c.r, n: c.list.length, mag: c.mag == null ? GAIA_MAG_MAX : c.mag, ra: c.ra, dec: c.dec });
      }
      return out;
    },
    gaiaCone: function (raDeg, decDeg, rDeg, max) {
      if (!on) return Promise.resolve({ rows: [], endpoint: '' });
      return queryCone(raDeg, decDeg, clamp(rDeg, 0.5, 8), max || GAIA_MAX);
    },
    gaiaStars: gaiaStars,
    gaiaMeta: gaiaMeta,
    gaiaById: gaiaById,
    searchNames: searchNames,
    loadManifest: loadManifest,
    loadManifest14: loadManifest14,
    loadManifest15: loadManifest15,
    manifest: function () { return manifest; },
    manifest14: function () { return m14; },
    manifest15: function () { return m15; },
    /* 지금 실시간 Gaia 조회의 등급 하한(14~15등 타일이 있으면 15.0). */
    liveMagMin: liveMagMin,
    tiles15: function () { return Object.keys(tiles15); },
    /* 타일 목록 파일이 알려 준 판 — 검증·표기용(DR4 판이면 DR4) */
    tileRel: function () { return { t14: tileRelOf(m14), t15: tileRelOf(m15) }; },
    recenterGaia: function () { gi.key = null; },
    tileMag: TILE15_MAG,
    tileMag14: TILE14_MAG,
    tileMagHyg: TILE_MAG,
    thresholds: {
      liveLocalFov: LIVE_LOCAL_FOV, liveGaiaFov: LIVE_GAIA_FOV,
      skyLocalZoom: SKY_LOCAL_ZOOM, skyGaiaZoom: SKY_GAIA_ZOOM,
      warmGaiaFov: GAIA_WARM_FOV, warmR: GAIA_WARM_R, coverMin: GAIA_COVER_MIN,
      gaiaRMax: GAIA_R_MAX, tile14Mag: TILE14_MAG, tile15Mag: TILE15_MAG, tile15RMax: TILE15_RMAX,
      preFovMax: PRE_FOV_MAX, preR: PRE_R, preMax: PRE_MAX, preGrid: PRE_GRID, preDebounce: PRE_DEBOUNCE
    },
    stats: function () {
      return {
        on: on, tileReq: stats.tileReq, tileOk: stats.tileOk, tileErr: stats.tileErr,
        gaiaReq: stats.gaiaReq, gaiaOk: stats.gaiaOk, gaiaFail: stats.gaiaFail,
        tilesHeld: Object.keys(tiles).length, starsLoaded: stats.stars,
        tiles14Held: Object.keys(tiles14).length, stars14: stats.stars14,
        tiles15Held: Object.keys(tiles15).length, stars15: stats.stars15,
        tile15Req: stats.tile15Req, tile15Ok: stats.tile15Ok, tile15Err: stats.tile15Err,
        liveMin: liveMagMin(),
        manifestCount: manifest ? manifest.count : 0, manifestError: manifestErr,
        manifest14Count: m14 ? m14.count : 0, manifest14Error: m14err,
        manifest15Count: m15 ? m15.count : 0, manifest15Tiles: m15 ? m15.tiles.length : 0, manifest15Error: m15err,
        lastEndpoint: stats.lastEndpoint, lastErr: stats.lastErr,
        gaiaBusy: gi.busy, gaiaCount: (gi.list || []).length,
        gaiaHit: stats.gaiaHit, gaiaCover: stats.gaiaCover, gaiaR: gi.r,
        warmReq: stats.warmReq, warmOk: stats.warmOk, warmBusy: warm.busy,
        preReq: stats.preReq, preOk: stats.preOk, preSkip: stats.preSkip,
        apiReq: stats.apiReq, apiOk: stats.apiOk, apiDown: apiState.down, apiBase: apiBase(),
        diskOk: disk.ok, diskRestored: disk.restored, diskSaved: disk.saved, diskErr: disk.err,
        preBusy: pre.busy
      };
    },
    /* 검증용 — 네트워크를 타지 않고 캐시를 비웁니다 */
    _reset: function () {
      abortGaia();
      if (warm.ctrl) { try { warm.ctrl.abort(); } catch (e) { } warm.ctrl = null; }
      clearTimeout(warm.timer); warm.timer = null; warm.busy = false; warm.ok = 0;
      if (pre.ctrl) { try { pre.ctrl.abort(); } catch (e) { } pre.ctrl = null; }
      clearTimeout(pre.timer); pre.timer = null; pre.busy = false; pre.ok = 0; pre.n = 0;
      clearTimeout(gi.timer); gi.timer = null; gi.key = null; gi.list = []; gi.busy = false; gi.stale = false; gi.r = 0;
      tiles = {}; tileState = {}; tileOrder = []; gaiaCache = {}; gaiaOrder = []; gaiaTried = {};
      tiles14 = {}; state14 = {}; order14 = [];
      tiles15 = {}; state15 = {}; order15 = []; keep15 = {};
      stats.tileReq = stats.tileOk = stats.tileErr = stats.gaiaReq = stats.gaiaOk = stats.gaiaFail = 0;
      stats.tile15Req = stats.tile15Ok = stats.tile15Err = 0;
      stats.stars14 = 0; stats.stars15 = 0;
      stats.gaiaHit = stats.gaiaCover = stats.warmReq = stats.warmOk = 0;
      stats.preReq = stats.preOk = stats.preSkip = 0;
      stats.apiReq = stats.apiOk = 0;
      apiState.down = 0;
    }
  };
})();
