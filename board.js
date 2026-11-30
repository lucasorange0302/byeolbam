/* =========================================================================
   board.js — 💬 별너울 공유 게시판 (v3.83)
   -------------------------------------------------------------------------
   · 같은 Supabase 프로젝트(퀴즈 순위표·내가 찍은 하늘과 동일)의
       public.board_posts   (id, created_at, category, title, body, nick, likes)
       public.board_comments(id, post_id, created_at, nick, body)
       rpc  like_board_post(p_id uuid)
     를 그대로 씁니다. 표·정책은 이미 만들어져 있습니다(읽기·쓰기 anon 허용).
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
  var B = { cat: '', q: '', rows: [], shown: 0, busy: false, open: null, like: {} };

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
  function sbFetch(url, opts) {
    opts = opts || {};
    var h = { apikey: SB.key, Authorization: 'Bearer ' + SB.key, Accept: 'application/json' };
    if (opts.headers) for (var k in opts.headers) h[k] = opts.headers[k];
    var o = { method: opts.method || 'GET', headers: h };
    if (opts.body != null) o.body = opts.body;
    if (!window.AbortController) return fetch(url, o);
    var ctrl = new AbortController();
    var t = setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout);
    o.signal = ctrl.signal;
    return fetch(url, o).then(function (r) { clearTimeout(t); return r; }, function (e) { clearTimeout(t); throw e; });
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
    var p = ['select=id,created_at,category,title,body,nick,likes',
      'order=created_at.desc',
      'limit=' + SB.page,
      'offset=' + (offset || 0)];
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
    list.innerHTML = B.rows.map(function (p) {
      var cat = catOf(p.category);
      return '<article class="bd-post" data-bd-open="' + esc(p.id) + '" tabindex="0" role="button" aria-label="' + esc(p.title) + ' 열기">' +
        '<span class="bd-cat bd-cat-' + esc(catKey(cat)) + '">' + esc(cat) + '</span>' +
        '<h3 class="bd-ttl">' + esc(p.title) + '</h3>' +
        '<p class="bd-body">' + esc(String(p.body || '').slice(0, 140)) + '</p>' +
        '<div class="bd-meta"><span>' + esc(validNick(p.nick)) + '</span><span>' + esc(when(p.created_at)) + '</span>' +
        '<span class="bd-likes">👍 ' + (Number(p.likes) || 0) + '</span></div>' +
        '</article>';
    }).join('');
    var c = $('#bdCount');
    if (c) c.textContent = B.rows.length + '개' + (B.cat ? ' · ' + B.cat : '') + (B.q ? ' · “' + B.q + '”' : '');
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

  function openPost(id) {
    var p = findRow(id);
    var box = $('#bdModal');
    if (!p || !box) return;
    B.open = id;
    var cat = catOf(p.category);
    box.innerHTML =
      '<div class="bd-bg" data-bd-close="1"></div>' +
      '<div class="bd-card" role="dialog" aria-modal="true" aria-label="' + esc(p.title) + '">' +
      '  <button class="bd-x" type="button" data-bd-close="1" aria-label="닫기">×</button>' +
      '  <span class="bd-cat bd-cat-' + esc(catKey(cat)) + '">' + esc(cat) + '</span>' +
      '  <h3 class="bd-detail-title">' + esc(p.title) + '</h3>' +
      '  <p class="bd-detail-meta">' + esc(validNick(p.nick)) + ' · ' + esc(when(p.created_at)) + '</p>' +
      '  <div class="bd-detail-body">' + esc(p.body || '').replace(/\n/g, '<br>') + '</div>' +
      '  <div class="bd-detail-acts">' +
      '    <button class="mini-btn bd-like" type="button" data-bd-like="' + esc(p.id) + '">👍 공감 <span id="bdLikeN">' + (Number(p.likes) || 0) + '</span></button>' +
      '  </div>' +
      '  <div class="bd-comments" id="bdComments"><p class="bd-cmt-empty">댓글을 불러오는 중…</p></div>' +
      '  <div class="bd-cmt-form">' +
      '    <input type="text" id="bdCmtNick" maxlength="16" placeholder="닉네임" aria-label="댓글 닉네임" value="">' +
      '    <input type="text" id="bdCmtBody" maxlength="300" placeholder="댓글을 남겨 보세요" aria-label="댓글 내용">' +
      '    <button class="btn btn-primary btn-sm" type="button" data-bd-cmt="' + esc(p.id) + '">등록</button>' +
      '  </div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('bd-open');
    loadComments(p.id);
    var x = $('.bd-card .bd-x', box);
    if (x) x.focus();
  }

  function closePost() {
    var box = $('#bdModal');
    if (!box) return;
    box.hidden = true; box.innerHTML = '';
    document.body.classList.remove('bd-open');
    B.open = null;
  }

  function loadComments(pid) {
    var box = $('#bdComments');
    if (!box) return;
    if (!on()) { box.innerHTML = '<p class="bd-cmt-empty">댓글은 인터넷에 연결되면 보입니다.</p>'; return; }
    sbFetch(SB.url + '/rest/v1/board_comments?select=id,created_at,nick,body&post_id=eq.' + encodeURIComponent(pid) + '&order=created_at.asc&limit=100')
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (rows) {
        if (B.open !== pid) return;
        var list = rows || [];
        box.innerHTML = '<p class="bd-cmt-title">댓글 ' + list.length + '개</p>' + (list.length ? list.map(function (c) {
          return '<div class="bd-cmt"><b>' + esc(validNick(c.nick)) + '</b><span>' + esc(when(c.created_at)) + '</span><p>' + esc(c.body) + '</p></div>';
        }).join('') : '<p class="bd-cmt-empty">첫 댓글을 남겨 보세요.</p>');
      }).catch(function () {
        if (B.open === pid) box.innerHTML = '<p class="bd-cmt-empty">댓글을 불러오지 못했습니다.</p>';
      });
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

  function addComment(pid) {
    var nickEl = $('#bdCmtNick'), bodyEl = $('#bdCmtBody');
    var nick = validNick(nickEl ? nickEl.value : '');
    var body = String(bodyEl ? bodyEl.value : '').trim();
    if (!body) { toast('댓글 내용을 적어 주세요.'); return; }
    if (!on()) { toast('인터넷에 연결되면 댓글을 남길 수 있습니다.'); return; }
    var btn = $('[data-bd-cmt]');
    if (btn) btn.disabled = true;
    sbFetch(SB.url + '/rest/v1/board_comments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify({ post_id: pid, nick: nick, body: body.slice(0, 300) })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      if (bodyEl) bodyEl.value = '';
      loadComments(pid);
      toast('댓글을 남겼습니다.');
    }).catch(function () {
      toast('댓글을 보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    }).then(function () { if (btn) btn.disabled = false; });
  }

  /* ------------------------------------------------------------- 새 글 쓰기 */
  function openForm() {
    var box = $('#bdForm');
    if (!box) return;
    box.innerHTML =
      '<div class="bd-bg" data-bd-close="1"></div>' +
      '<div class="bd-card bd-form-card" role="dialog" aria-modal="true" aria-label="새 글 쓰기">' +
      '  <button class="bd-x" type="button" data-bd-close="1" aria-label="닫기">×</button>' +
      '  <h3 class="bd-detail-title">✍ 새 글 쓰기</h3>' +
      '  <label class="field"><span class="field-label">분류</span>' +
      '    <select id="bdCat">' + CATS.slice(1).map(function (c) { return '<option value="' + esc(c[0]) + '"' + (B.cat === c[0] ? ' selected' : '') + '>' + esc(c[1]) + '</option>'; }).join('') + '</select>' +
      '  </label>' +
      '  <label class="field"><span class="field-label">제목 *</span><input type="text" id="bdTtl" maxlength="60" placeholder="예: 오리온 대성운 처음 봤습니다"></label>' +
      '  <label class="field"><span class="field-label">닉네임</span><input type="text" id="bdNick" maxlength="16" placeholder="익명"></label>' +
      '  <label class="field"><span class="field-label">본문 *</span><textarea id="bdTxt" rows="7" maxlength="2000" placeholder="어떤 하늘을 보셨나요? 궁금한 점을 적어 주세요."></textarea></label>' +
      '  <p class="bd-form-err" id="bdErr" hidden></p>' +
      '  <div class="bd-form-acts">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="bdSubmit">올리기</button>' +
      '    <button class="mini-btn" type="button" data-bd-close="1">취소</button>' +
      '  </div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('bd-open');
    var t = $('#bdTtl');
    if (t) t.focus();
  }

  function closeForm() {
    var box = $('#bdForm');
    if (!box) return;
    box.hidden = true; box.innerHTML = '';
    document.body.classList.remove('bd-open');
  }

  function val(id) { var el = $('#' + id); return el ? String(el.value || '').trim() : ''; }

  function submit() {
    var err = $('#bdErr');
    function fail(m) { if (err) { err.hidden = false; err.textContent = m; } toast(m); }
    var title = val('bdTtl'), body = val('bdTxt');
    if (!title) { fail('제목을 적어 주세요.'); return; }
    if (!body) { fail('본문을 적어 주세요.'); return; }
    if (!on()) { fail('인터넷에 연결되면 글을 올릴 수 있습니다.'); return; }
    var btn = $('#bdSubmit');
    if (btn) { btn.disabled = true; btn.textContent = '올리는 중…'; }
    var row = { category: catOf(val('bdCat')), title: title.slice(0, 60), body: body.slice(0, 2000), nick: validNick(val('bdNick')) };
    if (B.cat === '') B.cat = row.category;
    sbFetch(SB.url + '/rest/v1/board_posts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
      body: JSON.stringify(row)
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      var rec = (rows && rows[0]) || row;
      closeForm();
      B.cat = ''; B.q = '';
      var q = $('#bdQ'); if (q) q.value = '';
      paintChips();
      B.rows.unshift(rec);
      render();
      toast('글을 올렸습니다.');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }).catch(function () {
      if (btn) { btn.disabled = false; btn.textContent = '올리기'; }
      fail('글을 올리지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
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
      if (e.target.closest('#bdNew')) { openForm(); return; }
      if (e.target.closest('#bdMore')) { load(true); return; }
      var likeBtn = e.target.closest('[data-bd-like]');
      if (likeBtn) { like(likeBtn.getAttribute('data-bd-like'), likeBtn); return; }
      var cmtBtn = e.target.closest('[data-bd-cmt]');
      if (cmtBtn) { addComment(cmtBtn.getAttribute('data-bd-cmt')); return; }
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
    form: openForm,
    category: function () { return B.cat; }
  };
})();
