  /* ======================================================================
     실험 9 — 시선속도법
        v_r = K[cos(ν+ω) + e cos ω],  K = 28.4329 m/s · (Mp/MJ)(P/yr)^(−1/3)(M_star/M☉)^(−2/3)/√(1−e²)
     ====================================================================== */
  function keplerNu(Mrad, e) {
    var E = Mrad;
    for (var i = 0; i < 8; i++) E = E - (E - e * Math.sin(E) - Mrad) / (1 - e * Math.cos(E));
    return 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2));
  }
  function rvK(mp, P, e) {
    var a = Math.pow(P / 365.256, 2 / 3);
    return 28.4329 * mp * Math.pow(a, -0.5) / Math.sqrt(1 - e * e);
  }

  function simRV(host) {
    createSim(host, {
      id: 'rv', title: '📈 시선속도법 — 별이 흔들리는 정도', height: 320,
      controls: [
        { k: 'mp', label: '행성 질량', min: 0.05, max: 10, step: 0.05, value: 1, fmt: function (v) { return v.toFixed(2) + ' × 목성'; } },
        { k: 'P', label: '공전 주기', min: 1, max: 1000, step: 1, value: 365, fmt: function (v) { return v.toFixed(0) + '일'; } },
        { k: 'e', label: '이심률', min: 0, max: 0.8, step: 0.01, value: 0.05, fmt: function (v) { return v.toFixed(2); } }
      ],
      draw: function (ctx, W, H, S, T) {
        var a = Math.pow(S.P / 365.256, 2 / 3);
        var K = rvK(S.mp, S.P, S.e);
        var L = 46, R = W - 16, TOP = 30, BOT = H - 40;
        var mid = (TOP + BOT) / 2;
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(L, mid); ctx.lineTo(R, mid); ctx.moveTo(L, TOP); ctx.lineTo(L, BOT); ctx.stroke();
        // ±K 눈금
        ctx.strokeStyle = 'rgba(126,224,192,0.28)'; ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(L, TOP + 8); ctx.lineTo(R, TOP + 8);
        ctx.moveTo(L, BOT - 8); ctx.lineTo(R, BOT - 8); ctx.stroke(); ctx.setLineDash([]);
        ctx.strokeStyle = T.accent2; ctx.lineWidth = 2.2; ctx.beginPath();
        var N = 240;
        for (var i = 0; i <= N; i++) {
          var ph = i / N;
          var Mrad = ph * Math.PI * 2;
          var nu = keplerNu(Mrad, S.e);
          var rv = -K * Math.sin(nu);          // ω = 90°
          var x = L + ph * (R - L);
          var y = mid - rv / Math.max(K, 1e-6) * (BOT - TOP) / 2 * 0.92;
          if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        }
        ctx.stroke();
        label(ctx, '+' + nf(K, nf(K, 1) < 1 ? 2 : 1) + ' m/s', R - 2, TOP + 14, T.accent2, 10, 'right');
        label(ctx, '−' + nf(K, nf(K, 1) < 1 ? 2 : 1) + ' m/s', R - 2, BOT - 2, T.accent2, 10, 'right');
        label(ctx, '0', L - 6, mid + 3, T.faint, 9, 'right');
        label(ctx, '한 공전 주기 (' + nf(S.P, 0) + '일) →', (L + R) / 2, H - 12, T.muted, 10.5);
        label(ctx, '별의 시선속도 (도플러 이동)', L + 4, TOP - 10, T.muted, 9.5, 'left');
      },
      readout: function (S) {
        var a = Math.pow(S.P / 365.256, 2 / 3);
        var K = rvK(S.mp, S.P, S.e);
        return [
          ['시선속도 반진폭 K', nf(K, K < 1 ? 3 : 1) + ' m/s'],
          ['궤도 장반경 a', nf(a, 3) + ' AU'],
          ['행성 최소 질량 (M sin i)', nf(S.mp, 2) + ' × 목성 = ' + nf(S.mp * 317.8, 1) + ' × 지구'],
          ['도플러 이동 Δλ/λ', '≈ ' + (K / 299792458).toExponential(1)]
        ];
      },
      hint: '행성이 별을 끌어당기면 별도 질량중심 둘레를 작은 원으로 돕니다. 별빛의 스펙트럼 선이 주기적으로 움직이는 것을 재면 행성의 질량과 궤도를 알 수 있습니다. 지구를 도는 태양의 흔들림은 약 0.09 m/s로, 현재 기술의 한계에 가깝습니다.'
    });
  }
