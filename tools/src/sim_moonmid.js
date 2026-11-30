  /* ======================================================================
     실험 11 — 중학교 심화: 달의 위상과 일식·월식 (삭망월·항성월·교점·사로스)
        β = i · sin(교점에서의 각), 일식 한계 |β| < 1.5°, 월식 한계 |β| < 1.0°
     ====================================================================== */
  var SIDEREAL = 27.321661;
  var SAROS_DAY = 6585.321;

  function simMoonMid(host) {
    createSim(host, {
      id: 'moonMid', title: '🌗 달의 위상과 일식·월식 (중학 심화)', height: 316,
      controls: [
        { k: 'syn', label: '삭망월에서의 위치', min: 0, max: 29.5, step: 0.1, value: 2.0, cycle: true, sub: '삭망월 29.53일', fmt: function (v) { return v.toFixed(1) + '일'; } },
        { k: 'inc', label: '달 궤도 경사 i', min: 0, max: 10, step: 0.1, value: 5.1, fmt: function (v) { return v.toFixed(2) + '°'; } },
        { k: 'node', label: '교점과 태양 방향', min: 0, max: 90, step: 1, value: 25, fmt: function (v) { return v + '°'; } }
      ],
      buttons: [{ k: 'node0', label: '교점 맞추기' }, { k: 'reset', label: '초기화' }],
      onButton: function (k, S, render) {
        if (k === 'node0') { S.node = 2; render(); }
      },
      draw: function (ctx, W, H, S, T) {
        var SYN = 29.530589;
        // ---------- 1) 한 달 동안 달의 황위 β
        var x0 = 44, x1 = W - 16, y0 = 34, y1 = 138;
        var lim = Math.max(2, S.inc) * 1.25;
        function px(d) { return x0 + d / SYN * (x1 - x0); }
        function py(b) { return y0 + (lim - b) / (2 * lim) * (y1 - y0); }
        label(ctx, '달의 황위 β', x0 + 2, y0 - 12, T.muted, 9.5, 'left');
        label(ctx, '+' + nf(lim / 1.25, 1) + '°', x0 - 6, y0 + 4, T.faint, 9, 'right');
        label(ctx, '−', x0 - 6, y1 - 2, T.faint, 9, 'right');
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x0, py(0)); ctx.lineTo(x1, py(0)); ctx.stroke();
        // 식 한계 띠
        ctx.fillStyle = 'rgba(255,212,121,0.11)';
        ctx.fillRect(x0, py(1.5), x1 - x0, py(-1.5) - py(1.5));
        ctx.strokeStyle = 'rgba(255,212,121,0.45)'; ctx.setLineDash([4, 3]);
        ctx.beginPath(); ctx.moveTo(x0, py(1.5)); ctx.lineTo(x1, py(1.5));
        ctx.moveTo(x0, py(-1.5)); ctx.lineTo(x1, py(-1.5)); ctx.stroke(); ctx.setLineDash([]);
        label(ctx, '일식 한계 ±1.5°', x1, py(1.5) - 4, T.accent, 8.5, 'right');
        // β 곡선
        ctx.strokeStyle = T.accent2; ctx.lineWidth = 2; ctx.beginPath();
        for (var i = 0; i <= 120; i++) {
          var d = SYN * i / 120;
          var b = S.inc * Math.sin((d / SYN * 360 + S.node) * Math.PI / 180);
          if (i) ctx.lineTo(px(d), py(b)); else ctx.moveTo(px(d), py(b));
        }
        ctx.stroke();
        // 삭·망
        [[0, '삭'], [14.765, '망'], [SYN, '삭']].forEach(function (m) {
          var xx = px(Math.min(m[0], SYN));
          ctx.strokeStyle = 'rgba(255,255,255,0.18)'; ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(xx, y0 - 4); ctx.lineTo(xx, y1); ctx.stroke();
          label(ctx, m[1], xx, y1 + 13, T.muted, 9);
        });
        // 현재 위치
        var beta = S.inc * Math.sin((S.syn / SYN * 360 + S.node) * Math.PI / 180);
        circle(ctx, px(S.syn), py(beta), 4.5, T.accent, null);
        var lx = Math.min(x1 - 52, Math.max(x0 + 52, px(S.syn)));
        label(ctx, 'β ' + beta.toFixed(2) + '°', lx, Math.max(y0 + 4, py(beta) - 10), T.accent, 9.5);

        // ---------- 2) 삭망월 vs 항성월
        var ty = 176;
        function tx(d) { return x0 + d / SYN * (x1 - x0); }
        ctx.strokeStyle = 'rgba(255,255,255,0.16)'; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(x0, ty); ctx.lineTo(x1, ty); ctx.stroke();
        ctx.strokeStyle = T.accent3; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(x0, ty); ctx.lineTo(tx(SIDEREAL), ty); ctx.stroke();
        ctx.strokeStyle = T.accent; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(tx(SIDEREAL), ty); ctx.lineTo(tx(SYN), ty); ctx.stroke();
        label(ctx, '항성월 27.32일', x0, ty - 9, T.accent3, 9, 'left');
        label(ctx, '삭망월 29.53일', x1, ty - 9, T.accent, 9, 'right');
        label(ctx, '2.21일 더', x1, ty + 16, T.accent, 8.5, 'right');
        labelFit(ctx, '지구가 공전해 태양 방향이 27° 움직이므로 달은 2.21일 더 돌아야 합니다',
          (x0 + x1) / 2, ty + 34, T.muted, 9, x1 - x0);

        // ---------- 3) 이번 달 식 여부
        var bNew = S.inc * Math.sin(S.node * Math.PI / 180);
        var solar = Math.abs(bNew) < 1.5, lunar = Math.abs(bNew) < 1.0;
        var msg = solar && lunar ? '이번 달 삭·망 모두 식이 가능합니다 (경사가 작은 특별한 달)'
          : solar ? '이번 달 삭에서 일식이 가능합니다 (교점 근처)'
            : lunar ? '이번 달 망에서 월식이 가능합니다 (교점 근처)'
              : '이번 달은 삭·망 모두 교점에서 ' + S.node + '° 벗어나 식이 없습니다';
        ctx.fillStyle = 'rgba(255,255,255,0.05)';
        ctx.fillRect(10, H - 52, W - 20, 30);
        labelFit(ctx, msg, 16, H - 34, (solar || lunar) ? T.accent : T.muted, 10, W - 24, 'left');
        label(ctx, '사로스 18년 11일 · 개기일식 최대 7분 32초 · 금환일식은 달이 멀 때', 16, H - 8, T.faint, 8.5, 'left');
      },
      readout: function (S) {
        var SYN = 29.530589;
        var beta = S.inc * Math.sin((S.syn / SYN * 360 + S.node) * Math.PI / 180);
        var bNew = S.inc * Math.sin(S.node * Math.PI / 180);
        var sid = S.syn * SIDEREAL / SYN;
        return [
          ['삭망월 경과', S.syn.toFixed(1) + '일 / 29.53일'],
          ['항성월로 환산', sid.toFixed(1) + '일 / 27.32일'],
          ['달의 황위 β', beta.toFixed(2) + '°'],
          ['이번 삭의 식', Math.abs(bNew) < 1.5 ? '일식 가능 (|β| < 1.5°)' : '일식 없음 (|β| = ' + Math.abs(bNew).toFixed(1) + '°)'],
          ['이번 망의 식', Math.abs(bNew) < 1.0 ? '월식 가능 (|β| < 1.0°)' : '월식 없음 (|β| = ' + Math.abs(bNew).toFixed(1) + '°)'],
          ['사로스 주기', '18년 11일 = 6,585.3일']
        ];
      },
      hint: '삭망월(29.53일)이 항성월(27.32일)보다 2.21일 긴 것은 그동안 지구도 공전해 태양 방향이 움직이기 때문입니다. 달 궤도가 5.145° 기울어 있어 삭·망마다 달은 황도면에서 최대 5.1° 벗어나고, 교점 근처에서 |β|가 1.5°(일식)·1.0°(월식)보다 작을 때만 식이 일어납니다.'
    });
  }
