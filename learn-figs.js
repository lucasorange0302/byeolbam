/* =========================================================================
   learn-figs.js — 학습관 「개념 도해」 (2026-11-28)
   · 교과서·자습서에 없는 눈으로 보는 설명을 직접 그린 인라인 SVG 로 넣습니다.
     (외부 이미지 없음 → 오프라인·저작권 안전, SW 캐시는 JS 파일만 받으면 됨)
   · 모든 그림은 role="img" + aria-label, 아래에 figcaption.
   · 색은 CSS 변수(var(--text) 등)를 쓰므로 레드라이트 모드에서도 대비가 유지됩니다.
   · 수치는 tools/sky_motion_check.py · tools/audit_lab.py 로 독립 검증했습니다.
   ========================================================================= */
(function () {
  'use strict';

  var C = {
    text: 'var(--text, #eef2fb)',
    mut: 'var(--muted, #9aa6c0)',
    faint: 'var(--faint, #7c88a3)',
    acc: 'var(--accent, #ffd479)',
    acc2: 'var(--accent-2, #7ee0c0)',
    acc3: 'var(--accent-3, #8ab6ff)',
    line: 'rgba(255,255,255,.20)',
    grid: 'rgba(255,255,255,.10)',
    warm: '#ff8a5c',
    white: '#e9eef8'
  };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function n(v) { return Math.round(v * 10) / 10; }

  /* ---------------------------------------------------------------- 그리기 */
  function T(x, y, s, o) {
    o = o || {};
    return '<text x="' + n(x) + '" y="' + n(y) + '" fill="' + (o.c || C.mut) + '"' +
      ' font-size="' + (o.s || 10.5) + '" font-weight="' + (o.w || 500) + '"' +
      ' text-anchor="' + (o.a || 'middle') + '"' +
      (o.r ? ' transform="rotate(' + o.r + ' ' + n(x) + ' ' + n(y) + ')"' : '') + '>' + esc(s) + '</text>';
  }
  function L(x1, y1, x2, y2, o) {
    o = o || {};
    return '<line x1="' + n(x1) + '" y1="' + n(y1) + '" x2="' + n(x2) + '" y2="' + n(y2) + '"' +
      ' stroke="' + (o.c || C.line) + '" stroke-width="' + (o.w || 1) + '"' +
      (o.d ? ' stroke-dasharray="' + o.d + '"' : '') + ' stroke-linecap="round"/>';
  }
  function CIR(x, y, r, o) {
    o = o || {};
    return '<circle cx="' + n(x) + '" cy="' + n(y) + '" r="' + n(r) + '" fill="' + (o.f || 'none') + '"' +
      (o.s ? ' stroke="' + o.s + '" stroke-width="' + (o.w || 1) + '"' : '') + '/>';
  }
  function P(d, o) {
    o = o || {};
    return '<path d="' + d + '" fill="' + (o.f || 'none') + '" stroke="' + (o.c || 'none') + '"' +
      ' stroke-width="' + (o.w || 1) + '"' + (o.d ? ' stroke-dasharray="' + o.d + '"' : '') +
      ' stroke-linejoin="round" stroke-linecap="round"/>';
  }
  function ARR(x1, y1, x2, y2, o) {
    o = o || {};
    var a = Math.atan2(y2 - y1, x2 - x1), h = o.h || 5.5, c = o.c || C.acc2;
    return L(x1, y1, x2, y2, { c: c, w: o.w || 1.4 }) +
      P('M' + n(x2) + ' ' + n(y2) + 'L' + n(x2 - h * Math.cos(a - 0.45)) + ' ' + n(y2 - h * Math.sin(a - 0.45)) +
        'L' + n(x2 - h * Math.cos(a + 0.45)) + ' ' + n(y2 - h * Math.sin(a + 0.45)) + 'Z', { f: c });
  }
  function ARC(cx, cy, r, a1, a2, o) {
    o = o || {};
    var r1 = a1 * Math.PI / 180, r2 = a2 * Math.PI / 180;
    var x1 = cx + r * Math.cos(r1), y1 = cy + r * Math.sin(r1);
    var x2 = cx + r * Math.cos(r2), y2 = cy + r * Math.sin(r2);
    var large = Math.abs(a2 - a1) > 180 ? 1 : 0;
    return P('M' + n(x1) + ' ' + n(y1) + 'A' + n(r) + ' ' + n(r) + ' 0 ' + large + ' 1 ' + n(x2) + ' ' + n(y2),
      { c: o.c || C.acc, w: o.w || 1.2, d: o.d });
  }
  function BOX(x, y, w, h, o) {
    o = o || {};
    return '<rect x="' + n(x) + '" y="' + n(y) + '" width="' + n(w) + '" height="' + n(h) + '" rx="' + (o.r || 6) +
      '" fill="' + (o.f || 'rgba(255,255,255,.035)') + '"' + (o.s ? ' stroke="' + o.s + '" stroke-width="1"' : '') + '/>';
  }
  function starPath(x, y, r) {
    var d = '';
    for (var i = 0; i < 10; i++) {
      var a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.42 : r;
      d += (i ? 'L' : 'M') + n(x + Math.cos(a) * rr) + ' ' + n(y + Math.sin(a) * rr);
    }
    return d + 'Z';
  }
  function STAR(x, y, r, c) { return P(starPath(x, y, r), { f: c || C.acc }); }

  function wrap(key, w, h, label, caption, inner, cls) {
    return '<figure class="lu-figure ' + (cls || '') + '" data-fig-key="' + key + '">' +
      '<svg viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="' + esc(label) + '"' +
      ' preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">' + inner + '</svg>' +
      (caption ? '<figcaption>' + caption + '</figcaption>' : '') + '</figure>';
  }
  /** 여러 장을 격자로 (모바일 1열 · 넓은 화면 2열) */
  function grid(cells, key, caption) {
    return '<div class="lu-fig-grid" data-fig-key="' + key + '">' + cells.join('') + '</div>' +
      (caption ? '<p class="lu-fig-cap">' + caption + '</p>' : '');
  }
  function mini(w, h, label, inner) {
    return '<svg viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="' + esc(label) + '"' +
      ' preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">' + inner + '</svg>';
  }

  /* ====================================================================
     1. 연주시차 — 1 AU 기선과 p 의 정의
     ==================================================================== */
  function figParallax() {
    var S = { x: 160, y: 30 };            // 별
    var sun = { x: 160, y: 172 };
    var jan = { x: 258, y: 172 }, jul = { x: 62, y: 172 };
    var g = '';
    // 지구 궤도
    g += P('M62 172A98 30 0 0 0 258 172', { c: C.grid, w: 1, d: '3 4' });
    g += P('M62 172A98 30 0 0 1 258 172', { c: 'rgba(255,255,255,.05)', w: 1 });
    // 시선
    g += L(S.x, S.y, sun.x, sun.y, { c: C.faint, w: 1, d: '4 4' });
    g += L(jan.x, jan.y, S.x, S.y, { c: C.acc3, w: 1.3 });
    g += L(jul.x, jul.y, S.x, S.y, { c: C.acc, w: 1.3 });
    // 별
    g += STAR(S.x, S.y, 8, C.white);
    g += T(S.x + 16, S.y - 2, '별', { c: C.text, a: 'start', w: 700 });
    g += T(S.x + 16, S.y + 11, '아주 멀리 있음', { c: C.faint, a: 'start', s: 9 });
    // 태양·지구
    g += CIR(sun.x, sun.y, 8, { f: C.acc });
    g += T(sun.x, sun.y + 20, '태양', { c: C.mut, s: 9.5 });
    g += CIR(jan.x, jan.y, 6, { f: C.acc3 });
    g += T(jan.x + 2, jan.y + 20, '1월의 지구', { c: C.acc3, s: 9.5 });
    g += CIR(jul.x, jul.y, 6, { f: C.acc });
    g += T(jul.x - 2, jul.y + 20, '7월의 지구', { c: C.acc, s: 9.5 });
    // 기선: 태양~1월 지구 = 1 AU (지구 지름 2 AU)
    g += L(sun.x, 196, jan.x, 196, { c: C.acc2, w: 1.4 });
    g += L(sun.x, 192, sun.x, 200, { c: C.acc2, w: 1.4 });
    g += L(jan.x, 192, jan.x, 200, { c: C.acc2, w: 1.4 });
    g += T((sun.x + jan.x) / 2, 209, '기선 1 AU', { c: C.acc2, s: 9.5, w: 700 });
    // 별에서 두 시선이 만드는 각 2p
    g += ARC(S.x, S.y, 58, 74, 106, { c: C.acc2, w: 1.3 });
    g += T(S.x + 2, S.y + 50, '2p', { c: C.acc2, s: 11, w: 800 });
    g += T(S.x, 132, '두 시선 사이 각 = 2p', { c: C.mut, s: 9.5 });
    // 수식 상자
    g += BOX(6, 6, 150, 40);
    g += T(13, 22, 'd[pc] = 1 / p[″]', { c: C.acc, a: 'start', s: 11, w: 700 });
    g += T(13, 37, '1 pc = 3.26광년 = 206,265 AU', { c: C.mut, a: 'start', s: 8.5 });
    g += T(160, 222, '각도는 크게 과장했습니다 (실제 p는 1″ 이하)', { c: C.faint, s: 8.5 });
    return wrap('parallax', 320, 230,
      '연주시차 도해. 태양을 가운데 두고 1월과 7월의 지구 위치가 1 AU 기선을 이루며, 별에서 두 시선이 만드는 각의 절반이 연주시차 p 입니다.',
      '<b>연주시차의 정의</b> — 6개월 간격으로 별을 보면 방향이 조금 달라집니다. 그 차이의 절반이 p이고, 기선은 1 AU(지구–태양 거리)입니다. 두 지구 사이는 2 AU(약 3억 km)라서 별은 1년에 <b>2p</b> 만큼 왕복합니다. p를 각초로 재면 거리는 d[pc] = 1/p[″]. 그림의 각도는 아주 크게 과장했습니다.',
      g);
  }

  /* ====================================================================
     2. 일·월식이 드문 까닭 — 궤도 경사 5.145° 와 교점
     ==================================================================== */
  function figEclipse() {
    var W = 320, H = 268;
    var g = '';
    // 세 장면을 가로 띠로: (1) 교점의 삭 → 일식 (2) 교점에서 벗어난 삭 → 식 없음 (3) 망 → 월식
    function strip(y0, kind) {
      var ex = 236, ey = y0 + 34;        // 지구 중심
      var sun = { x: 24, y: ey };
      var o = '';
      o += L(8, ey, 312, ey, { c: C.grid, w: 1, d: '5 4' });
      o += CIR(sun.x, sun.y, 9, { f: C.acc });
      o += T(sun.x, sun.y + 18, '태양', { c: C.mut, s: 8 });
      o += CIR(ex, ey, 7, { f: C.acc3 });
      o += T(ex, ey + 20, '지구', { c: C.acc3, s: 8.5 });
      if (kind !== 'lunar') {
        // 삭: 달이 태양 쪽(왼쪽)
        var mx = ex - 78, dy = kind === 'solar' ? 0 : -13;   // 5.1° 를 과장
        o += CIR(mx, ey + dy, 5, { f: C.white });
        o += T(mx, ey + dy - 9, '삭의 달', { c: C.white, s: 8 });
        // 그림자: 달에서 지구 쪽으로
        var hit = kind === 'solar';
        o += P('M' + (mx + 4) + ' ' + (ey + dy) + 'L' + (ex + 34) + ' ' + (ey + dy + (hit ? 0 : dy * 0.5)) +
          'L' + (ex + 34) + ' ' + (ey + dy + (hit ? 0 : dy * 0.5) + 9) + 'L' + (mx + 4) + ' ' + (ey + dy + 9) + 'Z',
          { f: hit ? 'rgba(255,255,255,.22)' : 'rgba(255,255,255,.10)', c: 'rgba(255,255,255,.30)', w: 0.8 });
        if (hit) {
          o += T(300, ey - 30, '일식', { c: C.acc2, a: 'end', s: 10, w: 800 });
          o += T(300, ey - 18, '그림자가 지구를 덮음', { c: C.acc2, a: 'end', s: 8 });
        } else {
          o += T(300, ey - 30, '식 없음', { c: C.mut, a: 'end', s: 10, w: 800 });
          o += T(300, ey - 18, '그림자가 지구 위로 빗나감', { c: C.mut, a: 'end', s: 8 });
          o += L(mx + 4, ey + dy + 4, ex + 20, ey + dy * 0.5 + 4, { c: 'rgba(255,122,110,.6)', w: 1, d: '3 3' });
        }
      } else {
        // 망: 달이 지구 반대쪽(오른쪽) — 지구 그림자 속으로
        var mx2 = ex + 62;
        o += P('M' + (ex + 7) + ' ' + (ey - 3) + 'L' + (ex + 74) + ' ' + (ey - 12) + 'L' + (ex + 74) + ' ' + (ey + 12) + 'L' + (ex + 7) + ' ' + (ey + 3) + 'Z',
          { f: 'rgba(120,140,190,.20)', c: 'rgba(150,170,210,.35)', w: 0.8 });
        o += CIR(mx2, ey, 4.5, { f: C.white, s: C.acc2, w: 1 });
        o += T(300, ey - 30, '월식', { c: C.acc2, a: 'end', s: 10, w: 800 });
        o += T(300, ey - 18, '망의 달이 지구 그림자에 들어감', { c: C.acc2, a: 'end', s: 8 });
        o += T(mx2, ey - 14, '망의 달', { c: C.white, s: 8 });
      }
      return o;
    }
    g += T(8, 14, '① 교점 근처의 삭 — 세 천체가 거의 일직선', { c: C.text, a: 'start', s: 9, w: 700 });
    g += strip(22, 'solar');
    g += T(8, 106, '② 교점에서 벗어난 삭 — 달이 황도면 위로 5.1°(과장)', { c: C.text, a: 'start', s: 9, w: 700 });
    g += strip(114, 'none');
    g += T(8, 198, '③ 망 — 달이 지구 그림자 속으로 들어가면 월식', { c: C.text, a: 'start', s: 9, w: 700 });
    g += strip(206, 'lunar');
    g += T(160, 262, '달 궤도는 황도면에서 5.145° 기울어 → 교점의 삭·망에서만 식이 생깁니다', { c: C.mut, s: 8.5 });
    return wrap('eclipse', W, H,
      '일식과 월식이 드문 이유 도해. 교점 근처의 삭에서는 달 그림자가 지구를 덮어 일식이 되고, 교점에서 벗어난 삭에서는 그림자가 지구 위로 빗나갑니다. 망에는 달이 지구 그림자에 들어가면 월식이 됩니다.',
      '<b>왜 매달 식이 생기지 않을까</b> — 달 궤도는 황도면에서 5.145° 기울어져 있습니다. 그림의 1번처럼 교점 근처에서 삭이 되면 그림자가 지구를 덮어 일식이 되지만, 2번처럼 교점에서 벗어나면 달이 황도면 위나 아래로 최대 5.1° 떨어져 그림자가 빗나갑니다. 망에는 달이 지구 그림자 속으로 들어갈 때 월식이 됩니다. 그림의 기울기는 보기 쉽게 과장했습니다.',
      g);
  }

  /* ====================================================================
     3. 계절과 황도 경사 23.44°
     ==================================================================== */
  function figSeasons() {
    var g = '', cx = 160, cy = 104, R = 96;
    g += CIR(cx, cy, 10, { f: C.acc });
    g += T(cx, cy + 24, '태양', { c: C.mut, s: 9 });
    g += P('M' + (cx - R) + ' ' + cy + 'A' + R + ' ' + (R * 0.42) + ' 0 1 0 ' + (cx + R) + ' ' + cy +
      'A' + R + ' ' + (R * 0.42) + ' 0 1 0 ' + (cx - R) + ' ' + cy + 'Z', { c: C.grid, w: 1, d: '4 5' });
    var pos = [
      { m: '6월 하지', dec: '+23.44°', x: cx - R, y: cy },
      { m: '12월 동지', dec: '−23.44°', x: cx + R, y: cy },
      { m: '3월 춘분', dec: '0°', x: cx, y: cy + R * 0.42 },
      { m: '9월 추분', dec: '0°', x: cx, y: cy - R * 0.42 }
    ];
    pos.forEach(function (p) {
      var ax = Math.sin(23.44 * Math.PI / 180) * 15, ay = -Math.cos(23.44 * Math.PI / 180) * 15;
      g += L(p.x - ax, p.y - ay, p.x + ax, p.y + ay, { c: C.text, w: 1.3 });
      g += CIR(p.x + ax, p.y + ay, 2.4, { f: C.acc3 });
      g += CIR(p.x, p.y, 7, { f: 'rgba(138,182,255,.28)', s: C.acc3, w: 1 });
      var below = p.y >= cy;
      g += T(p.x, p.y + (below ? 30 : -16), p.m, { c: C.text, s: 9.5, w: 700 });
      g += T(p.x, p.y + (below ? 41 : -5), '태양 적위 ' + p.dec, { c: C.acc2, s: 8.5 });
    });
    g += T(cx, 12, '지구 자전축은 우주 공간에서 방향이 일정 (23.44° 기울어짐)', { c: C.mut, s: 9 });
    var bars = [['6월 하지', 14.6], ['춘·추분', 12.0], ['12월 동지', 9.6]];
    var bx = 16, by = 178, bw = 288;
    g += T(bx, by - 6, '북위 37°(오산)의 낮 길이 — 위도에 따라 이 값이 달라집니다', { c: C.faint, a: 'start', s: 8.5 });
    bars.forEach(function (b, i) {
      var y = by + i * 13, w = b[1] / 24 * (bw - 62);
      g += T(bx, y + 7, b[0], { c: C.mut, a: 'start', s: 8.5 });
      g += '<rect x="' + (bx + 54) + '" y="' + y + '" width="' + n(w) + '" height="7" rx="3.5" fill="' +
        (i === 0 ? C.acc : i === 1 ? C.acc2 : C.acc3) + '" opacity=".55"/>';
      g += T(bx + 58 + w, y + 7, b[1].toFixed(1) + '시간', { c: C.text, a: 'start', s: 8.5, w: 700 });
    });
    return wrap('seasons', 320, 224,
      '계절이 생기는 까닭 도해. 지구가 공전해도 자전축 방향은 일정해, 6월에는 북반구가 태양 쪽으로 기울어 태양 적위가 +23.44도, 12월에는 -23.44도가 됩니다.',
      '<b>축의 방향은 변하지 않습니다</b> — 지구가 공전해도 자전축은 같은 방향을 가리키므로, 6월에는 북반구가 태양 쪽으로 기울어 태양 적위가 +23.44°(정오 고도 최대), 12월에는 −23.44°가 됩니다. 낮 길이도 함께 달라집니다.',
      g);
  }

  /* ====================================================================
     4. H-R도 위의 별의 진화 경로
     ==================================================================== */
  function figHrEvolution() {
    var W = 320, H = 240, x0 = 40, x1 = 306, y0 = 22, y1 = 202;
    var g = '';
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    function px(T) { return x0 + (Math.log10(40000 / Math.max(2500, T)) / Math.log10(40000 / 2500)) * (x1 - x0); }
    function py(Lg) { return y1 - (Math.log10(Math.max(1e-4, Lg)) + 4) / 10 * (y1 - y0); }
    [30000, 10000, 6000, 3000].forEach(function (t) {
      g += L(px(t), y0, px(t), y1, { c: 'rgba(255,255,255,.06)', w: 1 });
      g += T(px(t), y1 + 11, (t / 1000) + 'k', { c: C.faint, s: 8.5 });
    });
    g += T((x0 + x1) / 2, 230, '표면 온도 (K) — 왼쪽이 뜨겁고 오른쪽이 차갑습니다', { c: C.mut, s: 9 });
    [1e-3, 1, 1e3, 1e6].forEach(function (l) {
      g += L(x0, py(l), x1, py(l), { c: 'rgba(255,255,255,.06)', w: 1 });
      g += T(x0 - 4, py(l) + 3, l === 1 ? '1' : (l === 1e-3 ? '10⁻³' : l === 1e3 ? '10³' : '10⁶'), { c: C.faint, s: 8.5, a: 'end' });
    });
    g += T(4, y0 - 8, '광도(태양=1)', { c: C.mut, a: 'start', s: 9 });
    // 주계열 (L = M^3.5, T = 5772 M^0.55 와 같은 근사를 씁니다)
    var ms = '';
    for (var m = 0.1; m <= 32; m *= 1.12) {
      var q = px(5772 * Math.pow(m, 0.55)), r = py(Math.pow(m, 3.5));
      ms += (ms ? 'L' : 'M') + n(q) + ' ' + n(r);
    }
    g += P(ms, { c: C.acc, w: 3.4 });
    g += T(px(9000), py(120), '주계열', { c: C.acc, s: 9.5, w: 700, a: 'start' });
    var sun = [px(5772), py(1)];
    g += CIR(sun[0], sun[1], 3.4, { f: C.white });
    g += T(sun[0] + 4, sun[1] + 13, '태양 5,772K', { c: C.text, a: 'start', s: 8.5 });
    var rg = [px(3500), py(1200)];
    g += CIR(rg[0], rg[1], 3.4, { f: C.warm });
    g += ARR(sun[0] + 3, sun[1] - 3, rg[0] + 2, rg[1] + 6, { c: C.warm, w: 1.2, h: 4.5 });
    g += T(rg[0] - 6, rg[1] - 6, '적색거성', { c: C.warm, a: 'end', s: 8.5, w: 700 });
    var wd = [px(15000), py(0.004)];
    g += ARR(rg[0] - 8, rg[1] + 2, wd[0] + 12, wd[1] - 6, { c: C.acc3, w: 1.2, h: 4.5 });
    g += CIR(wd[0], wd[1], 3, { f: C.acc3 });
    g += T(wd[0] + 6, wd[1] - 4, '백색왜성', { c: C.acc3, a: 'start', s: 8.5 });
    g += T(px(9000), py(0.02), '행성상 성운', { c: C.faint, s: 7.5 });
    var big = [px(30000), py(2e4)];
    g += CIR(big[0], big[1], 3.4, { f: C.acc2 });
    g += T(big[0] + 5, big[1] + 3, '15 M☉ 별', { c: C.acc2, a: 'start', s: 8.5, w: 700 });
    var sg = [px(3800), py(1.2e5)];
    g += ARR(big[0] - 2, big[1] - 3, sg[0] + 6, sg[1] + 4, { c: C.acc2, w: 1.2, h: 4.5 });
    g += CIR(sg[0], sg[1], 3.4, { f: C.warm });
    g += T(sg[0] - 5, sg[1] - 5, '초거성', { c: C.warm, a: 'end', s: 8.5 });
    g += T(px(2200), py(1.2e5) + 15, '→ 초신성 → 중성자별·블랙홀', { c: C.acc2, a: 'end', s: 8 });
    return wrap('hr-evolution', W, H,
      'H-R도 위의 별의 진화 경로. 태양 같은 별은 주계열에서 적색거성, 행성상 성운, 백색왜성으로 가고, 15태양질량 별은 청색 주계열에서 초거성, 초신성, 중성자별이나 블랙홀로 갑니다.',
      '<b>별의 생은 질량이 정합니다</b> — 태양(1 M☉)은 주계열에서 100억 년을 보낸 뒤 적색거성 → 행성상 성운 → 백색왜성으로 조용히 끝납니다. 8 M☉보다 무거운 별은 철 핵까지 만들어 초신성으로 폭발하고 중성자별이나 블랙홀을 남깁니다.',
      g);
  }

  /* ====================================================================
     5. 허블-르메트르 법칙 그래프
     ==================================================================== */
  function figHubble() {
    var W = 320, H = 214, x0 = 44, x1 = 300, y0 = 20, y1 = 176;
    var g = '';
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    var dmax = 500;
    function px(d) { return x0 + d / dmax * (x1 - x0); }
    function py(v) { return y1 - v / 35000 * (y1 - y0); }
    [0, 100, 200, 300, 400, 500].forEach(function (d) {
      g += T(px(d), y1 + 11, d, { c: C.faint, s: 8.5 });
      g += L(px(d), y1, px(d), y1 + 3, { c: C.line, w: 1 });
    });
    [0, 10000, 20000, 30000].forEach(function (v) {
      g += T(x0 - 4, py(v) + 3, (v / 1000) + '천', { c: C.faint, s: 8.5, a: 'end' });
    });
    g += T((x0 + x1) / 2, 202, '거리 d (Mpc)', { c: C.mut, s: 9 });
    g += T(4, y0 - 6, '후퇴 속도 (km/s)', { c: C.mut, a: 'start', s: 9 });
    g += L(px(0), py(0), px(dmax), py(70 * dmax), { c: C.acc, w: 2 });
    g += T(px(430), py(70 * 430) - 7, 'v = H₀d  (H₀ = 70)', { c: C.acc, a: 'end', s: 9, w: 700 });
    [[16, 1100, '처녀자리'], [60, 4000, '바다뱀자리'], [100, 6900, '머리털자리'], [250, 17500, ''], [400, 28500, '']].forEach(function (p) {
      g += CIR(px(p[0]), py(p[1]), 2.6, { f: C.acc2 });
      if (p[2]) g += T(px(p[0]) + 5, py(p[1]) - 5, p[2], { c: C.acc2, a: 'start', s: 8 });
    });
    g += T(px(120), py(70 * 120) + 16, '기울기 = 허블 상수 H₀', { c: C.acc, a: 'start', s: 9 });
    return wrap('hubble', W, H,
      '허블-르메트르 법칙 그래프. 가로축 거리, 세로축 후퇴 속도에서 은하들이 기울기 70킬로미터 매 초 매 메가파섹의 직선을 따라 놓입니다.',
      '<b>속도는 거리에 비례합니다</b> — 가까운 은하일수록 천천히, 먼 은하일수록 빠르게 멀어집니다. 직선의 기울기가 허블 상수 H₀이며, 100 Mpc 떨어진 은하의 후퇴 속도는 약 7,000 km/s입니다. 실제 은하들은 고유 운동 때문에 직선에서 조금씩 흩어집니다(그림의 점은 대표값).',
      g);
  }

  /* ====================================================================
     6. 분광형 OBAFGKM 색-온도 띠
     ==================================================================== */
  function figSpectral() {
    var g = '', W = 320;
    var cols = ['#9db4ff', '#aecaff', '#e8eefc', '#fff4e2', '#ffe9a8', '#ffc27a', '#ff9a6a'];
    var names = ['O', 'B', 'A', 'F', 'G', 'K', 'M'];
    var temps = ['≥30,000', '10,000~30,000', '7,500~10,000', '6,000~7,500', '5,200~6,000', '3,700~5,200', '2,400~3,700'];
    var ex = ['10 라켈타이', '리겔', '시리우스·베가', '프로키온', '태양·카펠라', '아르크투루스', '베텔게우스'];
    var bw = (W - 28) / 7;
    names.forEach(function (nm, i) {
      var x = 14 + i * bw;
      g += '<rect x="' + n(x) + '" y="18" width="' + n(bw - 1.5) + '" height="34" rx="4" fill="' + cols[i] +
        '" opacity="' + (nm === 'G' ? '.98' : '.85') + '"/>';
      g += T(x + bw / 2, 40, nm, { c: '#141a28', s: 15, w: 800 });
      g += T(x + bw / 2, 66, temps[i], { c: C.mut, s: 7.5 });
      g += T(x + bw / 2, 80, ex[i], { c: C.faint, s: 7.5 });
    });
    g += T(14, 12, '뜨거움 (파랑)', { c: C.acc3, a: 'start', s: 8.5, w: 700 });
    g += T(W - 14, 12, '차가움 (빨강)', { c: C.warm, a: 'end', s: 8.5, w: 700 });
    g += T(14, 100, '표면 온도(K)', { c: C.faint, a: 'start', s: 8 });
    g += T(14, 114, '태양은 G2V — 최대 복사 파장 502 nm(초록빛)이지만 눈에는 흰색으로 보입니다.', { c: C.mut, a: 'start', s: 8.5 });
    function planck(l, Tk) {
      var Lm = l * 1e-9, h = 6.62607015e-34, c = 2.99792458e8, k = 1.380649e-23;
      return (2 * h * c * c) / (Math.pow(Lm, 5) * (Math.exp(h * c / (Lm * k * Tk)) - 1));
    }
    var bx0 = 24, bx1 = W - 20, by0 = 128, by1 = 170;
    g += L(bx0, by1, bx1, by1, { c: C.line, w: 1 });
    g += L(bx0, by0, bx0, by1, { c: C.line, w: 1 });
    var nmMax = 1400;
    [[30000, C.acc3], [5800, C.white], [3000, C.warm]].forEach(function (it) {
      var Tk = it[0], col = it[1], pk = planck(2.898e6 / Tk, Tk), d = '';
      for (var nm = 20; nm <= nmMax; nm += 8) {
        var v = planck(nm, Tk) / pk;
        var x = bx0 + (nm - 20) / (nmMax - 20) * (bx1 - bx0);
        var y = by1 - v * (by1 - by0) * 0.94;
        d += (d ? 'L' : 'M') + n(x) + ' ' + n(y);
      }
      g += P(d, { c: col, w: 1.6 });
      g += T(bx0 + (2.898e6 / Tk - 20) / (nmMax - 20) * (bx1 - bx0), by1 + 10,
        n(2.898e6 / Tk) + 'nm', { c: col, s: 7.5 });
    });
    g += T(bx0 + 3, by0 + 8, '복사 세기(곡선마다 최대=1)', { c: C.faint, a: 'start', s: 7.5 });
    g += T(bx1, by1 + 10, '파장(nm) →', { c: C.faint, a: 'end', s: 7.5 });
    return wrap('spectral', W, 186,
      '분광형 OBAFGKM 색과 온도 띠, 그리고 30,000켈빈, 5,800켈빈, 3,000켈빈 흑체복사 곡선. 온도가 높을수록 최대 복사 파장이 짧아집니다.',
      '<b>색은 온도입니다</b> — 분광형 O·B·A·F·G·K·M은 알파벳 순서가 아니라 표면 온도 순서입니다. 온도가 높을수록 최대 복사 파장이 짧아져 파랗게, 낮을수록 길어져 붉게 보입니다(빈의 법칙).',
      g);
  }

  /* ====================================================================
     7. 세페이드 변광성의 주기-광도 관계
     ==================================================================== */
  function figCepheid() {
    var W = 320, H = 208, x0 = 46, x1 = 300, y0 = 24, y1 = 158;
    var g = '';
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    var LP0 = 0.4, LP1 = 2.1;                       // log P 0.4 ~ 2.1 (2.5일 ~ 126일)
    function px(lp) { return x0 + (lp - LP0) / (LP1 - LP0) * (x1 - x0); }
    function py(M) { return y0 + (M + 7) / 5.5 * (y1 - y0); }   // M -7 ~ -1.5
    [[1, '1'], [3, '3'], [10, '10'], [30, '30'], [100, '100']].forEach(function (it) {
      var lp = Math.log10(it[0]);
      g += T(px(lp), y1 + 11, it[1], { c: C.faint, s: 8.5 });
      g += L(px(lp), y1, px(lp), y1 + 3, { c: C.line, w: 1 });
    });
    [-6, -5, -4, -3, -2].forEach(function (M) {
      g += T(x0 - 4, py(M) + 3, M, { c: C.faint, s: 8.5, a: 'end' });
      g += L(x0, py(M), x1, py(M), { c: 'rgba(255,255,255,.06)', w: 1 });
    });
    g += T((x0 + x1) / 2, 196, '변광 주기 P (일, 로그 눈금)', { c: C.mut, s: 9 });
    g += T(6, y0 - 9, '절대등급 M (작을수록 밝음)', { c: C.mut, a: 'start', s: 8.5 });
    // M_V = −2.81 log P − 1.43 (고전적 세페이드)
    var d = '';
    for (var lp = LP0; lp <= LP1; lp += 0.05) {
      var M = -2.81 * lp - 1.43;
      d += (d ? 'L' : 'M') + n(px(lp)) + ' ' + n(py(M));
    }
    g += P(d, { c: C.acc, w: 2.2 });
    g += T(px(1.95), py(-2.81 * 1.95 - 1.43) + 14, 'M = −2.81 log P − 1.43', { c: C.acc, a: 'end', s: 9, w: 700 });
    [[5.37, 'δ 세페이'], [35.5, 'l 용골']].forEach(function (p) {
      var M = -2.81 * Math.log10(p[0]) - 1.43;
      g += CIR(px(Math.log10(p[0])), py(M), 2.8, { f: C.acc2 });
      g += T(px(Math.log10(p[0])) + 5, py(M) - 5, p[1], { c: C.acc2, a: 'start', s: 8 });
    });
    g += T(16, 176, '주기가 길수록 실제 밝기가 큽니다 → 겉보기 등급만 재면 거리를 알 수 있습니다', { c: C.mut, a: 'start', s: 8 });
    return wrap('cepheid', W, H,
      '세페이드 변광성의 주기-광도 관계 그래프. 주기가 길수록 절대등급이 밝아지는 직선 관계를 보여 줍니다.',
      '<b>우주의 자(ruler)</b> — 세페이드의 밝기 변화 주기를 재면 절대등급 M을 알 수 있습니다. 겉보기 등급 m과 비교해 d = 10^((m−M+5)/5) pc 로 거리를 구합니다. 1908년 헨리에타 리비트가 발견했고, 허블이 안드로메다까지의 거리를 재는 데 썼습니다.',
      g);
  }

  /* ====================================================================
     8. 남·북·동·서 하늘의 별 이동 — 실제 계산으로 그립니다
        (위도 37°, 적경·적위 → 방위·고도 변환, 시간당 위치 변화)
     ==================================================================== */
  var LAT37 = 37.0;
  function altaz(ra, dec, lst) {
    var H = ((lst - ra) % 360 + 360) % 360 * Math.PI / 180;
    var d = dec * Math.PI / 180, p = LAT37 * Math.PI / 180;
    var sh = Math.sin(d) * Math.sin(p) + Math.cos(d) * Math.cos(p) * Math.cos(H);
    var h = Math.asin(Math.max(-1, Math.min(1, sh))) * 180 / Math.PI;
    var az = Math.atan2(-Math.cos(d) * Math.sin(H),
      Math.sin(d) * Math.cos(p) - Math.cos(d) * Math.sin(p) * Math.cos(H)) * 180 / Math.PI;
    return { az: (az + 360) % 360, alt: h };
  }
  function skyPanel(o) {
    var W = 320, H = 158, HZ = 128, R = 104;    // 지평선 y, 천구 반지름(px)
    var g = '';
    // 지면
    g += '<rect x="0" y="' + HZ + '" width="' + W + '" height="' + (H - HZ) + '" fill="rgba(255,255,255,.035)"/>';
    // 천구 돔 반원
    g += P('M' + (160 - R) + ' ' + HZ + 'A' + R + ' ' + R + ' 0 0 1 ' + (160 + R) + ' ' + HZ,
      { c: 'rgba(255,255,255,.12)', w: 1, d: '3 5' });
    [30, 60].forEach(function (a2) {
      var y = HZ - R * Math.sin(a2 * Math.PI / 180);
      g += L(160 - R * Math.cos(a2 * Math.PI / 180), y, 160 + R * Math.cos(a2 * Math.PI / 180), y,
        { c: 'rgba(255,255,255,.06)', w: 1, d: '2 5' });
      g += T(160 + R * Math.cos(a2 * Math.PI / 180) + 4, y + 3, a2 + '°', { c: C.faint, a: 'start', s: 7 });
    });
    g += L(0, HZ, W, HZ, { c: C.line, w: 1.2 });
    o.labels.forEach(function (lb) {
      g += T(160 + R * Math.sin(lb[1] * Math.PI / 180), HZ + 13, lb[0], { c: C.mut, s: 9, w: 700 });
    });
    function proj(az, alt) {
      var daz = ((az - o.az0 + 540) % 360) - 180;
      var r = R * Math.cos(alt * Math.PI / 180);
      return { x: 160 + r * Math.sin(daz * Math.PI / 180), y: HZ - R * Math.sin(alt * Math.PI / 180), daz: daz };
    }
    o.tracks.forEach(function (tk) {
      var d = '', pts = [];
      for (var t = -780; t <= 780; t += 2.5) {
        var lst = t / 60 * 15.041;
        var v = altaz(tk.ra, tk.dec, lst);
        var q = (v.alt < 0.5 || v.alt > 88.5) ? null : proj(v.az, v.alt);
        if (q && Math.abs(q.daz) > 88) q = null;
        if (q) {
          d += (pts.length && pts[pts.length - 1] ? 'L' : 'M') + n(q.x) + ' ' + n(q.y);
          pts.push(q);
        } else pts.push(null);
      }
      g += P(d, { c: tk.c || 'rgba(200,215,240,.42)', w: 1.6 });
      // 시야 밖으로 이어지는 궤적은 점선으로 이어 줍니다 (잘린 느낌 방지)
      var real = pts.filter(function (q) { return !!q; });
      [[pts.indexOf(real[0]), -1], [pts.indexOf(real[real.length - 1]), 1]].forEach(function (pair) {
        var i0 = pair[0], dir = pair[1];
        if (i0 < 0 || real.length < 6) return;
        var q1 = pts[i0], q2 = pts[i0 + dir * 4];
        if (!q2) return;
        if (Math.abs(q1.y - HZ) < 6) return;             // 지평선에서 시작·종료한 궤적은 그대로
        var ang = Math.atan2(q1.y - q2.y, q1.x - q2.x);
        var ex2 = q1.x + Math.cos(ang) * 12, ey2 = q1.y + Math.sin(ang) * 12;
        g += L(q1.x, q1.y, ex2, ey2, { c: tk.c || C.mut, w: 1.1, d: '1 3' });
      });
      [0.12, 0.3, 0.5, 0.7, 0.88].forEach(function (f) {
        var i = Math.max(1, Math.floor(pts.length * f));
        var a1 = pts[i], b1 = pts[i + 5];
        if (!a1 || !b1) return;
        var ang = Math.atan2(b1.y - a1.y, b1.x - a1.x);
        g += ARR(a1.x - Math.cos(ang) * 4, a1.y - Math.sin(ang) * 4,
          a1.x + Math.cos(ang) * 10, a1.y + Math.sin(ang) * 10, { c: tk.c2 || C.acc2, w: 1.4, h: 5.2 });
      });
      if (tk.name) {
        var mid = pts[Math.floor(pts.length * 0.5)];
        if (mid) g += T(mid.x, mid.y - 9, tk.name, { c: tk.c || C.mut, s: 7.5, w: 700 });
      }
      if (tk.endLabel) {
        var lastQ = null;
        for (var z = pts.length - 1; z >= 0; z--) { if (pts[z]) { lastQ = pts[z]; break; } }
        if (lastQ) g += T(lastQ.x + (tk.endDx || 0), lastQ.y + (tk.endDy || -8), tk.endLabel,
          { c: tk.c2 || C.acc2, s: 7.5, w: 700, a: tk.endAnchor || 'middle' });
      }
    });
    if (o.polaris) {
      var q2 = proj(360, LAT37);
      g += STAR(q2.x, q2.y, 3.8, C.acc);
      g += T(8, 26, '★ 북극성 — 고도 37° (관측 위도와 같음)', { c: C.acc, a: 'start', s: 7.5, w: 700 });
    }
    g += T(8, 12, o.title, { c: C.text, a: 'start', s: 9.5, w: 800 });
    g += T(W - 8, 12, o.note || '', { c: C.acc2, a: 'end', s: 7.5, w: 700 });
    return mini(W, H, o.title + ' 하늘의 별 이동 도해 (위도 37도)', g);
  }
  function figSky4() {
    var panels = [
      { key: 'south', title: '남쪽 하늘 (방위 180°)', az0: 180,
        labels: [['동', -90], ['남', 0], ['서', 90]], note: '동 → 서 (왼 → 오)',
        tracks: [{ ra: 0, dec: 0, c: '#c9d6ef', c2: C.acc2 }, { ra: 0, dec: -22, c: '#8ab6ff', c2: C.acc3 }] },
      { key: 'north', title: '북쪽 하늘 (방위 0°)', az0: 0, polaris: true,
        labels: [['서', -90], ['북', 0], ['동', 90]], note: '북극성 둘레 반시계',
        tracks: [{ ra: 0, dec: 75, c: '#ffd479', c2: C.acc }, { ra: 180, dec: 66, c: '#8ab6ff', c2: C.acc3 }] },
      { key: 'east', title: '동쪽 하늘 (방위 90°)', az0: 90,
        labels: [['북', -90], ['동', 0], ['남', 90]], note: '떠올라 남(오른쪽)으로',
        tracks: [{ ra: 0, dec: 0, c: '#c9d6ef', c2: C.acc2, endLabel: '→ 남쪽 하늘로', endDx: 16, endDy: 2, endAnchor: 'start' }, { ra: 350, dec: -22, c: '#8ab6ff', c2: C.acc3 }] },
      { key: 'west', title: '서쪽 하늘 (방위 270°)', az0: 270,
        labels: [['남', -90], ['서', 0], ['북', 90]], note: '북(오른쪽)으로 지며',
        tracks: [{ ra: 0, dec: 0, c: '#c9d6ef', c2: C.acc2, endLabel: '→ 북쪽 하늘로', endDx: 16, endDy: -8, endAnchor: 'start' }, { ra: 10, dec: -22, c: '#8ab6ff', c2: C.acc3 }] }
    ];
    var cells = panels.map(skyPanel);
    return grid(cells, 'sky-motion',
      '<b>남쪽은 왼쪽(동)에서 오른쪽(서)으로, 북쪽은 북극성 둘레를 반시계로</b> — 모두 지구가 서에서 동으로 자전하기 때문에 생기는 겉보기 운동입니다. ' +
      '동쪽 하늘에서는 별이 지평선에서 떠올라 오른쪽(남쪽)으로 기울며 올라가고, 서쪽 하늘에서는 오른쪽(북쪽)으로 기울며 내려갑니다. ' +
      '화살표는 위도 37°(오산)에서 별의 적경·적위를 방위·고도로 바꿔 계산한 실제 이동 방향입니다.');
  }

  /* ====================================================================
     9. 우주배경복사 — 재결합과 지평선
     ==================================================================== */
  function figCmbRecomb() {
    var W = 320, H = 196;
    var g = '';
    g += T(8, 14, '빅뱅 뒤 우주는 뜨겁고 불투명 → 38만 년에 처음 투명해졌습니다', { c: C.mut, a: 'start', s: 8.5 });
    // 두 구간 상자
    g += BOX(10, 24, 130, 48, { f: 'rgba(255,138,92,.13)', s: 'rgba(255,138,92,.40)' });
    g += T(16, 40, '① 플라스마 우주 (불투명)', { c: C.warm, a: 'start', s: 8.5, w: 700 });
    g += T(16, 54, '자유 전자가 빛을 계속 튕겨', { c: C.mut, a: 'start', s: 7.5 });
    g += T(16, 65, '빛이 곧바로 나아가지 못함', { c: C.mut, a: 'start', s: 7.5 });
    g += BOX(170, 24, 140, 48, { f: 'rgba(126,224,192,.14)', s: 'rgba(126,224,192,.40)' });
    g += T(176, 40, '② 투명해진 우주', { c: C.acc2, a: 'start', s: 8.5, w: 700 });
    g += T(176, 54, '빛이 자유롭게 날아가', { c: C.mut, a: 'start', s: 7.5 });
    g += T(176, 65, '오늘 2.7255 K로 관측', { c: C.mut, a: 'start', s: 7.5 });
    g += ARR(142, 48, 168, 48, { c: C.acc, w: 1.4, h: 5 });
    g += T(155, 88, '재결합 — 38만 년 · z ≈ 1,100 · 약 3,000 K', { c: C.acc, s: 8.5, w: 700 });
    // 온도 곡선
    var x0 = 20, x1 = 306, y0 = 104, y1 = 142;
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    var d = '';
    for (var i = 0; i <= 120; i++) {
      var f = i / 120;
      var temp = 3000 * Math.pow(1 / 1101, f);        // 크기가 1/a 로 늘며 T ∝ 1/a
      var y = y0 + (1 - Math.log(temp / 2.7255) / Math.log(3000 / 2.7255)) * (y1 - y0);
      var x = x0 + f * (x1 - x0);
      d += (i ? 'L' : 'M') + n(x) + ' ' + n(y);
    }
    g += P(d, { c: C.acc3, w: 1.6 });
    g += T(x0 + 3, y0 + 9, '3,000 K', { c: C.acc3, a: 'start', s: 8 });
    g += T(x1 - 2, y1 - 4, '2.7255 K', { c: C.acc3, a: 'end', s: 8, w: 700 });
    g += L(151, 96, 151, y1, { c: 'rgba(255,212,121,.5)', w: 1, d: '2 3' });
    // 시간축
    [[16, '빅뱅'], [70, '3분'], [151, '38만 년'], [222, '1억 년'], [302, '138억 년']].forEach(function (t) {
      g += L(t[0], y1, t[0], y1 + 4, { c: C.line, w: 1 });
      g += T(Math.max(20, Math.min(300, t[0])), y1 + 15, t[1], { c: C.text, s: 8, w: 700 });
    });
    g += T(160, 184, '우주가 식으면서(T ∝ 1/크기) 빛의 파장도 함께 늘어났습니다', { c: C.mut, s: 8 });
    return wrap('cmb-recomb', W, H,
      '우주배경복사가 생긴 순간 도해. 빅뱅 뒤 38만 년, 온도가 약 3000켈빈으로 내려가 전자가 원자핵에 붙자 빛이 처음 자유롭게 날아갔고, 그 빛이 팽창하며 파장이 늘어 오늘 2.7255켈빈의 마이크로파로 온 하늘을 채웁니다.',
      '<b>우주가 처음 투명해진 순간</b> — 재결합 전의 우주는 자유 전자가 빛을 계속 흩뿌리는 안개였습니다. 38만 년(적색편이 z≈1,100)에 전자가 양성자에 붙어 중성 수소가 되자 빛이 곧바로 날아갈 수 있게 되었고, 그 빛이 138억 년 동안 팽창하며 파장이 약 1,100배 늘어 오늘 2.7255 K로 관측됩니다. 이 빛이 오는 마지막 산란면이 우주배경복사의 “지평선”입니다.',
      g);
  }
  /* ====================================================================
     10. CMB 흑체 스펙트럼 — 2.7255 K 과 완벽한 일치
     ==================================================================== */
  function figCmbSpectrum() {
    var W = 320, H = 208, x0 = 44, x1 = 306, y0 = 26, y1 = 148;
    var g = '';
    function planck(mm, Tk) {
      var l = mm * 1e-3, h = 6.62607015e-34, c = 2.99792458e8, k = 1.380649e-23;
      return (2 * h * c * c) / (Math.pow(l, 5) * (Math.exp(h * c / (l * k * Tk)) - 1));
    }
    var Tk = 2.7255, peak = 2.897771955 / Tk;
    var pk = planck(peak, Tk);
    function px(mm) { return x0 + mm / 3 * (x1 - x0); }
    function py(v) { return y1 - v / pk / 1.08 * (y1 - y0); }
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    [0, 1, 2, 3].forEach(function (mm) {
      g += T(px(mm), y1 + 12, mm, { c: C.faint, s: 8.5 });
    });
    g += T((x0 + x1) / 2, 176, '파장 (mm)', { c: C.mut, s: 9 });
    g += T(6, y0 - 8, '복사 세기', { c: C.mut, a: 'start', s: 8.5 });
    var d = '';
    for (var mm = 0.05; mm <= 3; mm += 0.02) {
      d += (d ? 'L' : 'M') + n(px(mm)) + ' ' + n(py(planck(mm, Tk)));
    }
    g += P(d, { c: C.acc, w: 2 });
    g += L(px(peak), y0, px(peak), y1, { c: C.acc2, w: 1, d: '3 3' });
    g += T(px(peak) + 7, y0 + 12, '최대 1.06 mm', { c: C.acc2, a: 'start', s: 8.5, w: 700 });
    g += T(px(peak) + 7, y0 + 23, '= 2.898 mm·K ÷ 2.7255 K', { c: C.mut, a: 'start', s: 7.5 });
    // 측정점 — 곡선 위에 찍습니다(흑체와 10⁻⁴ 까지 일치)
    [0.45, 0.65, 0.85, 1.06, 1.35, 1.7, 2.1, 2.55].forEach(function (mm) {
      g += CIR(px(mm), py(planck(mm, Tk)), 2.4, { f: C.acc2 });
    });
    g += T(8, 190, '● COBE/FIRAS 측정값 — 2.7255 K 흑체곡선과 1만 분의 1까지 일치', { c: C.acc2, a: 'start', s: 8 });
    return wrap('cmb-spectrum', W, H,
      '우주배경복사의 흑체 스펙트럼. 2.7255켈빈 흑체곡선의 최대가 1.06밀리미터에 있고, 측정점이 곡선 위에 정확히 놓입니다.',
      '<b>우주에서 가장 완벽한 흑체</b> — 우주배경복사의 스펙트럼은 2.7255 K 흑체복사와 10⁻⁴ 수준까지 일치합니다(COBE/FIRAS, 1990년). 최대 세기 파장은 빈의 법칙으로 2.898 mm·K ÷ 2.7255 K = 1.06 mm — 전파와 적외선 사이의 마이크로파 영역입니다.',
      g);
  }
  /* ====================================================================
     11. CMB 온도 요동의 음향 피크 — 우주가 평탄하다는 증거
     ==================================================================== */
  function figCmbPeaks() {
    var W = 320, H = 218, x0 = 40, x1 = 306, y0 = 24, y1 = 148;
    var g = '';
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    function px(l) { return x0 + (Math.log10(l) - Math.log10(2)) / (Math.log10(2500) - Math.log10(2)) * (x1 - x0); }
    function py(d) { return y1 - d / 6200 * (y1 - y0); }
    [10, 100, 500, 1000, 2000].forEach(function (l) {
      g += T(px(l), y1 + 12, l, { c: C.faint, s: 8 });
      g += L(px(l), y1, px(l), y1 + 3, { c: C.line, w: 1 });
    });
    [2000, 4000, 6000].forEach(function (d) {
      g += T(x0 - 4, py(d) + 3, d, { c: C.faint, s: 8, a: 'end' });
      g += L(x0, py(d), x1, py(d), { c: 'rgba(255,255,255,.06)', w: 1 });
    });
    g += T((x0 + x1) / 2, 176, '하늘 위 각도의 크기 ℓ (클수록 작은 각)', { c: C.mut, s: 9 });
    g += T(6, y0 - 8, '온도 요동 (µK²)', { c: C.mut, a: 'start', s: 8.5 });
    var d = '';
    for (var l = 2; l <= 2500; l += 4) {
      function bump(c, w, a) { return a * Math.exp(-Math.pow((l - c) / w, 2)); }
      var v = 2400 + bump(2, 220, -2200) + bump(220, 95, 3400) + bump(540, 110, 500) +
        bump(810, 130, 400) + bump(1120, 160, 200) + bump(1420, 190, 120);
      v *= (1 - 0.25 * Math.exp(-Math.pow((l - 60) / 90, 2))) * (1 / (1 + Math.pow(l / 1400, 2)));
      if (v < 0) v = 0;
      d += (d ? 'L' : 'M') + n(px(l)) + ' ' + n(py(v));
    }
    g += P(d, { c: C.acc, w: 1.8 });
    g += CIR(px(220), py(5745), 2.8, { f: C.acc2 });
    g += T(px(220) + 6, py(5745) - 6, '1. 제1피크 ℓ≈220', { c: C.acc2, a: 'start', s: 7.5, w: 700 });
    g += CIR(px(540), py(2500), 2.4, { f: C.acc2 });
    g += CIR(px(810), py(2450), 2.4, { f: C.acc2 });
    g += T(px(810) + 5, py(2450) - 8, '2·3 피크', { c: C.acc2, a: 'start', s: 7.5, w: 700 });
    g += L(px(180), y0, px(180), y1, { c: C.acc3, w: 1, d: '3 3' });
    g += T(px(180), y0 - 8, '≈1°', { c: C.acc3, s: 8.5, w: 700 });
    g += T(8, 196, '첫 피크가 하늘의 약 1°(ℓ≈220) → 우주 공간이 평탄(곡률 0)', { c: C.mut, a: 'start', s: 8 });
    g += T(8, 208, '2·3 피크의 높이비 → 보통 물질과 암흑물질의 비', { c: C.mut, a: 'start', s: 8 });
    return wrap('cmb-peaks', W, H,
      '우주배경복사의 온도 요동 파워 스펙트럼. 첫 번째 음향 피크가 다중극 220 근처, 하늘의 약 1도 각도에 있습니다.',
      '<b>우주의 모양을 재는 자</b> — 재결합 당시 물질과 빛이 함께 만든 음파가 남긴 요동의 세기 분포입니다. 첫 피크가 하늘의 약 1°(ℓ≈220)에 있다는 것은, 그 음파가 지나온 우주 공간이 평탄(곡률 0)하다는 뜻입니다. 둘째·셋째 피크의 높이비는 보통 물질과 암흑물질의 비를 알려 줍니다.',
      g);
  }
  /* ====================================================================
     12. 우주 거리 사다리
     ==================================================================== */
  function figLadder() {
    var W = 320, H = 210;
    var g = '';
    var rows = [
      ['연주시차', '1 pc ~ 10 kpc', '가이아 위성', 0.22],
      ['세페이드 변광성', '1 kpc ~ 40 Mpc', '주기-광도 관계', 0.40],
      ['Ia형 초신성', '10 Mpc ~ 1 Gpc', '같은 밝기의 폭발', 0.58],
      ['적색편이 + H₀', '1 Gpc ~ 우주 끝', '우주 팽창', 0.76]
    ];
    g += L(24, 186, 300, 186, { c: C.grid, w: 1 });
    rows.forEach(function (r, i) {
      var y = 40 + i * 38;
      var w = 40 + i * 26;
      g += '<rect x="' + (24 + i * 12) + '" y="' + y + '" width="' + w + '" height="20" rx="4" fill="' +
        (i % 2 ? 'rgba(126,224,192,.18)' : 'rgba(255,212,121,.18)') + '" stroke="' +
        (i % 2 ? 'rgba(126,224,192,.5)' : 'rgba(255,212,121,.5)') + '"/>';
      g += T(28 + i * 12, y + 14, (i + 1) + '. ' + r[0], { c: C.text, a: 'start', s: 9, w: 700 });
      g += T(30 + i * 12 + w, y + 14, r[1], { c: C.mut, a: 'start', s: 8 });
      g += T(26 + i * 12, y - 4, r[2], { c: C.faint, a: 'start', s: 7.5 });
    });
    g += ARR(28, 178, 296, 178, { c: C.acc3, w: 1.2, h: 5 });
    g += T(160, 200, '아래 칸은 위 칸에서 잰 거리를 기준으로 삼습니다 — 사다리를 오르듯 먼 우주로', { c: C.mut, s: 8 });
    return wrap('ladder', W, H,
      '우주 거리 사다리 도해. 연주시차, 세페이드 변광성, Ia형 초신성, 적색편이 순으로 더 먼 거리를 재며 각 단계가 다음 단계의 기준이 됩니다.',
      '<b>한 자로는 우주를 다 잴 수 없습니다</b> — 연주시차는 가까운 별까지, 세페이드는 그보다 먼 은하까지, Ia형 초신성은 수십억 광년까지 잽니다. 각 단계는 앞 단계로 보정한 “표준 광원”을 디딤돌로 삼습니다.',
      g);
  }

  /* ====================================================================
     13. 태양 흑점 주기 — 11년 활동과 극소기
     ==================================================================== */
  function figSunspot() {
    var W = 320, H = 178, x0 = 44, x1 = 306, y0 = 26, y1 = 142;
    var g = '';
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    function px(yr) { return x0 + (yr - 1975) / (2026 - 1975) * (x1 - x0); }
    function py(v) { return y1 - v / 260 * (y1 - y0); }
    [1980, 1990, 2000, 2010, 2020].forEach(function (yr) {
      g += T(px(yr), y1 + 11, yr, { c: C.faint, s: 8 });
      g += L(px(yr), y1, px(yr), y1 + 3, { c: C.line, w: 1 });
    });
    g += T(4, y0 - 9, '흑점 상대수 (연평균)', { c: C.mut, a: 'start', s: 8.5 });
    // 실제 태양 활동 주기의 모양(근사) — 주기 약 11년, 24-25주기 최대는 낮았습니다
    var d = '', v;
    for (var yr = 1975; yr <= 2026; yr += 0.25) {
      v = 150 * Math.pow(Math.max(0, Math.sin((yr - 1976.0) / 11.0 * Math.PI)), 2) + 6;
      if (yr > 2008 && yr < 2020) v *= 0.72;        // 24주기(극소기)
      d += (d ? 'L' : 'M') + n(px(yr)) + ' ' + n(py(v));
    }
    g += P(d, { c: C.acc, w: 1.6 });
    [[1989, '22주기'], [2000, '23주기'], [2013, '24주기'], [2024, '25주기']].forEach(function (p) {
      g += CIR(px(p[0]), py(150 * Math.pow(Math.max(0, Math.sin((p[0] - 1976.0) / 11.0 * Math.PI)), 2) * (p[0] > 2008 && p[0] < 2020 ? 0.72 : 1) + 6), 2.4, { f: C.acc2 });
      g += T(px(p[0]), py(150 * Math.pow(Math.max(0, Math.sin((p[0] - 1976.0) / 11.0 * Math.PI)), 2) * (p[0] > 2008 && p[0] < 2020 ? 0.72 : 1) + 6) - 7, p[1], { c: C.acc2, s: 7.5 });
    });
    g += T(160, 168, '흑점 수는 약 11년 주기로 늘고 줄며, 극소기에는 거의 사라집니다 (모양은 개략도)', { c: C.mut, s: 8 });
    return wrap('sunspot', W, H,
      '태양 흑점 수의 11년 주기 도해. 흑점 수가 늘었다 줄었다를 반복하고 극소기에는 거의 사라집니다.',
      '<b>태양은 일정하지 않습니다</b> — 흑점 수는 약 11년 주기로 늘고 줄며, 두 극소기를 거치면 자기장 극성이 뒤바뀝니다(22년 헤일 주기). 흑점이 많은 극대기에는 플레어·코로나 질량 방출이 잦아 오로라와 통신 장애가 늘어납니다. 흑점은 주변보다 약 1,500 K 낮아 어둡게 보이는 영역입니다.',
      g);
  }

  /* ====================================================================
     14. 중력렌즈 — 은하단이 만드는 확대 거울
     ==================================================================== */
  function figGravLens() {
    var W = 320, H = 186;
    var g = '';
    // 은하단(앞)
    g += CIR(160, 96, 26, { f: 'rgba(255,212,121,.12)', s: 'rgba(255,212,121,.4)', w: 1.2 });
    for (var i = 0; i < 9; i++) {
      var a = i / 9 * Math.PI * 2, rr = 8 + (i % 3) * 6;
      g += CIR(160 + Math.cos(a) * rr, 96 + Math.sin(a) * rr * 0.8, 2.6, { f: 'rgba(255,212,121,.55)' });
    }
    g += T(160, 136, '앞쪽 은하단(질량)', { c: C.acc, s: 8.5, w: 700 });
    // 먼 은하
    g += '<ellipse cx="288" cy="46" rx="9" ry="3" fill="rgba(138,182,255,.55)"/>';
    g += T(288, 34, '먼 은하', { c: C.acc3, s: 8 });
    // 휘어진 빛
    g += P('M288 46Q210 60 174 86', { c: 'rgba(138,182,255,.5)', w: 1.2, d: '3 3' });
    g += P('M288 46Q236 46 186 96', { c: 'rgba(138,182,255,.5)', w: 1.2, d: '3 3' });
    g += P('M288 46Q212 34 150 88', { c: 'rgba(138,182,255,.5)', w: 1.2, d: '3 3' });
    // 관측자
    g += CIR(28, 96, 7, { f: C.acc2 });
    g += T(28, 114, '지구', { c: C.acc2, s: 8.5 });
    g += ARR(36, 96, 130, 96, { c: 'rgba(126,224,192,.5)', w: 1.1 });
    // 휘어진 상
    g += P('M110 40A62 62 0 0 1 196 30', { c: C.warm, w: 1.6 });
    g += P('M116 150A62 62 0 0 0 200 152', { c: C.warm, w: 1.6 });
    g += T(120, 24, '휘어진 상(호)', { c: C.warm, a: 'start', s: 8 });
    g += T(160, 176, '은하단 질량이 시공간을 휘게 해 빛이 굽습니다 — 질량을 재는 방법', { c: C.mut, s: 8 });
    return wrap('gravlens', W, H,
      '중력렌즈 도해. 앞쪽 은하단의 질량이 시공간을 휘게 해 뒤쪽 은하의 빛이 굽어 호 모양의 상으로 보입니다.',
      '<b>질량이 만드는 거울</b> — 은하단처럼 큰 질량은 시공간을 휘게 하고, 그 뒤에서 오는 빛의 경로도 휩니다. 그래서 같은 은하의 상이 여러 개 또는 호 모양으로 보입니다(중력렌즈). 휘는 정도로 은하단의 질량을 재면, 보이는 별·가스보다 훨씬 큰 질량이 필요해 암흑물질의 증거가 됩니다.',
      g);
  }

  /* ====================================================================
     15. 성단의 색등급도 — 전향점이 나이를 말한다
     ==================================================================== */
  function figClusterCMD() {
    var W = 320, H = 212;
    var g = '';
    /* 한 패널: 색(오른쪽이 붉음)·등급(위가 밝음) 축과 주계열 + 적색거성 가지 */
    function panel(x0, y0, w, h, toY, title, age, col) {
      var s = '';
      var x1 = x0 + w, y1 = y0 + h;
      s += L(x0, y1, x1, y1, { c: C.line, w: 1 });
      s += L(x0, y0, x0, y1, { c: C.line, w: 1 });
      s += T(x0 + 2, y0 - 6, '밝음', { c: C.faint, s: 7.5, a: 'start' });
      s += T(x0 + 2, y1 + 9, '어두움', { c: C.faint, s: 7.5, a: 'start' });
      s += T(x0 + w / 2, y1 + 18, '색: 뜨거움 → 차가움', { c: C.faint, s: 7.5 });
      s += T(x0 + w / 2, y0 - 6, title, { c: C.text, s: 9, w: 700 });
      s += T(x0 + w / 2, y0 + 5, age, { c: col, s: 8, w: 700 });
      // 주계열 — 오른쪽 아래(어둡고 차가움)에서 전향점까지
      var ms = '', i, t, x, y, r;
      for (i = 0; i <= 18; i++) {
        t = i / 18;
        x = x0 + w * (0.90 - 0.58 * t);
        y = y1 - 2 - (y1 - 2 - toY) * Math.pow(t, 0.82);
        ms += (i ? 'L' : 'M') + n(x) + ' ' + n(y);
        r = 1.1 + 1.7 * Math.pow(t, 2.2);
        s += CIR(x, y, r, { f: col });
      }
      s += P(ms, { c: col, w: 1, });
      // 적색거성 가지 — 전향점에서 오른쪽 위로
      var gb = 'M' + n(x0 + w * 0.32) + ' ' + n(toY), j;
      var bx = x0 + w * 0.32, by = toY;
      for (j = 1; j <= 10; j++) {
        bx = x0 + w * (0.32 + 0.46 * j / 10);
        by = toY - 26 * Math.pow(j / 10, 0.72);
        gb += 'L' + n(bx) + ' ' + n(by);
        s += CIR(bx, by, 1.4 + 1.2 * (j / 10), { f: C.warm });
      }
      s += P(gb, { c: C.warm, w: 1, d: '3 3' });
      // 전향점 표시
      s += CIR(x0 + w * 0.32, toY, 4.6, { s: C.acc2, w: 1.4 });
      s += L(x0 + w * 0.32, toY, x0 + w * 0.32 - 22, toY - 16, { c: C.acc2, w: 1 });
      s += T(x0 + w * 0.30, toY - 20, '전향점', { c: C.acc2, s: 8, w: 800, a: 'end' });
      s += T(x0 + w * 0.62, y1 - 12, '주계열', { c: col, s: 7.5, w: 600 });
      return s;
    }
    g += panel(12, 20, 138, 130, 52, '산개성단', '약 1억 년', C.acc3);
    g += panel(170, 20, 138, 130, 96, '구상성단', '약 120억 년', C.acc);
    // 범례 — 패널 안에 넣으면 제목과 겹쳐서 아래에 한 줄로
    g += CIR(46, 178, 3.6, { s: C.acc2, w: 1.3 });
    g += T(54, 181, '전향점', { c: C.acc2, s: 8, a: 'start', w: 700 });
    g += CIR(112, 178, 3.2, { f: C.acc3 });
    g += T(120, 181, '주계열', { c: C.acc3, s: 8, a: 'start', w: 700 });
    g += CIR(170, 178, 3.2, { f: C.warm });
    g += T(178, 181, '적색거성 가지', { c: C.warm, s: 8, a: 'start', w: 700 });
    g += T(160, 196, '전향점이 아래(어둡고 차가움)로 내려갈수록 늙은 성단', { c: C.mut, s: 8 });
    g += T(160, 207, '같은 나이의 별을 모아 두어 나이를 읽습니다', { c: C.mut, s: 8 });
    return wrap('cluster-cmd', W, H,
      ' 산개성단과 구상성단의 색등급도 도해. 주계열이 끊기는 전향점이 산개성단은 왼쪽 위(밝고 뜨거움)에, 구상성단은 오른쪽 아래(어둡고 차가움)에 있어 구상성단이 훨씬 늙었음을 보여 줍니다.',
      '<b>전향점이 우주의 시계</b> — 같은 성단의 별은 나이·조성·거리가 같고 질량만 다릅니다. 질량이 큰 별부터 빨리 진화해 주계열을 떠나므로, 주계열이 끊기는 전향점의 위치가 곧 성단의 나이입니다. 산개성단(약 1억 년)은 전향점이 밝고 푸른 쪽에, 구상성단(약 120억 년)은 어둡고 붉은 쪽에 있습니다. 적색거성 가지가 길게 뻗은 것도 늙은 성단의 특징입니다.',
      g);
  }

  /* ====================================================================
     16. 태양계 소천체 — 소행성대·카이퍼벨트와 혜성의 두 꼬리
     ==================================================================== */
  function figSmallBodies() {
    var W = 320, H = 230;
    var g = '';
    // ---- 위: 거리 축(로그) 위의 소천체 띠 ----
    var x0 = 14, x1 = 306, yb = 54;
    var lo = Math.log10(0.3), hi = Math.log10(120);
    function px(au) { return x0 + (Math.log10(au) - lo) / (hi - lo) * (x1 - x0); }
    g += L(x0, yb, x1, yb, { c: C.line, w: 1 });
    g += T(x0, yb + 15, '0.3 AU', { c: C.faint, s: 7, a: 'start' });
    g += T(px(5.2), yb + 15, '5', { c: C.faint, s: 7 });
    g += T(px(30), yb + 15, '30', { c: C.faint, s: 7 });
    g += T(x1, yb + 15, '100 AU', { c: C.faint, s: 7, a: 'end' });
    // 소행성대 띠 (2.1~3.3 AU)
    g += '<rect x="' + n(px(2.1)) + '" y="' + (yb - 12) + '" width="' + n(px(3.3) - px(2.1)) + '" height="24" rx="3" fill="rgba(255,212,121,.20)" stroke="rgba(255,212,121,.55)"/>';
    g += T(px(2.6), yb - 17, '소행성대', { c: C.acc, s: 8, w: 700 });
    // 카이퍼벨트 띠 (30~50 AU)
    g += '<rect x="' + n(px(30)) + '" y="' + (yb - 12) + '" width="' + n(px(50) - px(30)) + '" height="24" rx="3" fill="rgba(138,182,255,.18)" stroke="rgba(138,182,255,.55)"/>';
    g += T(px(39), yb - 17, '카이퍼벨트', { c: C.acc3, s: 8, w: 700 });
    // 행성 표시 — 이름표는 두 줄로 엇갈려 놓아 로그 축에서도 겹치지 않게
    [[0.39, '수'], [0.72, '금'], [1, '지'], [1.52, '화'], [5.2, '목'], [9.5, '토'], [19.2, '천'], [30.1, '해']].forEach(function (p, i) {
      var x = px(p[0]);
      g += CIR(x, yb, 2.2, { f: i < 4 ? '#ff9a7a' : '#9fc4ff' });
      g += T(x, yb + 26 + (i % 2) * 9, p[1], { c: C.mut, s: 7 });
    });
    // 오르트 구름 화살표
    g += ARR(x1 - 40, yb - 30, x1 - 4, yb - 30, { c: C.faint, w: 1 });
    g += T(x1 - 6, yb - 35, '오르트 구름 (2,000 AU~)', { c: C.faint, s: 7, a: 'end' });
    g += T(x0 + 2, yb - 30, '안쪽', { c: C.faint, s: 7, a: 'start' });

    // ---- 아래: 혜성의 핵·코마·두 꼬리 ----
    var sy = 118;
    g += CIR(24, sy, 7, { f: C.acc });
    g += T(24, sy + 17, '태양', { c: C.acc, s: 8, w: 700 });
    g += L(34, sy, 94, sy, { c: 'rgba(255,212,121,.35)', w: 1, d: '3 4' });
    g += CIR(102, sy, 3.4, { f: C.white });
    g += CIR(102, sy, 9, { f: 'rgba(200,235,255,.20)', s: 'rgba(200,235,255,.45)' });
    g += T(88, sy + 17, '핵 · 코마', { c: C.text, s: 7.5, w: 600, a: 'middle' });
    // 이온 꼬리 — 태양 반대 방향으로 곧게
    g += P('M106 ' + sy + 'L276 ' + (sy - 26), { c: C.acc3, w: 2.4 });
    g += P('M106 ' + sy + 'L268 ' + (sy - 17), { c: 'rgba(138,182,255,.55)', w: 1.4 });
    // 먼지 꼬리 — 궤도 뒤쪽으로 휘어짐
    g += P('M106 ' + sy + 'Q174 ' + (sy + 6) + ' 246 ' + (sy + 30), { c: C.warm, w: 2.2 });
    g += P('M106 ' + sy + 'Q170 ' + (sy + 13) + ' 238 ' + (sy + 38), { c: 'rgba(255,138,92,.45)', w: 1.4 });
    // 범례
    function legend(y, color, text) {
      return L(14, y, 34, y, { c: color, w: 2.4 }) + T(40, y + 3, text, { c: C.mut, s: 8, a: 'start' });
    }
    g += legend(196, C.acc3, '이온 꼬리 — 태양 반대 방향으로 곧게');
    g += legend(210, C.warm, '먼지 꼬리 — 궤도 뒤쪽으로 휘어짐');
    g += T(14, 224, '두 꼬리는 같은 핵에서 나오지만 서로 다른 방향을 가리킵니다', { c: C.mut, s: 8, a: 'start' });
    return wrap('small-bodies', W, H,
      '태양계 소천체 분포와 혜성 꼬리 구조 도해. 화성과 목성 사이 소행성대, 해왕성 밖 카이퍼벨트, 그 너머 오르트 구름이 있고, 혜성은 태양 반대 방향의 곧은 이온 꼬리와 궤도 뒤로 휜 먼지 꼬리를 함께 만듭니다.',
      '<b>두 꼬리는 같은 곳에서 나와 다른 곳을 가리킵니다</b> — 이온 꼬리는 태양풍에 실려 태양 반대쪽으로 곧게, 먼지 꼬리는 복사압에 밀리며 궤도 뒤쪽으로 휩니다. 소행성대(2.1~3.3 AU)와 카이퍼벨트(30~50 AU)는 태양계 형성 때 남은 잔해로, 행성이 잃어버린 45억 년 전 기록을 간직한 화석입니다.',
      g);
  }

  /* ====================================================================
     17. 쌍성 — 식쌍성 광도곡선과 분광쌍성 시선속도 곡선
     ==================================================================== */
  function figBinary() {
    var W = 320, H = 262;
    var g = '';
    /* 위: 식쌍성 광도곡선 (위가 밝음) */
    var x0 = 22, x1 = 300, y0 = 32, y1 = 104;
    g += T(W / 2, 14, '식쌍성 광도곡선 — 주기마다 깊이가 다른 두 극소', { c: C.text, s: 9.5, w: 700 });
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    g += T(x0 + 3, y0 + 3, '밝음', { c: C.faint, s: 7.5, a: 'start' });
    g += T(x0 + 3, y1 - 3, '어두움', { c: C.faint, s: 7.5, a: 'start' });
    var d = '', i, ph, v;
    for (i = 0; i <= 160; i++) {
      ph = i / 160;
      v = 0.05;
      var d1 = Math.exp(-Math.pow((ph - 0.25) / 0.024, 2));   // 주극소(깊음)
      var d2 = Math.exp(-Math.pow((ph - 0.75) / 0.024, 2));   // 부극소(얕음)
      v += 0.66 * d1 + 0.13 * d2;
      d += (i ? 'L' : 'M') + n(x0 + 6 + ph * (x1 - x0 - 12)) + ' ' + n(y0 + 4 + v * (y1 - y0 - 12));
    }
    g += P(d, { c: C.acc, w: 1.7 });
    g += T(x0 + (x1 - x0) * 0.30 + 34, y1 - 8, '주극소(깊음)', { c: C.acc, s: 8, w: 700 });
    g += T(x0 + (x1 - x0) * 0.75 + 36, y1 - 8, '부극소(얕음)', { c: C.acc2, s: 8, w: 700, a: 'end' });
    g += T(x0 + (x1 - x0) * 0.52, y1 + 13, '1 주기 (알골 2.87일)', { c: C.faint, s: 7.5 });

    /* 아래: 분광쌍성 시선속도 곡선 (두 별이 반대 위상) */
    var X0 = 22, X1 = 300, Y0 = 148, Y1 = 220, yc = (Y0 + Y1) / 2;
    g += T(W / 2, 132, '분광쌍성 시선속도 — 두 별이 반대로 흔들립니다', { c: C.text, s: 9.5, w: 700 });
    g += L(X0, Y1, X1, Y1, { c: C.line, w: 1 });
    g += L(X0, yc, X1, yc, { c: C.grid, w: 1, d: '3 4' });
    g += T(X0 + 3, Y0 + 3, '다가옴(+)', { c: C.faint, s: 7.5, a: 'start' });
    g += T(X0 + 3, Y1 - 3, '멀어짐(−)', { c: C.faint, s: 7.5, a: 'start' });
    var r1 = '', r2 = '', j, t;
    for (j = 0; j <= 120; j++) {
      t = j / 120;
      var xx = X0 + 8 + t * (X1 - X0 - 16);
      r1 += (j ? 'L' : 'M') + n(xx) + ' ' + n(yc - Math.sin(2 * Math.PI * t) * 28);
      r2 += (j ? 'L' : 'M') + n(xx) + ' ' + n(yc + Math.sin(2 * Math.PI * t) * 14);   // 질량비 2:1
    }
    g += P(r1, { c: C.acc3, w: 1.8 });
    g += P(r2, { c: C.acc2, w: 1.8, d: '4 3' });
    g += T(X1 - 4, Y0 + 14, '별 1 (K₁)', { c: C.acc3, s: 8, w: 700, a: 'end' });
    g += T(X1 - 4, Y1 - 4, '별 2 (K₂)', { c: C.acc2, s: 8, w: 700, a: 'end' });
    // 진폭 표시
    g += L(X0 + 38, yc - 28, X0 + 38, yc, { c: C.acc3, w: 1, d: '2 3' });
    g += T(X0 + 33, yc - 13, 'K₁', { c: C.acc3, s: 8, w: 700, a: 'end' });
    g += L(X0 + 62, yc, X0 + 62, yc + 14, { c: C.acc2, w: 1, d: '2 3' });
    g += T(X0 + 67, yc + 12, 'K₂', { c: C.acc2, s: 8, w: 700, a: 'start' });

    g += T(W / 2, 238, '주극소·부극소 깊이 차 = 두 별의 표면 온도 차', { c: C.mut, s: 7.8 });
    g += T(W / 2, 250, 'K₁/K₂ = 질량비 · M₁+M₂ = a³/P² → 질량을 직접 잽니다', { c: C.acc, s: 7.8, w: 700 });
    return wrap('binary', W, H,
      '식쌍성 광도곡선과 분광쌍성 시선속도 곡선 도해. 광도곡선에는 깊이가 다른 두 극소가 주기마다 나타나고, 두 별의 시선속도 곡선은 서로 반대 위상으로 움직여 속도 진폭비가 질량비를 줍니다.',
      '<b>쌍성은 별의 질량을 직접 재는 저울</b> — 식쌍성의 광도곡선에서 궤도 경사와 반지름 비를, 분광쌍성의 도플러 이동에서 속도 진폭비(질량비)를 읽습니다. 두 방법을 함께 쓰는 분광식쌍성은 질량·반지름·광도를 모두 정확히 주어, 별의 진화 모형을 세우는 기준이 됩니다.',
      g);
  }

  /* ====================================================================
     v3.3 심화 도해 (1/2) — 별의 핵융합 · 우주론 · 블랙홀 · 중성자별 · 급팽창 · 중력렌즈
     ==================================================================== */

  /* ---------------------------------------------------------------- 17. 양파껍질 연소 구조 */
  function figOnionShell() {
    var W = 320, H = 310;
    var g = '';
    var rows = [
      { y: 32, h: 20, n: '불연소 수소 외피', t: '—', d: '수축하며 가열', f: 'rgba(255,212,121,.045)', s: 'rgba(255,212,121,.20)', c: C.faint, sz: 7.2 },
      { y: 52, h: 66, n: 'H 껍질  →  He', t: '4×10⁷ K', d: '700만 년', f: 'rgba(255,212,121,.15)', s: 'rgba(255,212,121,.55)', c: C.acc },
      { y: 118, h: 32, n: 'He 껍질  →  C, O', t: '2×10⁸ K', d: '50만 년', f: 'rgba(255,138,92,.16)', s: 'rgba(255,138,92,.55)', c: C.warm },
      { y: 150, h: 28, n: 'C 껍질  →  Ne, Mg', t: '8×10⁸ K', d: '600년', f: 'rgba(126,224,192,.15)', s: 'rgba(126,224,192,.50)', c: C.acc2 },
      { y: 178, h: 28, n: 'Ne 껍질  →  O, Mg', t: '1.6×10⁹ K', d: '1년', f: 'rgba(138,182,255,.14)', s: 'rgba(138,182,255,.48)', c: C.acc3 },
      { y: 206, h: 28, n: 'O 껍질  →  Si, S', t: '2×10⁹ K', d: '6개월', f: 'rgba(183,156,255,.14)', s: 'rgba(183,156,255,.48)', c: '#b79cff' },
      { y: 234, h: 28, n: 'Si 껍질  →  Fe', t: '3×10⁹ K', d: '1일', f: 'rgba(233,238,248,.10)', s: 'rgba(233,238,248,.42)', c: C.white },
      { y: 262, h: 30, n: '철 핵 (Fe-56)', t: '4×10⁹ K', d: '0.25초 뒤 붕괴', f: 'rgba(255,138,92,.30)', s: 'rgba(255,138,92,.85)', c: C.warm }
    ];
    g += T(160, 13, '25 태양질량 별의 심장 — 껍질이 겹겹이 타는 구조', { c: C.text, s: 9.5, w: 700 });
    g += T(18, 27, '층 (바깥 → 중심)', { c: C.faint, s: 7.2, a: 'start' });
    g += T(196, 27, '중심 온도', { c: C.faint, s: 7.2 });
    g += T(300, 27, '지속 시간', { c: C.faint, s: 7.2, a: 'end' });
    rows.forEach(function (r, i) {
      g += '<rect x="14" y="' + r.y + '" width="292" height="' + r.h + '" rx="4" fill="' + r.f + '" stroke="' + r.s + '" stroke-width="1"/>';
      var cy = r.y + r.h / 2 + 2.6;
      g += T(22, cy, r.n, { c: r.c, s: r.sz || 8.2, w: 700, a: 'start' });
      g += T(196, cy, r.t, { c: r.c, s: 8.2 });
      g += T(300, cy, r.d, { c: C.mut, s: 7.6, a: 'end' });
      if (i === 0) {
        g += T(168, cy, '↓ 중력 수축', { c: C.faint, s: 7, a: 'start' });
      }
      if (i === 1) {
        g += T(22, cy + 16, '수소 → 헬륨, 가장 오래가는 단계', { c: C.faint, s: 7, a: 'start' });
      }
    });
    // 코어 붕괴 안내
    g += T(160, 303, '철 핵이 1.44 M☉을 넘으면 전자 축퇴압도 버티지 못하고 무너집니다 → 초신성', { c: C.mut, s: 7.2 });
    return wrap('onion-shell', W, H,
      '거대 질량 별의 양파 껍질 연소 구조. 바깥의 수소 껍질부터 중심의 철 핵까지, 각 층이 타는 온도와 지속 시간을 나타낸 표형 도해입니다.',
      '<b>별은 껍질을 갈아 가며 탑니다</b> — 중심에 무거운 재가 쌓일수록 더 높은 온도가 필요하고, 연소 시간은 급격히 짧아집니다. 25 태양질량 별은 수소에 700만 년을 쓰지만 규소는 하루 만에 태우고, 철 핵이 만들어지는 순간 핵융합이 멈춥니다. 두께는 개념을 보여 주기 위한 것으로 실제 반지름 비율과 다릅니다.',
      g);
  }

  /* ---------------------------------------------------------------- 18. 핵자당 결합에너지 곡선 */
  function figBindingEnergy() {
    var W = 320, H = 232;
    var pts = [[1, 0], [2, 1.112], [3, 2.573], [4, 7.074], [6, 5.332], [7, 5.606], [9, 6.463],
      [10, 6.475], [11, 6.927], [12, 7.680], [14, 7.476], [16, 7.976], [20, 8.032], [24, 8.261],
      [28, 8.448], [32, 8.493], [40, 8.551], [48, 8.667], [56, 8.790], [62, 8.795], [70, 8.700],
      [84, 8.717], [98, 8.630], [120, 8.500], [140, 8.350], [160, 8.200], [180, 8.000],
      [208, 7.870], [238, 7.570], [260, 7.500]];
    function bA(A) {
      if (A <= 1) return 0;
      for (var i = 1; i < pts.length; i++) {
        if (A <= pts[i][0]) {
          var a0 = pts[i - 1][0], a1 = pts[i][0], v0 = pts[i - 1][1], v1 = pts[i][1];
          return v0 + (v1 - v0) * (A - a0) / (a1 - a0);
        }
      }
      return pts[pts.length - 1][1];
    }
    var x0 = 40, x1 = 302, y0 = 40, y1 = 176;
    function sx(A) { return x0 + (x1 - x0) * Math.pow(A / 260, 0.55); }
    function sy(v) { return y1 - (v / 9.6) * (y1 - y0); }
    var g = '';
    g += T(160, 13, '핵자당 결합에너지 — 철에서 정점, 그 뒤는 쪼개야 에너지', { c: C.text, s: 9.5, w: 700 });
    // 눈금
    [2, 4, 6, 8].forEach(function (v) {
      g += L(x0, sy(v), x1, sy(v), { c: C.grid, w: 1 });
      g += T(x0 - 4, sy(v) + 3, String(v), { c: C.faint, s: 7, a: 'end' });
    });
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    // 곡선
    var d = '', i, A, v, first = true;
    for (i = 0; i <= 340; i++) {
      A = 1 + 259 * Math.pow(i / 340, 1 / 0.55);
      v = bA(A);
      d += (first ? 'M' : 'L') + n(sx(A)) + ' ' + n(sy(v));
      first = false;
    }
    g += P(d + 'L' + n(sx(260)) + ' ' + n(y1) + 'L' + n(sx(1)) + ' ' + n(y1) + 'Z', { f: 'rgba(255,212,121,.07)' });
    g += P(d, { c: C.acc, w: 2 });
    // 정점 표시
    var fx = sx(56), fy = sy(8.790);
    g += L(fx, fy, fx, y1, { c: 'rgba(255,138,92,.55)', w: 1.1, d: '3 3' });
    g += CIR(fx, fy, 3.4, { f: C.warm });
    g += T(fx + 6, fy - 8, 'Fe-56 8.79 MeV', { c: C.warm, s: 8, w: 700, a: 'start' });
    g += T(fx + 6, fy + 12, 'Ni-62 8.795 (거의 같음)', { c: C.faint, s: 6.8, a: 'start' });
    // 주요 핵
    [[4, 'He-4', 0, -3, 19], [12, 'C-12', 1, 2, 20], [16, 'O-16', 1, 8, -12], [238, 'U-238', 0, 0, -10]].forEach(function (b) {
      var bx = sx(b[0]), by = sy(bA(b[0]));
      g += CIR(bx, by, 2.6, { f: C.acc2 });
      g += T(bx + b[3], by + b[4], b[1], { c: C.acc2, s: 7.2, a: b[2] ? 'start' : 'end' });
    });
    // 좌우 안내
    g += T(44, 50, '융합하면 에너지 ↑', { c: C.acc2, s: 7.4, w: 700, a: 'start' });
    g += ARR(250, 96, 190, 78, { c: C.acc3, w: 1.2, h: 4.5 });
    g += T(254, 92, '분열 → 에너지', { c: C.acc3, s: 7.6, w: 700, a: 'start' });
    g += T(160, 190, '질량수 A (수소 1 → 우라늄 238)', { c: C.faint, s: 7.4 });
    g += T(15, 112, 'B/A (MeV)', { c: C.faint, s: 7, r: -90 });
    g += T(160, 208, '철보다 무거운 핵은 융합해도 에너지가 나오지 않습니다 — 그래서 별은 철에서 멈춥니다', { c: C.mut, s: 7.4 });
    g += T(160, 220, '철보다 무거운 원소는 중성자 포획(r-과정)과 베타 붕괴로 만들어집니다', { c: C.acc, s: 7.4, w: 700 });
    return wrap('binding-energy', W, H,
      '핵자당 결합에너지 곡선. 질량수 56 근처에서 최대이고, 왼쪽은 융합, 오른쪽은 분열로 에너지를 냅니다.',
      '<b>핵의 주기율표에서 가장 단단한 곳</b> — 핵자당 결합에너지는 철-56(8.79 MeV)과 니켈-62(8.795 MeV) 근처에서 최대입니다. 가벼운 핵은 융합할수록, 무거운 핵은 쪼갤수록 에너지를 내지만, 철 핵은 어느 쪽으로도 에너지를 내지 않아 별의 핵융합이 여기서 멈춥니다.',
      g);
  }

  /* ---------------------------------------------------------------- 19. 우주 에너지 구성비 */
  function figCosmicBudget() {
    var W = 320, H = 200;
    var cx = 92, cy = 100, r = 62, sw = 26;
    var circ = 2 * Math.PI * r;
    var segs = [
      { v: 68.5, c: 'var(--accent-3, #8ab6ff)', t: '암흑에너지' },
      { v: 26.5, c: 'var(--accent-2, #7ee0c0)', t: '암흑물질' },
      { v: 4.9, c: 'var(--accent, #ffd479)', t: '보통물질' }
    ];
    var g = '';
    g += T(160, 13, '우주의 에너지 수지 — 보이는 것은 5%뿐', { c: C.text, s: 9.5, w: 700 });
    var off = 0;
    segs.forEach(function (s) {
      var len = circ * s.v / 100;
      g += '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="' + s.c + '" stroke-width="' + sw +
        '" stroke-dasharray="' + n(len - 2) + ' ' + n(circ - len + 2) + '" stroke-dashoffset="' + n(-off) +
        '" transform="rotate(-90 ' + cx + ' ' + cy + ')"/>';
      off += len;
    });
    g += T(cx, cy - 4, '68.5%', { c: C.acc3, s: 14, w: 800 });
    g += T(cx, cy + 12, '암흑에너지', { c: C.mut, s: 7.6 });
    g += T(cx, cy + 24, 'ΩΛ', { c: C.faint, s: 7 });
    // 범례
    var lx = 172;
    g += '<rect x="' + lx + '" y="46" width="9" height="9" rx="2" fill="var(--accent-3, #8ab6ff)"/>';
    g += T(lx + 14, 54, '암흑에너지  68.5%', { c: C.acc3, s: 8.4, w: 700, a: 'start' });
    g += T(lx + 14, 66, '우주 팽창을 가속', { c: C.mut, s: 7.4, a: 'start' });
    g += '<rect x="' + lx + '" y="80" width="9" height="9" rx="2" fill="var(--accent-2, #7ee0c0)"/>';
    g += T(lx + 14, 88, '암흑물질  26.5%', { c: C.acc2, s: 8.4, w: 700, a: 'start' });
    g += T(lx + 14, 100, '중력으로 구조를 만드는 질량', { c: C.mut, s: 7.4, a: 'start' });
    g += '<rect x="' + lx + '" y="114" width="9" height="9" rx="2" fill="var(--accent, #ffd479)"/>';
    g += T(lx + 14, 122, '보통물질  4.9%', { c: C.acc, s: 8.4, w: 700, a: 'start' });
    g += T(lx + 14, 134, '별 0.5% · 가스 4.4%', { c: C.mut, s: 7.4, a: 'start' });
    g += T(lx + 14, 152, '우리가 보고 만질 수 있는 것은', { c: C.faint, s: 7.2, a: 'start' });
    g += T(lx + 14, 163, '이 4.9% 안의 일부입니다', { c: C.faint, s: 7.2, a: 'start' });
    g += T(160, 186, 'Planck 2018 (우주배경복사) · ΩΛ + Ωc + Ωb = 1.000 ± 0.002', { c: C.faint, s: 7.2 });
    return wrap('cosmic-budget', W, H,
      '우주 에너지 구성비 도넛 그래프. 암흑에너지 68.5%, 암흑물질 26.5%, 보통물질 4.9%.',
      '<b>보이는 우주는 전체의 5%</b> — 중력으로 은하를 묶고 팽창을 가속하는 나머지 95%는 무엇인지 아직 모릅니다. 이 비율은 Planck 위성이 우주배경복사의 요동을 정밀하게 측정해 얻은 값입니다.',
      g);
  }

  /* ---------------------------------------------------------------- 20. 척도인자 a(t) — 감속에서 가속으로 */
  function figScaleFactor() {
    var W = 320, H = 226;
    var x0 = 40, x1 = 300, y0 = 44, y1 = 180;
    function sx(t) { return x0 + (x1 - x0) * (t / 28); }
    function sy(a) { return y1 - (a / 2.4) * (y1 - y0); }
    var g = '';
    g += T(160, 13, '우주의 크기 a(t) — 60억 년 전에 감속에서 가속으로', { c: C.text, s: 9.5, w: 700 });
    [0.5, 1, 1.5, 2].forEach(function (a) {
      g += L(x0, sy(a), x1, sy(a), { c: C.grid, w: 1 });
      g += T(x0 - 4, sy(a) + 3, a === 1 ? '1 (지금)' : String(a), { c: C.faint, s: 6.8, a: 'end' });
    });
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    var tAcc = 9.4;
    function aMatter(t) { return Math.pow(Math.max(t, 0.02) / 13.8, 2 / 3); }
    function aReal(t) {
      if (t <= tAcc) return aMatter(t);
      return aMatter(tAcc) * Math.exp(0.0582 * (t - tAcc));
    }
    var i, t, d1 = '', d2 = '';
    for (i = 0; i <= 200; i++) {
      t = 0.02 + (28 - 0.02) * i / 200;
      d1 += (i ? 'L' : 'M') + n(sx(t)) + ' ' + n(sy(aReal(t)));
      d2 += (i ? 'L' : 'M') + n(sx(t)) + ' ' + n(sy(aMatter(t)));
    }
    g += P(d2, { c: C.faint, w: 1.5, d: '5 4' });
    g += P(d1, { c: C.acc, w: 2.2 });
    // 가속 시작
    g += L(sx(tAcc), sy(aReal(tAcc)), sx(tAcc), y1, { c: 'rgba(255,138,92,.55)', w: 1.1, d: '3 3' });
    g += CIR(sx(tAcc), sy(aReal(tAcc)), 3.2, { f: C.warm });
    g += T(sx(tAcc) - 6, sy(1.42), '가속 시작 · z ≈ 0.6', { c: C.warm, s: 7.4, w: 700, a: 'end' });
    g += T(sx(tAcc) - 6, sy(1.24), '약 60억 년 전', { c: C.faint, s: 6.8, a: 'end' });
    // 지금
    g += CIR(sx(13.8), sy(1), 3.2, { f: C.acc2 });
    g += T(sx(13.8) + 6, sy(1) + 3, '지금', { c: C.acc2, s: 7.4, w: 700, a: 'start' });
    g += T(sx(13.8) + 6, sy(1) - 8, '138억 년', { c: C.faint, s: 6.8, a: 'start' });
    [0, 10, 20, 28].forEach(function (tk) {
      g += T(sx(tk), y1 + 12, tk === 0 ? '0' : tk + '억', { c: C.faint, s: 6.8 });
    });
    g += T(160, 212, '시간 (억 년)', { c: C.faint, s: 7.2 });
    g += T(14, 112, 'a(t)', { c: C.faint, s: 7.2, r: -90 });
    // 범례
    g += L(48, 30, 68, 30, { c: C.acc, w: 2.2 });
    g += T(72, 33, '실제 우주', { c: C.acc, s: 7.2, a: 'start' });
    g += L(122, 30, 142, 30, { c: C.faint, w: 1.5, d: '4 3' });
    g += T(146, 33, '암흑에너지가 없을 때 (t^2/3)', { c: C.faint, s: 7.2, a: 'start' });
    g += T(160, 186, '  ', { c: C.text, s: 6 });
    return wrap('scale-factor', W, H,
      '우주 척도인자 a(t) 그래프. 물질 우세 시기에는 t의 2/3제곱으로 자라다가, 60억 년 전부터 암흑에너지로 가속 팽창합니다.',
      '<b>팽창은 일정하지 않았습니다</b> — 물질이 우주를 지배하던 시기에는 중력이 팽창을 늦췄습니다(감속). 그러나 암흑에너지가 물질보다 커지면서 팽창이 가속으로 바뀌었고, 그 전환점이 적색편이 z ≈ 0.6(약 60억 년 전)입니다. 이 가속은 1998년 Ia형 초신성 관측으로 발견되었습니다.',
      g);
  }

  /* ---------------------------------------------------------------- 21. 허블 텐션 */
  function figHubbleTension() {
    var W = 320, H = 208;
    var x0 = 62, x1 = 300;
    function sx(v) { return x0 + (x1 - x0) * (v - 64) / 12; }
    var g = '';
    g += T(160, 13, '허블 상수 H₀ — 두 방법이 서로 맞지 않습니다', { c: C.text, s: 9.5, w: 700 });
    // 띠
    g += '<rect x="' + sx(66.7) + '" y="34" width="' + n(sx(68.1) - sx(66.7)) + '" height="112" fill="rgba(138,182,255,.10)"/>';
    g += '<rect x="' + sx(71.9) + '" y="34" width="' + n(sx(74.2) - sx(71.9)) + '" height="112" fill="rgba(255,212,121,.08)"/>';
    g += T(sx(67.4), 30, '우주론 (초기 우주)', { c: C.acc3, s: 7.2, w: 700 });
    g += T(sx(73.0), 30, '국소 측정 (가까운 우주)', { c: C.acc, s: 7.2, w: 700 });
    var rows = [
      { y: 54, v: 67.4, e: 0.5, t: 'Planck (CMB)', c: C.acc3 },
      { y: 76, v: 67.4, e: 0.5, t: 'DES+BAO+BBN', c: C.acc3 },
      { y: 100, v: 69.8, e: 1.6, t: 'TRGB', c: C.acc2 },
      { y: 124, v: 73.0, e: 1.0, t: 'SH0ES', c: C.acc }
    ];
    rows.forEach(function (r) {
      g += T(56, r.y + 3, r.t, { c: r.c, s: 7, a: 'end' });
      g += L(sx(r.v - r.e), r.y, sx(r.v + r.e), r.y, { c: r.c, w: 2.2 });
      g += L(sx(r.v - r.e), r.y - 4, sx(r.v - r.e), r.y + 4, { c: r.c, w: 1.4 });
      g += L(sx(r.v + r.e), r.y - 4, sx(r.v + r.e), r.y + 4, { c: r.c, w: 1.4 });
      g += CIR(sx(r.v), r.y, 3, { f: r.c });
    });
    // 축
    g += L(x0, 140, x1, 140, { c: C.line, w: 1 });
    [64, 66, 68, 70, 72, 74, 76].forEach(function (v) {
      g += L(sx(v), 140, sx(v), 144, { c: C.line, w: 1 });
      g += T(sx(v), 154, String(v), { c: C.faint, s: 6.8 });
    });
    g += T(160, 168, 'H₀ (km/s/Mpc)', { c: C.faint, s: 7.2 });
    // 간격 화살표
    g += ARR(sx(68.4), 174, sx(71.7), 174, { c: C.warm, w: 1.2, h: 4.5 });
    g += ARR(sx(71.7), 174, sx(68.4), 174, { c: C.warm, w: 1.2, h: 4.5 });
    g += T(160, 187, '같은 우주인데 4~5σ 어긋남 — 새 물리? 측정 오차?', { c: C.warm, s: 7.4, w: 700 });
    g += T(160, 199, 'H₀ 로 계산한 우주 나이는 128억 년 vs 138억 년 차이', { c: C.faint, s: 6.8 });
    return wrap('hubble-tension', W, H,
      '허블 상수 측정값 비교. 우주배경복사에서 구한 값 67.4와 세페이드로 잰 값 73.0이 오차 범위를 벗어나 어긋납니다.',
      '<b>허블 텐션</b> — 초기 우주(Planck)에서 계산한 H₀는 67.4 km/s/Mpc, 가까운 은하의 세페이드로 직접 잰 값은 73.0입니다. 두 값의 오차가 각각 0.5, 1.0이라 통계적으로 4~5σ 어긋납니다. 측정 체계 어딘가의 오류일 수도, 표준 우주 모형에 빠진 물리가 있을 수도 있습니다.',
      g);
  }

  /* ---------------------------------------------------------------- 22. 블랙홀 구조 */
  function figBlackHole() {
    var W = 340, H = 282;
    var cx = 112, cy = 140;
    var g = '';
    g += T(112, 13, '블랙홀의 구조 (정지 블랙홀 단면)', { c: C.text, s: 9.5, w: 700 });
    // 제트
    g += P('M' + (cx - 9) + ' 20L' + (cx + 11) + ' 20L' + (cx + 4) + ' 92L' + (cx - 3) + ' 92Z', { f: 'rgba(138,182,255,.20)' });
    g += P('M' + (cx - 9) + ' 228L' + (cx + 11) + ' 228L' + (cx + 4) + ' 190L' + (cx - 3) + ' 190Z', { f: 'rgba(138,182,255,.20)' });
    g += T(cx + 16, 34, '상대론적 제트', { c: C.acc3, s: 7.2, a: 'start' });
    // 강착원반
    g += '<ellipse cx="' + cx + '" cy="' + cy + '" rx="100" ry="25" fill="rgba(255,138,92,.10)" stroke="rgba(255,138,92,.45)" stroke-width="1"/>';
    g += '<ellipse cx="' + cx + '" cy="' + cy + '" rx="81" ry="20" fill="none" stroke="rgba(255,212,121,.55)" stroke-width="1.1" stroke-dasharray="3 3"/>';
    // 광자구·지평선
    g += CIR(cx, cy, 40, { s: 'rgba(138,182,255,.55)', w: 1.1 });
    g += CIR(cx, cy, 27, { f: '#05070f', s: 'rgba(233,238,248,.85)', w: 1.6 });
    // 라벨
    g += T(cx, cy, '사건의 지평선', { c: C.white, s: 6.8, w: 700 });
    g += T(cx, cy + 10, 'R_s', { c: C.mut, s: 7 });
    g += L(cx + 40, cy - 22, cx + 62, cy - 52, { c: C.acc3, w: 1 });
    g += T(cx + 64, cy - 54, '광자구 1.5R_s', { c: C.acc3, s: 7, a: 'start' });
    g += L(cx - 30, cy + 22, cx - 48, cy + 50, { c: C.acc, w: 1 });
    g += T(cx - 52, cy + 56, 'ISCO 3R_s', { c: C.acc, s: 7, a: 'end' });
    g += T(56, 100, '강착원반', { c: C.warm, s: 7, a: 'end' });
    // 오른쪽: 시간 지연
    g += L(206, 24, 206, 196, { c: C.line, w: 1, d: '3 4' });
    g += T(276, 34, '중력 시간 지연', { c: C.text, s: 8.4, w: 700 });
    g += T(276, 46, '1 + z = 1 / √(1 − R_s/r)', { c: C.acc, s: 7.4 });
    var rows = [
      { r: '10 R_s', v: '5.4% 느림', y: 70, f: 0.90 },
      { r: '3 R_s', v: '22% 느림', y: 112, f: 0.78 },
      { r: '1.01 R_s', v: '10배 느림', y: 154, f: 0.30 }
    ];
    rows.forEach(function (o) {
      var x = 224;
      g += CIR(x, o.y, 11, { s: 'rgba(233,238,248,.35)', w: 1 });
      g += L(x, o.y, x, o.y - 7, { c: C.white, w: 1.2 });
      g += L(x, o.y, x + 4 * o.f, o.y + 4 * o.f, { c: C.white, w: 1.2 });
      g += T(x + 16, o.y - 1, o.r, { c: C.acc3, s: 7.4, w: 700, a: 'start' });
      g += T(x + 16, o.y + 10, o.v, { c: C.mut, s: 7, a: 'start' });
    });
    g += T(276, 180, '멀리 있는 관측자에게', { c: C.faint, s: 6.8 });
    g += T(276, 190, '가까운 시계일수록 느립니다', { c: C.faint, s: 6.8 });
    // 아래 설명
    g += T(160, 214, 'R_s = 2GM/c² = 2.95 km × (M / M☉)', { c: C.acc, s: 8.2, w: 700 });
    g += T(160, 228, '태양이 블랙홀이 되면 반지름 2.95 km, 지구는 8.9 mm', { c: C.mut, s: 7.2 });
    g += T(160, 246, '실제로 사진에 찍힌 것은 지평선이 아니라 그 앞을 지나는 가스의 그림자입니다', { c: C.mut, s: 7.2 });
    g += T(160, 258, 'M87* 42 μas (2019) · Sgr A* 52 μas (2022) — EHT', { c: C.acc2, s: 7.4, w: 700 });
    g += T(160, 272, '지구 크기의 가상 망원경, 파장 1.3 mm', { c: C.faint, s: 6.8 });
    return wrap('blackhole', W, H,
      '블랙홀 구조 도해. 사건의 지평선, 광자구, ISCO, 강착원반, 제트와 세 지점의 중력 시간 지연.',
      '<b>지평선은 표면이 아닙니다</b> — 탈출 속도가 광속이 되는 경계일 뿐이고, 그 안을 직접 볼 수는 없습니다. 바깥에서 관측하는 것은 지평선 주위를 도는 뜨거운 가스(강착원반)와, 그 가스가 만드는 그림자입니다. 지평선에 가까운 시계일수록 느리게 가고, 그 빛은 더 붉게 보입니다.',
      g);
  }

  /* ---------------------------------------------------------------- 23. 펄서 · 킬로노바 */
  function figPulsarKilonova() {
    var W = 320, H = 258;
    var g = '';
    // ---------- 왼쪽: 펄서
    g += T(78, 14, '펄서 — 우주 등대', { c: C.text, s: 9, w: 700 });
    var nx = 78, ny = 128;
    var tilt = 24 * Math.PI / 180;
    // 자기축 빔
    function beam(sign) {
      var ux = Math.sin(tilt) * sign, uy = -Math.cos(tilt);
      var tipx = nx + ux * 104, tipy = ny + uy * 104;
      var px = Math.cos(tilt) * 9 * sign, py = Math.sin(tilt) * 9;
      return P('M' + n(nx - px * 0.4) + ' ' + n(ny - py * 0.4) + 'L' + n(tipx - px * 0.35) + ' ' + n(tipy - py * 0.35) +
        'L' + n(tipx + px * 0.9) + ' ' + n(tipy + py * 0.9) + 'L' + n(nx + px * 0.6) + ' ' + n(ny + py * 0.6) + 'Z',
        { f: 'rgba(138,182,255,.16)' });
    }
    g += beam(1) + beam(-1);
    // 자전축
    g += L(nx, 40, nx, 216, { c: 'rgba(233,238,248,.35)', w: 1, d: '4 4' });
    g += T(nx + 4, 44, '자전축', { c: C.mut, s: 7, a: 'start' });
    // 자기축
    g += L(nx - Math.sin(tilt) * 62, ny + Math.cos(tilt) * 62, nx + Math.sin(tilt) * 62, ny - Math.cos(tilt) * 62,
      { c: C.acc, w: 1.2 });
    g += T(nx + 54, ny - 48, '자기축', { c: C.acc, s: 7, a: 'start' });
    // 중성자별
    g += CIR(nx, ny, 9, { f: 'rgba(233,238,248,.92)' });
    g += CIR(nx, ny, 16, { s: 'rgba(126,224,192,.45)', w: 1 });
    // 회전 화살표
    g += P('M50 96A34 34 0 0 1 100 92', { c: C.acc2, w: 1.3 });
    g += ARR(96, 90, 102, 96, { c: C.acc2, w: 1.3, h: 4.5 });
    g += T(78, 240, 'P = 1.4 ms ~ 33 ms', { c: C.acc2, s: 7.4, w: 700 });
    g += T(78, 252, '초당 최대 716번 회전', { c: C.faint, s: 6.6 });
    // ---------- 오른쪽: 킬로노바
    g += L(158, 20, 158, 246, { c: C.line, w: 1, d: '3 4' });
    g += T(240, 14, '킬로노바 — 금이 만들어지는 순간', { c: C.text, s: 9, w: 700 });
    var mx = 240, my = 112;
    // 나선 궤도
    g += P('M188 168Q206 132 226 120', { c: 'rgba(138,182,255,.5)', w: 1.2, d: '3 2' });
    g += P('M292 168Q274 132 254 120', { c: 'rgba(138,182,255,.5)', w: 1.2, d: '3 2' });
    // 분출물
    g += '<ellipse cx="' + mx + '" cy="' + my + '" rx="52" ry="34" fill="rgba(255,138,92,.13)" stroke="rgba(255,138,92,.35)" stroke-width="1"/>';
    g += '<ellipse cx="' + mx + '" cy="' + my + '" rx="30" ry="19" fill="rgba(255,212,121,.16)"/>';
    g += CIR(mx, my, 7, { f: C.white });
    g += T(mx, my + 4, 'BH', { c: '#05070f', s: 6, w: 800 });
    // r-과정 원소
    g += T(mx - 34, my - 22, 'Au', { c: C.acc, s: 8, w: 700 });
    g += T(mx + 32, my - 18, 'Pt', { c: C.acc, s: 8, w: 700 });
    g += T(mx + 30, my + 26, 'U', { c: C.acc2, s: 8, w: 700 });
    g += T(mx - 40, my + 22, 'Eu', { c: C.acc2, s: 7.4, w: 700 });
    g += ARR(196, 152, 186, 168, { c: C.acc3, w: 1.2, h: 4.5 });
    g += ARR(284, 152, 294, 168, { c: C.acc3, w: 1.2, h: 4.5 });
    g += T(240, 196, '중성자별 두 개가 나선을 그리며 합체', { c: C.mut, s: 7.2 });
    g += T(240, 210, '→ 중성자가 풍부한 분출물', { c: C.mut, s: 7.2 });
    g += T(240, 224, '→ r-과정으로 무거운 원소', { c: C.acc, s: 7.4, w: 700 });
    g += T(240, 238, 'GW170817 (2017) 에서 실제 관측', { c: C.acc2, s: 7.2, w: 700 });
    return wrap('pulsar-kilonova', W, H,
      '펄서의 등대 빔 구조와 중성자별 충돌 킬로노바. 자기축이 자전축과 어긋나 빔이 하늘을 쓸고, 충돌에서는 r-과정으로 금·백금·우라늄이 만들어진다.',
      '<b>두 개의 우주 실험실</b> — 펄서는 자기축이 자전축과 어긋나 빔이 등대처럼 하늘을 쓸어, 규칙적인 펄스로 자전을 알려 줍니다. 두 중성자별이 합쳐지면 중성자가 넘치는 물질이 분출되고, 짧은 시간에 여러 번의 중성자 포획(r-과정)이 일어나 금·백금·우라늄 같은 무거운 원소가 만들어집니다.',
      g);
  }

  /* ---------------------------------------------------------------- 24. 인플레이션 */
  function figInflation() {
    var W = 320, H = 268;
    var x0 = 38, x1 = 302, y0 = 40, y1 = 168;
    function sx(lt) { return x0 + (x1 - x0) * (lt + 44) / 62; }
    var g = '';
    g += T(160, 13, '급팽창 — 10⁻³⁶초에 우주가 지수적으로 커졌습니다', { c: C.text, s: 9.5, w: 700 });
    // 시대 띠
    var eras = [
      { a: -44, b: -36, t: '플랑크', c: 'rgba(255,255,255,.03)' },
      { a: -36, b: -32, t: '급팽창', c: 'rgba(255,212,121,.13)' },
      { a: -32, b: 4.7, t: '복사 우세', c: 'rgba(138,182,255,.05)' },
      { a: 4.7, b: 17.6, t: '물질 우세', c: 'rgba(126,224,192,.05)' },
      { a: 17.6, b: 18, t: 'Λ', c: 'rgba(255,138,92,.10)' }
    ];
    eras.forEach(function (e) {
      g += '<rect x="' + n(sx(e.a)) + '" y="' + y0 + '" width="' + n(sx(e.b) - sx(e.a)) + '" height="' + (y1 - y0) + '" fill="' + e.c + '"/>';
      g += T((sx(e.a) + sx(e.b)) / 2, y1 + 12, e.t, { c: e.t === '급팽창' ? C.acc : C.faint, s: 6.6, w: e.t === '급팽창' ? 700 : 500 });
    });
    g += L(x0, y1, x1, y1, { c: C.line, w: 1 });
    g += L(x0, y0, x0, y1, { c: C.line, w: 1 });
    // 곡선 (y: 로그 크기, 눈금 없음)
    var pts = [[-44, 132], [-36, 130], [-34, 96], [-32, 66], [-30, 64], [-20, 60], [-10, 56], [0, 52], [4.7, 48], [10, 40], [13.8, 33], [17.6, 24]];
    var d = '';
    pts.forEach(function (p, i) { d += (i ? 'L' : 'M') + n(sx(p[0])) + ' ' + n(p[1]); });
    g += P(d, { c: C.acc, w: 2.2 });
    // 급팽창 화살표 + e-folds
    g += ARR(sx(-35.4), 88, sx(-32.6), 70, { c: C.acc2, w: 1.2, h: 4.5 });
    g += T(sx(-34), 58, 'N ≥ 60 e-folds', { c: C.acc2, s: 7.2, w: 700, a: 'start' });
    // 지평선 표시 (인플레이션 동안 함께 늘어남)
    g += L(sx(-36), 116, sx(-32), 116, { c: C.acc3, w: 1.6 });
    g += T(sx(-36) - 3, 119, '지평선', { c: C.acc3, s: 6.4, a: 'end' });
    // 재가열
    g += L(sx(-32), 60, sx(-32), y1, { c: 'rgba(255,138,92,.5)', w: 1, d: '3 3' });
    g += T(sx(-32) + 4, 96, '재가열', { c: C.warm, s: 6.8, a: 'start' });
    // 재결합·지금
    g += CIR(sx(13.1), 35, 2.6, { f: C.acc3 });
    g += T(sx(13.1) - 5, 60, '재결합', { c: C.acc3, s: 6.8, a: 'end' });
    g += CIR(sx(17.6), 24, 2.6, { f: C.acc2 });
    g += T(sx(17.6) + 3, 21, '지금', { c: C.acc2, s: 6.8, a: 'end' });
    g += T(15, 104, '우주의', { c: C.faint, s: 6.6, r: -90 });
    g += T(26, 104, '크기', { c: C.faint, s: 6.6, r: -90 });
    g += T(x1 - 2, 200, '시간 → (로그, 초)', { c: C.faint, s: 6.8, a: 'end' });
    // 아래: 해결한 문제
    g += BOX(12, 208, 146, 38, { f: 'rgba(138,182,255,.07)', s: 'rgba(138,182,255,.25)' });
    g += T(85, 221, '지평선 문제', { c: C.acc3, s: 7.6, w: 700 });
    g += T(85, 234, '닿을 수 없던 두 점이', { c: C.mut, s: 6.8 });
    g += T(85, 243, '한 점에서 갈라져 나옴', { c: C.mut, s: 6.8 });
    g += BOX(164, 208, 144, 38, { f: 'rgba(255,212,121,.07)', s: 'rgba(255,212,121,.25)' });
    g += T(236, 221, '편평도 문제', { c: C.acc, s: 7.6, w: 700 });
    g += T(236, 234, '곡률 반지름이 늘어나', { c: C.mut, s: 6.8 });
    g += T(236, 243, '공간이 평평해짐', { c: C.mut, s: 6.8 });
    g += T(160, 259, '양자 요동 → ΔT/T ≈ 10⁻⁵ → 은하의 씨앗', { c: C.acc2, s: 7, w: 700 });
    return wrap('inflation', W, H,
      '급팽창 도해. 플랑크 시대 뒤 10⁻³⁶초에 우주가 60 e-folds 이상 팽창하고, 이어 복사·물질 우세 시대로 이어진다.',
      '<b>급팽창은 폭발이 아니라 공간의 지수적 팽창</b> — 아주 짧은 순간에 우주가 10²⁶배 이상 커지면서, 인과적으로 닿을 수 없던 하늘의 두 점이 한 점에서 갈라져 나오고 공간 곡률이 평평해집니다. 이때의 미세한 양자 요동이 오늘 우주배경복사의 온도 요동과 은하의 씨앗이 되었습니다.',
      g);
  }

  /* ---------------------------------------------------------------- 25. 중력렌즈 기하와 세 가지 종류 */
  function figLensGeometry() {
    var W = 320, H = 272;
    var g = '';
    g += T(160, 13, '중력렌즈 — 질량이 빛의 길을 휘게 합니다', { c: C.text, s: 9.5, w: 700 });
    // 세 평면
    var xObs = 40, xLens = 168, xSrc = 292;
    g += L(xObs, 42, xObs, 172, { c: C.line, w: 1, d: '3 3' });
    g += L(xLens, 42, xLens, 172, { c: C.line, w: 1, d: '3 3' });
    g += L(xSrc, 42, xSrc, 172, { c: C.line, w: 1, d: '3 3' });
    g += T(xObs, 184, '관측자', { c: C.acc2, s: 7.4, w: 700 });
    g += T(xLens, 184, '렌즈 (질량)', { c: C.acc, s: 7.4, w: 700 });
    g += T(xSrc, 184, '광원', { c: C.acc3, s: 7.4, w: 700 });
    // 렌즈 은하
    g += '<ellipse cx="' + xLens + '" cy="108" rx="18" ry="13" fill="rgba(255,212,121,.14)" stroke="rgba(255,212,121,.45)" stroke-width="1"/>';
    // 광원
    g += '<ellipse cx="' + xSrc + '" cy="66" rx="10" ry="4" fill="rgba(138,182,255,.55)"/>';
    // 시선(직선)과 휘는 빛
    g += L(xObs, 108, xSrc, 66, { c: C.faint, w: 1, d: '4 4' });
    g += P('M' + xSrc + ' 66L' + (xLens + 4) + ' 104L' + xObs + ' 108', { c: C.acc3, w: 1.6 });
    g += P('M' + xSrc + ' 66L' + (xLens - 6) + ' 118L' + xObs + ' 108', { c: C.acc, w: 1.6 });
    g += T(214, 78, '상 1', { c: C.acc3, s: 7.2, w: 700 });
    g += T(206, 134, '상 2', { c: C.acc, s: 7.2, w: 700 });
    // 관측자
    g += CIR(xObs, 108, 6, { f: C.acc2 });
    // θ_E 표시
    g += P('M' + (xObs + 20) + ' 108A40 40 0 0 1 ' + (xObs + 40) + ' 96', { c: C.mut, w: 1 });
    g += T(xObs + 30, 122, 'θ_E', { c: C.mut, s: 7.4, w: 700 });
    g += T(160, 202, 'θ_E = √(4GM/c² · D_LS / (D_L·D_S)) — 아인슈타인 반지름', { c: C.acc2, s: 7.4, w: 700 });
    // 세 종류 패널
    var py = 216;
    function panel(x, title, sub) {
      var s = '';
      s += BOX(x, py, 96, 46, { f: 'rgba(255,255,255,.03)', s: 'rgba(255,255,255,.12)' });
      s += T(x + 48, py + 12, title, { c: C.text, s: 7.2, w: 700 });
      s += sub(x + 48, py + 26);
      return s;
    }
    // 강한 렌즈: 고리
    g += panel(12, '강한 렌즈', function (cx, cy) {
      var s = '';
      s += CIR(cx, cy, 7, { s: 'rgba(255,212,121,.4)', w: 1 });
      s += CIR(cx, cy, 15, { s: C.acc3, w: 1.6 });
      s += T(cx, cy + 30, '호·다중상·고리', { c: C.mut, s: 6.4 });
      return s;
    });
    // 약한 렌즈: 격자
    g += panel(112, '약한 렌즈', function (cx, cy) {
      var s = '';
      for (var i = -2; i <= 2; i++) {
        s += P('M' + (cx - 30) + ' ' + (cy + i * 7 + 2) + 'Q' + cx + ' ' + (cy + i * 7 - (3 - Math.abs(i)) * 1.6) + ' ' + (cx + 30) + ' ' + (cy + i * 7 + 2),
          { c: i === 0 ? C.acc2 : 'rgba(126,224,192,.45)', w: 1 });
      }
      s += T(cx, cy + 30, '모양의 미세한 전단', { c: C.mut, s: 6.4 });
      return s;
    });
    // 미세 렌즈: 광도곡선
    g += panel(212, '미세 렌즈', function (cx, cy) {
      var s = '', i, x, y, d2 = '';
      for (i = 0; i <= 40; i++) {
        x = cx - 30 + 60 * i / 40;
        y = cy + 8 - 16 * Math.exp(-Math.pow((x - cx) / 7, 2)) - 4 * Math.exp(-Math.pow((x - cx - 12) / 3, 2));
        d2 += (i ? 'L' : 'M') + n(x) + ' ' + n(y);
      }
      s += P(d2, { c: C.acc, w: 1.5 });
      s += T(cx, cy + 30, '별 하나의 밝기 변화', { c: C.mut, s: 6.4 });
      return s;
    });
    return wrap('lens-geometry', W, H,
      '중력렌즈 기하 도해. 광원에서 나온 빛이 렌즈 질량 근처에서 휘어 관측자에게 두 개의 상으로 도착하며, 아래에 강한·약한·미세 렌즈의 모습을 나타냈다.',
      '<b>같은 물리, 세 가지 규모</b> — 질량이 클수록 빛이 더 크게 휘어 호와 고리를 만들고(강한 렌즈), 작으면 은하 모양이 1% 정도 찌그러지는 통계로만 드러나며(약한 렌즈), 별 하나 정도면 배경 별의 밝기가 잠깐 밝아집니다(미세 렌즈). 세 방법 모두 질량을 재는 데 쓰입니다.',
      g);
  }

  /* ====================================================================
     v3.3 심화 도해 (2/2) — JWST · 외계문명 · 항성 진화 · 은하 · 성운
     ==================================================================== */

  /* ---------------------------------------------------------------- 26. JWST와 L2 */
  function figJwstL2() {
    var W = 320, H = 262;
    var g = '';
    g += T(160, 13, '제임스 웹 — 지구-태양 L2점과 5겹 차광막', { c: C.text, s: 9.5, w: 700 });
    // 태양
    g += CIR(2, 84, 38, { f: 'rgba(255,138,92,.28)', s: 'rgba(255,138,92,.7)', w: 1.4 });
    g += T(20, 88, '태양', { c: C.warm, s: 7.4, w: 700, a: 'start' });
    // 궤도 (태양 중심)
    g += P('M104 62A114 114 0 0 1 104 106', { c: 'rgba(138,182,255,.35)', w: 1, d: '4 4' });
    g += P('M218 30A228 228 0 0 1 218 138', { c: 'rgba(138,182,255,.22)', w: 1, d: '4 4' });
    // 지구
    g += CIR(104, 84, 8, { f: 'rgba(138,182,255,.85)' });
    g += T(104, 108, '지구', { c: C.acc3, s: 7.4, w: 700 });
    // L2 / JWST
    g += CIR(218, 84, 5, { f: C.acc });
    g += P('M212 76L204 92L212 90L212 76Z', { f: 'rgba(255,212,121,.45)', c: C.acc, w: 0.8 });
    g += T(226, 80, 'JWST', { c: C.acc, s: 7.6, w: 700, a: 'start' });
    g += T(226, 91, 'L2', { c: C.mut, s: 7, a: 'start' });
    // 거리 표시
    g += L(104, 122, 218, 122, { c: C.acc2, w: 1 });
    g += L(104, 118, 104, 126, { c: C.acc2, w: 1 });
    g += L(218, 118, 218, 126, { c: C.acc2, w: 1 });
    g += T(161, 134, '150만 km (지구-태양 거리의 1%)', { c: C.acc2, s: 7.2, w: 700 });
    // 태양빛 화살표
    g += ARR(44, 74, 196, 78, { c: C.warm, w: 1.1, h: 4.5 });
    g += T(120, 70, '태양빛·열', { c: C.warm, s: 6.8 });
    // 차광막 단면
    g += T(160, 160, '5겹 차광막 단면 — 열을 한 방향으로만 받습니다', { c: C.text, s: 8.2, w: 700 });
    var i, x;
    for (i = 0; i < 5; i++) {
      x = 44 + i * 21;
      g += L(x, 170, x + 30, 234, { c: i === 0 ? 'rgba(255,138,92,.75)' : 'rgba(255,212,121,' + (0.30 + i * 0.08) + ')', w: 1.4 });
    }
    g += T(20, 166, '383 K', { c: C.warm, s: 7.2, w: 700, a: 'start' });
    g += T(20, 176, '(110 °C)', { c: C.faint, s: 6.4, a: 'start' });
    g += T(178, 172, '36 K', { c: C.acc3, s: 7.6, w: 700, a: 'start' });
    g += T(178, 182, '(−237 °C)', { c: C.faint, s: 6.4, a: 'start' });
    g += T(178, 196, '카프톤 필름 5겹', { c: C.mut, s: 6.8, a: 'start' });
    g += T(178, 207, '21.2 × 14.2 m', { c: C.mut, s: 6.8, a: 'start' });
    g += T(178, 218, '층 사이 진공이 열 차단', { c: C.mut, s: 6.8, a: 'start' });
    g += T(160, 252, '먼 은하의 빛은 늘어나 적외선이 됩니다 — z = 10이면 121.6 nm → 1.34 μm', { c: C.acc, s: 7, w: 700 });
    return wrap('jwst-l2', W, H,
      '제임스 웹 우주망원경의 라그랑주 L2 궤도와 5겹 차광막 단면. 태양 쪽 383 K에서 망원경 쪽 36 K로 온도가 떨어진다.',
      '<b>적외선을 보려면 아주 차가워야 합니다</b> — 우주 팽창으로 먼 은하의 빛은 적외선으로 늘어나고, 적외선 관측에는 망원경 자신의 열이 잡음이 됩니다. 지구-태양 L2점에서 5겹 차광막으로 태양 쪽 383 K를 망원경 쪽 36 K까지 떨어뜨려, 허블이 볼 수 없던 먼지 속 별의 탄생과 초기 은하를 관측합니다.',
      g);
  }

  /* ---------------------------------------------------------------- 27. 드레이크 방정식 */
  function figDrake() {
    var W = 320, H = 238;
    var g = '';
    g += T(160, 13, '드레이크 방정식 — 무엇을 모르는지 드러내는 곱셈', { c: C.text, s: 9.5, w: 700 });
    g += T(160, 29, 'N = R* · f_p · n_e · f_l · f_i · f_c · L', { c: C.acc, s: 9, w: 700 });
    var cells = [
      { k: 'R*', v: '1.9 /년', s: '별 탄생률', c: C.acc2 },
      { k: 'f_p', v: '0.5~1', s: '행성을 가진 별', c: C.acc2 },
      { k: 'n_e', v: '0.2~0.5', s: '생명가능지대 행성', c: C.acc2 },
      { k: 'f_l', v: '?', s: '생명이 생길 확률', c: C.acc3 },
      { k: 'f_i', v: '?', s: '지능이 생길 확률', c: C.acc3 },
      { k: 'f_c', v: '?', s: '교신 기술', c: C.acc3 },
      { k: 'L', v: '10³~10⁶ 년', s: '문명이 지속되는 기간', c: C.acc3 },
      { k: 'N', v: '10⁻³~10⁶', s: '교신 가능한 문명 수', c: C.acc }
    ];
    cells.forEach(function (o, i) {
      var col = i % 4, row = Math.floor(i / 4);
      var x = 12 + col * 76, y = 42 + row * 46;
      var isN = o.k === 'N';
      g += BOX(x, y, 68, 40, { f: isN ? 'rgba(255,212,121,.12)' : 'rgba(255,255,255,.03)', s: isN ? 'rgba(255,212,121,.55)' : 'rgba(255,255,255,.13)' });
      g += T(x + 34, y + 13, o.k, { c: o.c, s: 8.2, w: 800 });
      g += T(x + 34, y + 25, o.v, { c: o.c, s: 7.6, w: 700 });
      g += T(x + 34, y + 35, o.s, { c: C.mut, s: 6.4 });
    });
    // 범위 막대
    var bx0 = 40, bx1 = 300;
    function lx(lg) { return bx0 + (bx1 - bx0) * (lg + 3) / 9; }
    g += L(bx0, 164, bx1, 164, { c: C.line, w: 1 });
    g += ARR(bx0 + 4, 157, bx1 - 4, 157, { c: 'rgba(255,212,121,.7)', w: 1.2, h: 4.5 });
    g += ARR(bx1 - 4, 157, bx0 + 4, 157, { c: 'rgba(255,212,121,.7)', w: 1.2, h: 4.5 });
    var tickLabels = ['10⁻³', '1', '10³', '10⁶'];
    [-3, 0, 3, 6].forEach(function (lg, ti) {
      g += L(lx(lg), 164, lx(lg), 169, { c: C.line, w: 1 });
      g += T(lx(lg), 179, tickLabels[ti], { c: C.faint, s: 6.8 });
    });
    g += T(lx(-3) + 6, 148, '비관', { c: C.acc3, s: 6.8, w: 700, a: 'start' });
    g += T(lx(6) - 6, 148, '낙관', { c: C.acc, s: 6.8, w: 700, a: 'end' });
    g += T(160, 194, 'N (교신 가능한 문명 수) — 뒤 네 항이 결과를 10⁹배까지 바꿉니다', { c: C.mut, s: 7.2 });
    g += T(160, 212, '앞의 세 항은 관측으로 좁혀졌고, 뒤의 네 항은 우리 하나만 압니다', { c: C.mut, s: 7.2 });
    g += T(160, 228, '그래서 이 방정식은 정답이 아니라 "무엇을 모르는지"의 목록입니다', { c: C.acc2, s: 7.4, w: 700 });
    return wrap('drake', W, H,
      '드레이크 방정식의 일곱 항과 현재의 추정값을 상자로 나타낸 도해. 뒤의 네 항은 값이 알려지지 않았고, 결과 범위가 10의 9제곱 배까지 벌어진다.',
      '<b>곱셈 하나에 담긴 겸손</b> — 은하의 별 탄생률과 행성 통계는 이제 관측으로 상당히 정해졌지만, 생명이 생길 확률부터 문명의 수명까지는 표본이 지구 하나뿐입니다. 그래서 N의 추정 범위는 10⁻³에서 10⁶까지 벌어지고, 그 범위를 좁히는 것이 외계행성·생명 탐사의 목표입니다.',
      g);
  }

  /* ---------------------------------------------------------------- 28. 카르다쇼프 척도 */
  function figKardashev() {
    var W = 320, H = 208;
    var g = '';
    g += T(160, 13, '카르다쇼프 척도 — 문명이 다루는 에너지의 크기', { c: C.text, s: 9.5, w: 700 });
    var base = 160;
    var bars = [
      { x: 24, w: 78, h: 46, c: 'rgba(138,182,255,.30)', s: 'rgba(138,182,255,.75)', t: 'I형', v: '10¹⁶ W', d: '행성이 받는 햇빛' },
      { x: 116, w: 78, h: 92, c: 'rgba(126,224,192,.28)', s: 'rgba(126,224,192,.75)', t: 'II형', v: '4×10²⁶ W', d: '항성 전체 (태양 광도)' },
      { x: 208, w: 78, h: 132, c: 'rgba(255,212,121,.26)', s: 'rgba(255,212,121,.75)', t: 'III형', v: '4×10³⁷ W', d: '은하 전체' }
    ];
    bars.forEach(function (b) {
      g += '<rect x="' + b.x + '" y="' + (base - b.h) + '" width="' + b.w + '" height="' + b.h + '" rx="5" fill="' + b.c + '" stroke="' + b.s + '" stroke-width="1.2"/>';
      g += T(b.x + b.w / 2, base - b.h + 16, b.t, { c: C.text, s: 10, w: 800 });
      g += T(b.x + b.w / 2, base - b.h + 30, b.v, { c: C.text, s: 7.4, w: 700 });
      g += T(b.x + b.w / 2, base + 14, b.d, { c: C.mut, s: 6.6 });
    });
    g += L(18, base, 306, base, { c: C.line, w: 1 });
    // 인류
    g += CIR(84, base - 34, 3.2, { f: C.acc });
    g += L(84, base - 31, 84, base - 92, { c: 'rgba(255,212,121,.45)', w: 1, d: '2 3' });
    g += T(84, base - 98, '인류 0.73', { c: C.acc, s: 7.4, w: 700 });
    g += T(84, base - 86, '2×10¹³ W', { c: C.faint, s: 6.4 });
    g += T(160, 196, 'K = (log₁₀P − 6) / 10 · 인류는 I형(10¹⁶ W)의 0.2% 수준입니다', { c: C.mut, s: 7.2 });
    return wrap('kardashev', W, H,
      '카르다쇼프 척도 도해. I형(행성), II형(항성), III형(은하)의 에너지 규모와 현재 인류 0.73의 위치.',
      '<b>에너지로 본 문명의 규모</b> — I형은 행성이 받는 햇빛을 모두 쓰는 단계(10¹⁶ W), II형은 항성 전체(4×10²⁶ W), III형은 은하 전체(4×10³⁷ W)입니다. 인류는 약 2×10¹³ W로 0.73에 머물러 있고, 이 척도는 기술 수준이나 지속가능성은 담지 않는 거친 지표입니다.',
      g);
  }

  /* ---------------------------------------------------------------- 29. 대여과기 */
  function figGreatFilter() {
    var W = 320, H = 200;
    var g = '';
    g += T(160, 13, '대여과기 — 어느 단계에 장벽이 있을까', { c: C.text, s: 9.5, w: 700 });
    var nodes = [
      { x: 38, t: '생명 탄생', s: '40억 년 전' },
      { x: 92, t: '진핵생물', s: '20억 년 전' },
      { x: 146, t: '다세포', s: '6억 년 전' },
      { x: 200, t: '지능', s: '수십만 년 전' },
      { x: 254, t: '문명', s: '1만 년 전' },
      { x: 300, t: '지속?', s: '앞으로' }
    ];
    g += L(24, 96, 306, 96, { c: C.line, w: 1.2 });
    nodes.forEach(function (o, i) {
      g += CIR(o.x, 96, 4.2, { f: i === nodes.length - 1 ? 'none' : C.acc2, s: i === nodes.length - 1 ? C.acc : '' , w: 1.4 });
      g += T(o.x, 84 - (i % 2) * 0, '?', { c: C.acc3, s: 9, w: 800 });
      g += T(o.x, 114, o.t, { c: C.mut, s: 6.8, w: 700 });
      g += T(o.x, 124, o.s, { c: C.faint, s: 6.2 });
    });
    // 장벽 후보 표시
    g += '<rect x="26" y="54" width="272" height="18" rx="9" fill="rgba(138,182,255,.10)" stroke="rgba(138,182,255,.3)" stroke-dasharray="3 3"/>';
    g += T(160, 67, '어느 하나가 "대여과기"일 수 있습니다 — 우리는 이미 지난 것일 수도, 앞에 둔 것일 수도', { c: C.acc3, s: 6.8, w: 700 });
    g += T(160, 146, '생명은 흔하지만 지능은 드물다?  ↔  지능은 흔하지만 문명이 오래가지 못한다?', { c: C.mut, s: 7 });
    g += T(160, 162, '두 경우 모두 "우리가 보이지 않는 이유"를 설명합니다 — 어느 쪽인지는 아직 모릅니다', { c: C.mut, s: 7 });
    g += T(160, 184, '페르미 역설: 은하에 수십억 개의 별과 130억 년이 있는데, 왜 아무도 보이지 않는가', { c: C.acc, s: 7.4, w: 700 });
    return wrap('great-filter', W, H,
      '대여과기 가설 도해. 생명 탄생부터 문명의 지속까지 여섯 단계를 늘어놓고, 어느 단계에 넘기 어려운 장벽이 있는지 묻는다.',
      '<b>어디에서 막히는가</b> — 대여과기는 생명의 기원부터 문명의 지속까지 어느 한 단계에 넘기 어려운 장벽이 있다고 봅니다. 장벽이 앞쪽이면 우주에 생명은 드물고, 뒤쪽이면 생명은 흔하지만 문명이 오래가지 못합니다. 우리가 그 장벽을 이미 지났는지, 앞에 두었는지는 알 수 없습니다.',
      g);
  }

  /* ---------------------------------------------------------------- 30. 항성 진화 분기 */
  function figStellarBranch() {
    var W = 320, H = 300;
    var g = '';
    g += T(160, 13, '질량이 운명을 가릅니다 — 항성 진화의 분기', { c: C.text, s: 9.5, w: 700 });
    // 질량 축
    g += L(38, 34, 38, 286, { c: C.line, w: 1 });
    g += T(16, 40, '질량', { c: C.faint, s: 6.8, a: 'middle' });
    var tracks = [
      { y: 54, m: '> 25', life: '300만 년', c: C.acc, boxes: ['주계열성', '초거성', '초신성', '블랙홀'] },
      { y: 108, m: '8~25', life: '3,000만 년', c: C.warm, boxes: ['주계열성', '초거성', '초신성', '중성자별'] },
      { y: 174, m: '0.5~8', life: '100억 년', c: C.acc2, boxes: ['주계열성', '적색거성', '행성상성운', '백색왜성'] },
      { y: 238, m: '< 0.5', life: '수조 년', c: C.acc3, boxes: ['적색왜성', '헬륨 백색왜성'] }
    ];
    tracks.forEach(function (t) {
      g += T(34, t.y + 4, t.m, { c: t.c, s: 7.2, w: 800, a: 'end' });
      g += T(34, t.y + 15, 'M☉', { c: C.faint, s: 6, a: 'end' });
      g += T(34, t.y + 26, t.life, { c: C.faint, s: 6.2, a: 'end' });
      var n2 = t.boxes.length, bw = 50, gap = (306 - 50 - n2 * bw) / Math.max(1, n2 - 1);
      t.boxes.forEach(function (b, i) {
        var x = 50 + i * (bw + gap);
        g += BOX(x, t.y - 12, bw, 26, { f: 'rgba(255,255,255,.04)', s: 'rgba(255,255,255,.16)' });
        g += T(x + bw / 2, t.y + 5, b, { c: C.text, s: 7.2, w: 700 });
        if (i < n2 - 1) g += ARR(x + bw + 1, t.y + 1, x + bw + gap - 1, t.y + 1, { c: t.c, w: 1.2, h: 4 });
      });
    });
    // 쌍성·Ia 표시
    g += T(160, 276, '백색왜성이 1.44 M☉을 넘으면 Ia형 초신성 — 우주의 표준촛불', { c: C.mut, s: 7 });
    g += T(160, 290, 't ∝ M^−2.5 — 무거운 별일수록 짧게 살고 격렬하게 죽습니다', { c: C.acc, s: 7.4, w: 700 });
    return wrap('stellar-branch',
      W, H,
      '항성 진화 분기 도해. 질량에 따라 주계열성에서 초거성·초신성·블랙홀로, 또는 적색거성·행성상성운·백색왜성으로 갈라진다.',
      '<b>갈림길은 질량</b> — 태양보다 8배 무거우면 철 핵까지 만들고 초신성으로 폭발해 중성자별이나 블랙홀을 남깁니다. 그보다 가벼우면 탄소 연소 전에 멈추고 행성상성운을 남긴 뒤 백색왜성이 됩니다. 주계열 수명은 질량의 2.5제곱에 반비례해, 무거운 별은 300만 년, 작은 별은 수조 년을 삽니다.',
      g);
  }

  /* ---------------------------------------------------------------- 31. 은하의 계층적 병합 */
  function figGalaxyMerge() {
    var W = 320, H = 254;
    var g = '';
    g += T(160, 13, '은하의 성장 — 작은 것부터 자라는 계층적 병합', { c: C.text, s: 9.5, w: 700 });
    function frame(x, y, title, num) {
      var s = BOX(x, y, 144, 100, { f: 'rgba(255,255,255,.025)', s: 'rgba(255,255,255,.12)' });
      s += T(x + 10, y + 15, num, { c: C.acc, s: 8, w: 800, a: 'start' });
      s += T(x + 22, y + 15, title, { c: C.text, s: 7.6, w: 700, a: 'start' });
      return s;
    }
    // ① 암흑물질 헤일로
    g += frame(12, 26, '암흑물질 헤일로', '①');
    var i;
    g += CIR(84, 80, 40, { f: 'rgba(126,224,192,.03)', s: 'rgba(126,224,192,.16)', w: 1 });
    g += CIR(84, 80, 28, { f: 'rgba(126,224,192,.04)', s: 'rgba(126,224,192,.20)', w: 1 });
    for (i = 0; i < 11; i++) {
      var oo = [[-18, -14, 2.6], [-6, -22, 3], [9, -17, 2.4], [19, -6, 2.8], [16, 11, 3.2], [4, 19, 2.6], [-11, 17, 3], [-21, 5, 2.4], [0, 1, 3.8], [-2, 9, 2.2], [11, 3, 2.4]][i];
      g += CIR(84 + oo[0], 80 + oo[1], oo[2], { f: 'rgba(126,224,192,' + (0.28 + 0.12 * (i % 3)) + ')' });
    }
    g += T(84, 118, '보이지 않는 중력 우물', { c: C.mut, s: 6.6 });
    // ② 병합
    g += frame(166, 26, '계층적 병합', '②');
    g += CIR(196, 78, 10, { f: 'rgba(255,212,121,.28)', s: 'rgba(255,212,121,.6)', w: 1 });
    g += CIR(246, 86, 7, { f: 'rgba(255,212,121,.22)', s: 'rgba(255,212,121,.5)', w: 1 });
    g += ARR(212, 80, 236, 84, { c: C.acc, w: 1.2, h: 4.5 });
    g += CIR(274, 62, 4.5, { f: 'rgba(138,182,255,.35)', s: 'rgba(138,182,255,.6)', w: 0.8 });
    g += ARR(270, 68, 250, 80, { c: C.acc2, w: 1.1, h: 4 });
    g += T(238, 118, '작은 은하가 큰 은하로', { c: C.mut, s: 6.6 });
    // ③ 원반 형성
    g += frame(12, 136, '가스 냉각 → 원반', '③');
    g += '<ellipse cx="84" cy="184" rx="46" ry="14" fill="rgba(138,182,255,.12)" stroke="rgba(138,182,255,.45)" stroke-width="1"/>';
    g += P('M60 184A34 11 0 0 0 104 190', { c: 'rgba(126,224,192,.7)', w: 1.4 });
    g += P('M104 178A40 13 0 0 0 58 180', { c: 'rgba(255,212,121,.6)', w: 1.4 });
    g += CIR(84, 184, 5, { f: 'rgba(255,212,121,.5)' });
    g += ARR(84, 152, 84, 166, { c: C.acc2, w: 1.1, h: 4 });
    g += T(84, 228, '냉각된 가스가 회전 원반으로', { c: C.mut, s: 6.6 });
    // ④ 분기
    g += frame(166, 136, '분기 — 나선 vs 타원', '④');
    // 나선
    g += '<ellipse cx="200" cy="180" rx="26" ry="8" fill="none" stroke="rgba(126,224,192,.6)" stroke-width="1.1"/>';
    g += P('M182 178A20 7 0 0 0 216 182', { c: 'rgba(126,224,192,.85)', w: 1.3 });
    g += CIR(200, 180, 4, { f: 'rgba(255,212,121,.6)' });
    g += T(200, 200, '나선 (가스 많음)', { c: C.acc2, s: 6.6, w: 700 });
    // 타원
    g += '<ellipse cx="278" cy="180" rx="18" ry="12" fill="rgba(255,138,92,.16)" stroke="rgba(255,138,92,.6)" stroke-width="1.1"/>';
    g += T(278, 200, '타원 (병합·AGN)', { c: C.warm, s: 6.6, w: 700 });
    g += ARR(246, 180, 258, 180, { c: C.mut, w: 1.1, h: 4 });
    g += T(238, 226, '병합 → 별 탄생 폭발 → AGN 피드백', { c: C.mut, s: 6.2 });
    return wrap('galaxy-merge',
      W, H,
      '은하의 계층적 병합 도해. 암흑물질 헤일로가 먼저 뭉치고 가스가 냉각해 원반을 이루며, 병합과 AGN 피드백이 나선은하와 타원은하를 가른다.',
      '<b>암흑물질이 먼저, 별이 나중</b> — 암흑물질은 복사에 밀리지 않아 먼저 중력 우물을 만듭니다. 가스가 그 우물로 흘러들어 식으며 원반을 만들고, 작은 은하들이 합쳐지며 큰 은하가 됩니다. 가스를 많이 가진 채 병합하면 별 탄생이 폭발하고 AGN이 가스를 밀어내 타원은하가 되고, 원반이 살아남으면 나선은하가 됩니다.',
      g);
  }

  /* ---------------------------------------------------------------- 32. 허블 분류 */
  function figHubbleFork() {
    var W = 320, H = 210;
    var g = '';
    g += T(160, 13, '허블 분류 — 모습으로 정리한 은하의 갈래', { c: C.text, s: 9.5, w: 700 });
    function galaxy(cx, cy, rx, ry, arms, c) {
      var s = '<ellipse cx="' + cx + '" cy="' + cy + '" rx="' + rx + '" ry="' + ry + '" fill="rgba(255,255,255,.05)" stroke="' + c + '" stroke-width="1.1"/>';
      if (arms) {
        s += P('M' + (cx - rx * 0.9) + ' ' + (cy + ry * 0.4) + 'Q' + cx + ' ' + (cy - ry * 1.6) + ' ' + (cx + rx) + ' ' + (cy - ry * 0.3),
          { c: c, w: 1.2 });
        s += P('M' + (cx + rx * 0.9) + ' ' + (cy - ry * 0.4) + 'Q' + cx + ' ' + (cy + ry * 1.6) + ' ' + (cx - rx) + ' ' + (cy + ry * 0.3),
          { c: c, w: 1.2 });
      }
      return s;
    }
    // E 계열
    var e = [[10, 8], [11, 6], [12, 4.4], [12, 3.2]];
    e.forEach(function (r, i) {
      var cx = 30 + i * 26;
      g += '<ellipse cx="' + cx + '" cy="96" rx="' + r[0] + '" ry="' + r[1] + '" fill="rgba(255,138,92,.16)" stroke="rgba(255,138,92,.65)" stroke-width="1.1"/>';
      g += T(cx, 122, 'E' + (i * 2), { c: C.warm, s: 6.8 });
    });
    g += T(66, 140, '타원은하 (편평도)', { c: C.warm, s: 7, w: 700 });
    // S0
    g += galaxy(140, 96, 16, 6, 0, 'rgba(255,212,121,.75)');
    g += T(140, 122, 'S0', { c: C.acc, s: 6.8 });
    g += T(140, 140, '렌즈', { c: C.mut, s: 6.6 });
    // 포크
    g += L(156, 96, 172, 76, { c: C.line, w: 1 });
    g += L(156, 96, 172, 116, { c: C.line, w: 1 });
    var up = [[184, 74, 'Sa'], [226, 70, 'Sb'], [268, 66, 'Sc']];
    up.forEach(function (o) {
      g += galaxy(o[0], o[1], 15, 5, 2, 'rgba(126,224,192,.8)');
      g += T(o[0], o[1] + 20, o[2], { c: C.acc2, s: 6.8 });
    });
    var dn = [[184, 118, 'SBa'], [226, 122, 'SBb'], [268, 126, 'SBc']];
    dn.forEach(function (o) {
      g += '<rect x="' + (o[0] - 11) + '" y="' + (o[1] - 2) + '" width="22" height="4" rx="2" fill="rgba(138,182,255,.5)"/>';
      g += galaxy(o[0], o[1], 15, 5, 2, 'rgba(138,182,255,.8)');
      g += T(o[0], o[1] + 20, o[2], { c: C.acc3, s: 6.8 });
    });
    g += T(226, 156, '나선 (막대 나선 SB · 정상 나선 S)', { c: C.acc2, s: 7, w: 700 });
    // 불규칙
    g += P('M296 88Q306 82 306 94Q314 96 306 104Q300 110 292 102Q288 94 296 88Z', { f: 'rgba(255,255,255,.10)', c: 'rgba(255,255,255,.35)', w: 1 });
    g += T(302, 122, 'Irr', { c: C.mut, s: 7, w: 700 });
    g += T(160, 196, '오늘의 모습을 정리한 것이지, 진화 순서가 아닙니다 — 타원은하가 나선은하보다 "늙은" 것이 아닙니다', { c: C.mut, s: 6.8 });
    return wrap('hubble-fork',
      W, H,
      '허블 분류 소리굽쇠 도해. 타원은하 E0~E6, 렌즈은하 S0, 정상 나선 Sa~Sc와 막대 나선 SBa~SBc, 불규칙 은하를 모습으로 나눈다.',
      '<b>모습의 분류, 진화의 순서가 아님</b> — 허블은 은하를 타원(E), 렌즈(S0), 나선(S·SB), 불규칙(Irr)으로 정리했습니다. 뒤에 알려진 사실은 이 갈래가 나이 순서가 아니라 병합 역사와 가스 양의 차이라는 것입니다.',
      g);
  }

  /* ---------------------------------------------------------------- 33. 성운·성단의 순환 */
  function figNebulaCycle() {
    var W = 320, H = 276;
    var g = '';
    g += T(160, 13, '성운과 성단 — 별의 탄생과 죽음이 잇는 순환', { c: C.text, s: 9.5, w: 700 });
    var cx = 160, cy = 148, R = 88;
    var nodes = [
      { a: -90, t: '분자운', s: '10 K · 10⁴ cm⁻³', c: C.acc3 },
      { a: -18, t: '진스 불안정성', s: '파편화 → 원시별', c: C.acc2 },
      { a: 54, t: '산개성단', s: '같은 구름에서 태어난 별들', c: C.acc },
      { a: 126, t: '별의 죽음', s: '행성상성운 · 초신성', c: C.warm },
      { a: 198, t: '원소 풍부한 가스', s: '무거운 원소를 우주로', c: C.acc2 }
    ];
    var pos = nodes.map(function (o) {
      var r = o.a * Math.PI / 180;
      return { x: cx + Math.cos(r) * R, y: cy + Math.sin(r) * R * 0.80, o: o };
    });
    // 순환 화살표 — 원을 따라 굽은 호(화살촉 포함)
    function arcArrow(a1, a2) {
      var s = '', i, t, ang, x, y, px = 0, py = 0;
      var step = 14;
      for (i = 0; i <= step; i++) {
        t = a1 + (a2 - a1) * i / step;
        ang = t * Math.PI / 180;
        x = cx + Math.cos(ang) * R;
        y = cy + Math.sin(ang) * R * 0.80;
        s += (i ? 'L' : 'M') + n(x) + ' ' + n(y);
        if (i === step - 1) { px = x; py = y; }
      }
      var out = P(s, { c: 'rgba(126,224,192,.72)', w: 1.7 });
      out += ARR(px, py, x, y, { c: 'rgba(126,224,192,.85)', w: 1.7, h: 6 });
      return out;
    }
    for (var k = 0; k < pos.length; k++) {
      var a1 = nodes[k].a, a2 = nodes[(k + 1) % pos.length].a;
      if (k === pos.length - 1) a2 += 360;
      g += arcArrow(a1 + 22, a2 - 22);
    }
    pos.forEach(function (p) {
      g += BOX(p.x - 46, p.y - 15, 92, 30, { f: 'rgba(255,255,255,.04)', s: 'rgba(255,255,255,.16)' });
      g += T(p.x, p.y - 3, p.o.t, { c: p.o.c, s: 7.4, w: 700 });
      g += T(p.x, p.y + 9, p.o.s, { c: C.mut, s: 6 });
    });
    g += T(cx, cy - 8, '물질의 순환', { c: C.text, s: 8.4, w: 700 });
    g += T(cx, cy + 6, '별은 가스를 빌려', { c: C.mut, s: 6.6 });
    g += T(cx, cy + 17, '원소를 돌려줍니다', { c: C.mut, s: 6.6 });
    g += T(160, 258, '산개성단은 원반에서, 구상성단은 헤일로에서 — 같은 순환이지만 나이와 금속량이 다릅니다', { c: C.faint, s: 6.6 });
    return wrap('nebula-cycle',
      W, H,
      '성운과 성단의 순환 도해. 분자운이 진스 불안정성으로 무너져 원시별과 산개성단이 되고, 별의 죽음이 원소를 우주로 돌려준다.',
      '<b>별은 빌리고 갚습니다</b> — 차갑고 빽빽한 분자운이 중력으로 조각나 별이 태어나고, 같은 구름에서 태어난 별들이 산개성단을 이룹니다. 별이 죽으면 행성상성운이나 초신성 잔해로 무거운 원소를 돌려주고, 그 가스가 다시 분자운이 되어 다음 세대의 별을 만듭니다.',
      g);
  }

  /* ---------------------------------------------------------------- 34. 성운의 세 가지 얼굴 */
  function figNebulaTypes() {
    var W = 320, H = 200;
    var g = '';
    g += T(160, 13, '성운의 세 가지 얼굴 — 빛을 내고, 반사하고, 가립니다', { c: C.text, s: 9.5, w: 700 });
    function frame(x, title) {
      return BOX(x, 26, 96, 112, { f: 'rgba(255,255,255,.02)', s: 'rgba(255,255,255,.12)' }) +
        T(x + 48, 40, title, { c: C.text, s: 7.6, w: 700 });
    }
    // 발광
    g += frame(12, '발광성운');
    for (var i = 3; i >= 1; i--) {
      g += CIR(60, 96, 12 + i * 10, { f: 'rgba(255,138,92,' + (0.05 * i) + ')' });
    }
    g += STAR(60, 96, 6, C.white);
    g += STAR(44, 76, 4, C.acc);
    g += T(60, 128, 'Hα 656 nm 붉게', { c: C.warm, s: 6.4 });
    // 반사
    g += frame(112, '반사성운');
    for (var j = 3; j >= 1; j--) {
      g += CIR(160, 96, 12 + j * 9, { f: 'rgba(138,182,255,' + (0.05 * j) + ')' });
    }
    g += STAR(148, 84, 4, C.white);
    g += STAR(170, 92, 3.4, C.white);
    g += STAR(158, 106, 3, C.white);
    g += T(160, 128, '짧은 파장 산란 = 파랑', { c: C.acc3, s: 6.4 });
    // 암흑
    g += frame(212, '암흑성운');
    for (var k = 0; k < 12; k++) {
      g += CIR(232 + (k * 37) % 60, 52 + (k * 53) % 66, 1.4, { f: 'rgba(233,238,248,.6)' });
    }
    g += '<ellipse cx="260" cy="98" rx="26" ry="30" fill="rgba(5,7,15,.92)" stroke="rgba(255,255,255,.12)" stroke-width="1"/>';
    g += T(260, 128, '먼지가 뒤 빛을 가림', { c: C.mut, s: 6.4 });
    g += T(160, 156, '발광 = 스스로 빛(이온화) · 반사 = 산란 · 암흑 = 흡수 — 같은 먼지와 가스도 빛을 만나면 다르게 보입니다', { c: C.mut, s: 6.8 });
    g += T(160, 172, '죽음의 성운은 행성상성운(고리성운)과 초신성 잔해(게성운)로 나뉩니다', { c: C.acc2, s: 7, w: 700 });
    g += T(160, 188, '성운은 별이 태어나는 곳이자 별이 돌려준 물질이 모이는 곳입니다', { c: C.faint, s: 6.8 });
    return wrap('nebula-types',
      W, H,
      '발광성운·반사성운·암흑성운 세 가지를 나란히 그린 도해. 각각 이온화로 빛나고, 별빛을 산란하고, 뒤 빛을 가린다.',
      '<b>같은 재료, 다른 빛</b> — 성운은 스스로 빛을 내지 않습니다. 옆의 젊은 별이 자외선을 쏘이면 수소가 이온화되어 붉게 빛나고(발광), 먼지가 별빛을 산란하면 파랗게 보이며(반사), 뒤쪽 빛을 가리면 검은 실루엣이 됩니다(암흑).',
      g);
  }

  /* ====================================================================
     내보내기
     ==================================================================== */
  var FIG = {
    parallax: figParallax,
    eclipse: figEclipse,
    seasons: figSeasons,
    'hr-evolution': figHrEvolution,
    hubble: figHubble,
    spectral: figSpectral,
    cepheid: figCepheid,
    'sky-motion': figSky4,
    'cmb-recomb': figCmbRecomb,
    'cmb-spectrum': figCmbSpectrum,
    'cmb-peaks': figCmbPeaks,
    ladder: figLadder,
    sunspot: figSunspot,
    gravlens: figGravLens,
    'cluster-cmd': figClusterCMD,
    'small-bodies': figSmallBodies,
    binary: figBinary,
    'onion-shell': figOnionShell,
    'binding-energy': figBindingEnergy,
    'cosmic-budget': figCosmicBudget,
    'scale-factor': figScaleFactor,
    'hubble-tension': figHubbleTension,
    'blackhole': figBlackHole,
    'pulsar-kilonova': figPulsarKilonova,
    'inflation': figInflation,
    'lens-geometry': figLensGeometry,
    'jwst-l2': figJwstL2,
    'drake': figDrake,
    'kardashev': figKardashev,
    'great-filter': figGreatFilter,
    'stellar-branch': figStellarBranch,
    'galaxy-merge': figGalaxyMerge,
    'hubble-fork': figHubbleFork,
    'nebula-cycle': figNebulaCycle,
    'nebula-types': figNebulaTypes
  };
  window.LearnFigs = {
    has: function (k) { return !!FIG[k]; },
    html: function (k) { try { return FIG[k] ? FIG[k]() : ''; } catch (e) { return ''; } },
    keys: Object.keys(FIG)
  };
})();
