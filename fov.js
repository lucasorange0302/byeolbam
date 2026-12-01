/* =========================================================================
   fov.js — 🔭 라이브 하늘 장비 화각(FOV) 시뮬레이터 (v3.8)
   -------------------------------------------------------------------------
   · 고른 망원경·쌍안경·카메라 렌즈가 하늘에서 실제로 몇 도를 담는지, 라이브
     하늘 캔버스 가운데에 **진짜 각도 크기**로 겹쳐 그립니다.
   · 크기는 현재 시야(live.fov, 화면 세로 시야)와 같은 입체 투영(project)으로
     계산합니다 — 중심에서 반화각만큼 떨어진 점의 화면 좌표를 그대로 쓰므로,
     넓은 시야에서도 프레임이 화면과 정확히 같은 비율로 커지고 작아집니다.
   · 프리셋은 실제 장비 스펙(배율 = 초점거리 ÷ 아이피스, 화각 = 겉보기시야 ÷ 배율,
     카메라는 2·atan(센서/2f))으로 계산한 값이고, 계산기 탭(#fovFocal …)과
     값을 주고받아 두 화면의 숫자가 어긋나지 않습니다.
   ========================================================================= */
window.FovGuide = (function () {
  'use strict';
  var DEG = Math.PI / 180;

  var PRESETS = [
    { id: 'eye', name: '맨눈', w: 60, h: 60, shape: 'circle', note: '두 눈으로 보는 전체 시야는 약 60°. 가운데 선명하게 읽히는 범위는 20~30°입니다.' },
    { id: 'bino', name: '10×50 쌍안경', w: 6.5, h: 6.5, shape: 'circle', note: '보급형 10×50 쌍안경의 실제 시야는 6~7°. 달·플레이아데스·은하수 흐름을 담기 좋습니다.', calc: { mode: 'scope', focal: 500, eyepiece: 25, afov: 65 } },
    { id: 'ref70', name: '입문 굴절 70/700 + 25mm', w: 1.79, h: 1.79, shape: 'circle', note: '700÷25 = 28배, 겉보기시야 50° → 실제 1.79°. 달 전체가 딱 들어갑니다.', calc: { mode: 'scope', focal: 700, eyepiece: 25, afov: 50 } },
    { id: 'dob8', name: '8인치 돕소니언 + 10mm', w: 0.65, h: 0.65, shape: 'circle', note: '1200÷10 = 120배, 광시야 아이피스 78° → 0.65°. 목성 원반과 위성 4개가 한 시야에 들어갑니다.', calc: { mode: 'scope', focal: 1200, eyepiece: 10, afov: 78 } },
    { id: 'ff50', name: '풀프레임 DSLR + 50mm', w: 39.6, h: 27.0, shape: 'rect', note: '2·atan(36/2·50) = 39.6°. 별자리 하나를 통째로 담는 화각입니다.', calc: { mode: 'camera', focal: 50, sensor: '36,24' } },
    { id: 'ff200', name: '풀프레임 DSLR + 200mm', w: 10.3, h: 6.9, shape: 'rect', note: '10.3°×6.9°. 오리온 대성운과 주변 별밭이 한 장에 들어갑니다.', calc: { mode: 'camera', focal: 200, sensor: '36,24' } },
    { id: 'ff400', name: '풀프레임 DSLR + 400mm', w: 5.2, h: 3.4, shape: 'rect', note: '5.2°×3.4°. 안드로메다은하(M31) 전체가 들어가는 대표적인 은하 촬영 화각입니다.', calc: { mode: 'camera', focal: 400, sensor: '36,24' } },
    { id: 'phone', name: '스마트폰 메인(24mm 환산)', w: 73.7, h: 53.1, shape: 'rect', note: '35mm 환산 24mm · 36×24mm 센서 기준. 야간 모드로 은하수·유성우를 담을 때의 화각입니다.' }
  ];

  var P = { on: false, id: 'bino', w: 6.5, h: 6.5, shape: 'circle', name: '10×50 쌍안경', custom: false, anim: null };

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
  function fmtDeg(v) {
    if (v >= 10) return nf(v, 1) + '°';
    if (v >= 1) return nf(v, 2) + '°';
    return nf(v * 60, 1) + '′';
  }

  /* ------------------------------------------------------------ 프리셋 적용 */
  function applyPreset(id, silent) {
    var p = PRESETS.filter(function (x) { return x.id === id; })[0];
    if (!p) return;
    P.id = p.id; P.w = p.w; P.h = p.h; P.shape = p.shape; P.name = p.name; P.custom = false;
    syncCalcFromPreset(p);
    paint();
    if (window.LiveSky && window.LiveSky.redraw) window.LiveSky.redraw();
    if (!silent && window.OneulBam && window.OneulBam.toast) {
      window.OneulBam.toast(p.name + ' — ' + (p.shape === 'circle'
        ? '원형 시야 ' + fmtDeg(p.w) : '사각 시야 ' + fmtDeg(p.w) + ' × ' + fmtDeg(p.h)));
    }
  }

  /* 계산기 탭과 값 맞추기 — 같은 숫자를 두 곳에서 다르게 보여 주지 않습니다. */
  function syncCalcFromPreset(p) {
    if (!p.calc) return;
    var modeBtn = document.querySelector('[data-fovmode="' + p.calc.mode + '"]');
    try {
      if (modeBtn) modeBtn.click();
      if (p.calc.mode === 'scope') {
        var f = $('#fovFocal'), e = $('#fovEyepiece'), a = $('#fovAfov');
        if (f && p.calc.focal) { f.value = String(p.calc.focal); f.dispatchEvent(new Event('input', { bubbles: true })); }
        if (e && p.calc.eyepiece) { e.value = String(p.calc.eyepiece); e.dispatchEvent(new Event('input', { bubbles: true })); }
        if (a && p.calc.afov) { a.value = String(p.calc.afov); a.dispatchEvent(new Event('input', { bubbles: true })); }
      } else {
        var cf = $('#fovCamFocal'), sn = $('#fovSensor');
        if (cf && p.calc.focal) { cf.value = String(p.calc.focal); cf.dispatchEvent(new Event('input', { bubbles: true })); }
        if (sn && p.calc.sensor) { sn.value = String(p.calc.sensor); sn.dispatchEvent(new Event('input', { bubbles: true })); }
      }
    } catch (err) { /* 계산기 화면이 아직 없어도 가이드는 그대로 동작합니다 */ }
  }

  /* 계산기 탭의 지금 값을 가이드로 가져옵니다. */
  function readCalc() {
    var scopeTab = document.querySelector('[data-fovmode="scope"]');
    var isScope = !scopeTab || scopeTab.classList.contains('is-active');
    if (isScope) {
      var f = Number(($('#fovFocal') || {}).value) || 700;
      var ep = Number(($('#fovEyepiece') || {}).value) || 25;
      var af = Number(($('#fovAfov') || {}).value) || 50;
      var tf = af / (f / ep);
      if (!(tf > 0) || !isFinite(tf)) return false;
      P.id = 'custom'; P.name = '직접 입력 ' + nf(f, 0) + '/' + nf(ep, 0) + 'mm';
      P.w = tf; P.h = tf; P.shape = 'circle'; P.custom = true;
    } else {
      var cf = Number(($('#fovCamFocal') || {}).value) || 200;
      var sensor = String(($('#fovSensor') || {}).value || '36,24').split(',').map(Number);
      var sw = sensor[0] || 36, sh = sensor[1] || 24;
      P.id = 'custom'; P.name = '직접 입력 ' + nf(cf, 0) + 'mm';
      P.w = 2 * Math.atan(sw / (2 * cf)) / DEG;
      P.h = 2 * Math.atan(sh / (2 * cf)) / DEG;
      P.shape = 'rect'; P.custom = true;
    }
    paint();
    if (window.LiveSky && window.LiveSky.redraw) window.LiveSky.redraw();
    return true;
  }

  /* --------------------------------------------------------------- 그리기 */
  function drawLive(ctx, o) {
    if (!P.on) return;
    var project = o.project, W = o.W, H = o.H;
    var liveObj = (window.OneulBam && window.OneulBam.live) || null;
    var az = liveObj ? liveObj.az : 180, alt = liveObj ? liveObj.alt : 30;
    var c = project(alt, az);
    if (!c) return;
    var hw = Math.min(80, P.w / 2), hh = Math.min(80, P.h / 2);
    var px = project(alt, (az + hw) % 360);
    var mx = project(alt, ((az - hw) % 360 + 360) % 360);
    var py = project(clamp(alt + hh, -90, 90), az);
    var my = project(clamp(alt - hh, -90, 90), az);
    if (!px || !mx || !py || !my) return;
    var rx = Math.abs(px.x - mx.x) / 2, ry = Math.abs(py.y - my.y) / 2;
    /* 화면 밖으로 너무 커지면(화각 > 시야) 테두리만 살짝 보이게 두고 안내를 띄웁니다. */
    var huge = Math.max(rx, ry) > Math.max(W, H) * 0.75;
    var red = !!o.red;
    var col = red ? 'rgba(255,150,120,.85)' : 'rgba(126,224,192,.85)';
    var colDim = red ? 'rgba(255,150,120,.3)' : 'rgba(126,224,192,.32)';

    ctx.save();
    ctx.strokeStyle = col;
    ctx.lineWidth = 1.4;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    if (P.shape === 'circle') ctx.ellipse(c.x, c.y, Math.max(2, rx), Math.max(2, ry), 0, 0, Math.PI * 2);
    else ctx.rect(c.x - rx, c.y - ry, rx * 2, ry * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    /* 모서리·중심 표시 — 프레임이 별 위에 묻히지 않게 */
    ctx.strokeStyle = colDim;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(c.x - 8, c.y); ctx.lineTo(c.x + 8, c.y);
    ctx.moveTo(c.x, c.y - 8); ctx.lineTo(c.x, c.y + 8);
    ctx.stroke();
    if (!huge) {
      ctx.strokeStyle = col;
      ctx.lineWidth = 1.6;
      var t = 10;
      ctx.beginPath();
      if (P.shape === 'rect') {
        [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(function (s) {
          ctx.moveTo(c.x + s[0] * rx, c.y + s[1] * ry - s[1] * t);
          ctx.lineTo(c.x + s[0] * rx, c.y + s[1] * ry);
          ctx.lineTo(c.x + s[0] * rx - s[0] * t, c.y + s[1] * ry);
        });
      } else {
        for (var a = 0; a < 360; a += 90) {
          var r1 = rx - 8, r2 = rx;
          ctx.moveTo(c.x + Math.cos(a * DEG) * r1, c.y + Math.sin(a * DEG) * r1);
          ctx.lineTo(c.x + Math.cos(a * DEG) * r2, c.y + Math.sin(a * DEG) * r2);
        }
      }
      ctx.stroke();
    }
    /* 이름표 — 프레임 위쪽 모서리 */
    var label = P.name + ' · ' + (P.shape === 'circle' ? fmtDeg(P.w) : fmtDeg(P.w) + '×' + fmtDeg(P.h));
    ctx.font = '700 10.5px system-ui, sans-serif';
    var tw = ctx.measureText(label).width;
    var lx = clamp(c.x - rx, 6, W - tw - 10), ly = clamp(c.y - ry - 16, 8, H - 8);
    ctx.fillStyle = red ? 'rgba(24,4,2,.72)' : 'rgba(4,10,18,.72)';
    ctx.fillRect(lx - 4, ly - 11, tw + 8, 15);
    ctx.fillStyle = col;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, lx, ly - 3);
    if (huge) {
      var hint = '화각이 지금 시야보다 넓습니다 —「이 화각으로 맞춤」을 누르세요';
      ctx.font = '600 10px system-ui, sans-serif';
      var hw2 = ctx.measureText(hint).width;
      ctx.fillStyle = red ? 'rgba(24,4,2,.72)' : 'rgba(4,10,18,.72)';
      ctx.fillRect(W / 2 - hw2 / 2 - 6, H - 30, hw2 + 12, 17);
      ctx.fillStyle = col;
      ctx.textAlign = 'center';
      ctx.fillText(hint, W / 2, H - 21);
    }
    ctx.restore();
  }

  /* ---------------------------------------------------------- 확대 맞춤 */
  function targetFov() {
    var need = Math.max(P.w, P.h) * 1.35;
    return clamp(need, 1 / 60, 115);
  }
  function zoomTo() {
    var liveObj = window.OneulBam && window.OneulBam.live;
    if (!liveObj) return;
    var from = liveObj.fov, to = targetFov(), t0 = performance.now(), dur = 460;
    if (P.anim) cancelAnimationFrame(P.anim);
    function step() {
      var t = Math.min(1, (performance.now() - t0) / dur);
      var k = 1 - Math.pow(1 - t, 3);
      var f = from + (to - from) * k;
      if (window.LiveSky && window.LiveSky.setView) window.LiveSky.setView(null, null, f);
      P.anim = t < 1 ? requestAnimationFrame(step) : null;
    }
    P.anim = requestAnimationFrame(step);
    if (window.OneulBam && window.OneulBam.toast) {
      window.OneulBam.toast(P.name + ' 화각(' + (P.shape === 'circle' ? fmtDeg(P.w) : fmtDeg(P.w) + '×' + fmtDeg(P.h)) + ')에 맞춰 확대했습니다.');
    }
  }

  /* --------------------------------------------------------------- 카드 UI */
  function paint() {
    var box = $('#fovCard');
    if (!box) return;
    var chips = PRESETS.map(function (p) {
      return '<button class="ltc-chip' + (!P.custom && P.id === p.id ? ' is-active' : '') + '" type="button" data-fov="' + p.id + '">' + esc(p.name) + '</button>';
    }).join('');
    var p = PRESETS.filter(function (x) { return x.id === P.id; })[0];
    box.innerHTML =
      '<div class="ltc-head"><b>🔭 장비 화각 가이드</b>' +
      '<span class="fov-now">' + esc(P.custom ? P.name : (p ? p.name : '')) + '</span>' +
      '<button class="ltc-x" type="button" data-fov-close aria-label="화각 가이드 닫기">✕</button></div>' +
      '<div class="ltc-presets fov-presets">' + chips + '</div>' +
      '<div class="fov-read">' +
      '  <div><span>지금 화각</span><b>' + (P.shape === 'circle' ? fmtDeg(P.w) : fmtDeg(P.w) + ' × ' + fmtDeg(P.h)) + '</b></div>' +
      '  <div><span>내 시야</span><b>' + nf((window.OneulBam && window.OneulBam.live ? window.OneulBam.live.fov : 0), 1) + '°</b></div>' +
      '</div>' +
      (p && p.note ? '<p class="fov-note">' + esc(p.note) + '</p>' : '') +
      '<div class="fov-actions">' +
      '  <button class="btn btn-primary btn-sm" type="button" data-fov-zoom>이 화각으로 맞춤</button>' +
      '  <button class="mini-btn" type="button" data-fov-calc>계산기 값 그대로</button>' +
      '  <button class="mini-btn" type="button" data-fov-off>' + (P.on ? '가이드 끄기' : '가이드 켜기') + '</button>' +
      '</div>';
  }

  function openCard(open) {
    var card = $('#fovCard');
    if (!card) return;
    var want = open != null ? !!open : card.hidden;
    if (want) {
      /* 같은 자리를 쓰는 다른 카드(시각·위성·즐겨찾기)는 닫습니다. */
      var sc = $('#satCard'); if (sc) sc.hidden = true;
      var tc = $('#liveTimeCard'); if (tc) tc.hidden = true;
      var tb = $('#liveTimeBtn'); if (tb) { tb.setAttribute('aria-expanded', 'false'); tb.classList.remove('is-on'); }
      var sb = $('#liveSatBtn'); if (sb) { sb.classList.remove('is-on'); sb.setAttribute('aria-expanded', 'false'); }
      if (window.SatSky && window.SatSky.closePanel) window.SatSky.closePanel();
      if (window.SkyLiveFav && window.SkyLiveFav.closeCard) window.SkyLiveFav.closeCard();
    }
    card.hidden = !want;
    var b = $('#liveFovBtn');
    if (b) { b.classList.toggle('is-on', want); b.setAttribute('aria-expanded', String(want)); }
    /* v3.88 — 브라우저 뒤로 가기 한 번에 화각 카드가 닫힙니다. */
    if (window.SkyHist) {
      if (want) SkyHist.open('fovCard', function () { if (!card.hidden) openCard(false); });
      else SkyHist.dismiss('fovCard');
    }
    if (want) { paint(); if (P.on) readCalcQuiet(); }
  }
  function readCalcQuiet() { /* 카드가 열릴 때 계산기 값과 다르면 안내만 */ }

  function setOn(on) {
    P.on = !!on;
    var b = $('#liveFovBtn');
    if (b) { b.classList.toggle('is-on', P.on); b.setAttribute('aria-pressed', String(P.on)); }
    paint();
    if (window.LiveSky && window.LiveSky.redraw) window.LiveSky.redraw();
  }

  function wire() {
    var btn = $('#liveFovBtn');
    if (btn && !btn.dataset.wired) {
      btn.dataset.wired = '1';
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        var card = $('#fovCard');
        var opening = card && card.hidden;
        openCard(opening);
        if (opening && !P.on) setOn(true);
        else if (opening) paint();
      });
    }
    var card = $('#fovCard');
    if (card && !card.dataset.wired) {
      card.dataset.wired = '1';
      card.addEventListener('click', function (e) {
        if (e.target.closest('[data-fov-close]')) { openCard(false); return; }
        var chip = e.target.closest('[data-fov]');
        if (chip) { applyPreset(chip.getAttribute('data-fov')); return; }
        if (e.target.closest('[data-fov-zoom]')) { if (!P.on) setOn(true); zoomTo(); return; }
        if (e.target.closest('[data-fov-calc]')) {
          if (readCalc()) {
            if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast('계산기 탭의 값을 가이드에 그대로 옮겼습니다.');
          } else if (window.OneulBam) {
            window.OneulBam.toast('계산기 값을 읽지 못했습니다. 계산기 탭에서 초점거리를 확인해 주세요.');
          }
          return;
        }
        if (e.target.closest('[data-fov-off]')) { setOn(!P.on); paint(); return; }
      });
    }
  }

  function boot() { wire(); paint(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else setTimeout(boot, 0);

  return {
    drawLive: drawLive,
    setOn: setOn,
    open: openCard,
    closeCard: function () { openCard(false); },
    preset: applyPreset,
    zoomTo: zoomTo,
    targetFov: targetFov,
    readCalc: readCalc,
    status: function () {
      return { on: P.on, id: P.id, name: P.name, w: P.w, h: P.h, shape: P.shape,
        custom: P.custom, fov: (window.OneulBam && window.OneulBam.live ? window.OneulBam.live.fov : null) };
    }
  };
})();
