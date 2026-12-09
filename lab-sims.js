/* =========================================================================
   lab-sims.js — 🧪 학습관 인터랙티브 시뮬레이션 실험실 (v3.8)
   -------------------------------------------------------------------------
   슬라이더를 직접 움직여 원리를 몸으로 익히는 실험 3종:
     ① 별의 질량 → 수명 · 표면온도 · 최후 진화 (HR도 위에서)
     ② 케플러 타원 궤도 & 면적속도 일정 법칙
     ③ 도플러 효과 & 우주 적색편이 (흡수선이 움직이는 스펙트럼)
   · 모든 수치는 교과서에 실리는 근사식 그대로입니다(각 실험 아래에 식과
     적용 범위를 적었습니다). 실제 천체의 정밀 값이 아니라 '경향'을 보는 실험입니다.
   · 학습관 4번째 탭(#learnLabBody)에 그려집니다.
   ========================================================================= */
window.LabSims = (function () {
  'use strict';
  var DEG = Math.PI / 180, RAD = Math.PI / 180;
  var T_SUN = 5772, L_SUN = 1, GYR = 1e9;

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nf(v, d) {
    if (v == null || !isFinite(v)) return '—';
    return Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d == null ? 1 : d, minimumFractionDigits: 0 });
  }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  /* 흑체 온도 → 화면 색 (Tanner Helland 근사). 1,000~40,000 K 에서 자연스럽습니다. */
  function kelvinRGB(k) {
    var t = clamp(k, 1000, 40000) / 100, r, g, b;
    if (t <= 66) r = 255; else { r = t - 60; r = 329.698727446 * Math.pow(r, -0.1332047592); }
    if (t <= 66) g = 99.4708025861 * Math.log(t) - 161.1195681661;
    else g = 288.1221695283 * Math.pow(t - 60, -0.0755148492);
    if (t >= 66) b = 255; else if (t <= 19) b = 0; else b = 138.5177312231 * Math.log(t - 10) - 305.0447927307;
    return [clamp(r, 0, 255) | 0, clamp(g, 0, 255) | 0, clamp(b, 0, 255) | 0];
  }
  function rgbCss(c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (a == null ? 1 : a) + ')'; }

  /* 검증이 읽기 쉬운 자리 — heat(0~1)를 받아 그 자리의 배경광을 더합니다. */
  function fg() { return getComputedStyle(document.body).getPropertyValue('--text').trim() || '#eef2fb'; }
  function muted() { return getComputedStyle(document.body).getPropertyValue('--muted').trim() || '#9fb0c9'; }
  function faint() { return getComputedStyle(document.body).getPropertyValue('--faint').trim() || '#6b7a90'; }
  function accent() { return getComputedStyle(document.body).getPropertyValue('--accent').trim() || '#ffd479'; }
  function border() { return getComputedStyle(document.body).getPropertyValue('--border').trim() || 'rgba(255,255,255,.12)'; }

  /* ---------------------------------------------------- 공통 실험 틀 */
  function makeSim(host, cfg) {
    var wrap = document.createElement('div');
    wrap.className = 'sim lsim';
    wrap.setAttribute('data-sim', cfg.id);
    var ctrls = (cfg.controls || []).map(function (c) {
      return '<label class="sim-ctrl"><span class="sim-ctrl-label">' + esc(c.label) + '</span>' +
        '<input type="range" data-k="' + c.k + '" min="' + c.min + '" max="' + c.max + '" step="' + c.step + '" value="' + c.value + '" aria-label="' + esc(c.label) + '">' +
        '<output class="sim-ctrl-val" data-out="' + c.k + '"></output></label>';
    }).join('');
    wrap.innerHTML =
      '<div class="sim-head"><h4>' + cfg.title + '</h4>' +
      '<div class="sim-btns"><button class="mini-btn" type="button" data-act="play">▶ ' + (cfg.playLabel || '재생') + '</button>' +
      '<button class="mini-btn" type="button" data-act="reset">↺ 처음</button></div></div>' +
      '<div class="sim-canvas"><canvas aria-label="' + esc(cfg.label || cfg.title) + '"></canvas></div>' +
      '<div class="sim-readout" aria-live="polite"></div>' +
      '<div class="sim-controls">' + ctrls + '</div>' +
      (cfg.hint ? '<p class="sim-hint">' + cfg.hint + '</p>' : '');
    host.appendChild(wrap);

    var cv = wrap.querySelector('canvas');
    var ctx = cv.getContext('2d');
    var ro = wrap.querySelector('.sim-readout');
    var S = {};
    (cfg.controls || []).forEach(function (c) { S[c.k] = c.value; });
    var T = { t: 0, playing: false, raf: null, last: 0 };

    wrap.querySelectorAll('input[type="range"]').forEach(function (inp) {
      inp.addEventListener('input', function () {
        S[inp.getAttribute('data-k')] = Number(inp.value);
        paint();
      });
    });
    wrap.addEventListener('click', function (e) {
      var b = e.target.closest('[data-act]');
      if (!b) return;
      var act = b.getAttribute('data-act');
      if (act === 'play') {
        T.playing = !T.playing;
        b.textContent = T.playing ? '⏸ ' + (cfg.pauseLabel || '멈춤') : '▶ ' + (cfg.playLabel || '재생');
        b.classList.toggle('is-on', T.playing);
        if (T.playing) { T.last = 0; loop(0); } else if (T.raf) { cancelAnimationFrame(T.raf); T.raf = null; }
      } else if (act === 'reset') {
        T.t = 0; T.playing = false;
        if (T.raf) { cancelAnimationFrame(T.raf); T.raf = null; }
        var pb = wrap.querySelector('[data-act="play"]');
        if (pb) { pb.textContent = '▶ ' + (cfg.playLabel || '재생'); pb.classList.remove('is-on'); }
        (cfg.controls || []).forEach(function (c) { S[c.k] = c.value; });
        wrap.querySelectorAll('input[type="range"]').forEach(function (inp) { inp.value = String(S[inp.getAttribute('data-k')]); });
        paint();
      }
    });

    function size() {
      var w = cv.parentNode.clientWidth || 320;
      var dpr = Math.min(2, window.devicePixelRatio || 1);
      var h = Math.round(clamp(w * 0.62, 210, 340));
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      cv.style.height = h + 'px';
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return { W: w, H: h };
    }

    function paint() {
      var d = size();
      ctx.clearRect(0, 0, d.W, d.H);
      var rows = [];
      try { rows = cfg.draw(ctx, d.W, d.H, S, T) || []; } catch (err) { rows = [['오류', String(err && err.message || err)]]; }
      if (rows && rows.length) {
        ro.innerHTML = rows.map(function (r) {
          var wide = String(r[1]).replace(/<[^>]*>/g, '').length > 26;
          return '<span class="sim-ro' + (r[2] ? ' is-key' : '') + (wide ? ' is-wide' : '') + '"><span>' + esc(r[0]) + '</span><strong>' + (r[1]) + '</strong></span>';
        }).join('');
      }
      wrap.querySelectorAll('output[data-out]').forEach(function (o) {
        var k = o.getAttribute('data-out');
        var c = (cfg.controls || []).filter(function (x) { return x.k === k; })[0];
        o.textContent = c && c.fmt ? c.fmt(S[k]) : nf(S[k], 1);
      });
    }

    function loop(ts) {
      if (!T.playing) return;
      if (!T.last) T.last = ts;
      var dt = Math.min(0.05, (ts - T.last) / 1000);
      T.last = ts;
      T.t += dt;
      if (cfg.tick) cfg.tick(S, T, dt);
      paint();
      T.raf = requestAnimationFrame(loop);
    }

    if (window.ResizeObserver) new ResizeObserver(function () { paint(); }).observe(cv.parentNode);
    setTimeout(paint, 0);
    paint();
    return { paint: paint, wrap: wrap, S: S, T: T };
  }

  /* ==================================================================
     ① 별의 질량 → 수명 · 표면온도 · 최후 진화
     · 주계열: L ≈ M^3.5 (M≳1), R ≈ M^0.8, T = T☉(L/R²)^0.25
     · 수명: t ≈ 10 Gyr × M^-2.5  (질량이 클수록 연료를 훨씬 빠르게 태웁니다)
     · 최후: 8 M☉ 이상은 철 핵이 무너져 초신성 → 중성자별(≲25 M☉) / 블랙홀
     ================================================================== */
  function simMass(host) {
    function star(m) {
      var L = Math.pow(m, 3.5);
      var R = Math.pow(m, 0.8);
      var Tk = T_SUN * Math.pow(L / (R * R), 0.25);
      var life = 10 * Math.pow(m, -2.5);          // Gyr
      var fate, fateNote, fateColor;
      if (m < 8) {
        fate = '백색왜성'; fateColor = '#cfe3ff';
        fateNote = '적색거성 → 행성상성운 → 탄소·산소 백색왜성(지구 크기, 약 0.6 M☉)';
      } else if (m < 25) {
        fate = '중성자별'; fateColor = '#9fd8ff';
        fateNote = '초신성(II형) 폭발 → 지름 20 km 남짓 중성자별';
      } else {
        fate = '블랙홀'; fateColor = '#b48cff';
        fateNote = '초신성 폭발 뒤 중심핵이 블랙홀로 붕괴(경계는 회전·금속함량에 따라 20~25 M☉)';
      }
      return { L: L, R: R, T: Tk, life: life, fate: fate, fateNote: fateNote, fateColor: fateColor };
    }

    return makeSim(host, {
      id: 'mass', title: '⭐ 별의 질량 → 수명 · 최후', playLabel: '수명 흐름 보기', pauseLabel: '수명 흐름 멈춤',
      label: '별의 질량에 따른 HR도 위치',
      controls: [{ k: 'm', label: '별의 질량 (태양 = 1)', min: 0.5, max: 40, step: 0.5, value: 1, fmt: function (v) { return nf(v, 1) + ' M☉'; } }],
      hint: '태양(1 M☉)의 주계열 수명을 약 100억 년(10 Gyr)으로 두면 <b>수명 ≈ 10 Gyr × (질량)^−2.5</b>입니다. 질량이 10배면 연료는 10배지만 밝기는 3,000배가 넘어 수명은 1/300로 줄어듭니다. 그래서 파란 별은 짧게 살고, 빨간 왜성은 우주 나이보다 오래 삽니다.',
      tick: function (S, T) { if (T.t > 6) T.t = 0; },
      draw: function (ctx, W, H, S, T) {
        var m = S.m, st = star(m), col = kelvinRGB(st.T);
        var pad = 34, w = W - pad * 2, h = H - pad * 2;
        /* HR도 축 — 오른쪽이 차가운 별(교과서식) */
        ctx.strokeStyle = border(); ctx.lineWidth = 1;
        ctx.strokeRect(pad, pad * 0.6, w, h);
        var tMin = 2500, tMax = 40000;
        function xOf(t) { return pad + w * (Math.log(tMax) - Math.log(clamp(t, tMin, tMax))) / (Math.log(tMax) - Math.log(tMin)); }
        function yOf(l) { return pad * 0.6 + h * (1 - clamp((Math.log10(clamp(l, 1e-4, 1e6)) + 4) / 10, 0, 1)); }
        ctx.fillStyle = faint(); ctx.font = '600 9px system-ui, sans-serif'; ctx.textAlign = 'center';
        ['40,000 K', '10,000 K', '5,000 K', '3,000 K'].forEach(function (lb, i) {
          var t = [40000, 10000, 5000, 3000][i];
          ctx.fillText(lb, xOf(t), pad * 0.6 + h + 12);
        });
        ctx.save(); ctx.translate(11, pad * 0.6 + h / 2); ctx.rotate(-Math.PI / 2);
        ctx.fillText('광도 (태양 = 1)', 0, 0); ctx.restore();
        ctx.textAlign = 'left';
        ctx.fillText('← 뜨거움 (O·B)', pad + 4, pad * 0.6 + 12);
        ctx.textAlign = 'right';
        ctx.fillText('차가움 (K·M) →', pad + w - 4, pad * 0.6 + 12);
        /* 주계열 곡선 */
        ctx.beginPath();
        for (var mm = 0.5; mm <= 40; mm += 0.5) {
          var s2 = star(mm);
          var x = xOf(s2.T), y = yOf(s2.L);
          if (mm === 0.5) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = 'rgba(140,180,255,.55)'; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = muted(); ctx.font = '600 9px system-ui, sans-serif';
        ctx.fillText('주계열', xOf(9000) + 6, yOf(200) - 6);
        /* 태양 표시 */
        var sun = star(1);
        ctx.beginPath(); ctx.arc(xOf(sun.T), yOf(sun.L), 3, 0, Math.PI * 2);
        ctx.fillStyle = '#ffd479'; ctx.fill();
        /* 지금 별 */
        var c = kelvinRGB(st.T);
        var glow = ctx.createRadialGradient(xOf(st.T), yOf(st.L), 0, xOf(st.T), yOf(st.L), 22);
        glow.addColorStop(0, rgbCss(c, .9)); glow.addColorStop(1, rgbCss(c, 0));
        ctx.fillStyle = glow;
        ctx.beginPath(); ctx.arc(xOf(st.T), yOf(st.L), 22, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(xOf(st.T), yOf(st.L), clamp(3 + Math.log10(st.R + 1) * 2.4, 3, 11), 0, Math.PI * 2);
        ctx.fillStyle = rgbCss(c, 1); ctx.fill();
        /* 수명 막대 */
        var barY = H - 12, barW = W - pad * 2;
        var frac = clamp(Math.log10(st.life * GYR / 1e6) / 6, 0, 1);   // 1 Myr ~ 1 Tyr
        ctx.fillStyle = 'rgba(255,255,255,.09)';
        ctx.fillRect(pad, barY, barW, 5);
        ctx.fillStyle = rgbCss(c, .95);
        ctx.fillRect(pad, barY, barW * frac, 5);
        ctx.fillStyle = faint(); ctx.font = '600 9px system-ui, sans-serif'; ctx.textAlign = 'left';
        ctx.fillText('수명', pad, barY - 5);
        ctx.textAlign = 'right';
        ctx.fillText(st.life > 1 ? nf(st.life, 1) + ' Gyr' : nf(st.life * 1000, 0) + ' Myr', pad + barW, barY - 5);
        return [
          ['표면 온도', nf(st.T, 0) + ' K', true],
          ['밝기(광도)', nf(st.L, st.L >= 100 ? 0 : 2) + ' L☉'],
          ['반지름', nf(st.R, 2) + ' R☉'],
          ['주계열 수명', st.life >= 0.1 ? nf(st.life, 1) + ' Gyr (약 ' + nf(st.life * 10, 0) + '억 년)' : nf(st.life * 1000, 0) + '백만 년', true],
          ['최후 단계', '<span style="color:' + st.fateColor + '">' + esc(st.fate) + '</span>', true],
          ['진화 경로', esc(st.fateNote)]
        ];
      }
    });
  }

  /* ==================================================================
     ② 케플러 타원 궤도 & 면적속도 일정 법칙
     · r = a(1−e²)/(1+e·cosν)   · v = √(GM(2/r − 1/a))
     · 같은 시간에 쓸고 지나간 면적은 항상 같습니다(각운동량 보존).
     ================================================================== */
  function simKepler(host) {
    var GM = 4 * Math.PI * Math.PI;   // AU³/yr² (태양 질량 기준)
    function speedAt(r) { return Math.sqrt(GM * (2 / r - 1)); }   // AU/yr
    return makeSim(host, {
      id: 'kepler', title: '🪐 케플러 타원 궤도 · 면적속도 일정', playLabel: '공전 재생', pauseLabel: '공전 멈춤',
      label: '타원 궤도 위 행성의 공전',
      controls: [{ k: 'e', label: '이심률 e', min: 0, max: 0.8, step: 0.02, value: 0.5, fmt: function (v) { return nf(v, 2); } }],
      hint: '이심률이 커질수록 근일점에서 빠르게, 원일점에서 느리게 움직입니다 — 쓸고 지나간 <b>면적</b>은 같습니다(케플러 제2법칙). 태양은 타원의 중심이 아니라 <b>초점</b>에 있습니다.',
      tick: function (S, T, dt) {
        /* 편심근 E 를 일정하게 돌리면 근일점에서 실제로 빨라집니다(면적속도 일정). */
        T.t += dt * 0.55 * (1 - S.e * 0.35);
      },
      draw: function (ctx, W, H, S, T) {
        var e = S.e, a = 1, b = a * Math.sqrt(1 - e * e), cxa = a * e;
        /* v3.121 — 이심률이 커져도 궤도가 캔버스를 벗어나지 않게.
           화면에는 초점(태양)이 아니라 **타원 전체**가 들어와야 합니다. 타원의 가로 폭은
           2a(1+e)까지 벌어지므로 그 폭과 세로 폭(2b)으로 배율을 잡고, 타원 중심을 화면
           가운데에 둡니다(초점은 그 왼쪽으로 a·e만큼 치우침). */
        var padX = 34, padY = 30;
        var sc = Math.min((W - padX * 2) / (2 * a * (1 + e)), (H - padY * 2) / (2 * b));
        var cy = H / 2;
        /* 타원 전체가 화면 가운데에 오도록 초점(태양)을 오른쪽으로 a·e·sc 만큼 옮깁니다.
           궤도 x 범위는 초점 기준 −a(1+e) ~ +a(1−e) 이므로, 이렇게 두면 좌우가 대칭입니다. */
        var focusX = W / 2 + a * e * sc;
        function P(nu) {   // 진근점이각 → 화면 좌표(태양 = 초점)
          var r = a * (1 - e * e) / (1 + e * Math.cos(nu));
          return { x: focusX + r * Math.cos(nu) * sc, y: cy - r * Math.sin(nu) * sc };
        }
        /* 궤도 */
        ctx.beginPath();
        for (var i = 0; i <= 360; i += 2) { var p = P(i * DEG); if (i === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y); }
        ctx.strokeStyle = 'rgba(160,190,255,.5)'; ctx.lineWidth = 1.6; ctx.stroke();
        /* 같은 시간 → 같은 면적: 근일점·원일점에서 각각 1/12 주기를 칠합니다 */
        var nuFromE = function (E) { return 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2)); };
        var n1 = nuFromE(0.0), n2 = nuFromE(2 * Math.PI / 12);
        var sunX2 = focusX;
        ctx.save();
        ctx.strokeStyle = 'rgba(126,224,192,.85)'; ctx.lineWidth = 1.2;
        ctx.beginPath();
        for (var k = 0; k <= 24; k++) { var p = P(k * (n2 - n1) / 24); if (k === 0) ctx.moveTo(sunX2, cy); ctx.lineTo(p.x, p.y); }
        ctx.closePath(); ctx.fillStyle = 'rgba(126,224,192,.20)'; ctx.fill(); ctx.stroke();
        /* 원일점 쪽 같은 시간(π 근처) */
        var e1 = Math.PI, e2 = Math.PI + 2 * Math.PI / 12;
        var q1 = nuFromE(e1), q2 = nuFromE(e2);
        ctx.beginPath();
        for (var k2 = 0; k2 <= 24; k2++) { var p2 = P(q1 + (q2 - q1) * k2 / 24); if (k2 === 0) ctx.moveTo(sunX2, cy); ctx.lineTo(p2.x, p2.y); }
        ctx.closePath(); ctx.fillStyle = 'rgba(255,212,121,.18)'; ctx.fill(); ctx.stroke();
        ctx.restore();
        /* 태양(초점) */
        ctx.beginPath(); ctx.arc(sunX2, cy, 7, 0, Math.PI * 2);
        var sg = ctx.createRadialGradient(sunX2, cy, 0, sunX2, cy, 14);
        sg.addColorStop(0, 'rgba(255,230,150,1)'); sg.addColorStop(1, 'rgba(255,190,80,0)');
        ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(sunX2, cy, 14, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(sunX2, cy, 5.5, 0, Math.PI * 2); ctx.fillStyle = '#ffe9a8'; ctx.fill();
        /* 행성 — 편심근 E 를 시간에 비례해 돌립니다 */
        var E = (T.t * 1.0) % (2 * Math.PI);
        var nu = nuFromE(E);
        var pos = P(nu);
        var r = a * (1 - e * e) / (1 + e * Math.cos(nu));
        var v = speedAt(r);
        /* 속도 화살표(궤도 접선) */
        var p3 = P(nu + 0.02);
        var dx = p3.x - pos.x, dy = p3.y - pos.y, dl = Math.hypot(dx, dy) || 1;
        var len = clamp(v * 12, 10, 46);
        ctx.strokeStyle = 'rgba(126,224,192,.9)'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(pos.x, pos.y);
        ctx.lineTo(pos.x + dx / dl * len, pos.y + dy / dl * len); ctx.stroke();
        ctx.beginPath(); ctx.arc(pos.x, pos.y, 6, 0, Math.PI * 2);
        ctx.fillStyle = '#8ab6ff'; ctx.fill();
        ctx.strokeStyle = 'rgba(255,255,255,.6)'; ctx.lineWidth = 1; ctx.stroke();
        /* 라벨 */
        ctx.font = '600 9.5px system-ui, sans-serif'; ctx.textAlign = 'left';
        ctx.fillStyle = 'rgba(126,224,192,.95)';
        ctx.fillText('근일점 — 같은 시간에 넓은 면적', 8, 14);
        ctx.fillStyle = 'rgba(255,212,121,.95)';
        ctx.fillText('원일점 — 같은 시간, 좁고 긴 면적', 8, 27);
        var rP = a * (1 - e), rA = a * (1 + e);
        return [
          ['근일점 거리', nf(rP, 3) + ' AU'],
          ['원일점 거리', nf(rA, 3) + ' AU'],
          ['근일점 속도', nf(speedAt(rP) * 4.74047, 2) + ' km/s', true],
          ['원일점 속도', nf(speedAt(rA) * 4.74047, 2) + ' km/s', true],
          ['속도 비 (근/원)', nf((rA / rP), 2) + '배'],
          ['지금 거리·속도', nf(r, 3) + ' AU · ' + nf(v * 4.74047, 2) + ' km/s']
        ];
      }
    });
  }

  /* ==================================================================
     ③ 도플러 효과 & 우주 적색편이
     · z = √((1+β)/(1−β)) − 1  (β = v/c)
     · 관측 파장 λ_obs = λ_rest × (1+z)
     · 허블 법칙(가까운 우주 근사) 거리 d ≈ (c·z)/H₀, H₀ = 70 km/s/Mpc
     ================================================================== */
  var LINES = [
    { nm: 393.37, name: 'Ca K', col: '#b9a6ff' },
    { nm: 486.13, name: 'Hβ', col: '#8ad7ff' },
    { nm: 500.68, name: 'O III', col: '#7ef0d0' },
    { nm: 517.7, name: 'Mg b', col: '#a8e06a' },
    { nm: 589.29, name: 'Na D', col: '#ffd479' },
    { nm: 656.28, name: 'Hα', col: '#ff8a8a' }
  ];

  function simRedshift(host) {
    var C = 299792.458, H0 = 70;
    return makeSim(host, {
      id: 'redshift', title: '🌈 도플러 효과 · 우주 적색편이', playLabel: '은하 흐름 보기', pauseLabel: '은하 흐름 멈춤',
      label: '흡수선이 이동하는 스펙트럼',
      controls: [
        { k: 'v', label: '후퇴 속도 (광속 대비)', min: 0, max: 0.95, step: 0.01, value: 0.03, fmt: function (v) { return nf(v * 100, 0) + '% c'; } }
      ],
      hint: '은하가 멀어지면 빛의 파장이 늘어나 흡수선이 <b>붉은 쪽(오른쪽)</b>으로 밀립니다. z 는 파장이 늘어난 비율(λ_obs/λ_rest − 1)이고, 가까운 은하에서는 허블 법칙으로 거리와 이어집니다(먼 우주는 우주론적 적색편이).',
      tick: function (S, T, dt) { T.t += dt; },
      draw: function (ctx, W, H, S, T) {
        /* v3.121 — 재생을 누르면 실제로 움직입니다. 슬라이더 값까지 후퇴 속도를
           0 → 최대값으로 왕복시키며, 흡수선이 붉은 쪽으로 밀렸다 돌아옵니다. */
        var wave = T.playing ? (0.5 - 0.5 * Math.cos(T.t * 0.9)) : 1;
        var beta = clamp(S.v * wave, 0, 0.95);
        var z = Math.sqrt((1 + beta) / (1 - beta)) - 1;
        var lam0 = 380, lam1 = 900;
        var padX = 12, barY = H * 0.42, barH = 54;
        var barW = W - padX * 2;
        function xOf(nm) { return padX + barW * clamp((nm - lam0) / (lam1 - lam0), 0, 1); }
        /* 스펙트럼 바탕 — 파장별 색 */
        for (var x = 0; x < barW; x++) {
          var nm = lam0 + (lam1 - lam0) * x / barW;
          var c = wavelengthRGB(nm);
          ctx.fillStyle = rgbCss(c, 1);
          ctx.fillRect(padX + x, barY, 1.2, barH);
        }
        /* 기준 흡수선(회색)과 관측 흡수선(검은 선 + 색 이름표) */
        LINES.forEach(function (L) {
          var xr = xOf(L.nm), xo = xOf(L.nm * (1 + z));
          ctx.strokeStyle = 'rgba(0,0,0,.45)';
          ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(xr, barY); ctx.lineTo(xr, barY + barH); ctx.stroke();
          ctx.strokeStyle = '#05070f'; ctx.lineWidth = 2.4;
          ctx.beginPath(); ctx.moveTo(xo, barY); ctx.lineTo(xo, barY + barH); ctx.stroke();
          if (Math.abs(xo - xr) > 3) {
            ctx.strokeStyle = 'rgba(255,255,255,.55)'; ctx.lineWidth = 1;
            ctx.setLineDash([2, 2]);
            ctx.beginPath(); ctx.moveTo(xr, barY - 8); ctx.lineTo(xo, barY - 8); ctx.stroke();
            ctx.setLineDash([]);
          }
        });
        ctx.fillStyle = faint(); ctx.font = '600 9px system-ui, sans-serif';
        ['400', '500', '600', '700', '800', '900'].forEach(function (nm, ni, arr) {
          var x = xOf(Number(nm));
          /* 오른쪽 끝 「900 nm」가 잘리지 않게 양 끝은 안쪽으로 정렬합니다. */
          ctx.textAlign = ni === 0 ? 'left' : ni === arr.length - 1 ? 'right' : 'center';
          ctx.fillText(nm + ' nm', x, barY + barH + 12);
        });
        /* 흡수선 이름 — 관측된 자리 아래에 두 줄로 엇갈려 적습니다(겹침 방지). */
        ctx.font = '700 9px system-ui, sans-serif';
        LINES.forEach(function (L, li) {
          var xo = xOf(L.nm * (1 + z));
          ctx.fillStyle = L.col;
          ctx.textAlign = 'center';
          ctx.fillText(L.name, xo, barY + barH + 26 + (li % 2) * 11);
        });
        /* 위: 원래 스펙트럼, 아래: 관측 */
        ctx.textAlign = 'left'; ctx.font = '700 10px system-ui, sans-serif';
        ctx.fillStyle = muted();
        ctx.fillText('실험실 기준선 (정지한 기체)', padX, barY - 16);
        /* 화살표: 적색 이동 */
        var hA = 656.28, x0 = xOf(hA), x1 = xOf(hA * (1 + z));
        ctx.strokeStyle = 'rgba(255,138,138,.9)'; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(x0, barY - 26); ctx.lineTo(Math.max(x0 + 2, x1), barY - 26); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(Math.max(x0 + 2, x1), barY - 30); ctx.lineTo(Math.max(x0 + 2, x1) + 5, barY - 26);
        ctx.lineTo(Math.max(x0 + 2, x1), barY - 22); ctx.fillStyle = 'rgba(255,138,138,.9)'; ctx.fill();
        ctx.fillStyle = 'rgba(255,138,138,.95)'; ctx.font = '700 9px system-ui, sans-serif';
        var haTxt = 'Hα ' + nf(hA * (1 + z), 1) + ' nm';
        var haX = Math.max(x0 + 6, x1 + 8);
        if (haX + ctx.measureText(haTxt).width > W - 4) { ctx.textAlign = 'right'; haX = W - 4; } else ctx.textAlign = 'left';
        ctx.fillText(haTxt, haX, barY - 30);
        /* 아래: 파장 늘어남 비율 막대 */
        var by = H - 26, bw = W - padX * 2;
        ctx.fillStyle = 'rgba(255,255,255,.10)'; ctx.fillRect(padX, by, bw, 6);
        ctx.fillStyle = 'rgba(255,138,138,.85)'; ctx.fillRect(padX, by, bw * clamp(z / 2, 0, 1), 6);
        ctx.fillStyle = faint(); ctx.font = '600 9px system-ui, sans-serif'; ctx.textAlign = 'left';
        ctx.fillText('적색편이 z = 0', padX, by - 4);
        ctx.textAlign = 'right'; ctx.fillText('z = 2', padX + bw, by - 4);
        var vKm = beta * C;
        var dMpc = z < 0.3 ? z * C / H0 : null;   // 가까운 우주 근사만 정직하게
        return [
          ['적색편이 z', nf(z, 3), true],
          ['후퇴 속도', nf(vKm, 0) + ' km/s'],
          ['Hα 관측 파장', nf(656.28 * (1 + z), 1) + ' nm (기준 656.3)', true],
          ['파장 늘어난 비율', '+' + nf(z * 100, 1) + ' %'],
          ['허블 거리(근사)', dMpc == null ? '먼 우주 — 우주론 계산 필요' : nf(dMpc, 0) + ' Mpc (' + nf(dMpc * 3.26, 0) + '백만 광년)'],
          ['보이는 색', z < 0.02 ? '거의 그대로' : z < 0.2 ? '살짝 붉게' : z < 1 ? '뚜렷이 붉게' : '적외선으로 밀려남']
        ];
      }
    });
  }

  /* 파장(nm) → 대략적인 가시광 색 */
  function wavelengthRGB(nm) {
    var r = 0, g = 0, b = 0;
    if (nm >= 380 && nm < 440) { r = -(nm - 440) / 60; b = 1; }
    else if (nm < 490) { g = (nm - 440) / 50; b = 1; }
    else if (nm < 510) { g = 1; b = -(nm - 510) / 20; }
    else if (nm < 580) { r = (nm - 510) / 70; g = 1; }
    else if (nm < 645) { r = 1; g = -(nm - 645) / 65; }
    else if (nm <= 780) { r = 1; }
    else { r = 0.35; g = 0.12; b = 0.06; }   // 적외선 쪽은 어두운 붉은색으로
    var f = 1;
    if (nm < 420) f = 0.35 + 0.65 * (nm - 380) / 40;
    else if (nm > 700) f = 0.35 + 0.65 * (780 - Math.min(nm, 780)) / 80;
    return [Math.round(255 * clamp(r * f, 0, 1)), Math.round(255 * clamp(g * f, 0, 1)), Math.round(255 * clamp(b * f, 0, 1))];
  }

  /* --------------------------------------------------------------- 렌더 */
  function render() {
    var host = $('#learnLabBody');
    if (!host || host.dataset.built) return;
    host.dataset.built = '1';
    host.innerHTML =
      '<div class="lsim-intro">' +
      '  <p><b>슬라이더를 움직이는 순간 결과가 바뀝니다</b> — 별의 수명·최후, 이심률에 따른 궤도, 흡수선의 적색 이동을 직접 확인하세요.</p>' +
      '</div>' +
      '<div class="lsim-grid"><div data-lsim="mass" class="lsim-slot"></div>' +
      '<div data-lsim="kepler" class="lsim-slot"></div>' +
      '<div data-lsim="redshift" class="lsim-slot"></div></div>' +
      '<p class="sim-hint lsim-foot">수치는 교과서 근사식으로 계산한 <b>경향</b>입니다(별: L≈M³·⁵, 수명≈10 Gyr·M⁻²·⁵ / 궤도: 케플러 법칙 / 적색편이: 특수상대론 + 허블 법칙). 실제 천체의 정밀 값은 질량·금속함량·회전에 따라 달라집니다.</p>';
    var slots = host.querySelectorAll('[data-lsim]');
    if (slots[0]) simMass(slots[0]);
    if (slots[1]) simKepler(slots[1]);
    if (slots[2]) simRedshift(slots[2]);
  }

  function boot() { render(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    render: render,
    star: function (m) {
      var L = Math.pow(m, 3.5), R = Math.pow(m, 0.8);
      return { L: L, R: R, T: T_SUN * Math.pow(L / (R * R), 0.25), life: 10 * Math.pow(m, -2.5),
        fate: m < 8 ? '백색왜성' : m < 25 ? '중성자별' : '블랙홀' };
    },
    kepler: function (e, nuDeg) {
      var a = 1, r = a * (1 - e * e) / (1 + e * Math.cos(nuDeg * DEG));
      var GM = 4 * Math.PI * Math.PI;
      return { r: r, vKm: Math.sqrt(GM * (2 / r - 1)) * 4.74047 };
    },
    /* 검증용 — 이심률 e·캔버스 W×H 에서 궤도(타원)가 차지하는 화면 범위. */
    keplerFit: function (e, W, H) {
      var a = 1, b = Math.sqrt(1 - e * e), padX = 34, padY = 30;
      var sc = Math.min((W - padX * 2) / (2 * a * (1 + e)), (H - padY * 2) / (2 * b));
      var cy = H / 2, focusX = W / 2 + a * e * sc;
      return { minX: focusX - a * (1 + e) * sc, maxX: focusX + a * (1 - e) * sc,
        minY: cy - b * sc, maxY: cy + b * sc, W: W, H: H };
    },
    redshift: function (beta) {
      var z = Math.sqrt((1 + beta) / (1 - beta)) - 1;
      return { z: z, vKm: beta * 299792.458, haNm: 656.28 * (1 + z), dMpc: z * 299792.458 / 70 };
    }
  };
})();
