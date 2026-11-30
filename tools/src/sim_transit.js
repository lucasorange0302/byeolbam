  /* ======================================================================
     실험 8 — 외계행성 트랜짓
        깊이 = 겹친 면적/πR² (그레이징이면 (Rp/Rs)² 보다 작음)
        지속 = P/π · asin(√((1+k)²−b²)/(a/Rs))
     ====================================================================== */
  function circleOverlap(r1, r2, d) {
    if (d >= r1 + r2) return 0;
    if (d <= Math.abs(r1 - r2)) return Math.PI * Math.min(r1, r2) * Math.min(r1, r2);
    var a1 = Math.acos(Math.max(-1, Math.min(1, (d * d + r1 * r1 - r2 * r2) / (2 * d * r1))));
    var a2 = Math.acos(Math.max(-1, Math.min(1, (d * d + r2 * r2 - r1 * r1) / (2 * d * r2))));
    return r1 * r1 * (a1 - Math.sin(2 * a1) / 2) + r2 * r2 * (a2 - Math.sin(2 * a2) / 2);
  }
  function transitGeom(k, b, P) {
    var aRs = 215.032 * Math.pow(P / 365.256, 2 / 3);      // 별 반지름 = 1 R☉ 가정
    var dur = P / Math.PI * Math.asin(Math.min(1, Math.sqrt(Math.pow(1 + k, 2) - b * b) / aRs));
    var depth = circleOverlap(1, k, b) / Math.PI;
    return { aRs: aRs, dur: dur, depth: depth };
  }

  function simTransit(host) {
    createSim(host, {
      id: 'transit', title: '🪐 외계행성 트랜짓 광도곡선', height: 300,
      controls: [
        { k: 'rp', label: '행성/항성 반지름 비 (Rp/Rs)', min: 0.01, max: 0.2, step: 0.005, value: 0.06, fmt: function (v) { return v.toFixed(3); } },
        { k: 'b', label: '충돌 계수 b', min: 0, max: 1, step: 0.01, value: 0.2, fmt: function (v) { return v.toFixed(2); } },
        { k: 'P', label: '공전 주기', min: 1, max: 60, step: 0.5, value: 10, fmt: function (v) { return v.toFixed(1) + '일'; } }
      ],
      draw: function (ctx, W, H, S, T) {
        var g = transitGeom(S.rp, S.b, S.P);
        var L = 46, R = W - 14, TOP = 30, BOT = H - 44;
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(L, BOT); ctx.lineTo(R, BOT); ctx.moveTo(L, TOP); ctx.lineTo(L, BOT); ctx.stroke();
        var win = Math.max(0.01, g.dur * 1.85);            // 보이는 시간 폭(일) — 입출을 함께
        function px(t) { return L + (t + win) / (2 * win) * (R - L); }
        var dipFrac = 0.20 + 0.45 * Math.min(1, Math.max(0, (Math.log10(g.depth) + 5) / (Math.log10(0.04) + 5)));
        var full = TOP + (BOT - TOP) * 0.12;
        function py(flux) { return full + (1 - flux) / Math.max(g.depth, 1e-9) * (BOT - TOP) * dipFrac; }
        // 기준선
        ctx.strokeStyle = 'rgba(255,255,255,0.16)'; ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(L, full); ctx.lineTo(R, full); ctx.stroke(); ctx.setLineDash([]);
        label(ctx, '광도 100%', L + 4, full - 8, T.faint, 9, 'left');
        // 곡선
        ctx.strokeStyle = T.accent3; ctx.lineWidth = 2.2; ctx.beginPath();
        for (var i = 0; i <= 240; i++) {
          var t = -win + 2 * win * i / 240;
          var x = g.aRs * Math.sin(2 * Math.PI * t / S.P);
          var sep = Math.sqrt(S.b * S.b + x * x);
          var flux = 1 - circleOverlap(1, S.rp, sep) / Math.PI;
          var y = py(flux);
          if (i) ctx.lineTo(px(t), y); else ctx.moveTo(px(t), y);
        }
        ctx.stroke();
        // 깊이 표시
        ctx.strokeStyle = 'rgba(255,122,110,0.6)'; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(px(0), full); ctx.lineTo(px(0), py(1 - g.depth)); ctx.stroke(); ctx.setLineDash([]);
        label(ctx, '−' + nf(g.depth * 100, 3) + '%', px(0) + 6, (full + py(1 - g.depth)) / 2 + 3, T.danger, 10, 'left');
        label(ctx, '시간 (공전 위상)', (L + R) / 2, H - 12, T.muted, 10.5);
        label(ctx, '세로 과장(로그 눈금)', L + 4, TOP - 10, T.muted, 9, 'left');
        label(ctx, '식 ' + nf(g.dur * 24, 1) + '시간', R - 4, TOP - 10, T.accent2, 10, 'right');
      },
      readout: function (S) {
        var g = transitGeom(S.rp, S.b, S.P);
        return [
          ['광도 감소 깊이', nf(g.depth * 100, 3) + '% (' + nf(g.depth * 1e6, 0) + ' ppm)'],
          ['(Rp/Rs)² 근사값', nf(S.rp * S.rp * 100, 3) + '%'],
          ['식 지속 시간', nf(g.dur * 24, 2) + '시간'],
          ['행성 반지름', nf(S.rp * 696340 / 6371, 1) + ' × 지구 (태양형 별 기준)'],
          ['공전 주기', nf(S.P, 1) + '일']
        ];
      },
      hint: '행성이 별 앞을 지나면 별빛이 아주 조금 줄어듭니다. 감소 폭은 (Rp/Rs)², 지속 시간은 궤도 크기와 경로에 따라 달라집니다. 충돌 계수 b가 커지면(스치듯 지나면) 깊이가 얕아지고 지속 시간도 짧아집니다. 케플러·TESS가 이 방법으로 수천 개의 행성을 찾았습니다.'
    });
  }
