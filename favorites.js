/* =========================================================================
   favorites.js — ⭐ 천체 즐겨찾기 (v3.87)
   -------------------------------------------------------------------------
   · 로그인한 사람의 즐겨찾기를 **계정에 저장**합니다. 따로 표를 만들지 않고
     Supabase Auth 의 user_metadata.favorites 에 넣습니다:
         PUT /auth/v1/user   { "data": { "favorites": [ … ] } }
     (auth.js 의 SkyAuth.updateProfile 이 요청·세션 동기화를 맡습니다.)
     → 이 기기의 저장 세션(bw.auth.session.v1)도 즉시 바뀌므로 새로고침해도 그대로이고,
       같은 계정으로 다른 기기에서 로그인해도 같은 목록이 내려옵니다.
   · 한 항목의 모양
         { id, name, sub, kind, ra, dec, addedAt }
       id   — 같은 천체를 두 번 담지 않기 위한 열쇠
              ('cat:<도감 id>' · 'wide:<전체 도감 id>' · 'star:<별 이름>' · 'planet:<key>' …)
       kind — 'cat' | 'wide' | 'star' | 'con' | 'planet' | 'moon' | 'sun'
       ra(도, J2000) · dec(도) — 🎯 라이브 조준에 씁니다.
   · 비로그인 상태에서 ☆ 를 누르면 안내 토스트와 함께 로그인 모달을 열고,
     로그인을 마치면 **누르려던 천체를 그대로 이어서** 담습니다.
   · 화면의 버튼은 어디서든 같은 모양입니다.
         <button data-fav-toggle data-fav-id=… data-fav-name=… >☆ 즐겨찾기</button>
     클릭은 이 파일이 문서 단위로 받아 처리하고, 로그인 상태가 바뀌면 글자와
     aria-pressed 를 다시 그립니다.
   ========================================================================= */
window.SkyFav = (function () {
  'use strict';

  var MAX = 200;      // 계정 metadata 가 지나치게 커지지 않게 (1개 ≈ 100바이트)
  var subs = [];      // v3.88 — 목록이 바뀔 때 알립니다(라이브 즐겨찾기 카드 등)

  function emit() {
    for (var i = 0; i < subs.length; i++) {
      try { subs[i](); } catch (e) { /* 한 곳이 실패해도 나머지는 그대로 */ }
    }
  }

  function auth() { return window.SkyAuth || null; }
  function user() { var a = auth(); return a ? a.user() : null; }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(v) {
    if (v == null || v === '') return null;
    var n = Number(v);
    return isFinite(n) ? n : null;
  }

  function norm(e) {
    e = e || {};
    return {
      id: String(e.id || ''),
      name: String(e.name || ''),
      sub: String(e.sub || '').slice(0, 120),
      kind: String(e.kind || ''),
      ra: num(e.ra),
      dec: num(e.dec),
      addedAt: Number(e.addedAt) || 0
    };
  }

  /* 계정(세션)에 실린 즐겨찾기 — 없으면 빈 배열 */
  function list() {
    var a = auth();
    var m = (a && a.meta) ? a.meta() : {};
    var f = m && m.favorites;
    if (!Array.isArray(f)) return [];
    var out = [];
    for (var i = 0; i < f.length; i++) {
      var e = norm(f[i]);
      if (e.id && e.name) out.push(e);
    }
    return out;
  }
  function find(id) {
    var l = list();
    for (var i = 0; i < l.length; i++) if (l[i].id === String(id)) return l[i];
    return null;
  }
  function has(id) { return !!find(id); }
  function count() { return list().length; }

  /* 저장 — auth.js 가 계정 metadata(PUT /auth/v1/user)에 반영하고 세션도 맞춥니다. */
  function save(next) {
    var a = auth();
    if (!a || !a.updateProfile) return Promise.reject(new Error('로그인이 필요합니다.'));
    return a.updateProfile({ favorites: next.slice(0, MAX) });
  }

  function entryOf(el) {
    return norm({
      id: el.getAttribute('data-fav-id'),
      name: el.getAttribute('data-fav-name'),
      sub: el.getAttribute('data-fav-sub'),
      kind: el.getAttribute('data-fav-kind'),
      ra: el.getAttribute('data-fav-ra'),
      dec: el.getAttribute('data-fav-dec')
    });
  }

  function toggle(entry) {
    entry = norm(entry);
    if (!entry.id || !entry.name) return;
    if (!user()) {
      /* 비로그인 — 안내하고 로그인 모달로 안내, 로그인하면 이어서 담습니다. */
      toast('로그인하면 천체 즐겨찾기를 계정에 저장할 수 있어요.');
      var a = auth();
      if (a && a.requireLogin) {
        a.requireLogin({
          reason: '로그인하면 천체 즐겨찾기를 계정에 저장할 수 있어요. 다른 기기에서도 그대로 보입니다.',
          then: function () { toggle(entry); }
        });
      } else if (a) a.open('login', '로그인하면 천체 즐겨찾기를 계정에 저장할 수 있어요.');
      return;
    }
    var cur = list(), i = -1;
    for (var k = 0; k < cur.length; k++) if (cur[k].id === entry.id) { i = k; break; }
    var adding = i < 0;
    if (adding) {
      entry.addedAt = Date.now();
      cur.unshift(entry);
    } else {
      cur.splice(i, 1);
    }
    /* 먼저 화면을 바꾸고(빠른 반응) 저장한다. 실패하면 세션 값 기준으로 되돌립니다. */
    paint(cur);
    emit();
    save(cur).then(function () {
      toast(adding ? '⭐ ' + entry.name + ' 을(를) 즐겨찾기에 담았습니다.' : '☆ ' + entry.name + ' 을(를) 즐겨찾기에서 뺐습니다.');
      if (window.SkyMypage && window.SkyMypage.onFavorites) window.SkyMypage.onFavorites();
    }).catch(function (e) {
      paint(list());
      emit();
      toast('즐겨찾기를 계정에 저장하지 못했습니다. ' + ((e && e.message) || '잠시 뒤 다시 시도해 주세요.'));
    });
  }

  /* 화면의 모든 즐겨찾기 버튼 글자를 지금 상태로 */
  function paint(preview) {
    var cur = preview || list();
    var ids = {};
    for (var i = 0; i < cur.length; i++) ids[cur[i].id] = 1;
    var btns = document.querySelectorAll('[data-fav-toggle]');
    for (var b = 0; b < btns.length; b++) {
      var el = btns[b];
      var id = el.getAttribute('data-fav-id');
      var on = !!ids[id];
      var txt = on ? '⭐ 즐겨찾기됨' : '☆ 즐겨찾기';
      if (el.textContent !== txt) el.textContent = txt;
      el.classList.toggle('is-on', on);
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.title = on ? '누르면 즐겨찾기에서 뺍니다' : '누르면 계정에 저장합니다';
    }
  }

  /* 버튼 HTML — 도감·라이브·전천 지도 어디서나 같은 모양 */
  function button(e, cls) {
    e = norm(e);
    var on = has(e.id);
    return '<button type="button" class="mini-btn fav-btn' + (on ? ' is-on' : '') + (cls ? ' ' + cls : '') + '"' +
      ' data-fav-toggle' +
      ' data-fav-id="' + esc(e.id) + '"' +
      ' data-fav-name="' + esc(e.name) + '"' +
      ' data-fav-sub="' + esc(e.sub) + '"' +
      ' data-fav-kind="' + esc(e.kind) + '"' +
      ' data-fav-ra="' + (e.ra == null ? '' : esc(e.ra)) + '"' +
      ' data-fav-dec="' + (e.dec == null ? '' : esc(e.dec)) + '"' +
      ' aria-pressed="' + (on ? 'true' : 'false') + '"' +
      ' title="' + (on ? '누르면 즐겨찾기에서 뺍니다' : '누르면 계정에 저장합니다') + '">' +
      (on ? '⭐ 즐겨찾기됨' : '☆ 즐겨찾기') + '</button>';
  }

  /* 문서 단위 클릭 — 캡처 단계에서 받아, 뒤따르는 카드·모달 클릭으로 번지지 않게 합니다. */
  document.addEventListener('click', function (ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest('[data-fav-toggle]') : null;
    if (!el) return;
    ev.preventDefault();
    ev.stopPropagation();
    toggle(entryOf(el));
  }, true);

  /* 로그인/로그아웃/닉네임 변경 때 글자 다시 */
  function wireAuth() {
    var a = auth();
    if (!a) { setTimeout(wireAuth, 200); return; }
    if (a.onChange) a.onChange(function () { paint(); });
    paint();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(wireAuth, 0); });
  else setTimeout(wireAuth, 0);

  return {
    list: list,
    has: has,
    find: find,
    count: count,
    toggle: toggle,
    button: button,
    paint: paint,
    /* v3.88 — 담기/빼기·로그인 변경 때 부르는 구독 */
    onChange: function (fn) { if (typeof fn === 'function') subs.push(fn); },
    MAX: MAX
  };
})();
