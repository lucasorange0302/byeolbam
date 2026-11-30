  /* ======================================================================
     실험 7 — 플랑크 흑체복사
        Bλ(T) = 2hc²/λ⁵ · 1/(e^(hc/λkT) − 1), 최대 파장 λmax = 2.898×10⁻³/T
     ====================================================================== */
  function planck(lambdaNm, Tk) {
    var l = lambdaNm * 1e-9;
    var h = 6.62607015e-34, c = 2.99792458e8, k = 1.380649e-23;
    return (2 * h * c * c) / (Math.pow(l, 5) * (Math.exp(h * c / (l * k * Tk)) - 1));
  }

  function simPlanck(host) {
    createSim(host, {
      id: 'planck', title: '🔥 플랑크 흑체복사 곡선', height: 324,
      controls: [
        { k: 'temp', label: '별의 표면 온도', min: 1000, max: 30000, step: 100, value: 5772, fmt: function (v) { return nf(v, 0) + ' K'; } }
      ],
      draw: function (ctx, W, H, S, T) {
        var L = 48, R = W - 14, TOP = 24, BOT = H - 36;
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(L, BOT); ctx.lineTo(R, BOT); ctx.moveTo(L, TOP); ctx.lineTo(L, BOT); ctx.stroke();
        var peakNm = 2.898e6 / S.temp;
        var maxL = Math.max(900, peakNm * 2.3);
        if (maxL > 20000) maxL = 20000;
        function px(nm) { return L + nm / maxL * (R - L); }
        var peakB = planck(peakNm, S.temp);
        function py(b) { return BOT - (b / peakB) * (BOT - TOP) * 0.94; }
        // 가시광 영역
        if (px(750) > L) {
          ctx.fillStyle = 'rgba(255,255,255,0.05)';
          ctx.fillRect(px(380), TOP, Math.max(0, px(750) - px(380)), BOT - TOP);
          label(ctx, '가시광', (px(380) + px(750)) / 2, TOP + 10, T.faint, 9);
        }
        // 곡선
        ctx.strokeStyle = T.accent; ctx.lineWidth = 2.4; ctx.beginPath();
        var started = false;
        for (var i = 0; i <= 220; i++) {
          var nm = 5 + (maxL - 5) * i / 220;
          var b = planck(nm, S.temp);
          if (!started) { ctx.moveTo(px(nm), py(b)); started = true; } else ctx.lineTo(px(nm), py(b));
        }
        ctx.lineTo(px(maxL), BOT); ctx.lineTo(px(5), BOT); ctx.closePath();
        ctx.fillStyle = 'rgba(255,212,121,0.10)'; ctx.fill();
        ctx.strokeStyle = T.accent; ctx.lineWidth = 2.4; ctx.beginPath();
        started = false;
        for (var j = 0; j <= 220; j++) {
          var nm2 = 5 + (maxL - 5) * j / 220;
          if (!started) { ctx.moveTo(px(nm2), py(planck(nm2, S.temp))); started = true; }
          else ctx.lineTo(px(nm2), py(planck(nm2, S.temp)));
        }
        ctx.stroke();
        // 최대 파장
        var pk = px(peakNm);
        ctx.strokeStyle = T.accent2; ctx.setLineDash([4, 4]);
        ctx.beginPath(); ctx.moveTo(pk, TOP); ctx.lineTo(pk, BOT); ctx.stroke(); ctx.setLineDash([]);
        label(ctx, '최대 ' + nf(peakNm, 0) + 'nm', pk + 6, TOP + 34, T.accent2, 10, 'left');
        label(ctx, '파장 (nm)', (L + R) / 2, H - 12, T.muted, 10.5);
        label(ctx, '복사 세기 (최대값=1)', L + 4, TOP - 10, T.muted, 9.5, 'left');
        var step = maxL / 4, mag = Math.pow(10, Math.floor(Math.log10(step)));
        step = Math.ceil(step / mag) * mag;
        for (var tk = 0; tk <= maxL + 1; tk += step) {
          label(ctx, nf(tk, 0), px(tk), BOT + 12, T.faint, 8.5);
        }
      },
      readout: function (S) {
        var peakNm = 2.898e6 / S.temp;
        var total = 5.670374419e-8 * Math.pow(S.temp, 4);
        return [
          ['표면 온도', nf(S.temp, 0) + ' K'],
          ['최대 복사 파장 (빈의 법칙)', nf(peakNm, 0) + ' nm'],
          ['빛의 색', peakNm < 450 ? '푸르고 뜨거움' : peakNm < 600 ? '흰색에 가까움' : peakNm < 800 ? '주황색' : '붉고 차가움'],
          ['단위면적당 복사 에너지 (σT⁴)', nf(total / 1e6, 1) + ' × 10⁶ W/m²']
        ];
      },
      hint: '온도가 높아질수록 곡선 전체가 위로 올라가고(σT⁴), 최대 지점은 짧은 파장 쪽으로 이동합니다(빈의 법칙 λmax = 2.898×10⁶/T nm). 태양(5,772 K)의 최대는 초록빛 근처(502 nm)입니다.'
    });
  }
