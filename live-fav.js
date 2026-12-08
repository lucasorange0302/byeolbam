/* =========================================================================
   live-fav.js — ⭐ 라이브 하늘 안의 즐겨찾기 목록·조준 (v3.88)
   -------------------------------------------------------------------------
   라이브 하늘(`#live`) 오른쪽 확대 열에 ⭐ 버튼(`#liveFavBtn`)을 두고,
   누르면 그 자리에서 `SkyFav.list()` 를 카드(`#liveFavCard`)로 펼칩니다.

   · 비로그인 — 「로그인 · 회원가입」 안내. 로그인을 마치면 카드가 곧바로 목록으로.
   · 로그인 · 0개 — 도감에서 ☆ 로 담으라는 안내 + `#catalog` 이동 버튼.
   · 목록 — 이름 · 분류 · `🎯 조준` · `☆ 해제`.
       🎯 조준은 `OneulBam.savedAim(entry)` 가 맡습니다. 해·달·행성처럼 시간에 따라
       움직이는 천체는 **저장 당시 좌표가 아니라 지금 라이브 뷰 시각의 실제 위치**로
       조준하고, 좌표가 없는 항목은 버튼을 잠급니다.
   · 열 때 같은 자리를 쓰는 다른 카드(시각·화각·위성·조작)는 닫습니다.
   · 브라우저 뒤로 가기 — `SkyHist` 를 거쳐 함께 닫힙니다.
   ========================================================================= */
window.SkyLiveFav = (function () {
  'use strict';

  var KEY = 'liveFavCard';
  var KINDLABEL = { cat: '도감', wide: '전체 도감', star: '항성', con: '별자리',
    planet: '행성', moon: '달', sun: '태양' };

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function auth() { return window.SkyAuth || null; }
  function user() { var a = auth(); return a && a.user ? a.user() : null; }
  function favs() { return (window.SkyFav && SkyFav.list) ? SkyFav.list() : []; }
  function find(id) {
    var l = favs();
    for (var i = 0; i < l.length; i++) if (l[i].id === String(id)) return l[i];
    return null;
  }
  function label(e) { return e.sub || KINDLABEL[e.kind] || '천체'; }

  /* 조준할 수 있는가 — 저장 좌표가 있거나, 해·달·행성처럼 지금 위치를 계산할 수 있는 항목.
     (행성 도감 항목은 저장 좌표가 낡았으므로 app.js 가 지금 위치로 다시 계산합니다.) */
  function aimable(e) {
    if (window.OneulBam && OneulBam.savedAimable) {
      try { return !!OneulBam.savedAimable(e); } catch (err) { }
    }
    return e && e.ra != null && e.dec != null;
  }

  /* ---------------------------------------------------------------- 그리기 */
  function render() {
    var card = $('#liveFavCard');
    if (!card || card.hidden) return;
    var body = $('#liveFavBody');
    var cnt = $('#liveFavCount');
    if (!body) return;

    if (!user()) {
      if (cnt) cnt.textContent = '';
      body.innerHTML =
        '<div class="lf-empty">' +
        '<p>로그인하면 저장한 천체 즐겨찾기를 바로 불러와 라이브뷰에서 찾을 수 있어요.</p>' +
        '<button class="btn btn-primary btn-sm" type="button" data-lf-login="1">로그인 · 회원가입</button>' +
        '</div>';
      return;
    }

    var list = favs();
    if (cnt) cnt.textContent = list.length ? list.length + '개' : '';
    if (!list.length) {
      body.innerHTML =
        '<div class="lf-empty">' +
        '<p>아직 즐겨찾기한 천체가 없습니다. 도감에서 <b>☆ 즐겨찾기</b>를 눌러 담아 보세요.</p>' +
        '<button class="mini-btn" type="button" data-lf-goto="1">🔭 도감에서 담기</button>' +
        '</div>';
      return;
    }

    body.innerHTML = list.map(function (e) {
      var ok = aimable(e);
      return '<div class="lf-row" data-lf-row="' + esc(e.id) + '">' +
        '<div class="lf-txt"><b>' + esc(e.name) + '</b><span>' + esc(label(e)) + '</span></div>' +
        '<div class="lf-acts">' +
        '<button class="mini-btn lf-aim" type="button" data-lf-aim="' + esc(e.id) + '"' +
        (ok ? ' title="지금 라이브뷰에서 이 천체를 찾습니다"'
          : ' disabled aria-disabled="true" title="저장된 좌표가 없어 찾을 수 없습니다"') +
        '>🎯 라이브뷰 찾기</button>' +
        '<button class="mini-btn lf-del" type="button" data-lf-del="' + esc(e.id) + '"' +
        ' aria-label="' + esc(e.name) + ' 즐겨찾기에서 빼기">☆ 해제</button>' +
        '</div></div>';
    }).join('');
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
    closeControls();
    try { if (window.SkyHist && SkyHist.isOpen('liveControls')) SkyHist.dismiss('liveControls'); } catch (e) { }
  }

  /* ------------------------------------------------------------------ 열기/닫기 */
  function open(on) {
    var card = $('#liveFavCard');
    if (!card) return;
    var want = on == null ? !!card.hidden : !!on;
    if (want) closeSiblings();
    card.hidden = !want;
    var b = $('#liveFavBtn');
    if (b) {
      b.classList.toggle('is-on', want);
      b.setAttribute('aria-pressed', String(want));
      b.setAttribute('aria-expanded', String(want));
    }
    if (want) {
      render();
      if (window.SkyHist) SkyHist.open(KEY, close);
    } else if (window.SkyHist) {
      SkyHist.dismiss(KEY);
    }
  }

  /* 화면만 닫기 — SkyHist 가 부르는 콜백 (fromHistory=true) */
  function close(fromHistory) {
    var card = $('#liveFavCard');
    if (!card) return;
    card.hidden = true;
    var b = $('#liveFavBtn');
    if (b) {
      b.classList.remove('is-on');
      b.setAttribute('aria-pressed', 'false');
      b.setAttribute('aria-expanded', 'false');
    }
    if (!fromHistory && window.SkyHist) SkyHist.dismiss(KEY);
  }

  /* ------------------------------------------------------------------- 조준 */
  function aim(e) {
    if (!e) return;
    var B = window.OneulBam;
    if (!B) return;
    var ok = false;
    if (B.aimSaved) ok = !!B.aimSaved(e);
    else if (B.savedAim) ok = !!B.savedAim(e);
    else if (B.aimRaDec && e.ra != null && e.dec != null) ok = !!B.aimRaDec(Number(e.ra), Number(e.dec), e.name);
    if (!ok) {
      toast(e.name + ' 은(는) 저장된 좌표가 없어 라이브뷰에서 찾을 수 없습니다.');
      return;
    }
    close(false);
  }

  function goCatalog() {
    close(false);
    try {
      if (window.__VIEWS_MODE__ && window.__views && window.__views.go) { window.__views.go('catalog'); return; }
    } catch (e) { }
    try { location.hash = '#catalog'; } catch (e2) { }
  }

  /* ------------------------------------------------------------------ 배선 */
  function wire() {
    var b = $('#liveFavBtn');
    if (b && !b.dataset.wired) {
      b.dataset.wired = '1';
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        open();
      });
    }
    var card = $('#liveFavCard');
    if (card && !card.dataset.wired) {
      card.dataset.wired = '1';
      card.addEventListener('click', function (e) {
        var t = e.target;
        if (!t || !t.closest) return;
        if (t.closest('#liveFavClose')) { e.preventDefault(); close(false); return; }
        var del = t.closest('[data-lf-del]');
        if (del) {
          e.preventDefault(); e.stopPropagation();
          var de = find(del.getAttribute('data-lf-del'));
          if (de && window.SkyFav && SkyFav.toggle) SkyFav.toggle(de);
          return;
        }
        var am = t.closest('[data-lf-aim]');
        if (am) {
          e.preventDefault(); e.stopPropagation();
          if (am.disabled) return;
          aim(find(am.getAttribute('data-lf-aim')));
          return;
        }
        if (t.closest('[data-lf-login]')) {
          e.preventDefault();
          var a = auth();
          if (a && a.requireLogin) {
            a.requireLogin({
              reason: '로그인하면 저장한 천체 즐겨찾기를 바로 불러와 라이브뷰에서 찾을 수 있어요.',
              then: function () { render(); }
            });
          } else if (a && a.open) a.open('login', '로그인하면 저장한 천체 즐겨찾기를 바로 불러올 수 있어요.');
          return;
        }
        if (t.closest('[data-lf-goto]')) { e.preventDefault(); goCatalog(); return; }
        /* 카드 안의 다른 곳을 눌렀을 때 라이브 하늘로 클릭이 번지지 않게 */
        e.stopPropagation();
      });
      card.addEventListener('pointerdown', function (e) { e.stopPropagation(); });
      card.addEventListener('touchstart', function (e) { e.stopPropagation(); }, { passive: true });
    }
  }

  function boot() {
    wire();
    var a = auth();
    if (a && a.onChange) a.onChange(function () { render(); });
    if (window.SkyFav && SkyFav.onChange) SkyFav.onChange(function () { render(); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    open: open,
    closeCard: function () { close(false); },
    render: render,
    status: function () {
      var c = $('#liveFavCard');
      return { open: !!(c && !c.hidden), n: favs().length, login: !!user() };
    }
  };
})();
