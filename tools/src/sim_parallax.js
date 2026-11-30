  /* ======================================================================
     실험 3 — 연주시차 (중학교 '별과 우주')
        6개월 사이 지구 이동 = 2 AU, 별에서 두 시선이 만드는 각 = 2p
     ====================================================================== */
  function simParallax(host) {
    createSim(host, {
      id: 'parallax', title: '📐 연주시차로 별까지 거리 재기', height: 356,
      controls: [
        { k: 'dpc', label: '별까지 거리', min: 0.2, max: 10, step: 0.05, value: 1.3, fmt: function (v) { return v.toFixed(2) + ' pc'; } },
        { k: 'month', label: '지구의 공전 위치', min: 0, max: 12, step: 0.5, value: 0, cycle: true, sub: '1년 12개월', fmt: function (v) {
          if (v === 0 || v === 12) return '1월';
          if (v === 6) return '7월';
          return (v < 6 ? '1월+' : '7월+') + Math.abs(v - (v < 6 ? 0 : 6)).toFixed(1) + '개월';
        } }
      ],
      buttons: [{ k: 'play', label: '▶ 6개월 이동' }, { k: 'reset', label: '1월로' }],
      tick: function (S, dt) {
        S.month = (S.month + dt * 3) % 12;
        return true;
      },
      draw: function (ctx, W, H, S, T) {
        var p = 1 / S.dpc;                            // 각초
        var cx = W * 0.24, cy = H * 0.40, R = Math.min(W * 0.15, 62);
        circle(ctx, cx, cy, R, null, T.grid);
        circle(ctx, cx, cy, 10, T.accent, null);
        label(ctx, '태양', cx, cy + 22, T.muted, 10.5);
        var a = (S.month / 12) * Math.PI * 2;
        var ex = cx + Math.cos(a) * R, ey = cy + Math.sin(a) * R;
        var a2 = a + Math.PI;
        var e2x = cx + Math.cos(a2) * R, e2y = cy + Math.sin(a2) * R;
        // 기선 2 AU
        ctx.strokeStyle = 'rgba(126,224,192,0.55)'; ctx.lineWidth = 1.4; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.moveTo(ex, ey); ctx.lineTo(e2x, e2y); ctx.stroke(); ctx.setLineDash([]);
        label(ctx, '6개월 사이 이동 = 2 AU', cx, cy + R + 30, T.accent2, 9.5);
        circle(ctx, e2x, e2y, 5, 'rgba(138,182,255,0.40)', null);
        circle(ctx, ex, ey, 7, T.accent3, null);
        label(ctx, '지구', ex, ey - 14, T.accent3, 9.5);

        // 별
        var sx = W * 0.60 + Math.log10(S.dpc / 0.2) * (W * 0.09);
        var sy = H * 0.40;
        // 배경 별
        var seed = 7;
        function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
        for (var i = 0; i < 24; i++) {
          var bxp = W * 0.50 + rnd() * W * 0.46, byp = 30 + rnd() * (H * 0.52);
          if (Math.abs(bxp - sx) < 16 && Math.abs(byp - sy) < 16) continue;
          circle(ctx, bxp, byp, 1.3, 'rgba(200,210,230,0.55)', null);
        }
        star(ctx, sx, sy, 9, T.accent);
        label(ctx, '가까운 별', sx + 12, sy - 12, T.accent, 10.5, 'left');
        // 두 시선
        arrow(ctx, ex, ey, sx, sy, 'rgba(126,224,192,0.75)', 1.2);
        arrow(ctx, e2x, e2y, sx, sy, 'rgba(255,212,121,0.55)', 1.2);
        // 별에서의 각 2p
        var a1 = Math.atan2(ey - sy, ex - sx), a2b = Math.atan2(e2y - sy, e2x - sx);
        var r0 = 52;
        ctx.strokeStyle = T.accent2; ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.arc(sx, sy, r0, a1, a2b, false);
        ctx.stroke();
        label(ctx, '2p = ' + (2 * p).toFixed(2) + '″', sx - 26, sy + r0 + 12, T.accent2, 10.5);
        label(ctx, '(과장)', sx - 26, sy + r0 + 24, T.faint, 8.5);

        // 망원경 시야: 배경에 대한 별의 이동
        var vx = W * 0.20, vy = H - 54, vr = 36;
        circle(ctx, vx, vy, vr, 'rgba(5,10,20,0.75)', T.grid);
        ctx.strokeStyle = 'rgba(255,255,255,0.07)'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(vx - vr, vy); ctx.lineTo(vx + vr, vy);
        ctx.moveTo(vx, vy - vr); ctx.lineTo(vx, vy + vr); ctx.stroke();
        var shiftX = Math.cos(a) * vr * 0.55, shiftY = -Math.sin(a) * vr * 0.55;
        circle(ctx, vx - shiftX / 2, vy - shiftY / 2, 2.4, 'rgba(255,212,121,0.45)', null);
        circle(ctx, vx + shiftX / 2, vy + shiftY / 2, 3.2, T.accent, null);
        labelFit(ctx, '6개월 간격으로 본 별의 위치(과장)', W * 0.24, vy + vr + 14, T.faint, 8.5, W * 0.40);

        ctx.fillStyle = 'rgba(255,255,255,0.04)';
        ctx.fillRect(8, 6, W - 16, 34);
        labelFit(ctx, '지구가 6개월 동안 2 AU 움직여 생기는 시선 차이의 절반이 p입니다',
          W / 2, 18, T.muted, 10, W - 20);
        labelFit(ctx, 'd[pc] = 1 / p[″] · 1 pc = 3.26광년 = 206,265 AU', W / 2, 32, T.accent, 10, W - 24);
      },
      readout: function (S) {
        var p = 1 / S.dpc;
        return [
          ['연주시차 p', p.toFixed(2) + '″ (각초)'],
          ['거리 d = 1 / p', S.dpc.toFixed(2) + ' pc (파섹)'],
          ['광년으로', (S.dpc * 3.26156).toFixed(2) + '광년'],
          ['관측된 시선 이동', (2 * p).toFixed(2) + '″ (6개월 사이, 2p)'],
          ['1 pc의 정의', '1 AU를 1″로 보는 거리 = 206,265 AU = 3.26광년']
        ];
      },
      hint: '지구가 6개월 동안 3억 km를 이동하기 때문에 가까운 별이 먼 배경 별에 대해 조금 움직여 보입니다. 이 각도(연주시차 p)의 역수가 거리입니다. p가 1각초이면 거리는 1파섹(3.26광년)입니다.'
    });
  }
