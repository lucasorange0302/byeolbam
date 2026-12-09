/* =========================================================================
   live-find.js — 🔍 라이브뷰에서 천체 찾기 (v3.110)
   -------------------------------------------------------------------------
   라이브 하늘(`#live`) 오른쪽 확대 열의 🔍 버튼(`#liveFindBtn`)을 누르면
   그 자리에서 카드(`#liveFindCard`)가 열리고, 이름·번호로 천체를 찾아
   바로 시선을 돌립니다(찾기 안내 화살표가 목표까지 남은 각도를 보여 줍니다).

   · 찾는 곳 — 대표 도감 52종 + 하늘 전체 도감(내장 2,589종) + (불러온 경우) 확장 2만 3천여 종
       「메시에」 → 메시에 110종 전부, 「M4」·「메시에 4」 → 메시에 4번,
       「말머리 성운」·「솜브레로 은하」·「NGC 7000」·「베가」 모두 같은 검색창에서.
   · 결과를 누르면 `OneulBam.aimObject`(대표 도감) 또는 `OneulBam.aimWide`(전체 도감)로
     라이브뷰 시선이 그 천체로 돌아가고, 카드는 닫힙니다. 해·달·행성은 실시간 위치로 찾습니다.
   · 열 때 같은 자리를 쓰는 다른 카드(시각·화각·위성·즐겨찾기·조작)는 닫습니다.
   · 브라우저 뒤로 가기 — `SkyHist` 를 거쳐 함께 닫힙니다.
   ========================================================================= */
window.SkyLiveFind = (function () {
  'use strict';

  var KEY = 'liveFindCard';
  var POPULAR = ['메시에', 'M42', 'M31', '말머리 성운', '장미 성운', '솜브레로 은하', '베가'];

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function labels() { return window.SPACE_LABELS || {}; }
  function displayId(id) { return labels().displayId ? labels().displayId(id) : String(id || ''); }
  function conName(c) { return labels().conName ? labels().conName(c) : (c || ''); }
  function typeName(t) { var m = labels().TYPE_KO || {}; return m[t] || t || '천체'; }

  var FIND = { q: '', hits: [], pending: false, loaded: false };

  /* --------------------------------------------------------------- 검색
     대표 도감(52종, 행성·달·유성우 포함)과 전체 도감을 한 목록으로 합칩니다.
     같은 천체는 대표 도감 항목을 먼저 남깁니다. */
  function qnorm(s) {
    return String(s == null ? '' : s).toLowerCase()
      .replace(/^(ngc|ic)0+(\d)/, '$1$2').replace(/^m0+(\d)/, 'm$1')
      .replace(/\s+/g, '');
  }
  function isMessierQuery(q) {
    var n = qnorm(q);
    return n === '메시에' || n === 'messier';
  }
  function messierNumber(q) {
    var m = qnorm(q).match(/^(?:메시에|messier|m)(\d{1,3})$/);
    return m ? Number(m[1]) : null;
  }
  function conOf(o) {
    /* 대표 도감은 이미 「오리온자리」, 전체 도감은 약자(Ori)를 씁니다. */
    var c = o.con || o.c || '';
    return /[가-힣]/.test(c) ? c : conName(c);
  }
  function messierOf(o) {
    if (o.M) return o.M;
    var m = String(o.sub || '').match(/\bM(\d{1,3})\b/);
    return m ? 'M' + m[1] : '';
  }
  function repHits(q) {
    var nq = qnorm(q);
    var messAll = isMessierQuery(q), messNo = messierNumber(q);
    var cat = (window.SKY_DATA && window.SKY_DATA.catalog) || [];
    var out = [];
    cat.forEach(function (o) {
      var M = messierOf(o);
      var keys = [o.name, o.sub, o.id, o.con, o.en].filter(Boolean).map(qnorm);
      var nm = o.name || o.id;
      var rank = 9;
      if (messNo != null) {
        if (!M || Number(String(M).replace(/\D/g, '')) !== messNo) return;
        rank = 0;
      } else if (messAll) {
        if (!M) return;
        rank = 0;
      } else {
        if (keys.indexOf(nq) >= 0) rank = 0;
        else {
          for (var i = 0; i < keys.length; i++) if (keys[i].indexOf(nq) === 0) { rank = 1; break; }
          if (rank > 2) for (var j = 0; j < keys.length; j++) if (keys[j].indexOf(nq) >= 0) { rank = 2; break; }
        }
        if (rank > 2) return;
      }
      out.push({
        kind: 'rep', id: o.id, name: nm, M: M, rank: rank,
        sub: [o.type, conOf(o), o.dist].filter(function (v) { return v && v !== '—'; }).join(' · ')
      });
    });
    return out;
  }
  function wideHits(q) {
    var U = window.SpaceUI;
    if (!U || !U.searchCatalog) return [];
    return U.searchCatalog(q, 200).map(function (h) {
      return {
        kind: 'wide', id: h.id, name: h.name, M: h.M || '', rank: h.rank,
        sub: [h.type, conName(h.c), (h.m != null ? (h.m > 0 ? '+' : '') + Number(h.m).toFixed(1) + '등' : '')]
          .filter(Boolean).join(' · ')
      };
    });
  }
  function search(q) {
    var seen = Object.create(null);
    var out = [];
    repHits(q).forEach(function (h) {
      seen[qnorm(h.name)] = 1;
      if (h.M) seen[qnorm(h.M)] = 1;
      out.push(h);
    });
    wideHits(q).forEach(function (h) {
      var k = qnorm(h.name);
      if (seen[k] || (h.M && seen[qnorm(h.M)])) return;
      if (seen['#' + h.id]) return;
      seen['#' + h.id] = 1;
      out.push(h);
    });
    var messAll = isMessierQuery(q), messNo = messierNumber(q);
    if (messAll || messNo != null) {
      /* 메시에 번호로 찾을 때는 번호순 — M1, M2, M3 … */
      out.sort(function (a, b) {
        return Number(String(a.M || 0).replace(/\D/g, '')) - Number(String(b.M || 0).replace(/\D/g, ''));
      });
    } else {
      out.sort(function (a, b) { return (a.rank || 0) - (b.rank || 0); });
    }
    return out;
  }

  /* -------------------------------------------------------------- 그리기 */
  function rowHtml(h) {
    return '<button class="lf-find-row" type="button" data-lf-go="' + esc(h.kind + ':' + h.id) + '" title="이 천체가 있는 방향으로 라이브 하늘을 돌려 화살표로 안내합니다">' +
      '<span class="lf-find-txt"><b>' + esc(h.name) +
      (h.M ? ' <span class="lf-mbadge">' + esc(displayId(h.M)) + '</span>' : '') + '</b>' +
      '<small>' + esc(h.sub || typeName('')) + '</small></span>' +
      '<span class="lf-find-go">🎯 찾기</span></button>';
  }

  function render() {
    var body = $('#liveFindBody');
    var cnt = $('#liveFindCount');
    if (!body) return;
    var q = FIND.q.trim();
    if (!q) {
      if (cnt) cnt.textContent = '';
      body.innerHTML = '<p class="lf-find-hint">이름이나 번호로 찾아보세요. 결과를 누르면 라이브뷰 시선이 그 천체로 돌아갑니다.</p>' +
        '<div class="lf-chips">' + POPULAR.map(function (t) {
          return '<button class="chip" type="button" data-lf-q="' + esc(t) + '">' + esc(t) + '</button>';
        }).join('') + '</div>';
      return;
    }
    var hits = search(q);
    FIND.hits = hits;
    if (cnt) cnt.textContent = hits.length ? hits.length + '개' + (FIND.pending ? ' · 확장 불러오는 중' : '') : '';
    if (!hits.length) {
      body.innerHTML = '<p class="lf-find-hint">「' + esc(q) + '」로 찾은 천체가 없습니다.' +
        (FIND.pending ? ' 확장 목록을 불러오는 중입니다 — 잠시 뒤 다시 찾아보세요.' : ' 이름이나 번호를 바꿔 보세요.') + '</p>';
      return;
    }
    body.innerHTML = hits.slice(0, 60).map(rowHtml).join('') +
      (hits.length > 60 ? '<p class="lf-find-hint">앞 60개만 보여 줍니다 — 검색어를 더 자세히 적으면 좁혀집니다.</p>' : '') +
      (FIND.pending ? '<p class="lf-find-hint">확장 목록(2만 3천여 종)을 불러오는 중입니다…</p>' : '');
  }

  /* ------------------------------------------------------------------ 찾기 */
  function go(token) {
    if (!token) return;
    var sp = token.indexOf(':');
    var kind = token.slice(0, sp), id = token.slice(sp + 1);
    var B = window.OneulBam;
    if (!B) return;
    if (kind === 'rep') {
      if (B.aimObject) B.aimObject(id);
    } else if (B.aimWide) {
      B.aimWide(id);
    }
    close(false);
  }

  /* ------------------------------------------------------- 같은 자리 카드 닫기 */
  function closeControls() {
    var panel = $('#live .live-panel') || $('.live-panel');
    var tools = $('#liveToolsBtn');
    if (panel) panel.classList.remove('is-controls-open');
    if (tools) { tools.setAttribute('aria-expanded', 'false'); tools.textContent = '⚙ 조작'; }
  }
  function closeSiblings() {
    try { if (window.SatSky && SatSky.closePanel) SatSky.closePanel(); } catch (e) { }
    try { if (window.FovGuide && FovGuide.closeCard) FovGuide.closeCard(); } catch (e) { }
    try { if (window.OneulBam && OneulBam.liveTimeCard) OneulBam.liveTimeCard(false); } catch (e) { }
    try { if (window.SkyLiveFav && SkyLiveFav.closeCard) SkyLiveFav.closeCard(); } catch (e) { }
    closeControls();
    try { if (window.SkyHist && SkyHist.isOpen('liveControls')) SkyHist.dismiss('liveControls'); } catch (e) { }
  }

  /* ------------------------------------------------------------------ 열기/닫기 */
  function open(on) {
    var card = $('#liveFindCard');
    if (!card) return;
    var want = on == null ? !!card.hidden : !!on;
    if (want) closeSiblings();
    card.hidden = !want;
    var b = $('#liveFindBtn');
    if (b) {
      b.classList.toggle('is-on', want);
      b.setAttribute('aria-pressed', String(want));
      b.setAttribute('aria-expanded', String(want));
    }
    if (want) {
      render();
      if (window.SkyHist) SkyHist.open(KEY, close);
      /* 확장 목록은 한 번만 받아 둡니다 — 받으면 결과를 다시 그립니다. */
      if (window.SpaceUI && SpaceUI.loadIndex && !FIND.loaded) {
        FIND.pending = true;
        SpaceUI.loadIndex().then(function (ok) {
          FIND.loaded = !!ok;
          FIND.pending = false;
          render();
        }).catch(function () { FIND.pending = false; render(); });
      }
      var inp = $('#liveFindQ');
      if (inp) setTimeout(function () { try { inp.focus({ preventScroll: true }); } catch (e) { } }, 60);
    } else if (window.SkyHist) {
      SkyHist.dismiss(KEY);
    }
  }

  function close(fromHistory) {
    var card = $('#liveFindCard');
    if (!card) return;
    card.hidden = true;
    var b = $('#liveFindBtn');
    if (b) {
      b.classList.remove('is-on');
      b.setAttribute('aria-pressed', 'false');
      b.setAttribute('aria-expanded', 'false');
    }
    if (!fromHistory && window.SkyHist) SkyHist.dismiss(KEY);
  }

  /* ------------------------------------------------------------------ 배선 */
  function wire() {
    var b = $('#liveFindBtn');
    if (b && !b.dataset.wired) {
      b.dataset.wired = '1';
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        open();
      });
    }
    var card = $('#liveFindCard');
    if (card && !card.dataset.wired) {
      card.dataset.wired = '1';
      card.addEventListener('click', function (e) {
        var t = e.target;
        if (!t || !t.closest) return;
        if (t.closest('#liveFindClose')) { e.preventDefault(); close(false); return; }
        var quick = t.closest('[data-lf-q]');
        if (quick) {
          var inp = $('#liveFindQ');
          if (inp) { inp.value = quick.getAttribute('data-lf-q'); FIND.q = inp.value; render(); }
          return;
        }
        var goBtn = t.closest('[data-lf-go]');
        if (goBtn) { e.preventDefault(); e.stopPropagation(); go(goBtn.getAttribute('data-lf-go')); return; }
        e.stopPropagation();
      });
      card.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      card.addEventListener('touchstart', function (e) { e.stopPropagation(); }, { passive: true });
    }
    var inp = $('#liveFindQ');
    if (inp && !inp.dataset.wired) {
      inp.dataset.wired = '1';
      var tm = 0;
      inp.addEventListener('input', function () {
        clearTimeout(tm);
        var v = inp.value;
        tm = setTimeout(function () { FIND.q = v; render(); }, 140);
      });
      inp.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          FIND.q = inp.value;
          render();
          if (FIND.hits.length) go(FIND.hits[0].kind + ':' + FIND.hits[0].id);
        }
      });
    }
  }

  function boot() { wire(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    open: open,
    closeCard: function () { close(false); },
    render: render,
    search: search,
    status: function () {
      var c = $('#liveFindCard');
      return { open: !!(c && !c.hidden), q: FIND.q, hits: FIND.hits.length, loaded: FIND.loaded, pending: FIND.pending };
    }
  };
})();
