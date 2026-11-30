  /* ======================================================================
     실험 5 — H-R도
        질량–광도: M<0.43 → L=0.23M^2.3 / M<2 → L=M^4 / M≥2 → L=1.4M^3.5
        반지름: R = M^0.8 (M<1), M^0.6 (M≥1) → T = 5772 (L/R²)^0.25
     ====================================================================== */
  function msModel(M) {
    var L = M < 0.43 ? 0.23 * Math.pow(M, 2.3) : (M < 2 ? Math.pow(M, 4) : 1.4 * Math.pow(M, 3.5));
    var R = M < 1 ? Math.pow(M, 0.8) : Math.pow(M, 0.6);
    var T = 5772 * Math.pow(L / (R * R), 0.25);
    return { L: L, R: R, T: T, life: 1e10 * Math.pow(M, -2.5) };
  }
  function lifeText(yr) {
    if (yr >= 1e12) return (yr / 1e12).toFixed(1) + '조 년';
    if (yr >= 1e8) return Math.round(yr / 1e8) + '억 년';
    return (yr / 1e6).toFixed(0) + '백만 년';
  }

  function simHR(host) {
    createSim(host, {
      id: 'hr', title: '⭐ H-R도 — 별의 밝기와 표면 온도', height: 366,
      controls: [
        { k: 'mass', label: '별의 질량', min: 0.1, max: 30, step: 0.1, value: 1, fmt: function (v) { return v.toFixed(1) + ' × 태양'; } }
      ],
      draw: function (ctx, W, H, S, T) {
        var L0 = 46, R1 = W - 14, TOP = 26, BOT = H - 36;
        var x0 = L0, x1 = R1, y0 = TOP, y1 = BOT;
        ctx.strokeStyle = T.grid; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x0, y1); ctx.lineTo(x1, y1); ctx.moveTo(x0, y0); ctx.lineTo(x0, y1); ctx.stroke();
        var temps = [30000, 10000, 6000, 3000];
        temps.forEach(function (t) {
          var x = x0 + (Math.log10(40000 / t) / Math.log10(40000 / 2500)) * (x1 - x0);
          ctx.strokeStyle = 'rgba(255,255,255,0.07)';
          ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke();
          label(ctx, (t / 1000) + 'k', x, y1 + 12, T.faint, 9.5);
        });
        label(ctx, '표면 온도 (K) — 왼쪽이 뜨겁습니다', (x0 + x1) / 2, H - 12, T.muted, 10.5);
        [1e-3, 1, 1e3, 1e6].forEach(function (l) {
          var y = y1 - (Math.log10(l) + 4) / 10 * (y1 - y0);
          ctx.strokeStyle = 'rgba(255,255,255,0.07)';
          ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
          label(ctx, l === 1 ? '1' : (l === 1e-3 ? '10⁻³' : l === 1e3 ? '10³' : '10⁶'), x0 - 6, y, T.faint, 9, 'right');
        });
        label(ctx, '광도 (태양=1)', x0 + 2, y0 - 10, T.muted, 9.5, 'left');

        function pos(Tk, Lg) {
          var x = x0 + (Math.log10(40000 / Math.max(2500, Tk)) / Math.log10(40000 / 2500)) * (x1 - x0);
          var y = y1 - (Math.log10(Math.max(1e-4, Lg)) + 4) / 10 * (y1 - y0);
          return { x: x, y: y };
        }
        // 주계열
        ctx.strokeStyle = 'rgba(255,212,121,0.55)'; ctx.lineWidth = 3;
        ctx.beginPath();
        var first = true;
        for (var m = 0.08; m <= 40; m *= 1.1) {
          var md = msModel(m);
          var q = pos(md.T, md.L);
          if (first) { ctx.moveTo(q.x, q.y); first = false; } else ctx.lineTo(q.x, q.y);
        }
        ctx.stroke();
        // 거성·백색왜성 무리
        ctx.fillStyle = 'rgba(255,140,90,0.35)';
        for (var i = 0; i < 26; i++) {
          var gx = x0 + 0.50 * (x1 - x0) + (i % 7) * 9, gy = y0 + 0.14 * (y1 - y0) + Math.floor(i / 7) * 10;
          ctx.beginPath(); ctx.arc(gx, gy, 3, 0, 6.28); ctx.fill();
        }
        label(ctx, '거성 · 초거성', x0 + 0.56 * (x1 - x0), y0 + 0.08 * (y1 - y0), 'rgba(255,150,110,0.9)', 9.5);
        ctx.fillStyle = 'rgba(140,200,255,0.35)';
        for (var j = 0; j < 12; j++) {
          var wx = x0 + 0.22 * (x1 - x0) + (j % 6) * 9, wy = y1 - 0.13 * (y1 - y0) + Math.floor(j / 6) * -10;
          ctx.beginPath(); ctx.arc(wx, wy, 2.4, 0, 6.28); ctx.fill();
        }
        label(ctx, '백색왜성', x0 + 0.30 * (x1 - x0), y1 - 0.26 * (y1 - y0), 'rgba(150,205,255,0.9)', 9.5);
        label(ctx, '주계열', x0 + 0.30 * (x1 - x0), y1 - 0.62 * (y1 - y0), T.accent, 10.5);

        var md2 = msModel(S.mass);
        var p2 = pos(md2.T, md2.L);
        circle(ctx, p2.x, p2.y, 8, 'rgba(126,224,192,0.25)', T.accent2);
        circle(ctx, p2.x, p2.y, 3.4, T.accent2, null);
        var tag = S.mass < 0.5 ? '적색왜성' : S.mass < 1.5 ? '태양형' : S.mass < 4 ? '청색 주계열성' : '거대 청색별';
        label(ctx, tag, p2.x, p2.y - 14, T.accent2, 10);
      },
      readout: function (S) {
        var md = msModel(S.mass);
        return [
          ['광도', nf(md.L, 3) + ' × 태양'],
          ['표면 온도', nf(md.T, 0) + ' K'],
          ['반지름', nf(md.R, 2) + ' × 태양'],
          ['주계열 수명', lifeText(md.life)]
        ];
      },
      hint: '주계열성은 질량이 클수록 훨씬 밝고 뜨겁습니다(L ≈ M^3.5). 그래서 수명은 짧습니다. 별의 위치를 바꾸면 광도·온도·반지름이 함께 어떻게 변하는지 보세요.'
    });
  }
