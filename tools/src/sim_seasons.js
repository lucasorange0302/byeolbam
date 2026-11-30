  /* ======================================================================
     실험 2 — 계절과 태양 고도
        태양 적위는 월 중순의 황경으로 계산: δ = asin(sin ε · sin λ)
        오른쪽 그림은 위도에 따른 하루 태양 고도 곡선(낮 길이·정오 고도)
     ====================================================================== */
  var MONTH_DAY = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];

  /** 그 달 15일의 태양 적위(도) — ε = 23.4393°, λ = 0 은 춘분(3월 20일경) */
  function solarDec(month) {
    var day = MONTH_DAY[Math.max(1, Math.min(12, month)) - 1] + 15;
    var lam = (day - 80) / 365.2422 * 2 * Math.PI;
    var e = 23.4393 * Math.PI / 180;
    return Math.asin(Math.sin(e) * Math.sin(lam)) * 180 / Math.PI;
  }
  /** 태양 고도(도) — 시각 t(시), 위도 lat, 적위 dec */
  function sunAlt(t, lat, dec) {
    var H = (t - 12) * 15 * Math.PI / 180;
    var p = lat * Math.PI / 180, d = dec * Math.PI / 180;
    var s = Math.sin(p) * Math.sin(d) + Math.cos(p) * Math.cos(d) * Math.cos(H);
    return Math.asin(Math.max(-1, Math.min(1, s))) * 180 / Math.PI;
  }
  /** 낮 길이(시간). cos H0 = −tan φ tan δ */
  function dayLength(lat, dec) {
    var p = lat * Math.PI / 180, d = dec * Math.PI / 180;
    var c = -Math.tan(p) * Math.tan(d);
    if (c <= -1) return 24;
    if (c >= 1) return 0;
    return Math.acos(c) / Math.PI * 24;
  }

  function simSeasons(host) {
    createSim(host, {
      id: 'seasons', title: '🌍 계절은 지구의 기울기 때문에 생깁니다', height: 312,
      controls: [
        { k: 'month', label: '지구의 공전 위치', min: 1, max: 12, step: 1, value: 6, cycle: true, sub: '12개월', fmt: function (v) { return v + '월'; } },
        { k: 'lat', label: '관측 위도', min: -66, max: 66, step: 1, value: 37, fmt: function (v) { return (v >= 0 ? '북위 ' : '남위 ') + Math.abs(v) + '°'; } }
      ],
      draw: function (ctx, W, H, S, T) {
        var dec = solarDec(S.month);
        // ---------- 왼쪽: 공전 궤도와 자전축
        var cx = W * 0.21, cy = H * 0.33;
        circle(ctx, cx, cy, 17, T.accent, null);
        label(ctx, '태양', cx, cy + 30, T.muted, 10.5);
        var R = Math.min(W * 0.17, H * 0.23);
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.ellipse(cx, cy, R, R * 0.52, 0, 0, Math.PI * 2); ctx.stroke();
        var ang = Math.PI + ((S.month - 1) / 12) * Math.PI * 2;
        var ex = cx + Math.cos(ang) * R, ey = cy + Math.sin(ang) * R * 0.52;
        var tilt = 23.44 * Math.PI / 180;
        var ax = Math.sin(tilt) * 16, ay = -Math.cos(tilt) * 16;
        ctx.strokeStyle = T.text; ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(ex - ax, ey - ay); ctx.lineTo(ex + ax, ey + ay); ctx.stroke();
        circle(ctx, ex + ax, ey + ay, 2.6, T.accent3, null);
        circle(ctx, ex, ey, 10, T.accent3, null);
        label(ctx, S.month + '월', ex, ey + 24, T.text, 11, 'center');
        labelFit(ctx, '자전축은 23.44° 기울어진 채 방향 일정', 6, H * 0.90, T.muted, 10, W * 0.46, 'left');

        // ---------- 오른쪽: 그 위도에서 하루 동안의 태양 고도
        var bx = W * 0.50, bw = W * 0.47, by = H * 0.12, bh = H * 0.66;
        function px(t) { return bx + t / 24 * bw; }
        function py(a) { return by + bh - (a + 30) / 120 * bh; }
        // 밤 영역(고도 0 아래)
        ctx.fillStyle = 'rgba(10,16,30,0.55)';
        ctx.fillRect(bx, py(0), bw, bh - (py(0) - by));
        ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 1;
        [0, 30, 60, 90].forEach(function (a) {
          ctx.beginPath(); ctx.moveTo(bx, py(a)); ctx.lineTo(bx + bw, py(a)); ctx.stroke();
          label(ctx, a + '°', bx - 4, py(a), T.faint, 8.5, 'right');
        });
        [0, 6, 12, 18, 24].forEach(function (t) {
          label(ctx, t + '시', Math.max(bx + 8, Math.min(bx + bw - 8, px(t))), by + bh + 12, T.faint, 8.5);
        });
        ctx.strokeStyle = 'rgba(255,255,255,0.28)'; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(bx, py(0)); ctx.lineTo(bx + bw, py(0)); ctx.stroke();
        label(ctx, '지평선', bx + bw - 2, py(0) - 5, T.faint, 8.5, 'right');
        // 태양 고도 곡선
        ctx.strokeStyle = T.accent; ctx.lineWidth = 2;
        ctx.beginPath();
        var started = false;
        for (var t = 0; t <= 24.001; t += 0.25) {
          var a = sunAlt(t, S.lat, dec);
          var y = py(Math.max(-30, a));
          if (!started) { ctx.moveTo(px(t), y); started = true; } else ctx.lineTo(px(t), y);
        }
        ctx.stroke();
        // 정오 표시
        var noon = sunAlt(12, S.lat, dec);
        ctx.strokeStyle = 'rgba(255,212,121,0.35)'; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(px(12), py(0)); ctx.lineTo(px(12), py(noon)); ctx.stroke();
        ctx.setLineDash([]);
        circle(ctx, px(12), py(noon), 5, T.accent, null);
        label(ctx, '정오 ' + Math.round(noon) + '°', px(12), py(noon) - 12, T.text, 10);
        // 낮 길이
        var dl = dayLength(S.lat, dec);
        var dlTxt = dl >= 24 ? '백야 (24시간)' : dl <= 0 ? '극야 (0시간)' :
          Math.floor(dl) + '시간 ' + Math.round((dl % 1) * 60) + '분';
        label(ctx, '낮 ' + dlTxt, bx + bw / 2, by - 10, T.accent2, 10.5, 'center');
        label(ctx, (S.lat >= 0 ? '북위 ' : '남위 ') + Math.abs(S.lat) + '°에서 본 태양의 하루', bx + bw / 2, by + bh + 26, T.muted, 9.5);
      },
      readout: function (S) {
        var dec = solarDec(S.month);
        var dl = dayLength(S.lat, dec);
        var alt = 90 - Math.abs(S.lat - dec);
        var season;
        if (S.lat >= 0) season = dec > 15 ? '북반구 여름' : dec < -15 ? '북반구 겨울' : (S.month >= 4 && S.month <= 8 ? '북반구 봄~여름 사이' : '북반구 가을~겨울 사이');
        else season = dec > 15 ? '남반구 겨울' : dec < -15 ? '남반구 여름' : (S.month >= 4 && S.month <= 8 ? '남반구 가을~겨울 사이' : '남반구 봄~여름 사이');
        return [
          ['태양 적위', (dec >= 0 ? '+' : '') + dec.toFixed(1) + '°'],
          ['정오 태양 고도', Math.round(alt) + '°'],
          ['낮 길이', dl >= 24 ? '24시간 (백야)' : dl <= 0 ? '0시간 (극야)' : Math.floor(dl) + '시간 ' + Math.round((dl % 1) * 60) + '분'],
          ['계절', season]
        ];
      },
      hint: '계절이 생기는 까닭은 지구와 태양 사이 거리가 아니라 자전축의 기울기입니다. 축이 기울어 태양빛이 비스듬히 들어오는 곳은 같은 빛을 넓게 받아 덜 데워집니다. 위도를 바꾸면 정오 고도와 낮 길이가 함께 달라집니다.'
    });
  }
