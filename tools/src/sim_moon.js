  /* ======================================================================
     실험 1 — 달의 위상과 일·월식 (초등)
        삭망월 29.53일, 달 궤도 기울기 → 황위 β = i · sin(교점에서의 각)
     ====================================================================== */
  var SYNODIC = 29.530589;

  function simMoon(host) {
    createSim(host, {
      id: 'moon', title: '🌙 달의 위상과 일·월식', height: 300,
      controls: [
        { k: 'day', label: '삭망 주기', min: 0, max: 29.5, step: 0.1, value: 7.4, cycle: true, sub: '삭망월 29.53일', fmt: function (v) { return v.toFixed(1) + '일'; } },
        { k: 'tilt', label: '달 궤도 기울기', min: 0, max: 8, step: 0.145, value: 5.1, fmt: function (v) { return v.toFixed(2) + '°'; } }
      ],
      buttons: [{ k: 'play', label: '▶ 재생' }, { k: 'reset', label: '초기화' }],
      state: { orbit: 0, node: 18 },
      tick: function (S, dt) {
        S.day = (S.day + dt * 2.2) % 29.5;
        return true;
      },
      draw: function (ctx, W, H, S, T) {
        var node = S.node;                         // 이번 달 교점과 태양 방향의 각(도)
        var cx = W * 0.29, cy = H * 0.40, R = Math.min(W * 0.23, 92);
        // 태양빛 (왼쪽에서)
        label(ctx, '☀ 태양빛', 10, 16, T.accent, 12, 'left');
        for (var i = 0; i < 3; i++) arrow(ctx, 14, 38 + i * 15, cx - R - 20, 38 + i * 15, 'rgba(255,212,121,0.30)', 1);
        // 궤도
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
        // 지구
        circle(ctx, cx, cy, 13, T.accent3, null);
        label(ctx, '지구', cx, cy + 27, T.muted, 11);
        // 달 위치: day 0 = 태양 쪽(왼쪽)
        var ang = Math.PI + (S.day / SYNODIC) * Math.PI * 2;
        var u = (S.day / SYNODIC) * 360 + node;      // 교점에서 잰 각
        var beta = S.tilt * Math.sin(u * Math.PI / 180);
        var mx = cx + Math.cos(ang) * R, my = cy + Math.sin(ang) * R * 0.9;
        // 황도면(수평 기준선)
        ctx.strokeStyle = 'rgba(255,255,255,0.10)'; ctx.setLineDash([5, 5]);
        ctx.beginPath(); ctx.moveTo(cx - R - 18, cy); ctx.lineTo(cx + R + 18, cy); ctx.stroke();
        ctx.setLineDash([]);
        label(ctx, '황도면', cx + R + 16, cy - 6, T.faint, 9, 'right');
        // 달 (기울기만큼 화면 위아래로)
        var dy = beta * 2.4;
        if (Math.abs(dy) > 1) {
          // 황도면 위로 떠 있는 달 — 기준 위치는 흐린 원, 실제 달은 그 위
          circle(ctx, mx, my, 9, 'rgba(207,214,228,0.22)', null);
          ctx.strokeStyle = 'rgba(126,224,192,0.45)'; ctx.lineWidth = 1; ctx.setLineDash([2, 3]);
          ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(mx, my - dy); ctx.stroke(); ctx.setLineDash([]);
          circle(ctx, mx, my - dy, 9, '#cfd6e4', null);
          label(ctx, '위 ' + Math.abs(beta).toFixed(1) + '°', mx, my - dy - 17, T.accent2, 9);
        } else {
          circle(ctx, mx, my, 9, '#cfd6e4', null);
        }
        // 빛을 받는 쪽(왼쪽) 표시
        ctx.fillStyle = 'rgba(16,18,26,0.70)';
        ctx.beginPath(); ctx.arc(mx, my - dy, 9, -Math.PI / 2, Math.PI / 2, false); ctx.fill();
        // 그림자: 삭 무렵에만 지구 쪽으로
        var elong = (S.day / SYNODIC) * 360;
        var nearNew = elong < 13 || elong > 347;
        var nearFull = Math.abs(elong - 180) < 13;
        if (nearNew || nearFull) {
          var k8 = 13 / 1.5;                        // 1.5° = 지구 반지름(그리기 배율)
          var off = beta * k8;
          var hit = Math.abs(beta) < 1.5;
          ctx.strokeStyle = hit ? 'rgba(255,212,121,0.85)' : 'rgba(255,255,255,0.28)';
          ctx.lineWidth = hit ? 2 : 1.2;
          ctx.setLineDash(hit ? [] : [4, 4]);
          ctx.beginPath();
          ctx.moveTo(mx + (nearNew ? 6 : -6), my - dy);
          ctx.lineTo(cx + (nearNew ? 0 : 0) + 26, cy - off);
          ctx.stroke(); ctx.setLineDash([]);
          label(ctx, hit ? '그림자가 지구를 맞음 → 식' : '그림자가 빗나감 (β ' + Math.abs(beta).toFixed(1) + '° > 1.5°)',
            cx + 4, cy + 34, hit ? T.accent : T.muted, 9.5, 'left');
        }
        // 지구에서 본 모양
        var vx = W * 0.73, vy = H * 0.36, vr = Math.min(W * 0.14, 58);
        var k = (1 - Math.cos(S.day / SYNODIC * Math.PI * 2)) / 2;
        var waxing = S.day < 14.75;
        label(ctx, '지구에서 본 모양', vx, vy - vr - 16, T.text, 11.5);
        circle(ctx, vx, vy, vr, '#0a0f1c', T.grid);
        ctx.save();
        ctx.beginPath(); ctx.arc(vx, vy, vr, 0, Math.PI * 2); ctx.clip();
        ctx.fillStyle = '#e8e4d6';
        var rx = Math.abs(1 - 2 * k) * vr;
        if (k > 0.001) {
          ctx.beginPath();
          if (waxing) {
            ctx.arc(vx, vy, vr, -Math.PI / 2, Math.PI / 2, false);
            ctx.ellipse(vx, vy, Math.max(0.01, rx), vr, 0, Math.PI / 2, -Math.PI / 2, k > 0.5);
          } else {
            ctx.arc(vx, vy, vr, Math.PI / 2, -Math.PI / 2, false);
            ctx.ellipse(vx, vy, Math.max(0.01, rx), vr, 0, -Math.PI / 2, Math.PI / 2, k > 0.5);
          }
          ctx.closePath(); ctx.fill();
        }
        ctx.restore();
        circle(ctx, vx, vy, vr, null, T.grid);
        var names = ['삭(신월)', '초승달', '상현달', '차오르는 달', '보름달', '기우는 달', '하현달', '그믐달'];
        var idx = Math.round((S.day / 29.5) * 8) % 8;
        label(ctx, names[idx], vx, vy + vr + 18, T.accent2, 12.5);
        // 아래 안내
        ctx.fillStyle = 'rgba(255,255,255,0.04)';
        ctx.fillRect(8, H - 44, W - 16, 36);
        labelFit(ctx, '기울기 0° → 매달 식 · 5.1° → 교점 근처에서만 (이번 달 교점은 태양에서 ' + node + '°)',
          14, H - 26, S.tilt < 5 ? T.accent : T.muted, 10.5, W - 24, 'left');
      },
      readout: function (S) {
        var k = (1 - Math.cos(S.day / SYNODIC * Math.PI * 2)) / 2;
        var elong = (S.day / SYNODIC) * 360;
        var phase = (180 - elong + 360) % 360;      // 태양–달–지구 각(위상각): 삭에서 180°
        var u = (S.day / SYNODIC) * 360 + (S.node || 18);
        var beta = S.tilt * Math.sin(u * Math.PI / 180);
        return [
          ['삭망 주기', '삭에서 ' + S.day.toFixed(1) + '일 지남 · 29.53일 주기'],
          ['지구에서 보이는 밝은 비율', Math.round(k * 100) + '%'],
          ['위상각(태양–달–지구)', phase.toFixed(0) + '°'],
          ['달의 황위 β', beta.toFixed(2) + '°'],
          ['한 달(삭망월)', '29.53일']
        ];
      },
      hint: '달은 스스로 빛나지 않고 태양빛을 반사합니다. 지구에서 보는 각도가 달라지면서 밝은 부분의 모양이 바뀝니다. 달 궤도가 기울어져 있어 그림자가 지구를 빗나가는 달이 훨씬 많고, 교점 근처에서 기울기가 작을 때만 식이 일어납니다.'
    });
  }
