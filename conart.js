/* =========================================================================
   conart.js — ✨ 별자리 그림(실루엣) 88종 (v3.121 · 투영 v3.143)

   · 출처: Stellarium 「modern」 skyculture 의 별자리 그림 85종
     (Free Art License 1.3 · hongming/starplot-art 가 PNG 로 배포)
     푸푸스·벨라·뱀자리 3종은 그림이 없어 앱이 별자리 선으로 은은한 실루엣을 대신 그립니다.
   · 그림 파일은 assets/data/conart/{약자}.png (320px, 흰색 + 알파) — 화면에 보일 때만 받습니다.
   · index.json 의 기준점 3개(픽셀 ↔ HIP의 적경·적위)로 **구면 접평면(gnomonic)** 변환을
     풀어, 그림 네 모서리를 하늘에 투영한 뒤 캔버스 변환으로 그립니다.

   ## v3.143 — 북극 근처에서 그림이 찌그러지던 문제
   v3.121~v3.142 는 기준점 3개의 (적경, 적위)를 **평면 아핀**으로 풀었습니다. 적경은
   극으로 갈수록 좁아지는데(경선 수렴) 평면 아핀에는 그 규칙이 없어서, 용자리(Dra)·
   작은곰자리(UMi)·세페우스(Cep)·카시오페이아(Cas)처럼 적위가 높은 별자리는 그림이
   가로로 늘어나거나 비스듬히 찢어졌습니다(2026-12-12 남현님 제보 — 「비율이 이상해」).
   이제 기준점을 **3차원 단위벡터**로 바꾸고, 세 벡터의 중심 방향 C 와 그 접평면 기저
   E(동)·N(북)을 잡아 (픽셀) → (X, Y) 아핀을 풉니다. 픽셀 → 하늘은
   v = normalize(C + X·E + Y·N) 로 되돌리므로 극점 특이점이 없습니다.
   ========================================================================= */
(function () {
  'use strict';
  var BASE = 'assets/data/conart/';
  var STORE = 'bw.live.conArt';
  var D2R = Math.PI / 180, R2D = 180 / Math.PI;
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

  /* ---------------------------------------------------------- 벡터 도우미 */
  function vecOf(raDeg, decDeg) {
    var ra = raDeg * D2R, dec = decDeg * D2R, cd = Math.cos(dec);
    return [cd * Math.cos(ra), cd * Math.sin(ra), Math.sin(dec)];
  }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  }
  function unit(a) { var l = Math.sqrt(dot(a, a)) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }
  function skyOf(v) {
    var dec = Math.asin(Math.max(-1, Math.min(1, v[2]))) * R2D;
    var ra = Math.atan2(v[1], v[0]) * R2D;
    return { ra: ra < 0 ? ra + 360 : ra, dec: dec };
  }
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }

  /* 그림의 픽셀 좌표 → 적경(도)·적위(도) 변환 (v3.143 · 구면 접평면).
     · 기준점 3개로 (px, py) → (X, Y) 평면 아핀 6계수를 정확히 풉니다(3점 = 6방정식).
     · X·Y 는 중심 방향 C 에서 잰 접평면 좌표(= tan(각도))입니다. 극에서도 특이점이 없습니다.
     · 픽셀 → 하늘은 pixelSky() 로 되돌립니다. */
  function affine(it) {
    if (it._aff !== undefined) return it._aff;
    var a = it.a || [];
    if (a.length < 3) { it._aff = null; return null; }
    /* 세 기준점의 3차원 방향 → 중심 C 와 접평면 기저 E(동)·N(북) */
    var V = [vecOf(a[0][2], a[0][3]), vecOf(a[1][2], a[1][3]), vecOf(a[2][2], a[2][3])];
    var C = unit([V[0][0] + V[1][0] + V[2][0], V[0][1] + V[1][1] + V[2][1], V[0][2] + V[1][2] + V[2][2]]);
    /* 기준 방향 — 극에 가까운 그림(작은곰자리)에서도 기저가 무너지지 않게 고릅니다. */
    var up = Math.abs(C[2]) > 0.9 ? [1, 0, 0] : [0, 0, 1];
    var E = unit(cross(up, C));
    var N = cross(C, E);                       // 단위벡터끼리의 외적이라 이미 단위
    /* 각 기준점의 접평면 좌표 */
    var P = V.map(function (v) {
      var d = dot(v, C);
      if (Math.abs(d) < 1e-6) return null;
      return [dot(v, E) / d, dot(v, N) / d];
    });
    if (!P[0] || !P[1] || !P[2]) { it._aff = null; return null; }

    var p0 = a[0];
    var det = (a[1][0] - p0[0]) * (a[2][1] - p0[1]) - (a[2][0] - p0[0]) * (a[1][1] - p0[1]);
    if (Math.abs(det) < 1e-6) { it._aff = null; return null; }
    function solve(f0, f1, f2) {
      // f = A + B·(x−x0) + C·(y−y0)
      var B = ((f1 - f0) * (a[2][1] - p0[1]) - (f2 - f0) * (a[1][1] - p0[1])) / det;
      var Cc = ((f2 - f0) * (a[1][0] - p0[0]) - (f1 - f0) * (a[2][0] - p0[0])) / det;
      return [f0, B, Cc];
    }
    it._aff = {
      C: C, E: E, N: N, px0: p0[0], py0: p0[1],
      x: solve(P[0][0], P[1][0], P[2][0]),
      y: solve(P[0][1], P[1][1], P[2][1])
    };
    return it._aff;
  }

  /** 그림 픽셀 (px, py) → 하늘 {ra, dec} */
  function pixelSky(it, aff, px, py) {
    var X = aff.x[0] + aff.x[1] * (px - aff.px0) + aff.x[2] * (py - aff.py0);
    var Y = aff.y[0] + aff.y[1] * (px - aff.px0) + aff.y[2] * (py - aff.py0);
    return skyOf(unit([
      aff.C[0] + X * aff.E[0] + Y * aff.N[0],
      aff.C[1] + X * aff.E[1] + Y * aff.N[1],
      aff.C[2] + X * aff.E[2] + Y * aff.N[2]
    ]));
  }

  /* 픽셀 네 모서리 → [{ra,dec}×4] (좌상·우상·우하·좌하) — app.js drawConArt 이 씁니다. */
  function corners(it, aff) {
    var w = it.w, h = it.h;
    return [[0, 0], [w, 0], [w, h], [0, h]].map(function (p) {
      return pixelSky(it, aff, p[0], p[1]);
    });
  }

  /* 그림이 하늘에서 차지하는 크기(도) — 넓은 그림(용자리)인지 작은 그림인지 재는 값.
     캔버스 격자 분할 수를 정하는 데 씁니다. */
  function spanDeg(it, aff) {
    var w = it.w, h = it.h;
    var a = pixelSky(it, aff, 0, 0), b = pixelSky(it, aff, w, h);
    var v1 = vecOf(a.ra, a.dec), v2 = vecOf(b.ra, b.dec);
    return Math.max(0, Math.min(180, Math.acos(clamp(dot(v1, v2), -1, 1)) * R2D));
  }

  /* 검증용 — 기준점 3개가 (픽셀→하늘→픽셀) 왕복에서 얼마나 어긋나는지,
     그림의 가로·세로 배율이 서로 같은지(찌그러짐) 잽니다. */
  function check(abbr) {
    var it = S.index && S.index.items && S.index.items[abbr];
    if (!it) return null;
    var aff = affine(it);
    if (!aff) return null;
    /* 왕복 오차(픽셀) */
    var back = (it.a || []).map(function (p) {
      var s = pixelSky(it, aff, p[0], p[1]);
      var v = vecOf(s.ra, s.dec);
      var d = dot(v, aff.C);
      var X = dot(v, aff.E) / d, Y = dot(v, aff.N) / d;
      /* 역아핀 — 2×2 행렬 풀이 */
      var m = [[aff.x[1], aff.x[2]], [aff.y[1], aff.y[2]]];
      var det = m[0][0] * m[1][1] - m[0][1] * m[1][0];
      var dx = X - aff.x[0], dy = Y - aff.y[0];
      var px = (dx * m[1][1] - dy * m[0][1]) / det + aff.px0;
      var py = (m[0][0] * dy - m[1][0] * dx) / det + aff.py0;
      return Math.hypot(px - p[0], py - p[1]);
    });
    /* 가로·세로 배율 — 접평면 좌표계에서 1픽셀이 하늘에서 갖는 크기(도).
       두 값이 다르면 그림이 한쪽으로 늘어나 보입니다. */
    var c = [it.w / 2, it.h / 2];
    var s0 = pixelSky(it, aff, c[0], c[1]);
    var su = pixelSky(it, aff, c[0] + 20, c[1]);
    var sv = pixelSky(it, aff, c[0], c[1] + 20);
    var v0 = vecOf(s0.ra, s0.dec), vu = vecOf(su.ra, su.dec), vv = vecOf(sv.ra, sv.dec);
    var angU = Math.acos(clamp(dot(v0, vu), -1, 1)) * R2D / 20;
    var angV = Math.acos(clamp(dot(v0, vv), -1, 1)) * R2D / 20;
    return {
      anchorErrPx: back.map(function (x) { return Math.round(x * 1000) / 1000; }),
      degPerPxU: Math.round(angU * 10000) / 10000,
      degPerPxV: Math.round(angV * 10000) / 10000,
      ratio: angV ? Math.round((angU / angV) * 10000) / 10000 : null,
      span: Math.round(spanDeg(it, aff) * 10) / 10,
      pole: Math.round(Math.asin(clamp(aff.C[2], -1, 1)) * R2D * 10) / 10
    };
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
    pixelSky: pixelSky,
    spanDeg: spanDeg,
    check: check,
    tinted: tinted,
    /* 그릴 수 있는 별자리 목록 — index 로드 뒤에만. */
    ready: function () { return !!S.index; }
  };
})();
