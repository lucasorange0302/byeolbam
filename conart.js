/* =========================================================================
   conart.js — ✨ 별자리 그림(실루엣) 88종 (v3.121)

   · 출처: Stellarium 「modern」 skyculture 의 별자리 그림 85종
     (Free Art License 1.3 · hongming/starplot-art 가 PNG 로 배포)
     푸푸스·벨라·뱀자리 3종은 그림이 없어 앱이 별자리 선으로 은은한 실루엣을 대신 그립니다.
   · 그림 파일은 assets/data/conart/{약자}.png (320px, 흰색 + 알파) — 화면에 보일 때만 받습니다.
   · index.json 의 기준점 3개(픽셀 ↔ HIP의 적경·적위)로 픽셀→하늘 아핀 변환을 풀어,
     그림 네 모서리를 하늘에 투영한 뒤 캔버스 변환으로 그립니다. 그래서 확대·회전·천정을
     지나도 그림이 별자리 선과 함께 움직입니다.
   ========================================================================= */
(function () {
  'use strict';
  var BASE = 'assets/data/conart/';
  var STORE = 'bw.live.conArt';
  var S = {
    on: false, index: null, loading: null, imgs: {}, tinted: {},
    onReady: null, missing: 0
  };

  try { S.on = localStorage.getItem(STORE) === '1'; } catch (e) { }

  function loadIndex() {
    if (S.index) return Promise.resolve(S.index);
    if (S.loading) return S.loading;
    S.loading = fetch(BASE + 'index.json').then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (d) {
      S.index = d && d.items ? d : { items: {} };
      S.missing = 88 - Object.keys(S.index.items).length;
      return S.index;
    }).catch(function () {
      S.index = { items: {} };
      S.loading = null;
      return S.index;
    });
    return S.loading;
  }

  function img(abbr) {
    var it = S.index && S.index.items && S.index.items[abbr];
    if (!it) return null;
    var cur = S.imgs[abbr];
    if (cur === 'error') return null;
    if (cur && cur.complete && cur.naturalWidth) return cur;
    if (!cur) {
      cur = new Image();
      cur.decoding = 'async';
      cur.onload = function () { if (S.onReady) S.onReady(); };
      /* v3.122 — 첫 요청이 다른 자산과 겹쳐 실패하면 한 번만 다시 받습니다.
         (한 장이라도 실패하면 그 밤에는 그림이 통째로 안 보이던 문제) */
      cur.onerror = function () {
        if (!cur.__retry) { cur.__retry = 1; setTimeout(function () { try { cur.src = BASE + abbr + '.png?r=1'; } catch (e) { } }, 700); return; }
        S.imgs[abbr] = 'error';
      };
      cur.src = BASE + abbr + '.png';
      S.imgs[abbr] = cur;
    }
    return null;
  }

  /* 그림의 픽셀 좌표 → 적경(도)·적위(도) 아핀 변환.
     기준점 3개로 6개 계수를 최소제곱 없이 정확히 풉니다(3점 = 6방정식, 해 하나). */
  function affine(it) {
    if (it._aff !== undefined) return it._aff;
    var a = it.a || [];
    if (a.length < 3) { it._aff = null; return null; }
    var p0 = a[0], p1 = a[1], p2 = a[2];
    function solve(v0, v1, v2) {
      var det = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
      if (Math.abs(det) < 1e-6) return null;
      // v = A + B·(x−x0) + C·(y−y0)
      var B = ((v1 - v0) * (p2[1] - p0[1]) - (v2 - v0) * (p1[1] - p0[1])) / det;
      var C = ((v2 - v0) * (p1[0] - p0[0]) - (v1 - v0) * (p2[0] - p0[0])) / det;
      return [v0 - B * p0[0] - C * p0[1], B, C];
    }
    // 적경은 0°/360° 경계에서 이어지도록 기준점을 펴 줍니다.
    var ra0 = p0[2];
    function unwrap(r) {
      while (r - ra0 > 180) r -= 360;
      while (r - ra0 < -180) r += 360;
      return r;
    }
    var raFit = solve(ra0, unwrap(p1[2]), unwrap(p2[2]));
    var decFit = solve(p0[3], p1[3], p2[3]);
    if (!raFit || !decFit) { it._aff = null; return null; }
    it._aff = { ra: raFit, dec: decFit, ra0: ra0 };
    return it._aff;
  }

  /* 픽셀 네 모서리 → [{ra,dec}×4] (좌상·우상·우하·좌하) */
  function corners(it, aff) {
    var w = it.w, h = it.h;
    return [[0, 0], [w, 0], [w, h], [0, h]].map(function (p) {
      var ra = aff.ra[0] + aff.ra[1] * p[0] + aff.ra[2] * p[1];
      var dec = aff.dec[0] + aff.dec[1] * p[0] + aff.dec[2] * p[1];
      return { ra: ((ra % 360) + 360) % 360, dec: Math.max(-90, Math.min(90, dec)) };
    });
  }

  /* 캔버스에 색을 입힌 사본 — 레드라이트에서는 따뜻한 붉은색으로. 한 번만 만듭니다. */
  function tinted(abbr, image, color) {
    var key = abbr + '|' + color;
    if (S.tinted[key]) return S.tinted[key];
    try {
      var cv = document.createElement('canvas');
      cv.width = image.naturalWidth;
      cv.height = image.naturalHeight;
      var c2 = cv.getContext('2d');
      c2.drawImage(image, 0, 0);
      c2.globalCompositeOperation = 'source-in';
      c2.fillStyle = color;
      c2.fillRect(0, 0, cv.width, cv.height);
      S.tinted[key] = cv;
      return cv;
    } catch (e) { return image; }
  }

  window.ConArt = {
    get on() { return S.on; },
    set: function (v) {
      S.on = !!v;
      try { localStorage.setItem(STORE, S.on ? '1' : '0'); } catch (e) { }
      if (S.on) loadIndex();
      return S.on;
    },
    toggle: function () { return this.set(!S.on); },
    load: loadIndex,
    has: function (abbr) { return !!(S.index && S.index.items && S.index.items[abbr]); },
    item: function (abbr) { return (S.index && S.index.items && S.index.items[abbr]) || null; },
    image: img,
    affine: affine,
    corners: corners,
    tinted: tinted,
    /* 그릴 수 있는 별자리 목록 — index 로드 뒤에만. */
    ready: function () { return !!S.index; }
  };
})();
