  /* ======================================================================
     실험 6 — 적색편이와 허블-르메트르 법칙
        v ≈ cz (작은 z), 거리는 평탄 ΛCDM(Ωm 0.3, ΩΛ 0.7, H₀ 70)로 계산
     ====================================================================== */
  var C_KMS = 299792.458;
  function comovingMpc(z) {
    var N = 160, s = 0;
    function E(zz) { return Math.sqrt(0.3 * Math.pow(1 + zz, 3) + 0.7); }
    for (var i = 0; i < N; i++) {
      var z1 = z * i / N, z2 = z * (i + 1) / N;
      s += (1 / E(z1) + 1 / E(z2)) / 2 * (z2 - z1);
    }
    return 4282.749 * s;                 // c / H₀ (H₀ = 70 km/s/Mpc)
  }
  function redshiftInfo(z) {
    var v = z < 0.3 ? z * C_KMS : C_KMS * ((1 + z) * (1 + z) - 1) / ((1 + z) * (1 + z) + 1);
    var dL = (1 + z) * comovingMpc(z);
    return { v: v, dMpc: dL };
  }

  function simRedshift(host) {
    createSim(host, {
      id: 'redshift', title: '🌈 적색편이와 허블-르메트르 법칙', height: 268,
      controls: [
        { k: 'z', label: '적색편이 z', min: 0, max: 1, step: 0.005, value: 0.05, fmt: function (v) { return v.toFixed(3); } }
      ],
      draw: function (ctx, W, H, S, T) {
        var x0 = 22, x1 = W - 22, y = H * 0.40;
        var NM0 = 400, NM1 = 1400;
        function px(nm) { return x0 + (nm - NM0) / (NM1 - NM0) * (x1 - x0); }
        // 스펙트럼 띠 (가시광 400~700 만 색으로, 그 밖은 회색)
        ctx.fillStyle = 'rgba(255,255,255,0.06)';
        ctx.fillRect(px(700), y - 22, px(NM1) - px(700), 44);
        var grad = ctx.createLinearGradient(px(400), 0, px(700), 0);
        grad.addColorStop(0, '#4b1f8a'); grad.addColorStop(0.22, '#2244cc');
        grad.addColorStop(0.42, '#22bbdd'); grad.addColorStop(0.55, '#44dd77');
        grad.addColorStop(0.68, '#dde033'); grad.addColorStop(0.84, '#e08a22'); grad.addColorStop(1, '#b02a1a');
        ctx.fillStyle = grad; ctx.fillRect(px(400), y - 22, px(700) - px(400), 44);
        label(ctx, '가시광', (px(400) + px(700)) / 2, y - 30, T.faint, 9);
        label(ctx, '적외선', (px(700) + px(NM1)) / 2, y - 30, T.faint, 9);
        [400, 700, 1000, 1400].forEach(function (nm) {
          label(ctx, nm + 'nm', px(nm), y + 32, T.faint, 8.5);
        });
        // 수소 발머선: 기준선(검정) → 관측선(흰색)
        [434, 486, 656].forEach(function (nm) {
          ctx.strokeStyle = 'rgba(0,0,0,0.75)'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(px(nm), y - 22); ctx.lineTo(px(nm), y + 22); ctx.stroke();
          var obs = nm * (1 + S.z);
          if (obs <= NM1) {
            ctx.strokeStyle = 'rgba(255,255,255,0.9)'; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.moveTo(px(obs), y - 22); ctx.lineTo(px(obs), y + 22); ctx.stroke();
            if (S.z > 0.06) {
              ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 1; ctx.setLineDash([2, 3]);
              ctx.beginPath(); ctx.moveTo(px(nm) + 2, y - 26); ctx.lineTo(px(obs) - 2, y - 26); ctx.stroke(); ctx.setLineDash([]);
            }
          }
        });
        label(ctx, '검은 선 = 실험실 기준선(수소)', x0, y - 44, T.muted, 10, 'left');
        label(ctx, '흰 선 = 관측된 선 (오른쪽으로 이동 = 적색편이)', x0 + 4, y + 46, T.text, 10, 'left');
        // 거리·속도
        var info = redshiftInfo(S.z);
        label(ctx, 'z = ' + S.z.toFixed(3) + '   ·   후퇴 속도 ≈ ' + nf(info.v, 0) + ' km/s',
          W / 2, H - 34, T.accent2, 11.5);
        label(ctx, '거리 ≈ ' + nf(info.dMpc, 0) + ' Mpc = ' + nf(info.dMpc * 3.2616 / 100, 1) + '억 광년',
          W / 2, H - 16, T.text, 11);
      },
      readout: function (S) {
        var info = redshiftInfo(S.z);
        return [
          ['적색편이 z', S.z.toFixed(3)],
          ['후퇴 속도 (v ≈ cz)', nf(info.v, 0) + ' km/s'],
          ['거리 (평탄 ΛCDM)', nf(info.dMpc, 0) + ' Mpc = ' + nf(info.dMpc * 3.2616 / 100, 1) + '억 광년'],
          ['수소 발머선 Hα', '656.3nm → ' + nf(656.3 * (1 + S.z), 1) + 'nm'],
          ['작은 z에서', 'v/H₀ ≈ ' + nf(info.v / 70, 0) + ' Mpc (허블 법칙 근사)']
        ];
      },
      hint: '멀리 있는 은하일수록 스펙트럼 선이 더 붉은 쪽으로 치우칩니다. 허블-르메트르 법칙 v = H₀d 는 우주가 팽창한다는 가장 직접적인 증거입니다. 가까운 은하에서는 v/H₀ 로 거리를 어림할 수 있습니다.'
    });
  }
