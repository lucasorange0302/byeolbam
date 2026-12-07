/* =========================================================================
   board.js — 💬 패럴랙스 공유 게시판 (v3.85)
   -------------------------------------------------------------------------
   · 같은 Supabase 프로젝트(퀴즈 순위표·내가 찍은 하늘과 동일)의
       public.board_posts   (id, created_at, category, title, body, nick, likes, user_id)
       public.board_comments(id, post_id, created_at, nick, body, user_id)
       rpc  like_board_post(p_id uuid)
     를 그대로 씁니다.
   · 읽기·검색·공감은 **로그인 없이** 그대로 됩니다(SELECT 는 anon 허용).
     글쓰기·댓글은 로그인한 사람만(auth.uid() = user_id), 수정·삭제는 **본인 글만**.
   · 로그인/세션은 auth.js( window.SkyAuth )가 맡습니다. 쓰기 요청에는
     Authorization: Bearer <access_token> 을 붙여야 auth.uid() 가 인식됩니다.
   · 카테고리: 관측후기 · 질문 · 자유 · 장비·팁
   · 모든 입력값은 esc() 로 이스케이프해 XSS 를 막고, 길이를 잘라 저장합니다.
   · 인터넷·서버가 없으면 '지금은 게시판을 불러오지 못했습니다' 안내로 대체합니다.
   ========================================================================= */
window.ShareBoard = (function () {
  'use strict';

  var SB = {
    url: 'https://plwiefzmfqsfsriohzpd.supabase.co',
    key: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsd2llZnptZnFzZnNyaW9oenBkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NzIzMDEsImV4cCI6MjExMTQ0ODMwMX0.YAIBoLDJXtyMeLP_m1EaoSkPgBakinksFDrDEL1mIJM',
    timeout: 9000,
    page: 20
  };
  var CATS = [
    ['', '전체'],
    ['관측후기', '관측후기'],
    ['질문', '질문'],
    ['자유', '자유'],
    ['장비·팁', '장비·팁']
  ];
  var B = { cat: '', q: '', rows: [], cmts: [], shown: 0, busy: false, open: null, like: {}, edit: null };

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function on() {
    try { return /^https?:/.test(location.protocol) && !!window.fetch; } catch (e) { return false; }
  }
  function auth() { return window.SkyAuth || null; }
  function me() { var a = auth(); return a ? a.user() : null; }
  function myId() { var u = me(); return u ? String(u.id) : ''; }
  function isMine(uid) { return !!(uid && myId() && String(uid) === myId()); }
  /* 내 글이거나, 개발자(관리자)로 로그인했으면 다른 사람 글도 관리할 수 있습니다. */
  function canManage(uid) {
    if (isMine(uid)) return true;
    var a = auth();
    return !!(a && a.isAdmin && a.isAdmin());
  }
  function myNick() { var a = auth(), u = me(); if (!u) return ''; return (u.nick || String(u.email || '').split('@')[0] || '회원').slice(0, 16); }
  function isAdmin() { var a = auth(); return !!(a && a.isAdmin && a.isAdmin()); }
  /* 사전 검토(v3.85) — 새로 쓴 글·댓글은 status 'pending' 으로 저장되고,
     개발자가 [승인]해야 전체 공개됩니다. 예전 글은 'approved' 입니다. */
  function statusOf(p) { return (p && p.status) ? String(p.status) : 'approved'; }
  function isPending(p) { return statusOf(p) === 'pending'; }

  /* 쓰기 요청(auth)이면 Bearer access_token, 읽기면 anon 키를 씁니다. */
  function sbFetch(url, opts) {
    opts = opts || {};
    var a = auth();
    var tokP = (opts.auth && a) ? a.token() : Promise.resolve(SB.key);
    return tokP.then(function (tok) {
      var h = { apikey: SB.key, Authorization: 'Bearer ' + (tok || SB.key), Accept: 'application/json' };
      if (opts.headers) for (var k in opts.headers) h[k] = opts.headers[k];
      var o = { method: opts.method || 'GET', headers: h };
      if (opts.body != null) o.body = opts.body;
      if (!window.AbortController) return fetch(url, o);
      var ctrl = new AbortController();
      var t = setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout);
      o.signal = ctrl.signal;
      return fetch(url, o).then(function (r) { clearTimeout(t); return r; },
        function (e) { clearTimeout(t); throw e; });
    });
  }
  function when(d) {
    if (!d) return '';
    var t = Date.parse(d);
    if (!t) return '';
    var diff = Date.now() - t;
    if (diff < 60000) return '방금';
    if (diff < 3600000) return Math.floor(diff / 60000) + '분 전';
    if (diff < 86400000) return Math.floor(diff / 3600000) + '시간 전';
    if (diff < 604800000) return Math.floor(diff / 86400000) + '일 전';
    var x = new Date(t + 9 * 3600000);
    return x.getUTCFullYear() + '.' + String(x.getUTCMonth() + 1).padStart(2, '0') + '.' + String(x.getUTCDate()).padStart(2, '0');
  }
  function catOf(c) { return /^(관측후기|질문|자유|장비·팁)$/.test(c || '') ? c : '자유'; }
  function validNick(n) { return String(n || '').trim().slice(0, 16) || '익명'; }

  /* ------------------------------------------------------------------ 목록 */
  function listUrl(offset) {
    var p = ['select=id,created_at,category,title,body,nick,likes,user_id,status',
      'order=created_at.desc',
      'limit=' + SB.page,
      'offset=' + (offset || 0)];
    /* 개발자는 검토 대기까지 전부, 일반 이용자는 공개된 글 + 내가 쓴 글만 */
    var u = me();
    if (isAdmin()) { /* 전체 */ }
    else if (u) p.push('or=(status.eq.approved,user_id.eq.' + encodeURIComponent(u.id) + ')');
    else p.push('status=eq.approved');
    if (B.cat) p.push('category=eq.' + encodeURIComponent(B.cat));
    if (B.q) {
      var q = encodeURIComponent('*' + B.q.replace(/[%_]/g, '') + '*');
      p.push('or=(title.ilike.' + q + ',body.ilike.' + q + ',nick.ilike.' + q + ')');
    }
    return SB.url + '/rest/v1/board_posts?' + p.join('&');
  }

  function load(more) {
    if (!on()) { paintError('인터넷에 연결되면 게시판 글이 보입니다.'); return; }
    if (B.busy) return;
    B.busy = true;
    paintMore();
    var offset = more ? B.rows.length : 0;
    sbFetch(listUrl(offset)).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      rows = rows || [];
      if (more) B.rows = B.rows.concat(rows);
      else B.rows = rows;
      B.shown = B.rows.length;
      B.busy = false;
      render();
      paintMore();
    }).catch(function () {
      B.busy = false;
      paintMore();
      if (!B.rows.length) paintError('지금은 게시판을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.');
      else toast('글을 더 불러오지 못했습니다.');
    });
  }

  function paintError(msg) {
    var list = $('#bdList');
    if (list) list.innerHTML = '<p class="bd-empty">' + esc(msg) + '</p>';
    var c = $('#bdCount');
    if (c) c.textContent = '—';
    paintMore();
  }

  function paintMore() {
    var b = $('#bdMore');
    if (b) { b.hidden = B.shown < SB.page; b.disabled = B.busy; b.textContent = B.busy ? '불러오는 중…' : '글 더 보기'; }
  }

  function render() {
    var list = $('#bdList');
    if (!list) return;
    if (!B.rows.length) {
      list.innerHTML = '<p class="bd-empty">' + (B.cat || B.q ? '조건에 맞는 글이 없습니다.' : '아직 글이 없습니다. 첫 글을 남겨 보세요!') + '</p>';
      $('#bdCount').textContent = '0개';
      return;
    }
    var shown = B.rows.filter(function (x) { return !isPending(x) || isMine(x.user_id) || isAdmin(); });
    list.innerHTML = shown.map(function (p) {
      var cat = catOf(p.category);
      return '<article class="bd-post" data-bd-open="' + esc(p.id) + '" tabindex="0" role="button" aria-label="' + esc(p.title) + ' 열기">' +
        '<span class="bd-cat bd-cat-' + esc(catKey(cat)) + '">' + esc(cat) + '</span>' +
        '<h3 class="bd-ttl">' + esc(p.title) + (isMine(p.user_id) ? ' <span class="bd-mine">내 글</span>' : '') +
        (isPending(p) ? (isAdmin() ? ' <span class="bd-pend">⏳ 승인 대기</span>' : ' <span class="bd-pend">⏳ 검토 대기 중</span>') : '') + '</h3>' +
        '<p class="bd-body">' + esc(String(p.body || '').slice(0, 140)) + '</p>' +
        '<div class="bd-meta"><span>' + esc(validNick(p.nick)) + '</span><span>' + esc(when(p.created_at)) + '</span>' +
        '<span class="bd-likes">👍 ' + (Number(p.likes) || 0) + '</span></div>' +
        '</article>';
    }).join('');
    var c = $('#bdCount');
    if (c) c.textContent = shown.length + '개' + (B.cat ? ' · ' + B.cat : '') + (B.q ? ' · “' + B.q + '”' : '');
  }
  function catKey(c) {
    return c === '관측후기' ? 'obs' : c === '질문' ? 'q' : c === '장비·팁' ? 'gear' : 'free';
  }

  function paintChips() {
    var box = $('#bdChips');
    if (!box) return;
    box.innerHTML = CATS.map(function (c) {
      return '<button class="chip' + (B.cat === c[0] ? ' is-active' : '') + '" type="button" data-bd-cat="' + esc(c[0]) + '">' + esc(c[1]) + '</button>';
    }).join('');
  }

  /* ------------------------------------------------------------- 글 상세 */
  function findRow(id) {
    for (var i = 0; i < B.rows.length; i++) if (B.rows[i].id === id) return B.rows[i];
    return null;
  }
  function findComment(id) {
    for (var i = 0; i < B.cmts.length; i++) if (String(B.cmts[i].id) === String(id)) return B.cmts[i];
    return null;
  }

  function openPost(id) {
    var p = findRow(id);
    var box = $('#bdModal');
    if (!p || !box) return;
    B.open = id;
    var cat = catOf(p.category);
    var mine = isMine(p.user_id);
    var manage = canManage(p.user_id);
    box.innerHTML =
      '<div class="bd-bg" data-bd-close="1"></div>' +
      '<div class="bd-card" role="dialog" aria-modal="true" aria-label="' + esc(p.title) + '">' +
      '  <button class="bd-x" type="button" data-bd-close="1" aria-label="닫기">×</button>' +
      '  <span class="bd-cat bd-cat-' + esc(catKey(cat)) + '">' + esc(cat) + (mine ? ' · 내가 쓴 글' : (manage ? ' · 관리자 보기' : '')) + '</span>' +
      (isPending(p) ? (isAdmin() ? '  <p class="bd-pending-note">⏳ 아직 공개 전인 글입니다. 승인하면 모두에게 보입니다.</p>'
        : '  <p class="bd-pending-note">⏳ 검토 대기 중입니다. 보통 5분 안에 공개됩니다.</p>') : '') +
      '  <h3 class="bd-detail-title">' + esc(p.title) + '</h3>' +
      '  <p class="bd-detail-meta">' + esc(validNick(p.nick)) + ' · ' + esc(when(p.created_at)) + '</p>' +
      '  <div class="bd-detail-body">' + esc(p.body || '').replace(/\n/g, '<br>') + '</div>' +
      '  <div class="bd-detail-acts">' +
      '    <button class="mini-btn bd-like" type="button" data-bd-like="' + esc(p.id) + '">👍 공감 <span id="bdLikeN">' + (Number(p.likes) || 0) + '</span></button>' +
      (isPending(p) && isAdmin() ? '<button class="btn btn-primary btn-sm" type="button" data-bd-approve="' + esc(p.id) + '">✅ 승인</button>' : '') +
      (manage ? '<button class="mini-btn" type="button" data-bd-edit="' + esc(p.id) + '">✏ 수정</button>' +
        '<button class="mini-btn bd-del" type="button" data-bd-del="' + esc(p.id) + '">🗑 삭제</button>' : '') +
      '  </div>' +
      '  <div class="bd-comments" id="bdComments"><p class="bd-cmt-empty">댓글을 불러오는 중…</p></div>' +
      '  <div class="bd-cmt-form">' +
      '    <input type="text" id="bdCmtNick" maxlength="16" placeholder="닉네임" aria-label="댓글 닉네임" value="' + esc(myNick()) + '">' +
      '    <input type="text" id="bdCmtBody" maxlength="300" placeholder="댓글을 남겨 보세요" aria-label="댓글 내용">' +
      '    <button class="btn btn-primary btn-sm" type="button" data-bd-cmt="' + esc(p.id) + '">등록</button>' +
      '  </div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('bd-open');
    if (window.SkyHist) SkyHist.open('bdModal', closePost);   /* v3.88 — 뒤로 가기로 닫힘 */
    loadComments(p.id);
    var x = $('.bd-card .bd-x', box);
    if (x) x.focus();
  }

  function closePost(fromHistory) {
    var box = $('#bdModal');
    if (!box) return;
    box.hidden = true; box.innerHTML = '';
    document.body.classList.remove('bd-open');
    B.open = null;
    B.cmts = [];
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('bdModal');
  }

  function loadComments(pid) {
    var box = $('#bdComments');
    if (!box) return;
    if (!on()) { box.innerHTML = '<p class="bd-cmt-empty">댓글은 인터넷에 연결되면 보입니다.</p>'; return; }
    sbFetch(SB.url + '/rest/v1/board_comments?select=id,created_at,nick,body,user_id,status&post_id=eq.' + encodeURIComponent(pid) + '&order=created_at.asc&limit=100')
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (rows) {
        if (B.open !== pid) return;
        var list = rows || [];
        B.cmts = list;
        box.innerHTML = '<p class="bd-cmt-title">댓글 ' + list.length + '개' + (cmtLoginHint(list) ? ' · ' + cmtLoginHint(list) : '') + '</p>' +
          (list.length ? list.map(function (c) {
            var own = canManage(c.user_id);
            var pend = isPending(c);
            if (pend && !own && !isAdmin()) return '';
            return '<div class="bd-cmt' + (pend ? ' is-pending' : '') + '" data-cmt-id="' + esc(c.id) + '">' +
              '<b>' + esc(validNick(c.nick)) + '</b><span>' + esc(when(c.created_at)) + '</span>' +
              (pend ? '<span class="bd-pend">' + (isAdmin() ? '⏳ 승인 대기' : '⏳ 검토 대기 중') + '</span>' : '') +
              '<span class="bd-cmt-acts">' +
              (pend && isAdmin() ? '<button class="mini-btn" type="button" data-bd-capprove="' + esc(c.id) + '">✅ 승인</button>' : '') +
              (own ? '<button class="mini-btn" type="button" data-bd-cedit="' + esc(c.id) + '">수정</button>' +
                '<button class="mini-btn" type="button" data-bd-cdel="' + esc(c.id) + '">삭제</button>' : '') +
              '</span>' +
              '<p>' + esc(c.body) + '</p></div>';
          }).join('') : '<p class="bd-cmt-empty">첫 댓글을 남겨 보세요.</p>');
      }).catch(function () {
        if (B.open === pid) box.innerHTML = '<p class="bd-cmt-empty">댓글을 불러오지 못했습니다.</p>';
      });
  }
  function cmtLoginHint(list) {
    var mine = 0;
    for (var i = 0; i < list.length; i++) if (isMine(list[i].user_id)) mine++;
    return mine ? '내 댓글 ' + mine + '개는 수정·삭제할 수 있어요' : '';
  }

  function like(pid, btn) {
    if (!on()) { toast('인터넷에 연결되면 공감을 누를 수 있습니다.'); return; }
    if (B.like[pid]) return;
    B.like[pid] = 1;
    if (btn) btn.disabled = true;
    sbFetch(SB.url + '/rest/v1/rpc/like_board_post', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ p_id: pid })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (n) {
      var row = findRow(pid);
      var val = (typeof n === 'number') ? n : ((row ? Number(row.likes) || 0 : 0) + 1);
      if (row) row.likes = val;
      var el = document.getElementById('bdLikeN');
      if (el) el.textContent = val;
      render();
      toast('공감을 눌렀습니다 👍');
    }).catch(function () {
      delete B.like[pid];
      if (btn) btn.disabled = false;
      toast('공감을 보내지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    });
  }

  /* --------------------------------------------------------------- 댓글 쓰기 */
  function addComment(pid) {
    var nickEl = $('#bdCmtNick'), bodyEl = $('#bdCmtBody');
    var body = String(bodyEl ? bodyEl.value : '').trim();
    if (!body) { toast('댓글 내용을 적어 주세요.'); return; }
    if (!on()) { toast('인터넷에 연결되면 댓글을 남길 수 있습니다.'); return; }
    var a = auth();
    if (!a || !me()) {
      if (a) a.requireLogin({
        reason: '댓글을 남기려면 로그인해 주세요. 적어 둔 내용은 그대로 남아 있습니다.',
        then: function () {
          var n = $('#bdCmtNick');
          if (n && !n.value) n.value = myNick();
          addComment(pid);
        }
      });
      return;
    }
    var nick = validNick(nickEl && nickEl.value ? nickEl.value : myNick());
    var btn = $('[data-bd-cmt]');
    if (btn) btn.disabled = true;
    sbFetch(SB.url + '/rest/v1/board_comments', {
      method: 'POST',
      auth: true,
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify({ post_id: pid, nick: nick, body: body.slice(0, 300), status: 'pending' })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      if (bodyEl) bodyEl.value = '';
      loadComments(pid);
      toast('등록되었습니다! 검토 후(최대 5분 이내) 전체 공개됩니다.');
    }).catch(function () {
      toast('댓글을 보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    }).then(function () { if (btn) btn.disabled = false; });
  }

  function startEditComment(id) {
    var c = findComment(id);
    var el = document.querySelector('[data-cmt-id="' + id + '"]');
    if (!c || !el) return;
    el.classList.add('is-editing');
    el.innerHTML = '<b>' + esc(validNick(c.nick)) + '</b><span>' + esc(when(c.created_at)) + '</span>' +
      '<textarea class="bd-cmt-input" id="bdCmtEdit" maxlength="300" aria-label="댓글 수정">' + esc(c.body) + '</textarea>' +
      '<div class="bd-cmt-acts"><button class="mini-btn" type="button" data-bd-csave="' + esc(c.id) + '">저장</button>' +
      '<button class="mini-btn" type="button" data-bd-ccancel="1">취소</button></div>';
    var ta = el.querySelector('textarea');
    if (ta) { try { ta.focus(); } catch (e) { } ta.setSelectionRange(ta.value.length, ta.value.length); }
  }

  function saveComment(id) {
    var el = document.querySelector('[data-cmt-id="' + id + '"] textarea');
    if (!el) return;
    var body = String(el.value || '').trim();
    if (!body) { toast('댓글 내용을 적어 주세요.'); return; }
    sbFetch(SB.url + '/rest/v1/board_comments?id=eq.' + encodeURIComponent(id), {
      method: 'PATCH', auth: true,
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify({ body: body.slice(0, 300) })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      toast('댓글을 고쳤습니다.');
      loadComments(B.open);
    }).catch(function () {
      toast('댓글을 고치지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  function deleteComment(id) {
    if (!window.confirm('이 댓글을 지울까요?')) return;
    sbFetch(SB.url + '/rest/v1/board_comments?id=eq.' + encodeURIComponent(id), {
      method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' }
    }).then(function (r) {
      if (!r.ok && r.status !== 204) throw new Error('HTTP ' + r.status);
      toast('댓글을 지웠습니다.');
      loadComments(B.open);
    }).catch(function () {
      toast('댓글을 지우지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  /* ------------------------------------------------------------- 글 쓰기·고치기 */
  function openForm(post) {
    var box = $('#bdForm');
    if (!box) return;
    var editing = !!(post && post.id);
    B.edit = editing ? post.id : null;
    box.innerHTML =
      '<div class="bd-bg" data-bd-close="1"></div>' +
      '<div class="bd-card bd-form-card" role="dialog" aria-modal="true" aria-label="' + (editing ? '글 고치기' : '새 글 쓰기') + '">' +
      '  <button class="bd-x" type="button" data-bd-close="1" aria-label="닫기">×</button>' +
      '  <h3 class="bd-detail-title">' + (editing ? '✏ 글 고치기' : '✍ 새 글 쓰기') + '</h3>' +
      '  <p class="bd-form-who">👤 <b>' + esc(myNick() || '회원') + '</b> 님의 이름으로 남깁니다.</p>' +
      '  <label class="field"><span class="field-label">분류</span>' +
      '    <select id="bdCat">' + CATS.slice(1).map(function (c) { return '<option value="' + esc(c[0]) + '"' + ((editing ? post.category : B.cat) === c[0] ? ' selected' : '') + '>' + esc(c[1]) + '</option>'; }).join('') + '</select>' +
      '  </label>' +
      '  <label class="field"><span class="field-label">제목 *</span><input type="text" id="bdTtl" maxlength="60" placeholder="예: 오리온 대성운 처음 봤습니다" value="' + esc(editing ? post.title : '') + '"></label>' +
      '  <label class="field"><span class="field-label">닉네임</span><input type="text" id="bdNick" maxlength="16" placeholder="익명" value="' + esc(editing ? post.nick : myNick()) + '"></label>' +
      '  <label class="field"><span class="field-label">본문 *</span><textarea id="bdTxt" rows="7" maxlength="2000" placeholder="어떤 하늘을 보셨나요? 궁금한 점을 적어 주세요.">' + esc(editing ? post.body : '') + '</textarea></label>' +
      '  <p class="bd-form-err" id="bdErr" hidden></p>' +
      '  <div class="bd-form-acts">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="bdSubmit">' + (editing ? '고치기 저장' : '올리기') + '</button>' +
      '    <button class="mini-btn" type="button" data-bd-close="1">취소</button>' +
      '  </div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('bd-open');
    if (window.SkyHist) SkyHist.open('bdForm', closeForm);   /* v3.88 — 뒤로 가기로 닫힘 */
    var t = $('#bdTtl');
    if (t) t.focus();
  }

  function closeForm(fromHistory) {
    var box = $('#bdForm');
    if (!box) return;
    box.hidden = true; box.innerHTML = '';
    document.body.classList.remove('bd-open');
    B.edit = null;
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('bdForm');
  }

  function val(id) { var el = $('#' + id); return el ? String(el.value || '').trim() : ''; }

  function submit() {
    var err = $('#bdErr');
    function fail(m) { if (err) { err.hidden = false; err.textContent = m; } toast(m); }
    var title = val('bdTtl'), body = val('bdTxt');
    if (!title) { fail('제목을 적어 주세요.'); return; }
    if (!body) { fail('본문을 적어 주세요.'); return; }
    if (!on()) { fail('인터넷에 연결되면 글을 올릴 수 있습니다.'); return; }
    var a = auth();
    if (!a || !me()) {
      if (a) a.requireLogin({
        reason: '글을 남기려면 로그인해 주세요. 적어 둔 내용은 그대로 남아 있습니다.',
        then: function () { submit(); }
      });
      return;
    }
    var editing = B.edit;
    var btn = $('#bdSubmit');
    if (btn) { btn.disabled = true; btn.textContent = editing ? '저장하는 중…' : '올리는 중…'; }
    var row = { category: catOf(val('bdCat')), title: title.slice(0, 60), body: body.slice(0, 2000), nick: validNick(val('bdNick') || myNick()) };
    if (!editing) row.status = 'pending';   /* 새 글은 검토 대기로 저장 */
    var url = editing ? (SB.url + '/rest/v1/board_posts?id=eq.' + encodeURIComponent(editing)) : (SB.url + '/rest/v1/board_posts');
    sbFetch(url, {
      method: editing ? 'PATCH' : 'POST',
      auth: true,
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify(row)
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      var rec = (rows && rows[0]) || row;
      closeForm();
      if (editing) {
        var cur = findRow(editing);
        if (cur) { for (var k in row) cur[k] = row[k]; }
        render();
        openPost(editing);
        toast('글을 고쳤습니다.');
        return;
      }
      B.cat = ''; B.q = '';
      var q = $('#bdQ'); if (q) q.value = '';
      paintChips();
      B.rows.unshift(rec);
      render();
      toast('등록되었습니다! 검토 후(최대 5분 이내) 전체 공개됩니다.');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }).catch(function () {
      if (btn) { btn.disabled = false; btn.textContent = editing ? '고치기 저장' : '올리기'; }
      fail(editing ? '글을 고치지 못했습니다. 잠시 뒤 다시 시도해 주세요.' : '글을 올리지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  function deletePost(id) {
    if (!window.confirm('이 글을 지울까요? 지운 글은 되돌릴 수 없습니다.')) return;
    var url = SB.url + '/rest/v1/board_posts?id=eq.' + encodeURIComponent(id);
    var done = function () {
      B.rows = B.rows.filter(function (p) { return p.id !== id; });
      closePost();
      render();
      toast('글을 지웠습니다.');
    };
    sbFetch(url, { method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' } }).then(function (r) {
      if (r.ok || r.status === 204) { done(); return; }
      /* 댓글이 남아 지워지지 않으면(외래키) 내 댓글을 먼저 정리하고 다시 시도합니다. */
      return sbFetch(SB.url + '/rest/v1/board_comments?post_id=eq.' + encodeURIComponent(id), {
        method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' }
      }).then(function () {
        return sbFetch(url, { method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' } });
      }).then(function (r2) {
        if (!r2.ok && r2.status !== 204) throw new Error('HTTP ' + r2.status);
        done();
      });
    }).catch(function () {
      toast('글을 지우지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  /* 개발자 승인 — 검토 대기 글·댓글을 바로 공개합니다. */
  function approve(kind, id) {
    var table = kind === 'comment' ? 'board_comments' : 'board_posts';
    sbFetch(SB.url + '/rest/v1/' + table + '?id=eq.' + encodeURIComponent(id), {
      method: 'PATCH', auth: true,
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify({ status: 'approved' })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      var rec = (rows && rows[0]) || null;
      if (kind === 'comment') { if (B.open) loadComments(B.open); }
      else {
        var row = findRow(id);
        if (row) row.status = 'approved';
        render();
        if (B.open === id) openPost(id);
      }
      void rec;
      toast('승인했습니다. 이제 모두에게 공개됩니다.');
    }).catch(function () {
      toast('승인하지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  function needLogin(reason, then) {
    var a = auth();
    if (!a) { toast('지금은 로그인을 쓸 수 없습니다.'); return; }
    if (a.isIn()) { then(); return; }
    a.requireLogin({ reason: reason, then: then });
  }

  /* --------------------------------------------------------------- 배선 */
  function wire() {
    var sec = $('#board');
    if (!sec || sec.dataset.wired) return;
    sec.dataset.wired = '1';
    paintChips();
    sec.addEventListener('click', function (e) {
      var chip = e.target.closest('[data-bd-cat]');
      if (chip) { B.cat = chip.getAttribute('data-bd-cat'); paintChips(); load(false); return; }
      if (e.target.closest('#bdNew')) { needLogin('글을 쓰려면 로그인해 주세요.', function () { openForm(); }); return; }
      if (e.target.closest('#bdMore')) { load(true); return; }
      var likeBtn = e.target.closest('[data-bd-like]');
      if (likeBtn) { like(likeBtn.getAttribute('data-bd-like'), likeBtn); return; }
      var cmtBtn = e.target.closest('[data-bd-cmt]');
      if (cmtBtn) { addComment(cmtBtn.getAttribute('data-bd-cmt')); return; }
      var ed = e.target.closest('[data-bd-edit]');
      if (ed) {
        var p = findRow(ed.getAttribute('data-bd-edit'));
        if (p) { closePost(); openForm(p); }
        return;
      }
      var del = e.target.closest('[data-bd-del]');
      if (del) { deletePost(del.getAttribute('data-bd-del')); return; }
      var ap = e.target.closest('[data-bd-approve]');
      if (ap) { approve('post', ap.getAttribute('data-bd-approve')); return; }
      var cap = e.target.closest('[data-bd-capprove]');
      if (cap) { approve('comment', cap.getAttribute('data-bd-capprove')); return; }
      var ced = e.target.closest('[data-bd-cedit]');
      if (ced) { startEditComment(ced.getAttribute('data-bd-cedit')); return; }
      var cdel = e.target.closest('[data-bd-cdel]');
      if (cdel) { deleteComment(cdel.getAttribute('data-bd-cdel')); return; }
      var csave = e.target.closest('[data-bd-csave]');
      if (csave) { saveComment(csave.getAttribute('data-bd-csave')); return; }
      if (e.target.closest('[data-bd-ccancel]')) { if (B.open) loadComments(B.open); return; }
      var card = e.target.closest('[data-bd-open]');
      if (card) { openPost(card.getAttribute('data-bd-open')); return; }
    });
    sec.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && e.target.id === 'bdCmtBody') { addComment(e.target.closest('[data-bd-cmt]') ? e.target.closest('[data-bd-cmt]').getAttribute('data-bd-cmt') : B.open); return; }
      if ((e.key === 'Enter' || e.key === ' ') && e.target.closest('[data-bd-open]')) {
        e.preventDefault();
        openPost(e.target.closest('[data-bd-open]').getAttribute('data-bd-open'));
      }
    });
    ['#bdModal', '#bdForm'].forEach(function (sel) {
      var box = $(sel);
      if (!box || box.dataset.wired) return;
      box.dataset.wired = '1';
      box.addEventListener('click', function (e) {
        if (e.target.closest('[data-bd-close]')) { if (sel === '#bdForm') closeForm(); else closePost(); return; }
        if (e.target.id === 'bdSubmit' || (e.target.closest && e.target.closest('#bdSubmit'))) submit();
      });
    });
    var q = $('#bdQ');
    if (q) {
      var tm = 0;
      q.addEventListener('input', function () {
        clearTimeout(tm);
        tm = setTimeout(function () { B.q = q.value.trim(); load(false); }, 320);
      });
    }
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var f = $('#bdForm'), m = $('#bdModal');
      if (f && !f.hidden) closeForm();
      else if (m && !m.hidden) closePost();
    });
    if (auth()) auth().onChange(function () { render(); if (B.open) loadComments(B.open); });
  }

  var LOADED = false;
  function ensure() {
    wire();
    if (LOADED) return;
    LOADED = true;
    load(false);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(ensure, 0); });
  else setTimeout(ensure, 0);

  return {
    reload: function () { load(false); },
    count: function () { return B.rows.length; },
    rows: function () { return B.rows.slice(); },
    open: openPost,
    /* v3.87 — 마이페이지에서 내 글을 눌렀을 때, 목록(최신 20개)에 없는 글이면 그 글만 받아 엽니다. */
    openById: function (id) {
      if (!id) return;
      if (findRow(id)) { openPost(id); return; }
      sbFetch(SB.url + '/rest/v1/board_posts?select=id,created_at,category,title,body,nick,likes,user_id,status&id=eq.' + encodeURIComponent(id))
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (rows) {
          if (rows && rows[0]) { B.rows.unshift(rows[0]); openPost(rows[0].id); }
          else toast('그 글을 찾지 못했습니다. 게시판에서 다시 열어 주세요.');
        }).catch(function () { toast('글을 열지 못했습니다. 잠시 뒤 다시 시도해 주세요.'); });
    },
    form: openForm,
    category: function () { return B.cat; }
  };
})();
