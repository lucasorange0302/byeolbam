/* =========================================================================
   mypage.js — 👤 마이페이지 (v3.87)
   -------------------------------------------------------------------------
   ☰ 더보기를 거치지 않고도 내 계정·내 기록을 한 화면에서 봅니다.

     ① 내 계정 · 로그인 관리
        · 비로그인 — 「로그인 · 회원가입」 버튼(auth.js 모달)
        · 로그인   — 닉네임(그 자리에서 바꾸기 → PUT /auth/v1/user data:{nick}),
                     이메일, 역할(일반 회원 / 🛡️ 개발자), 로그아웃
     ② ⭐ 즐겨찾기한 천체 — 계정 metadata(user_metadata.favorites, favorites.js)에 저장된 목록.
        누르면 도감 상세 · 🎯 라이브 조준 · ☆ 해제.
     ③ 📚 내가 남긴 것 — 로그인한 사람의 글·사진·댓글을 Supabase REST 에서
        user_id=eq.<내 id> 로 받아 옵니다(검토 대기 포함).
     ④ 내 활동 요약 — 이 기기에 남은 관측 기록·체크리스트·퀴즈 최고 기록·기기 보관 사진.
        (로그인 없이도 보입니다.)
   ========================================================================= */
window.SkyMypage = (function () {
  'use strict';

  var SB = {
    url: 'https://plwiefzmfqsfsriohzpd.supabase.co',
    timeout: 9000,
    photo: '/storage/v1/object/public/sky-photos/'
  };
  var M = { tab: 'posts', rows: { posts: [], photos: [], comments: [] }, state: 'idle', err: '', busy: false, nickEdit: false };

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function auth() { return window.SkyAuth || null; }
  function user() { var a = auth(); return a ? a.user() : null; }
  function isAdmin() { var a = auth(); return !!(a && a.isAdmin && a.isAdmin()); }
  function nickOf(u) { return u ? (u.nick || String(u.email || '').split('@')[0] || '회원') : ''; }
  function on() { try { return /^https?:/.test(location.protocol) && !!window.fetch; } catch (e) { return false; } }

  function when(t) {
    var ts = Date.parse(t || '');
    if (!ts) return '';
    var d = new Date(ts + 9 * 3600000);
    return d.getUTCFullYear() + '.' + String(d.getUTCMonth() + 1).padStart(2, '0') + '.' + String(d.getUTCDate()).padStart(2, '0');
  }
  var KINDLABEL = { cat: '도감', wide: '전체 도감', star: '항성', con: '별자리', planet: '행성', moon: '달', sun: '태양' };

  /* ---------------------------------------------------------- Supabase 읽기 */
  function sbFetch(path) {
    var a = auth();
    if (!a) return Promise.reject(new Error('offline'));
    return a.token().then(function (tok) {
      var h = { apikey: a.anonKey(), Accept: 'application/json' };
      if (tok) h.Authorization = 'Bearer ' + tok;
      var ctrl = window.AbortController ? new AbortController() : null;
      var o = { method: 'GET', headers: h };
      if (ctrl) o.signal = ctrl.signal;
      var t = setTimeout(function () { try { if (ctrl) ctrl.abort(); } catch (e) { } }, SB.timeout);
      return fetch(SB.url + path, o).then(function (r) {
        clearTimeout(t);
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }, function (e) { clearTimeout(t); throw e; });
    });
  }

  function loadMine() {
    var u = user();
    var list = $('#mpList');
    if (!u) {
      M.rows = { posts: [], photos: [], comments: [] };
      M.state = 'guest';
      renderMine();
      return;
    }
    if (!on() || M.busy) { if (!on()) { M.state = 'off'; renderMine(); } return; }
    M.busy = true;
    M.state = 'loading';
    M.err = '';
    renderMine();
    var id = encodeURIComponent(u.id);
    var jobs = [
      sbFetch('/rest/v1/board_posts?select=id,created_at,category,title,body,likes,status&user_id=eq.' + id + '&order=created_at.desc&limit=50'),
      sbFetch('/rest/v1/sky_photos?select=id,created_at,title,target,image_path,status&user_id=eq.' + id + '&order=created_at.desc&limit=50'),
      sbFetch('/rest/v1/board_comments?select=id,created_at,post_id,body,status&user_id=eq.' + id + '&order=created_at.desc&limit=50')
    ];
    Promise.all(jobs.map(function (p) { return p.catch(function () { return null; }); })).then(function (res) {
      M.busy = false;
      var failed = 0;
      ['posts', 'photos', 'comments'].forEach(function (k, i) {
        if (res[i] == null) { failed++; M.rows[k] = []; }
        else M.rows[k] = (res[i] || []).filter(function (r) { return r && r.id; });
      });
      M.state = failed === 3 ? 'err' : 'ok';
      renderMine();
    });
  }

  /* ------------------------------------------------------------- 내 계정 */
  function renderAccount() {
    var box = $('#mpAccount');
    if (!box) return;
    var u = user(), adm = isAdmin();
    var html;
    if (!u) {
      html = '<div class="panel-head"><h2>🔐 내 계정</h2><span class="panel-note">지금은 로그인하지 않았습니다</span></div>' +
        '<p class="mp-note">읽기·관측·검색·공감은 로그인 없이 그대로 쓸 수 있습니다. <b>글·댓글·사진을 남기거나 천체 즐겨찾기를 계정에 저장</b>하려면 이메일로 로그인해 주세요. 비밀번호는 Supabase에 암호화해 보관하며 패럴랙스는 볼 수 없습니다.</p>' +
        '<div class="mp-acts"><button class="btn btn-primary btn-sm" type="button" data-au-in="1">로그인 · 회원가입</button></div>';
    } else {
      html = '<div class="panel-head"><h2>🔐 내 계정</h2><span class="panel-note">' + (adm ? '🛡️ 개발자' : '일반 회원') + '</span></div>' +
        '<div class="mp-me">' +
        '  <div class="mp-me-avatar" aria-hidden="true">' + (adm ? '🛡️' : '👤') + '</div>' +
        '  <div class="mp-me-txt">' +
        (M.nickEdit
          ? '<div class="mp-nick-edit"><label class="field"><span class="field-label">닉네임 <em>게시판에 보일 이름</em></span>' +
            '<input type="text" id="mpNickInput" maxlength="16" autocomplete="nickname" value="' + esc(nickOf(u)) + '"></label>' +
            '<div class="mp-acts"><button class="mini-btn mp-save" type="button" id="mpNickSave">저장</button>' +
            '<button class="mini-btn" type="button" id="mpNickCancel">취소</button></div></div>'
          : '<p class="mp-me-nick"><b>' + esc(nickOf(u)) + '</b>' +
            (adm ? '<span class="au-adm">🛡️ 개발자</span>' : '') +
            '<button class="mini-btn mp-nick-btn" type="button" id="mpNickBtn">✏ 닉네임 변경</button></p>') +
        '    <p class="mp-me-mail">' + esc(u.email || '') + '</p>' +
        '    <p class="mp-me-role">역할 · ' + (adm ? '🛡️ 개발자 (다른 사람의 글·댓글·사진 관리)' : '일반 회원') + '</p>' +
        '  </div>' +
        '</div>' +
        '<div class="mp-acts"><button class="mini-btn" type="button" data-au-out="1">로그아웃</button></div>';
    }
    if (box.innerHTML !== html) box.innerHTML = html;
    var note = $('#mpMineNote');
    if (note) note.textContent = u ? (nickOf(u) + '님의 글·사진·댓글') : '로그인하면 내 글·사진·댓글이 모입니다';
  }

  function saveNick() {
    var inp = $('#mpNickInput');
    if (!inp) return;
    var nk = String(inp.value || '').trim().slice(0, 16);
    if (nk.length < 2) { toast('닉네임은 2자 이상으로 정해 주세요.'); return; }
    var btn = $('#mpNickSave');
    if (btn) { btn.disabled = true; btn.textContent = '저장 중…'; }
    var a = auth();
    a.updateProfile({ nick: nk }).then(function () {
      M.nickEdit = false;
      renderAccount();
      toast('닉네임을 「' + nk + '」로 바꿨습니다.');
    }).catch(function (e) {
      if (btn) { btn.disabled = false; btn.textContent = '저장'; }
      toast((e && e.message) || '닉네임을 바꾸지 못했습니다.');
    });
  }

  /* ------------------------------------------------------- ⭐ 즐겨찾기 */
  function renderFav() {
    var box = $('#mpFavList');
    if (!box) return;
    var u = user();
    var list = window.SkyFav ? SkyFav.list() : [];
    if (!u) {
      box.innerHTML = '<p class="mp-empty">로그인하면 ☆ 로 담아 둔 천체가 여기에 모입니다. ' +
        '도감·라이브 하늘·전천 지도에서 별을 고르고 <b>☆ 즐겨찾기</b>를 눌러 보세요.</p>' +
        '<div class="mp-acts"><button class="mini-btn" type="button" data-au-in="1">로그인 · 회원가입</button>' +
        '<a class="mini-btn" href="#catalog">도감에서 고르기</a></div>';
      return;
    }
    if (!list.length) {
      box.innerHTML = '<p class="mp-empty">아직 담은 천체가 없습니다. 도감이나 라이브 하늘에서 <b>☆ 즐겨찾기</b>를 눌러 보세요.</p>' +
        '<div class="mp-acts"><a class="mini-btn" href="#catalog">도감에서 고르기</a><a class="mini-btn" href="#live">라이브 하늘</a></div>';
      return;
    }
    box.innerHTML = '<p class="result-count">' + list.length + '개 · 최근에 담은 순</p>' +
      list.map(function (e) {
        var ra = e.ra == null ? '' : e.ra, dec = e.dec == null ? '' : e.dec;
        return '<div class="mp-fav-row" data-fav-row="' + esc(e.id) + '">' +
          '<span class="mp-fav-ico" aria-hidden="true">⭐</span>' +
          '<div class="mp-fav-txt"><b>' + esc(e.name) + '</b><span>' + esc(e.sub || KINDLABEL[e.kind] || '') + '</span></div>' +
          '<div class="mp-fav-acts">' +
          '<button class="mini-btn" type="button" data-mp-fav-open="' + esc(e.id) + '">도감 상세</button>' +
          (ra !== '' ? '<button class="mini-btn" type="button" data-mp-fav-aim="' + esc(e.id) + '" data-ra="' + esc(ra) + '" data-dec="' + esc(dec) + '" data-name="' + esc(e.name) + '">🎯 라이브 조준</button>' : '') +
          '<button class="mini-btn mp-fav-del" type="button" data-mp-fav-del="' + esc(e.id) + '">☆ 해제</button>' +
          '</div></div>';
      }).join('');
  }

  function openFav(id) {
    var e = window.SkyFav ? SkyFav.find(id) : null;
    if (!e) return;
    var bid = e.id.indexOf('wide:') === 0 ? e.id.slice(5) : '';
    if (bid && window.SpaceUI && SpaceUI.openCatalogObject) {
      if (window.__views) window.__views.go('catalog');
      setTimeout(function () { SpaceUI.openCatalogObject(bid); }, 120);
      return;
    }
    var cid = e.id.indexOf('cat:') === 0 ? e.id.slice(4) : '';
    if (cid && window.OneulBam && OneulBam.openObject) {
      if (window.__views) window.__views.go('catalog');
      setTimeout(function () { OneulBam.openObject(cid); }, 120);
      return;
    }
    /* 이름만 있는 하늘의 점 — 라이브 하늘의 카드로 엽니다. */
    if (e.ra != null && window.OneulBam) {
      if (window.__views) window.__views.go('live');
      setTimeout(function () {
        OneulBam.skyCard({ raH: e.ra / 15, decD: e.dec, name: e.name, sub: e.sub || '하늘의 별', mag: null });
      }, 150);
    }
  }

  /* ------------------------------------------------------- 내 활동 요약 */
  function readLS(key) {
    try { var v = localStorage.getItem(key); return v == null ? null : JSON.parse(v); } catch (e) { return null; }
  }
  function countTrue(o) {
    if (!o || typeof o !== 'object') return 0;
    var n = 0;
    for (var k in o) if (o[k]) n++;
    return n;
  }
  function renderActivity() {
    var box = $('#mpActivity');
    if (!box) return;
    var logs = readLS('ob.logs');
    logs = Array.isArray(logs) ? logs : [];
    var check = countTrue(readLS('ob.checklist'));
    var quiz = readLS('bw.quiz.best2');
    var quizN = 0, best = null;
    if (quiz && typeof quiz === 'object') {
      for (var k in quiz) {
        var r = quiz[k];
        if (!r || typeof r !== 'object') continue;
        quizN++;
        if (!best || (Number(r.s) || 0) > (Number(best.s) || 0)) best = r;
      }
    }
    var device = readLS('bw.mysky.posts.v1');
    var deviceN = Array.isArray(device) ? device.length : 0;
    var site = readLS('ob.site');
    var last = logs.length ? logs[logs.length - 1] : null;
    var favN = window.SkyFav ? SkyFav.count() : 0;

    function cell(ico, label, value, sub) {
      return '<div class="mp-act-cell"><span class="mp-act-ico" aria-hidden="true">' + ico + '</span>' +
        '<div><span class="mp-act-lab">' + esc(label) + '</span><b>' + esc(value) + '</b>' +
        (sub ? '<small>' + esc(sub) + '</small>' : '') + '</div></div>';
    }
    box.innerHTML = '<div class="panel-head"><h2>📊 내 활동 요약</h2><span class="panel-note">이 기기에 남은 기록</span></div>' +
      '<div class="mp-act-grid">' +
      cell('🔭', '관측 기록', logs.length + '건', last ? (when(last.date) + ' · ' + (last.place || '장소 미기록')) : '첫 관측을 남겨 보세요') +
      cell('✅', '준비 체크리스트', check + '개 완료', '관측 준비 목록에서 채웁니다') +
      cell('🧠', '퀴즈 최고 기록', quizN ? (best ? (best.s + ' / ' + (best.n || '?') + '점') : quizN + '종목') : '기록 없음',
        quizN ? quizN + '종목 도전' : '하늘 탐험 퀴즈에 도전해 보세요') +
      cell('📸', '이 기기에 보관한 사진', deviceN + '장', '공유한 사진은 위 「내 사진」에 모입니다') +
      cell('⭐', '즐겨찾기한 천체', favN + '개', user() ? '계정에 저장됨' : '로그인하면 계정에 저장됩니다') +
      cell('📍', '관측지', (site && site.name) ? String(site.name) : '서울(기본)', '☰ 더보기 · 오늘 밤에서 바꿀 수 있습니다') +
      '</div>';
  }

  /* --------------------------------------------------- 내가 남긴 것 목록 */
  function tabHtml() {
    var tabs = $('#mpTabs');
    if (!tabs) return;
    var items = tabs.querySelectorAll('[data-mp-tab]');
    Array.prototype.forEach.call(items, function (b) {
      var on = b.getAttribute('data-mp-tab') === M.tab;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  function renderMine() {
    var list = $('#mpList');
    if (!list) return;
    tabHtml();
    if (!user()) {
      list.innerHTML = '<p class="mp-empty">로그인하면 내가 쓴 게시글 · 하늘 사진 · 댓글이 여기에 모입니다. ' +
        '「⏳ 검토 대기 중」인 글도 내 계정에서는 볼 수 있습니다.</p>' +
        '<div class="mp-acts"><button class="btn btn-primary btn-sm" type="button" data-au-in="1">로그인 · 회원가입</button></div>';
      return;
    }
    if (M.state === 'loading') { list.innerHTML = '<p class="mp-empty">불러오는 중…</p>'; return; }
    if (M.state === 'off') { list.innerHTML = '<p class="mp-empty">인터넷에 연결되면 내 글·사진·댓글을 불러옵니다.</p>'; return; }
    if (M.state === 'err') { list.innerHTML = '<p class="mp-empty">지금은 내 글을 불러오지 못했습니다. 잠시 뒤 화면을 다시 열어 주세요.</p>'; return; }
    var rows = M.rows[M.tab] || [];
    if (!rows.length) {
      var msg = M.tab === 'posts' ? '아직 쓴 게시글이 없습니다.'
        : M.tab === 'photos' ? '아직 올린 하늘 사진이 없습니다.' : '아직 남긴 댓글이 없습니다.';
      var go = M.tab === 'photos' ? '#mysky' : '#board';
      var goLabel = M.tab === 'photos' ? '사진 올리러 가기' : '게시판 가기';
      list.innerHTML = '<p class="mp-empty">' + msg + '</p><div class="mp-acts"><a class="mini-btn" href="' + go + '">' + goLabel + '</a></div>';
      return;
    }
    var pend = function (r) { return String(r.status || 'approved') === 'pending'; };
    list.innerHTML = rows.map(function (r) {
      if (M.tab === 'posts') {
        return '<article class="mp-row" data-mp-post="' + esc(r.id) + '" tabindex="0" role="button" aria-label="' + esc(r.title) + ' 열기">' +
          '<span class="mp-row-cat">' + esc(r.category || '자유') + '</span>' +
          '<div class="mp-row-txt"><b>' + esc(r.title) + '</b><span>' + esc(when(r.created_at)) + ' · 👍 ' + (Number(r.likes) || 0) + '</span></div>' +
          (pend(r) ? '<span class="bd-pend">⏳ 검토 대기 중</span>' : '') +
          '<span class="mp-row-arrow" aria-hidden="true">›</span></article>';
      }
      if (M.tab === 'photos') {
        var img = r.image_path ? (SB.url + SB.photo + encodeURIComponent(r.image_path)) : '';
        return '<article class="mp-row mp-row-photo" data-mp-photo="' + esc(r.id) + '" tabindex="0" role="button" aria-label="' + esc(r.title) + ' 열기">' +
          (img ? '<img src="' + esc(img) + '" alt="' + esc(r.title) + '" loading="lazy" decoding="async">' : '<span class="mp-row-thumb">📷</span>') +
          '<div class="mp-row-txt"><b>' + esc(r.title) + '</b><span>' + esc(when(r.created_at)) + ' · ' + esc(r.target || '관측 대상 미기록') + '</span></div>' +
          (pend(r) ? '<span class="bd-pend">⏳ 검토 대기 중</span>' : '') +
          '<span class="mp-row-arrow" aria-hidden="true">›</span></article>';
      }
      return '<article class="mp-row" data-mp-comment="' + esc(r.post_id) + '" tabindex="0" role="button" aria-label="댓글이 달린 글 열기">' +
        '<span class="mp-row-cat">💬</span>' +
        '<div class="mp-row-txt"><b>' + esc(String(r.body || '').slice(0, 90)) + '</b><span>' + esc(when(r.created_at)) + ' · 글로 이동</span></div>' +
        (pend(r) ? '<span class="bd-pend">⏳ 검토 대기 중</span>' : '') +
        '<span class="mp-row-arrow" aria-hidden="true">›</span></article>';
    }).join('');
  }

  /* --------------------------------------------------------------- 배선 */
  function renderAll() {
    renderAccount();
    renderFav();
    renderActivity();
    renderMine();
  }

  function enter() {
    renderAll();
    loadMine();
    if (window.SkyFav) SkyFav.paint();
  }

  function openBoardPost(id) {
    if (!id) return;
    if (window.__views) window.__views.go('board');
    setTimeout(function () {
      if (window.ShareBoard && ShareBoard.openById) ShareBoard.openById(id);
      else if (window.ShareBoard) ShareBoard.open(id);
    }, 160);
  }
  function openSkyPhoto(id) {
    if (!id) return;
    if (window.__views) window.__views.go('mysky');
    setTimeout(function () {
      if (window.SkyBoard && SkyBoard.openById) SkyBoard.openById(id);
      else if (window.SkyBoard) SkyBoard.open(id);
    }, 200);
  }
  function aimFav(ra, dec, name) {
    if (ra == null || !isFinite(Number(ra))) { toast('이 천체는 좌표가 없어 조준할 수 없습니다.'); return; }
    if (window.OneulBam && OneulBam.aimRaDec) OneulBam.aimRaDec(Number(ra), Number(dec), name || '즐겨찾기');
    else toast('라이브 하늘을 여는 중입니다. 잠시 뒤 다시 눌러 주세요.');
  }

  function wire() {
    var sec = document.getElementById('mypage');
    if (!sec || sec.dataset.mpWired) return;
    sec.dataset.mpWired = '1';
    sec.addEventListener('click', function (e) {
      var t = e.target;
      if (t.closest('#mpNickBtn')) { M.nickEdit = true; renderAccount(); var i = $('#mpNickInput'); if (i) { i.focus(); try { i.select(); } catch (err) { } } return; }
      if (t.closest('#mpNickCancel')) { M.nickEdit = false; renderAccount(); return; }
      if (t.closest('#mpNickSave')) { saveNick(); return; }
      var tab = t.closest('[data-mp-tab]');
      if (tab) { M.tab = tab.getAttribute('data-mp-tab'); renderMine(); return; }
      var del = t.closest('[data-mp-fav-del]');
      if (del) {
        var id = del.getAttribute('data-mp-fav-del');
        var f = window.SkyFav && SkyFav.find(id);
        if (f) SkyFav.toggle(f);
        return;
      }
      var op = t.closest('[data-mp-fav-open]');
      if (op) { openFav(op.getAttribute('data-mp-fav-open')); return; }
      var aim = t.closest('[data-mp-fav-aim]');
      if (aim) { aimFav(aim.getAttribute('data-ra'), aim.getAttribute('data-dec'), aim.getAttribute('data-name')); return; }
      var post = t.closest('[data-mp-post]');
      if (post) { openBoardPost(post.getAttribute('data-mp-post')); return; }
      var cm = t.closest('[data-mp-comment]');
      if (cm) { openBoardPost(cm.getAttribute('data-mp-comment')); return; }
      var photo = t.closest('[data-mp-photo]');
      if (photo) { openSkyPhoto(photo.getAttribute('data-mp-photo')); return; }
    });
    sec.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var row = e.target.closest && e.target.closest('[data-mp-post],[data-mp-photo],[data-mp-comment]');
      if (!row) return;
      e.preventDefault();
      row.click();
    });
    var a = auth();
    if (a && a.onChange) a.onChange(function () { renderAll(); if (user()) loadMine(); });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (M.nickEdit) { M.nickEdit = false; renderAccount(); }
    });
  }

  function boot() {
    wire();
    renderAll();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    enter: enter,
    refresh: renderAll,
    onFavorites: function () { renderFav(); renderActivity(); },
    tab: function () { return M.tab; },
    rows: function () { return M.rows; }
  };
})();
