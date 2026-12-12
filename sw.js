/* =========================================================================
   PARALLAX 서비스 워커 (2026-12-09)
   · 같은 출처(이 사이트 자신)의 정적 파일만 다룹니다.
   · open-meteo.com · images-api.nasa.gov · skyview.gsfc.nasa.gov 등
     외부 API·CDN 요청은 여기서 가로채지 않고 브라우저에 그대로 넘깁니다.
   · HTML · JS · CSS · manifest 는 Network-first → 새 배포가 새로고침 한 번에 반영됩니다.
     (네트워크가 없을 때만 캐시로 대신합니다.)
   · 이미지(assets/)는 Cache-first → 한 번 본 사진은 오프라인에서도 열립니다.
   배포할 때마다 아래 VERSION 을 올리세요. 올리면 install 에서 코어 캐시를 새로 받습니다.
   ========================================================================= */

var VERSION = '2026-12-12.10';
/* v3.118 — 캐시 이름도 서비스 이름(PARALLAX)으로 바꿨습니다. 예전 이름(byeolneoul-)으로
   만들어진 캐시는 activate 에서 함께 지웁니다(LEGACY_PREFIX). 이름만 바뀌고 담는 파일·전략은
   그대로라 오프라인 동작은 같고, 첫 방문에서 코어 파일을 한 번 더 받습니다. */
var CACHE_NS = 'parallax-';
var CORE_CACHE = CACHE_NS + 'core-' + VERSION;
var ASSET_CACHE = CACHE_NS + 'assets-v1';
var DATA_CACHE = CACHE_NS + 'data-' + VERSION;   // 도감·쿠키 JSON 청크(지연 로딩)
var ASSET_LIMIT = 160;                     // 사진 캐시 최대 개수(무한정 커지지 않게)
var KEEP = [CORE_CACHE, ASSET_CACHE, DATA_CACHE];
/* 옛 이름(별너울) 시절 캐시 접두사 — 남아 있으면 지웁니다(브라우저 저장소 낭비 방지).
   단, 사용자가 받아 둔 Gaia 구역 캐시(deep.js 의 byeolneoul-gaia-v1)는 지우지 않습니다 —
   이름만 옛 것이고 담긴 별 목록은 지금도 쓰는 자료입니다. */
var LEGACY_PREFIX = ['byeolneoul-'];
var LEGACY_KEEP = ['byeolneoul-gaia-'];

/* 첫 설치 때 미리 받아 둘 파일 — 네트워크가 없어도 앱 화면과 계산 기능이 뜨도록 */
var CORE = [
  './',
  './index.html',
  './mobile.html',
  './desktop.html',
  './styles.css',
  './layout-mobile.css',
  './layout-desktop.css',
  './data.js',
  './data-extra.js',
  './data-conalias.js',
  './data-west-myths.js',
  './regions-kr.js',
  './data-catalog.js',
  './space-data.js',
  './catalog-photos.js',
  './photo-sets.js',
  './photo-ui.js',
  './gallery.js',
  './sky-weather.js',
  './astro.js',
  './conart.js',
  './data-eastern.js',
  './eastern.js',
  './stars-deep.js',
  './splash.js',
  './dial.js',
  './deep.js',
  './app.js',
  './night-card.js',
  './kr-map-data.js',
  './kr-map.js',
  './satellite.min.js',
  './data-sat.js',
  './sat.js',
  './fov.js',
  './events.js',
  './space-ui.js',
  './auth.js',
  './mypage.js',
  './hist.js',
  './live-fav.js',
  './live-find.js',
  './mysky.js',
  './board.js',
  './learn-figs.js',
  './learn-plus.js',
  './learn-qna.js',
  './learn.js',
  './lab-sims.js',
  './quiz.js',
  './records.js',
  './news.js',
  './data-notices.js',
  './notices.js',
  './feedback.js',
  './views.js',
  './layout.js',
  './pwa.js',
  './dev.js',
  './manifest.webmanifest',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png',
  './assets/icons/apple-touch-icon.png'
];

self.addEventListener('install', function (event) {
  event.waitUntil((async function () {
    var cache = await caches.open(CORE_CACHE);
    // 한 파일이 404여도 설치 자체는 실패하지 않게 하나씩 담습니다.
    await Promise.all(CORE.map(function (url) {
      return fetch(new Request(url, { cache: 'reload' }))
        .then(function (res) { if (res && res.ok) return cache.put(url, res); })
        .catch(function () { /* 오프라인 설치 등 — 다음 방문에 다시 채웁니다 */ });
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', function (event) {
  event.waitUntil((async function () {
    var names = await caches.keys();
    await Promise.all(names.map(function (name) {
      /* 지난 버전 코어 캐시 + 옛 이름(byeolneoul-) 캐시 정리 */
      var keepLegacy = LEGACY_KEEP.some(function (p) { return name.indexOf(p) === 0; });
      var legacy = !keepLegacy && LEGACY_PREFIX.some(function (p) { return name.indexOf(p) === 0; });
      /* v3.118 — KEEP 밖 캐시를 지우되, 사용자가 받아 둔 Gaia 구역 캐시는 남깁니다.
         (예전에는 SW 가 새로 설치될 때마다 이 캐시가 지워져 같은 구역을 다시 조회했습니다) */
      if (legacy || (KEEP.indexOf(name) === -1 && !keepLegacy)) return caches.delete(name);
    }));
    await self.clients.claim();
  })());
});

self.addEventListener('message', function (event) {
  var data = event.data || {};
  if (data.type === 'SKIP_WAITING') self.skipWaiting();
  if (data.type === 'VERSION' && event.source) {
    event.source.postMessage({ type: 'VERSION', version: VERSION });
  }
});

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET') return;

  var url;
  try { url = new URL(req.url); } catch (e) { return; }

  // 1) 다른 출처(외부 API·CDN·외부 사진)는 절대 가로채지 않습니다.
  if (url.origin !== self.location.origin) return;

  // 2) /api/* 는 절대 가로채지 않습니다 — 응답이 좌표마다 다른데 asset 캐시가
  //    검색어(ignoreSearch)를 무시하고 다른 구역의 별을 돌려줄 수 있습니다.
  if (url.pathname.indexOf('/api/') === 0) return;

  // 3) 서비스 워커 스크립트 자체는 캐시하지 않습니다(업데이트 판단이 꼬이지 않게).
  if (url.pathname.slice(-6) === '/sw.js') return;

  // 3) 이 사이트의 범위 밖 경로는 건드리지 않습니다.
  var scopePath = '/';
  try {
    scopePath = new URL(self.registration ? self.registration.scope : self.location.href).pathname;
  } catch (e) { scopePath = '/'; }
  scopePath = scopePath.replace(/\/+$/, '');
  if (scopePath && url.pathname.indexOf(scopePath) !== 0) return;

  var dest = req.destination;
  var isCode = req.mode === 'navigate' || dest === 'document' || dest === 'script' ||
               dest === 'style' || dest === 'worker' || /\.webmanifest$/.test(url.pathname);

  // 지연 로딩 JSON(도감·쿠키 청크)은 전용 캐시에 담아 사진 캐시를 밀어내지 않게 합니다.
  if (/\/assets\/data\//.test(url.pathname)) { event.respondWith(dataFirst(req)); return; }

  event.respondWith(isCode ? networkFirst(req) : cacheFirst(req));
});

/* ---------------------------------------------------------------- 전략 */

async function networkFirst(req) {
  try {
    var fresh = await fetchFresh(req);
    if (fresh && fresh.ok && fresh.type === 'basic') await put(CORE_CACHE, req, fresh.clone());
    return fresh;
  } catch (err) {
    var cached = await caches.match(req, { ignoreSearch: true });
    if (cached) return cached;
    if (req.mode === 'navigate') {
      // index.html 라우터나 처음 보는 주소로 들어와도 앱 화면이 뜨도록
      var shell = (await caches.match('./mobile.html')) || (await caches.match('./index.html'));
      if (shell) return shell;
    }
    return offlinePage();
  }
}

async function dataFirst(req) {
  var cache = await caches.open(DATA_CACHE);
  /* 주소를 그대로 맞춰 봅니다 — 타일은 ?v=<타일 판> 을 달고 오므로, 판이 바뀌면
     예전 타일(별 이름이 없던 판)을 돌려주지 않고 새로 받습니다. */
  var hit = await cache.match(req);
  if (hit) return hit;
  try {
    var res = await fetch(req);
    if (res && res.ok && res.type === 'basic') await put(DATA_CACHE, req, res.clone());
    return res;
  } catch (err) {
    var loose = await cache.match(req, { ignoreSearch: true });   // 오프라인 — 판 번호만 다른 같은 파일
    if (loose) return loose;
    return new Response('', { status: 504, statusText: 'offline' });
  }
}

async function cacheFirst(req) {
  var cache = await caches.open(ASSET_CACHE);
  var hit = await cache.match(req, { ignoreSearch: true });
  if (hit) return hit;
  try {
    var res = await fetch(req);
    if (res && res.ok && res.type === 'basic') {
      await put(ASSET_CACHE, req, res.clone());
      await trim(ASSET_CACHE, ASSET_LIMIT);
    }
    return res;
  } catch (err) {
    return new Response('', { status: 504, statusText: 'offline' });
  }
}

/* 브라우저 HTTP 캐시에 남은 옛 파일 대신 서버에 다시 물어봅니다(ETag 재검증). */
async function fetchFresh(req) {
  try {
    return await fetch(req, { cache: 'no-cache' });
  } catch (err) {
    if (typeof navigator !== 'undefined' && navigator.onLine === false) throw err;
    return fetch(req);
  }
}

function put(cacheName, req, res) {
  return caches.open(cacheName)
    .then(function (cache) { return cache.put(req, res); })
    .catch(function () { /* 용량 초과·불투명 응답 등은 조용히 넘깁니다 */ });
}

async function trim(cacheName, limit) {
  try {
    var cache = await caches.open(cacheName);
    var keys = await cache.keys();
    if (keys.length <= limit) return;
    for (var i = 0; i < keys.length - limit; i++) await cache.delete(keys[i]);
  } catch (e) { /* 정리 실패는 무시 */ }
}

function offlinePage() {
  return new Response(
    '<!DOCTYPE html><html lang="ko"><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">' +
    '<title>PARALLAX — 오프라인</title>' +
    '<body style="margin:0;background:#070b14;color:#eef2fb;font-family:system-ui,sans-serif;display:grid;place-items:center;min-height:100vh;min-height:100dvh;text-align:center;padding:24px">' +
    '<div><p style="font-size:1.4rem;margin:0 0 8px">연결이 끊겼습니다</p>' +
    '<p style="color:#9aa6c0;margin:0 0 18px;line-height:1.6">이 화면은 아직 저장되지 않았습니다.<br>인터넷에 연결한 뒤 다시 열어 주세요.</p>' +
    '<button onclick="location.reload()" style="background:#ffd479;border:0;border-radius:12px;padding:11px 22px;font-weight:700;color:#1a1206">다시 시도</button></div>',
    { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
  );
}
