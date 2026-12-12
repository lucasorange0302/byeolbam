/* =========================================================================
   night-card.js — 🖼 「오늘 밤 카드」 (v3.145)
   · 「오늘 밤」 화면의 10초 요약을 **그대로 담은 그림 카드**(1080×1350 PNG)를
     이 기기에서만 그립니다 — 외부 API·CDN·폰트 내려받기 없이 오프라인에서도 됩니다.
   · 재료는 app.js 의 OneulBam.nightCardData() 하나입니다. 화면에 적힌 점수·달·어둠·구름·
     맨눈 추천 3이 그림에서도 같은 값이 되도록, 숫자를 여기서 다시 계산하지 않습니다.
   · 저장은 canvas.toBlob → <a download>, 공유는 navigator.share(파일)이 되는 기기에서만
     버튼을 보입니다(아이폰 사파리·크롬 안드로이드). 둘 다 없으면 「이미지로 저장」만.
   · 레드라이트 모드에서는 붉은 팔레트로 그립니다(밤에 눈부시지 않게).
   ========================================================================= */
(function () {
  'use strict';

  var W = 1080, H = 1350;
  var FONT = '"Pretendard","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",system-ui,-apple-system,"Segoe UI",sans-serif';
  var last = null;          // 마지막으로 그린 {canvas, data, lines}
  var openState = false;
  var prevFocus = null;

  function pal(red) {
    return red ? {
      bg0: '#1b0603', bg1: '#2a0a05', bg2: '#0e0200',
      ink: '#ffd9c6', sub: '#ff9d76', dim: '#c9704f',
      accent: '#ff6a3d', accent2: '#ffb08a', line: 'rgba(255,120,80,.22)',
      track: 'rgba(255,140,100,.18)'
    } : {
      bg0: '#060a18', bg1: '#0b1330', bg2: '#04060f',
      ink: '#eaf1ff', sub: '#9fb0cf', dim: '#71809f',
      accent: '#7ee0c0', accent2: '#ffd479', line: 'rgba(255,255,255,.12)',
      track: 'rgba(255,255,255,.10)'
    };
  }

  /* ------------------------------------------------ 배경(별·은하수 띠·광운) */
  function seedOf(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = (h * 16777619) >>> 0; }
    return h || 12345;
  }
  function rng(seed) {
    var s = seed % 2147483647;
    if (s <= 0) s += 2147483646;
    return function () { s = (s * 16807) % 2147483647; return s / 2147483647; };
  }
  function glow(ctx, x, y, r, color) {
    var g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }

  function paintBackground(ctx, P, seed, red) {
    var g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, P.bg0);
    g.addColorStop(0.55, P.bg1);
    g.addColorStop(1, P.bg2);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    glow(ctx, W * 0.84, H * 0.12, 640, red ? 'rgba(255,96,52,.16)' : 'rgba(86,138,255,.15)');
    glow(ctx, W * 0.10, H * 0.74, 720, red ? 'rgba(255,60,30,.10)' : 'rgba(126,96,224,.12)');

    /* 은하수 띠 — 아주 옅은 대각선 띠 하나(그림이 평면으로 보이지 않게) */
    ctx.save();
    ctx.translate(W * 0.5, H * 0.44);
    ctx.rotate(-0.44);
    var lg = ctx.createLinearGradient(0, -280, 0, 280);
    lg.addColorStop(0, 'rgba(255,255,255,0)');
    lg.addColorStop(0.5, red ? 'rgba(255,130,90,.09)' : 'rgba(198,218,255,.09)');
    lg.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = lg;
    ctx.fillRect(-960, -280, 1920, 560);
    ctx.restore();

    /* 별 — 날짜·지역으로 고정된 씨앗이라 같은 밤에는 같은 그림이 나옵니다 */
    var rnd = rng(seed);
    for (var i = 0; i < 260; i++) {
      var x = rnd() * W, y = rnd() * H;
      var r = 0.6 + rnd() * (rnd() > 0.92 ? 2.2 : 1.3);
      var a = 0.25 + rnd() * 0.6;
      ctx.beginPath();
      ctx.fillStyle = 'rgba(255,255,255,' + a.toFixed(3) + ')';
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
      if (r > 2.2) {
        ctx.beginPath();
        ctx.strokeStyle = 'rgba(255,255,255,.16)';
        ctx.lineWidth = 1;
        ctx.moveTo(x - r * 3, y); ctx.lineTo(x + r * 3, y);
        ctx.moveTo(x, y - r * 3); ctx.lineTo(x, y + r * 3);
        ctx.stroke();
      }
    }
  }

  /* ------------------------------------------------------------- 글자 도우미 */
  function txt(ctx, s, x, y, size, color, weight, align) {
    ctx.font = (weight || 500) + ' ' + size + 'px ' + FONT;
    ctx.fillStyle = color;
    ctx.textAlign = align || 'left';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(s, x, y);
    return s;
  }
  function spaced(ctx, s, x, y, size, color, gap, weight, align) {
    ctx.font = (weight || 700) + ' ' + size + 'px ' + FONT;
    ctx.fillStyle = color;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    var widths = [], total = 0, i;
    for (i = 0; i < s.length; i++) { var w = ctx.measureText(s[i]).width; widths.push(w); total += w + gap; }
    total -= gap;
    var cx = align === 'center' ? x - total / 2 : (align === 'right' ? x - total : x);
    for (i = 0; i < s.length; i++) { ctx.fillText(s[i], cx, y); cx += widths[i] + gap; }
    return s;
  }
  function fit(ctx, s, maxW, size, weight) {
    ctx.font = (weight || 700) + ' ' + size + 'px ' + FONT;
    while (size > 22 && ctx.measureText(s).width > maxW) {
      size -= 2;
      ctx.font = (weight || 700) + ' ' + size + 'px ' + FONT;
    }
    return size;
  }
  function clip(ctx, s, maxW, size, weight) {
    ctx.font = (weight || 600) + ' ' + size + 'px ' + FONT;
    if (ctx.measureText(s).width <= maxW) return s;
    var out = s;
    while (out.length > 2 && ctx.measureText(out + '…').width > maxW) out = out.slice(0, -1);
    return out + '…';
  }

  /* --------------------------------------------------------------- 카드 그리기 */
  function build(d, opts) {
    opts = opts || {};
    var red = !!opts.red;
    var P = pal(red);
    var cv = document.createElement('canvas');
    cv.width = W;
    cv.height = H;
    var ctx = cv.getContext('2d');
    var lines = [];
    var pad = 84;

    paintBackground(ctx, P, seedOf((d.dateStr || '') + '|' + (d.region || '') + '|' + (d.score == null ? '' : d.score)), red);

    /* 머리 — 왼쪽 상호, 오른쪽 날짜 */
    lines.push(spaced(ctx, 'PARALLAX', pad, 118, 30, P.accent, 7, 800));
    lines.push(txt(ctx, d.yearLabel + ' ' + d.dateLabel, W - pad, 118, 30, P.sub, 600, 'right'));
    ctx.strokeStyle = P.line;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(pad, 150); ctx.lineTo(W - pad, 150); ctx.stroke();

    /* 지역 이름 + 기준 */
    var regionSize = fit(ctx, d.region, W - pad * 2, 92, 800);
    lines.push(txt(ctx, d.region, pad, 262, regionSize, P.ink, 800));
    var subBits = [];
    if (d.bortle) subBits.push('Bortle ' + d.bortle);
    subBits.push(d.timeLabel);
    lines.push(txt(ctx, subBits.join(' · '), pad, 312, 30, P.sub, 500));

    /* 점수 고리 */
    var cx = pad + 148, cy = 566, r = 132;
    ctx.beginPath();
    ctx.strokeStyle = P.track;
    ctx.lineWidth = 18;
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
    var score = Math.max(0, Math.min(100, Number(d.score) || 0));
    var arcGrad = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    arcGrad.addColorStop(0, P.accent);
    arcGrad.addColorStop(1, P.accent2);
    ctx.beginPath();
    ctx.strokeStyle = arcGrad;
    ctx.lineCap = 'round';
    ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * score / 100);
    ctx.stroke();
    ctx.lineCap = 'butt';
    lines.push(txt(ctx, String(score), cx, cy + 34, 104, P.ink, 800, 'center'));
    lines.push(txt(ctx, d.tierName || '', cx, cy + r + 52, 32, P.sub, 700, 'center'));

    /* 오른쪽 값 줄 — 화면의 10초 요약과 같은 숫자 */
    var x0 = pad + 336, x1 = W - pad;
    var rows = [
      ['달', d.moon.name + ' · ' + d.moon.illum + '%'],
      ['완전한 어둠', d.dark.from + ' → ' + d.dark.to + (d.dark.hours ? ' · ' + d.dark.hours : '')],
      ['가장 좋은 때', d.best
        ? (d.best.flat ? '밤새 비슷 (평균 ' + d.best.mean + '점)'
          : (d.best.single ? d.best.from + ' (평균 ' + d.best.mean + '점)'
            : d.best.from + '~' + d.best.to + ' (평균 ' + d.best.mean + '점)'))
        : '예보를 받지 못해 셈하지 못함'],
      ['구름', d.cloud == null ? '예보 없음' : d.cloud + '%' + (d.rain ? ' · 비 ' + d.rain : '') + ' (' + d.cloudBasis + ')']
    ];
    var ry = 418;
    rows.forEach(function (row) {
      lines.push(txt(ctx, row[0], x0, ry, 28, P.dim, 600));
      var val = clip(ctx, row[1], x1 - x0, 38, 700);
      lines.push(txt(ctx, val, x0, ry + 46, fit(ctx, val, x1 - x0, 38, 700), P.ink, 700));
      ry += 108;
    });

    /* 맨눈으로 보기 좋은 것 3 */
    var sy = 872;
    lines.push(spaced(ctx, '맨눈으로 보기 좋은 것', pad, sy, 28, P.sub, 3, 700));
    ctx.strokeStyle = P.line;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(pad, sy + 36); ctx.lineTo(W - pad, sy + 36); ctx.stroke();
    var top = (d.top3 || []).slice(0, 3);
    if (!top.length) {
      lines.push(txt(ctx, '이 시간대에 맨눈으로 볼 만한 대상이 없습니다.', pad, sy + 118, 34, P.sub, 500));
    } else {
      top.forEach(function (o, i) {
        var y = sy + 118 + i * 92;
        ctx.beginPath();
        ctx.fillStyle = red ? 'rgba(255,120,80,.16)' : 'rgba(126,224,192,.14)';
        ctx.arc(pad + 24, y - 12, 24, 0, Math.PI * 2);
        ctx.fill();
        txt(ctx, String(i + 1), pad + 24, y - 1, 26, P.accent, 800, 'center');
        var nameSize = fit(ctx, o.name, 320, 38, 700);
        lines.push(txt(ctx, o.name, pad + 66, y, nameSize, P.ink, 700));
        var nx = pad + 66 + ctx.measureText(o.name).width + 22;
        var why = clip(ctx, o.why || '', W - pad - nx, 28, 500);
        if (why) lines.push(txt(ctx, why, nx, y, 28, P.sub, 500));
      });
    }

    /* 발치 */
    ctx.strokeStyle = P.line;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(pad, 1206); ctx.lineTo(W - pad, 1206); ctx.stroke();
    lines.push(txt(ctx, 'parallax-kr.vercel.app', pad, 1268, 28, P.accent, 700));
    lines.push(txt(ctx, 'PARALLAX · 오늘 밤, 내 머리 위 하늘', W - pad, 1268, 26, P.dim, 500, 'right'));
    if (d.dark.moonless) lines.push(txt(ctx, '달 없는 시간 ' + d.dark.moonless, pad, 1322, 24, P.dim, 500));

    return { canvas: cv, data: d, lines: lines, red: red, width: W, height: H };
  }

  function data() {
    try {
      return (window.OneulBam && OneulBam.nightCardData) ? OneulBam.nightCardData() : null;
    } catch (e) { return null; }
  }

  function fileName(d) {
    var s = String((d && d.region) || 'parallax').replace(/[\\/:*?"<>|\s.]+/g, '');
    return 'parallax-' + ((d && d.dateStr) || 'today') + '-' + s + '.png';
  }

  /* ------------------------------------------------------------------- 모달 */
  function el(id) { return document.getElementById(id); }

  function red() {
    return !!(document.body && document.body.classList.contains('red'));
  }

  function open() {
    var d = data();
    if (!d) return false;
    last = build(d, { red: red() });
    var cv = el('nightCardCanvas');
    if (cv) {
      cv.width = W; cv.height = H;
      var c2 = cv.getContext('2d');
      c2.clearRect(0, 0, W, H);
      c2.drawImage(last.canvas, 0, 0);
    }
    var modal = el('nightCardModal');
    if (!modal) return false;
    var sh = el('ncShare');
    if (sh) {
      var canShareFile = false;
      try {
        canShareFile = !!(navigator.canShare && window.File &&
          navigator.canShare({ files: [new File([new Blob([''], { type: 'image/png' })], 'a.png', { type: 'image/png' })] }));
      } catch (e) { canShareFile = false; }
      sh.hidden = !canShareFile;
    }
    prevFocus = document.activeElement;
    modal.hidden = false;
    openState = true;
    document.body.style.overflow = 'hidden';
    var b = el('ncSave'); if (b && b.focus) { try { b.focus({ preventScroll: true }); } catch (e) { } }
    document.addEventListener('keydown', onKey, true);
    return true;
  }

  function close() {
    var modal = el('nightCardModal');
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    openState = false;
    document.body.style.overflow = '';
    document.removeEventListener('keydown', onKey, true);
    if (prevFocus && prevFocus.focus) { try { prevFocus.focus({ preventScroll: true }); } catch (e) { } }
  }

  function onKey(e) {
    if (e.key === 'Escape' && openState) { e.stopPropagation(); close(); }
  }

  /* ------------------------------------------------------------ 저장·공유 */
  function save() {
    var cv = last && last.canvas;
    if (!cv) return Promise.resolve(null);
    var d = last.data;
    return new Promise(function (resolve) {
      function done(blob) {
        if (!blob) return resolve(null);
        var name = fileName(d);
        try {
          var url = URL.createObjectURL(blob);
          var a = document.createElement('a');
          a.href = url;
          a.download = name;
          a.rel = 'noopener';
          document.body.appendChild(a);
          a.click();
          setTimeout(function () { URL.revokeObjectURL(url); if (a.parentNode) a.parentNode.removeChild(a); }, 5000);
        } catch (e) { /* 다운로드가 막힌 브라우저 — 아래 값으로도 확인할 수 있게 남깁니다 */ }
        last.save = { name: name, bytes: blob.size };
        resolve(last.save);
      }
      if (cv.toBlob) cv.toBlob(done, 'image/png');
      else resolve(null);
    });
  }

  function share() {
    var cv = last && last.canvas;
    if (!cv || !navigator.canShare) return false;
    cv.toBlob(function (blob) {
      if (!blob) return;
      var f = new File([blob], fileName(last.data), { type: 'image/png' });
      if (!navigator.canShare({ files: [f] })) return;
      navigator.share({ files: [f], title: 'PARALLAX · 오늘 밤 하늘', text: '오늘 밤 하늘 — ' + last.data.region + ' ' + last.data.dateLabel }).catch(function () { });
    }, 'image/png');
    return true;
  }

  /* --------------------------------------------------------------- 연결 */
  function wire() {
    var btn = el('btnNightCard');
    if (btn) btn.addEventListener('click', function () { open(); });
    var modal = el('nightCardModal');
    if (modal) {
      modal.addEventListener('click', function (e) {
        if (e.target.closest('[data-nc-close]')) close();
        if (e.target.closest('#ncSave')) save();
        if (e.target.closest('#ncShare')) share();
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  window.NightCard = {
    WIDTH: W, HEIGHT: H,
    build: build,
    data: data,
    open: open, close: close,
    save: save, share: share,
    fileName: fileName,
    isOpen: function () { return openState; },
    last: function () { return last; },
    lastLines: function () { return (last && last.lines) || []; }
  };
})();
