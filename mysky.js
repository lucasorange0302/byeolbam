/* =========================================================================
   mysky.js — 📸 「내가 찍은 하늘」 게시판 (v3.85)
   -------------------------------------------------------------------------
   · 자료관(#spacearchive)과 같은 카드 격자 + 큰 사진 모달. 다른 점은 사진을
     **방문자가 직접 올린다**는 것 — 제목·관측 대상·관측 날짜/시각·촬영지·
     장비/설정·닉네임·한 줄 소감을 적고, 브라우저가 사진을 1280px·JPEG 로
     자동 축소해 저장합니다(원본 그대로 올리지 않아 용량·개인정보 노출이 적습니다).
   · 저장 위치: 인터넷이 되면 같은 Supabase 프로젝트의 public.sky_photos 표와
     sky-photos 공개 버킷에 올려 **모두에게 공유**합니다. 올린 사진은 1280px JPEG 로 줄인 뒤
     버킷에 올리고(image_path = <uuid>.jpg), 주소는 공개 URL 로 만듭니다.
     인터넷이 없거나 업로드가 실패하면 이 기기의 localStorage 에만 저장하고 그 사실을
     알려 줍니다(오프라인·단일 파일판에서도 게시판이 비지 않게).
   · v3.85 — 보기·검색은 로그인 없이, **사진 올리기는 로그인 후**(auth.js).
     올린 사람(user_id)에게만 「수정」·「삭제」 버튼이 보이고, 삭제하면 버킷의
     사진 파일까지 함께 지웁니다(본인 파일만 DELETE 허용).
   · XSS: 모든 글자는 esc() 로 이스케이프하고, 사진은 data:image/(png|jpeg|webp)
     또는 이 사이트의 Supabase 공개 주소만 <img> 에 넣습니다.
   ========================================================================= */
window.SkyBoard = (function () {
  'use strict';
  var KEY = 'bw.mysky.posts.v1';
  var MAX_PX = 1280;              // 긴 변 기준 축소 크기
  var QUALITY = 0.82;             // JPEG 품질
  var BUDGET = 3.4 * 1024 * 1024; // 이 기기 저장 한도(문자 기준, dataURL 은 약 1.37배 부풀어 저장됩니다)

  var B = { posts: [], shared: [], filter: 'all', q: '', openId: null, sharedState: 'idle', edit: null };

  /* ── Supabase (퀴즈 순위표와 같은 프로젝트) ─────────────────────────────
     sky_photos: id, created_at, title, target, shot_date, shot_time, place, gear,
                 nick, memo, image_path, w, h, user_id    (bucket: sky-photos, public) */
  var SB = {
    url: 'https://plwiefzmfqsfsriohzpd.supabase.co',
    key: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsd2llZnptZnFzZnNyaW9oenBkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NzIzMDEsImV4cCI6MjExMTQ0ODMwMX0.YAIBoLDJXtyMeLP_m1EaoSkPgBakinksFDrDEL1mIJM',
    bucket: 'sky-photos',
    limit: 60,
    timeout: 9000
  };
  function auth() { return window.SkyAuth || null; }
  function me() { var a = auth(); return a ? a.user() : null; }
  function myId() { var u = me(); return u ? String(u.id) : ''; }
  function myNick() { var u = me(); if (!u) return ''; return (u.nick || String(u.email || '').split('@')[0] || '회원').slice(0, 16); }
  function isMine(p) { return !!(p && p.shared && p.uid && myId() && String(p.uid) === myId()); }
  /* 내 사진이거나, 개발자(관리자)로 로그인했으면 다른 사람 사진도 관리할 수 있습니다. */
  function isAdmin() { var a = auth(); return !!(a && a.isAdmin && a.isAdmin()); }
  function isPending(p) { return !!(p && String(p.status || '') === 'pending'); }
  function canManage(p) {
    if (isMine(p)) return true;
    var a = auth();
    return !!(p && p.shared && a && a.isAdmin && a.isAdmin());
  }
  function tokn(a) { var x = auth(); return (a && x) ? x.token() : Promise.resolve(SB.key); }

  function sbOn() {
    try { return /^https?:/.test(location.protocol) && !!window.fetch; } catch (e) { return false; }
  }
  function sbHeaders(extra, tok) {
    var h = { apikey: SB.key, Authorization: 'Bearer ' + (tok || SB.key), Accept: 'application/json' };
    if (extra) for (var k in extra) h[k] = extra[k];
    return h;
  }
  function sbFetch(url, opts) {
    opts = opts || {};
    if (!window.AbortController) return fetch(url, opts);
    var ctrl = new AbortController();
    var t = setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout);
    var o = {};
    for (var k in opts) o[k] = opts[k];
    o.signal = ctrl.signal;
    return fetch(url, o).then(function (r) { clearTimeout(t); return r; }, function (e) { clearTimeout(t); throw e; });
  }
  function sbImg(p) {
    if (!p) return '';
    if (p.path) return SB.url + '/storage/v1/object/public/' + SB.bucket + '/' + encodeURIComponent(p.path);
    return SB.url + '/storage/v1/object/public/' + SB.bucket + '/' + encodeURIComponent(p.image_path || '');
  }
  function uuid() {
    try { if (window.crypto && crypto.randomUUID) return crypto.randomUUID(); } catch (e) { }
    var s = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0, v = c === 'x' ? r : (r & 0x3 | 0x8);
      return v.toString(16);
    });
    return s;
  }
  /* 서버 사진 → 화면 카드 모양으로 */
  function fromShared(r) {
    return {
      id: 'sb-' + r.id, rid: r.id, shared: true, img: sbImg({ path: r.image_path }),
      path: r.image_path || '', uid: r.user_id || '',
      title: r.title || '', target: r.target || '', date: r.shot_date || '', time: r.shot_time || '',
      place: r.place || '', gear: r.gear || '', nick: r.nick || '익명', memo: r.memo || '',
      status: r.status || 'approved',
      ts: Date.parse(r.created_at || '') || 0, created: r.created_at || ''
    };
  }
  function fetchShared() {
    if (!sbOn()) { B.sharedState = 'off'; return Promise.resolve([]); }
    B.sharedState = 'loading';
    var url = SB.url + '/rest/v1/sky_photos?select=id,created_at,title,target,shot_date,shot_time,place,gear,nick,memo,image_path,user_id,status&order=created_at.desc&limit=' + SB.limit;
    /* 개발자는 검토 대기까지 전부, 일반 이용자는 공개된 사진 + 내가 올린 사진만 */
    var u = me();
    if (isAdmin()) { /* 전체 */ }
    else if (u) url += '&or=(status.eq.approved,user_id.eq.' + encodeURIComponent(u.id) + ')';
    else url += '&status=eq.approved';
    return sbFetch(url, { headers: sbHeaders() }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      B.shared = (rows || []).filter(function (r) { return r && r.image_path; }).map(fromShared);
      B.sharedState = 'ok';
      render();
      return B.shared;
    }).catch(function () {
      B.sharedState = 'err';
      render();
      return [];
    });
  }
  /* 사진 올리기 — 버킷에 올리고 표에 한 줄. 실패하면 null 을 돌려 로컬 저장으로 넘깁니다. */
  function uploadShared(post, dataUrl) {
    if (!sbOn()) return Promise.resolve(null);
    if (!me()) return Promise.reject(new Error('login'));
    var id = uuid();
    var path = id + '.jpg';
    var bin = atob(String(dataUrl).split(',')[1] || '');
    var arr = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
    var row = {
      id: id, title: post.title, target: post.target, shot_date: post.date || null,
      shot_time: post.time || null, place: post.place, gear: post.gear || '',
      nick: post.nick || '익명', memo: post.memo || '', image_path: path,
      w: post.w || null, h: post.h || null, status: 'pending'
    };
    return tokn(true).then(function (tok) {
      return sbFetch(SB.url + '/storage/v1/object/' + SB.bucket + '/' + path, {
        method: 'POST',
        headers: sbHeaders({ 'Content-Type': 'image/jpeg', 'cache-control': '3600', 'x-upsert': 'false' }, tok),
        body: arr
      });
    }).then(function (r) {
      if (!r.ok) throw new Error('storage ' + r.status);
      return tokn(true);
    }).then(function (tok) {
      return sbFetch(SB.url + '/rest/v1/sky_photos', {
        method: 'POST',
        headers: sbHeaders({ 'Content-Type': 'application/json', Prefer: 'return=representation' }, tok),
        body: JSON.stringify(row)
      });
    }).then(function (r) {
      if (!r.ok) throw new Error('row ' + r.status);
      return r.json();
    }).then(function (rows) {
      var rec = (rows && rows[0]) || row;
      B.shared.unshift(fromShared(rec));
      B.sharedState = 'ok';
      return rec;
    });
  }

  /* 사진 정보 고치기 — 사진 파일은 그대로 두고 표의 글자만 바꿉니다. */
  function patchShared(p, fields) {
    return tokn(true).then(function (tok) {
      return sbFetch(SB.url + '/rest/v1/sky_photos?id=eq.' + encodeURIComponent(p.rid), {
        method: 'PATCH',
        headers: sbHeaders({ 'Content-Type': 'application/json', Prefer: 'return=representation' }, tok),
        body: JSON.stringify(fields)
      });
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (rows) {
      var rec = (rows && rows[0]) || null;
      for (var k in fields) p[k] = fields[k];
      if (rec) { var np = fromShared(rec); np.img = p.img; for (var k2 in np) p[k2] = np[k2]; }
      render();
      return p;
    });
  }

  /* 사진 지우기 — 버킷의 파일(DELETE 는 본인 파일만 허용) → 표의 줄 */
  function deleteShared(p) {
    var u1 = SB.url + '/storage/v1/object/' + SB.bucket + '/' + encodeURIComponent(p.path || '');
    var u2 = SB.url + '/rest/v1/sky_photos?id=eq.' + encodeURIComponent(p.rid);
    return tokn(true).then(function (tok) {
      return sbFetch(u1, { method: 'DELETE', headers: sbHeaders({}, tok) }).then(function (r) {
        return { storage: r.status };
      }, function () { return { storage: 0 }; });
    }).then(function (st) {
      return tokn(true).then(function (tok) {
        return sbFetch(u2, { method: 'DELETE', headers: sbHeaders({ Prefer: 'return=minimal' }, tok) }).then(function (r) {
          if (!r.ok && r.status !== 204) throw new Error('HTTP ' + r.status);
          return st;
        });
      });
    });
  }

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function today() { return new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10); }
  function isImg(u) { return typeof u === 'string' && /^data:image\/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=\s]+$/.test(u); }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }

  /* ------------------------------------------------------------ 저장소 */
  function load() {
    var raw = null;
    try { raw = localStorage.getItem(KEY); } catch (e) { raw = null; }
    var arr = [];
    if (raw) { try { arr = JSON.parse(raw) || []; } catch (e) { arr = []; } }
    if (!Array.isArray(arr)) arr = [];
    B.posts = arr.filter(function (p) {
      if (!p || !p.id) return false;
      if (p.sample) return /^assets\/mysky\/[\w.-]+$/.test(String(p.img));
      return isImg(p.img);
    });
    if (!B.posts.length && !raw) seed();
  }
  function save() {
    var txt = JSON.stringify(B.posts);
    try {
      localStorage.setItem(KEY, txt);
      return { ok: true, bytes: txt.length };
    } catch (e) {
      return { ok: false, bytes: txt.length, err: String(e && e.name || e) };
    }
  }
  function used() { try { return (localStorage.getItem(KEY) || '').length; } catch (e) { return 0; } }

  /* 처음 연 방문자에게 보여 줄 예시 — 실제로 올린 글이 아니라 '이렇게 쓸 수 있다'는 안내입니다. */
  function seed() {
    var samples = [
      { id: 'sim-1', img: 'assets/mysky/sample-milkyway.jpg', sample: true, title: '영월 들판의 은하수', target: '은하수',
        date: '2026-09-19', time: '23:40', place: '강원 영월 들판', gear: '아이폰 15 Pro · 야간 모드 30초 × 12장 합성', nick: '패럴랙스 예시',
        memo: '동쪽 하늘로 은하수가 올라오는 밤. 논길 불빛이 지평선에 걸려서 위쪽만 담았습니다.' },
      { id: 'sim-2', img: 'assets/mysky/sample-orion.jpg', sample: true, title: '오리온 대성운 (M42)', target: 'M42',
        date: '2026-11-21', time: '01:20', place: '화성 화악산', gear: '8인치 돕소니언 · 25mm · 10초 × 30장', nick: '패럴랙스 예시',
        memo: '처음으로 성운의 날개가 보였던 밤. 고도가 40° 넘어가니 훨씬 또렷했습니다.' },
      { id: 'sim-3', img: 'assets/mysky/sample-moon.jpg', sample: true, title: '상현달 크레이터', target: '달',
        date: '2026-11-25', time: '19:05', place: '경기 양평', gear: '70mm 굴절(700mm) · 10mm 아이피스 · 폰 직초점', nick: '패럴랙스 예시',
        memo: '명암 경계선(터미네이터)에 코페르니쿠스가 걸린 순간. 상현달이 크레이터 보기엔 제일 좋습니다.' }
    ];
    B.posts = samples;
    try { localStorage.setItem(KEY, JSON.stringify(samples)); } catch (e) { }
  }

  /* --------------------------------------------------------- 사진 축소 */
  function shrink(file) {
    return new Promise(function (resolve, reject) {
      if (!file || !/^image\//.test(file.type)) { reject(new Error('사진 파일(JPEG·PNG·WebP)만 올릴 수 있습니다.')); return; }
      if (file.size > 30 * 1024 * 1024) { reject(new Error('사진이 너무 큽니다(30MB 이하).')); return; }
      var fr = new FileReader();
      fr.onerror = function () { reject(new Error('사진을 읽지 못했습니다.')); };
      fr.onload = function () {
        var img = new Image();
        img.onerror = function () { reject(new Error('사진 형식을 읽지 못했습니다.')); };
        img.onload = function () {
          var w = img.naturalWidth, h = img.naturalHeight;
          var k = Math.min(1, MAX_PX / Math.max(w, h));
          var cw = Math.max(1, Math.round(w * k)), ch = Math.max(1, Math.round(h * k));
          var c = document.createElement('canvas');
          c.width = cw; c.height = ch;
          var ctx = c.getContext('2d');
          ctx.fillStyle = '#05070f';
          ctx.fillRect(0, 0, cw, ch);
          ctx.drawImage(img, 0, 0, cw, ch);
          var out = c.toDataURL('image/jpeg', QUALITY);
          resolve({ data: out, w: cw, h: ch, bytes: Math.round(out.length * 0.75) });
        };
        img.src = String(fr.result);
      };
      fr.readAsDataURL(file);
    });
  }

  /* ------------------------------------------------------------- 그리기 */
  function allTargets() {
    var set = {};
    B.posts.concat(B.shared).forEach(function (p) { if (p.target) set[p.target] = 1; });
    return Object.keys(set).slice(0, 14);
  }

  function visible() {
    var q = B.q.trim().toLowerCase();
    var all = B.posts.concat(B.shared);
    return all.filter(function (p) {
      /* 검토 대기 사진은 개발자와 올린 사람에게만 보입니다. */
      if (isPending(p) && p.shared && !isMine(p) && !isAdmin()) return false;
      if (B.filter !== 'all' && p.target !== B.filter) return false;
      if (!q) return true;
      return [p.title, p.target, p.place, p.gear, p.nick, p.memo].join(' ').toLowerCase().indexOf(q) >= 0;
    }).sort(function (a, b) {
      var ka = (a.date || '') + ' ' + (a.time || ''), kb = (b.date || '') + ' ' + (b.time || '');
      return kb.localeCompare(ka);
    });
  }

  function cardHtml(p) {
    return '<button class="ms-card" type="button" data-ms-open="' + esc(p.id) + '" aria-label="' + esc(p.title) + ' 크게 보기">' +
      '<span class="ms-thumb"><img src="' + esc(p.img) + '" alt="' + esc(p.title) + ' — ' + esc(p.target || '') + '" loading="lazy" decoding="async">' +
      (p.sample ? '<span class="ms-badge">예시</span>'
        : (p.shared ? (isPending(p) ? '<span class="ms-badge ms-badge-pend">⏳ ' + (isAdmin() ? '승인 대기' : '검토 대기') + '</span>'
          : '<span class="ms-badge ms-badge-live">공유</span>') : '')) + '</span>' +
      '<span class="ms-body">' +
      '  <span class="ms-target">' + esc(p.target || '관측 대상 미기록') + (isMine(p) ? ' · 내 사진' : '') + '</span>' +
      '  <strong>' + esc(p.title) + '</strong>' +
      '  <span class="ms-meta">' + esc(p.date || '') + (p.time ? ' ' + esc(p.time) : '') +
      (p.place ? ' · ' + esc(p.place) : '') + '</span>' +
      '  <span class="ms-nick">' + esc(p.nick || '익명') + '</span>' +
      '</span></button>';
  }

  function render() {
    var grid = $('#msGrid');
    if (!grid) return;
    var vis = visible();
    grid.innerHTML = vis.length ? vis.map(cardHtml).join('')
      : '<p class="ms-empty">아직 이 조건의 사진이 없습니다. <b>[＋ 사진 올리기]</b>로 첫 사진을 올려 보세요.</p>';
    var cnt = $('#msCount');
    var live = B.sharedState === 'ok' ? ' · 모두에게 공유 중' : (B.sharedState === 'loading' ? ' · 공유 사진 불러오는 중' : '');
    if (cnt) cnt.textContent = (vis.length ? vis.length + '장 · 카드를 누르면 크게 볼 수 있습니다' : '0장') + live;
    paintChips();
  }

  function paintChips() {
    var box = $('#msChips');
    if (!box) return;
    var tags = allTargets();
    var chips = [['all', '전체']].concat(tags.map(function (t) { return [t, t]; }));
    box.innerHTML = chips.map(function (c) {
      return '<button class="chip' + (B.filter === c[0] ? ' is-active' : '') + '" type="button" data-ms-tag="' + esc(c[0]) + '">' + esc(c[1]) + '</button>';
    }).join('');
  }

  /* ------------------------------------------------------------- 모달 */
  function openPost(id) {
    var p = B.posts.concat(B.shared).filter(function (x) { return x.id === id; })[0];
    var box = $('#msModal');
    if (!p || !box) return;
    B.openId = id;
    var rows = [
      ['관측 대상', p.target],
      ['관측 날짜·시각', (p.date || '') + (p.time ? ' ' + p.time : '')],
      ['촬영지', p.place],
      ['장비 · 촬영 설정', p.gear],
      ['작성자', p.nick],
      ['한 줄 소감', p.memo]
    ].filter(function (r) { return r[1]; });
    var own = canManage(p);
    box.innerHTML =
      '<div class="ms-modal-bg" data-ms-close></div>' +
      '<div class="ms-modal-card" role="dialog" aria-modal="true" aria-label="' + esc(p.title) + '">' +
      '  <button class="ms-modal-x" type="button" data-ms-close aria-label="닫기">×</button>' +
      '  <div class="ms-modal-photo"><img src="' + esc(p.img) + '" alt="' + esc(p.title) + '"></div>' +
      '  <div class="ms-modal-body">' +
      '    <p class="ms-modal-target">' + esc(p.target || '관측 대상 미기록') + (p.sample ? ' · 예시' : (p.shared ? (isPending(p) ? ' · ⏳ 검토 대기' : ' · 공유') : '')) + '</p>' +
      (isPending(p) ? '    <p class="bd-pending-note">' + (isAdmin() ? '⏳ 아직 공개 전인 사진입니다. 승인하면 모두에게 보입니다.' : '⏳ 검토 대기 중입니다. 보통 5분 안에 공개됩니다.') + '</p>' : '') +
      '    <h3>' + esc(p.title) + '</h3>' +
      '    <dl class="ms-facts">' + rows.map(function (r) {
        return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1]) + '</dd></div>';
      }).join('') + '</dl>' +
      '    <div class="ms-modal-actions">' +
      (p.sample ? '<span class="ms-note">예시 카드입니다 — 실제로 올린 글이 아닙니다.</span>'
        : (isPending(p) && isAdmin() ? '<button class="btn btn-primary btn-sm" type="button" data-ms-approve="' + esc(p.id) + '">✅ 승인</button>' : '') +
          (own ? '<button class="mini-btn" type="button" data-ms-edit="' + esc(p.id) + '">✏ 수정</button>' +
          '<button class="mini-btn ms-del" type="button" data-ms-del="' + esc(p.id) + '">🗑 삭제</button>'
          : (p.shared ? '<span class="ms-note">모두에게 공유된 사진입니다 · 올린 사람만 수정·삭제할 수 있습니다.</span>'
            : '<button class="mini-btn" type="button" data-ms-del="' + esc(p.id) + '">🗑 이 기기에서 지우기</button>'))) +
      '      <button class="mini-btn" type="button" data-ms-close>닫기</button>' +
      '    </div>' +
      '  </div></div>';
    box.hidden = false;
    document.body.classList.add('ms-open');
    if (window.SkyHist) SkyHist.open('msModal', closePost);   /* v3.88 — 뒤로 가기로 닫힘 */
    var x = $('.ms-modal-x', box);
    if (x) x.focus();
  }
  function closePost(fromHistory) {
    var box = $('#msModal');
    if (!box) return;
    box.hidden = true;
    box.innerHTML = '';
    document.body.classList.remove('ms-open');
    B.openId = null;
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('msModal');
  }

  /* --------------------------------------------------------- 올리기·고치기 폼 */
  var DRAFT = { img: '', w: 0, h: 0 };

  function openForm(prefillImg, post) {
    var box = $('#msForm');
    if (!box) return;
    var editing = !!(post && post.rid);
    B.edit = editing ? post.id : null;
    DRAFT.img = prefillImg || (editing ? post.img : '');
    DRAFT.w = post ? (post.w || 0) : 0;
    DRAFT.h = post ? (post.h || 0) : 0;
    box.innerHTML =
      '<div class="ms-modal-bg" data-ms-close></div>' +
      '<div class="ms-form-card" role="dialog" aria-modal="true" aria-label="' + (editing ? '사진 정보 고치기' : '내가 찍은 하늘 올리기') + '">' +
      '  <button class="ms-modal-x" type="button" data-ms-close aria-label="닫기">×</button>' +
      '  <h3>' + (editing ? '✏ 사진 정보 고치기' : '📸 내가 찍은 하늘 올리기') + '</h3>' +
      '  <p class="ms-form-lead">' + (editing
        ? '사진은 그대로 두고 제목·관측 정보·소감만 고칩니다. 저장하면 모두가 보는 게시판에 바로 반영됩니다.'
        : '사진은 이 기기에서 자동으로 1280px·JPEG 로 줄여 올립니다. 인터넷이 되면 <b>패럴랙스 공유 게시판</b>에 올라가 모두가 볼 수 있습니다.') + '</p>' +
      '  <p class="ms-form-who">👤 <b>' + esc(myNick() || '회원') + '</b> 님의 이름으로 남깁니다.</p>' +
      '  <div class="ms-pick">' +
      (editing
        ? '<div class="ms-preview" id="msPreview"><img src="' + esc(DRAFT.img) + '" alt="고칠 사진"></div>'
        : '    <input type="file" id="msFile" accept="image/*" aria-label="사진 고르기">' +
          '    <div class="ms-preview" id="msPreview">' + (prefillImg ? '<img src="' + esc(prefillImg) + '" alt="올릴 사진 미리보기">' : '<span>사진을 고르면 여기에 미리 보입니다</span>') + '</div>') +
      '  </div>' +
      '  <div class="ms-fields">' +
      '    <label class="field"><span class="field-label">제목 *</span><input type="text" id="msTitle" maxlength="60" placeholder="예: 영월 들판의 은하수" value="' + esc(editing ? post.title : '') + '"></label>' +
      '    <label class="field"><span class="field-label">무엇을 관측했나요? *</span><input type="text" id="msTarget" maxlength="40" list="msTargetList" placeholder="예: M42 오리온대성운 · 은하수 · 달 · 목성" value="' + esc(editing ? post.target : '') + '"></label>' +
      '    <datalist id="msTargetList"><option value="은하수"></option><option value="M42 오리온대성운"></option><option value="달"></option><option value="목성"></option><option value="토성"></option><option value="화성"></option><option value="금성"></option><option value="플레이아데스"></option><option value="안드로메다은하"></option><option value="유성우"></option><option value="금환일식"></option></datalist>' +
      '    <div class="ms-field-row">' +
      '      <label class="field"><span class="field-label">관측 날짜 *</span><input type="date" id="msDate" value="' + esc(editing ? (post.date || today()) : today()) + '"></label>' +
      '      <label class="field"><span class="field-label">관측 시각</span><input type="time" id="msTime" step="60" value="' + esc(editing ? (post.time || '22:00') : '22:00') + '"></label>' +
      '    </div>' +
      '    <label class="field"><span class="field-label">촬영지 *</span><input type="text" id="msPlace" maxlength="40" placeholder="예: 강원 영월, 경기 양평, 서울" value="' + esc(editing ? post.place : '') + '"></label>' +
      '    <label class="field"><span class="field-label">장비 · 촬영 설정</span><input type="text" id="msGear" maxlength="70" placeholder="예: 아이폰 15 Pro 야간 모드, 10×50 쌍안경, DSLR + 200mm" value="' + esc(editing ? post.gear : '') + '"></label>' +
      '    <div class="ms-field-row">' +
      '      <label class="field"><span class="field-label">닉네임</span><input type="text" id="msNick" maxlength="16" placeholder="익명" value="' + esc(editing ? post.nick : myNick()) + '"></label>' +
      '      <label class="field"><span class="field-label">한 줄 소감</span><input type="text" id="msMemo" maxlength="80" placeholder="그 밤 어땠나요?" value="' + esc(editing ? post.memo : '') + '"></label>' +
      '    </div>' +
      '  </div>' +
      '  <p class="ms-form-err" id="msErr" hidden></p>' +
      '  <div class="ms-form-actions">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="msSubmit">' + (editing ? '고치기 저장' : '올리기') + '</button>' +
      '    <button class="mini-btn" type="button" data-ms-close>취소</button>' +
      '  </div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('ms-open');
    if (window.SkyHist) SkyHist.open('msForm', closeForm_);   /* v3.88 — 뒤로 가기로 닫힘 */
    var f = $('#msFile');
    if (f) f.addEventListener('change', function () { pickFile(f.files && f.files[0]); });
    var sub = $('#msSubmit');
    if (sub) sub.addEventListener('click', submit);
  }

  function pickFile(file) {
    var prev = $('#msPreview'), err = $('#msErr');
    if (!file) return;
    if (err) err.hidden = true;
    if (prev) prev.innerHTML = '<span>사진을 줄이는 중…</span>';
    shrink(file).then(function (r) {
      DRAFT.img = r.data; DRAFT.w = r.w; DRAFT.h = r.h;
      if (prev) prev.innerHTML = '<img src="' + esc(r.data) + '" alt="올릴 사진 미리보기">' +
        '<span class="ms-prev-note">' + r.w + '×' + r.h + ' · 약 ' + Math.max(1, Math.round(r.bytes / 1024)) + 'KB</span>';
    }).catch(function (e) {
      DRAFT.img = '';
      if (prev) prev.innerHTML = '<span>사진을 고르면 여기에 미리 보입니다</span>';
      if (err) { err.hidden = false; err.textContent = e.message; }
    });
  }

  function val(id) { var el = $('#' + id); return el ? String(el.value || '').trim() : ''; }

  function submit() {
    var err = $('#msErr');
    function fail(m) { if (err) { err.hidden = false; err.textContent = m; } toast(m); }
    var editing = B.edit;
    var editPost_ = editing ? (B.shared.filter(function (x) { return x.id === editing; })[0] || null) : null;
    if (editing && !editPost_) { fail('고칠 사진을 찾지 못했습니다. 목록을 새로 고쳐 주세요.'); return; }
    if (!editing && (!DRAFT.img || !isImg(DRAFT.img))) { fail('사진을 먼저 골라 주세요.'); return; }
    var title = val('msTitle'), target = val('msTarget'), date = val('msDate'), place = val('msPlace');
    if (!title) { fail('제목을 적어 주세요.'); return; }
    if (!target) { fail('무엇을 관측했는지 적어 주세요.'); return; }
    if (!date) { fail('관측 날짜를 골라 주세요.'); return; }
    if (!place) { fail('촬영지를 적어 주세요.'); return; }
    var fields = {
      title: title.slice(0, 60), target: target.slice(0, 40), shot_date: date,
      shot_time: val('msTime') || null, place: place.slice(0, 40),
      gear: val('msGear').slice(0, 70), nick: (val('msNick') || myNick() || '익명').slice(0, 16),
      memo: val('msMemo').slice(0, 80)
    };
    var btn = $('#msSubmit');
    if (btn) { btn.disabled = true; btn.textContent = editing ? '저장하는 중…' : '올리는 중…'; }
    function reset() { if (btn) { btn.disabled = false; btn.textContent = editing ? '고치기 저장' : '올리기'; } }
    function finish(msg) {
      closeForm_();
      B.filter = 'all'; B.q = '';
      var q = $('#msSearch');
      if (q) q.value = '';
      render();
      reset();
      toast(msg);
    }

    /* ① 고치기 — 표의 글자만 바꿉니다 */
    if (editing) {
      patchShared(editPost_, {
        title: fields.title, target: fields.target, shot_date: fields.shot_date, shot_time: fields.shot_time,
        place: fields.place, gear: fields.gear, nick: fields.nick, memo: fields.memo
      }).then(function () {
        finish('사진 정보를 고쳤습니다.');
        openPost(editPost_.id);
      }).catch(function () {
        reset();
        fail('사진 정보를 고치지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
      });
      return;
    }

    var post = {
      id: 'p' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
      img: DRAFT.img, title: fields.title, target: fields.target,
      date: fields.shot_date, time: fields.shot_time || '', place: fields.place,
      gear: fields.gear, nick: fields.nick || '익명', memo: fields.memo, ts: Date.now(), w: DRAFT.w, h: DRAFT.h
    };
    /* ② 모두에게 공유 — Supabase 버킷 + sky_photos 표 */
    function localSave() {
      var before = used();
      B.posts.push(post);
      var r = save();
      if (!r.ok || r.bytes > BUDGET) {
        /* 저장 한도를 넘으면 방금 것을 되돌리고 안내합니다(예전 글은 건드리지 않습니다). */
        B.posts.pop();
        save();
        reset();
        fail('이 기기의 저장 공간이 가득 찼습니다(약 ' + Math.round(BUDGET / 1024) + 'KB). 예전 글을 지우거나 더 작은 사진으로 올려 주세요.');
        return;
      }
      finish('사진을 올렸습니다. (이 기기에만 저장 · ' + Math.round(r.bytes / 1024) + 'KB 사용)');
    }
    if (!sbOn()) { localSave(); return; }
    uploadShared(post, DRAFT.img).then(function (rec) {
      if (!rec) { localSave(); return; }
      post.img = sbImg({ path: rec.image_path || '' });
      finish('등록되었습니다! 검토 후(최대 5분 이내) 전체 공개됩니다.');
    }).catch(function () {
      /* 공유가 안 되면 이 기기 저장으로 넘어가되, 그 사실을 분명히 알립니다. */
      localSave();
      setTimeout(function () { toast('지금은 공유 서버에 올리지 못해 이 기기에만 저장했습니다.'); }, 2400);
    });
  }

  function closeForm_(fromHistory) {
    var box = $('#msForm');
    if (!box) return;
    box.hidden = true; box.innerHTML = '';
    document.body.classList.remove('ms-open');
    B.edit = null;
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('msForm');
  }

  /* 개발자 승인 — 검토 대기 사진을 바로 공개합니다. */
  function approvePhoto(p) {
    var fields = { status: 'approved' };
    patchShared(p, fields).then(function () {
      p.status = 'approved';
      render();
      closePost();
      toast('승인했습니다. 이제 모두에게 공개됩니다.');
    }).catch(function () {
      toast('승인하지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  function removeShared(p) {
    if (!window.confirm('이 사진을 지울까요? 게시판과 저장소에서 함께 지워지고, 되돌릴 수 없습니다.')) return;
    deleteShared(p).then(function () {
      B.shared = B.shared.filter(function (x) { return x.id !== p.id; });
      closePost();
      render();
      toast('사진을 지웠습니다.');
    }).catch(function () {
      toast('사진을 지우지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    });
  }

  function removeLocal(id) {
    if (!window.confirm('이 글을 이 기기에서 지울까요?')) return;
    B.posts = B.posts.filter(function (p) { return p.id !== id; });
    save();
    closePost();
    render();
    toast('글을 지웠습니다.');
  }

  /* ------------------------------------------------- 라이브 하늘 인증 카드 */
  function proofDataUrl() {
    var cv = document.getElementById('liveCanvas');
    if (!cv || !cv.width) return '';
    var st = (window.OneulBam && window.OneulBam.state) || null;
    var lv = (window.OneulBam && window.OneulBam.live) || null;
    var c = document.createElement('canvas');
    c.width = cv.width;
    c.height = cv.height;
    var x = c.getContext('2d');
    x.drawImage(cv, 0, 0);
    var W = c.width, H = c.height;
    var dpr = Math.min(3, window.devicePixelRatio || 1);
    var barH = Math.round(Math.min(150, H * 0.2));
    var g = x.createLinearGradient(0, H - barH, 0, H);
    g.addColorStop(0, 'rgba(3,6,13,0)');
    g.addColorStop(0.45, 'rgba(3,6,13,.72)');
    g.addColorStop(1, 'rgba(3,6,13,.95)');
    x.fillStyle = g;
    x.fillRect(0, H - barH, W, barH);
    x.strokeStyle = 'rgba(255,212,121,.55)';
    x.lineWidth = Math.max(1, dpr);
    x.strokeRect(barH * 0.08, barH * 0.08, W - barH * 0.16, H - barH * 0.16);
    var fd = new Date(Date.now() + 9 * 3600000);
    var ds = fd.getUTCFullYear() + '-' + String(fd.getUTCMonth() + 1).padStart(2, '0') + '-' + String(fd.getUTCDate()).padStart(2, '0');
    var ts = String(fd.getUTCHours()).padStart(2, '0') + ':' + String(fd.getUTCMinutes()).padStart(2, '0');
    var place = st && st.site ? st.site.name : '';
    var dirs = ['북', '북동', '동', '남동', '남', '남서', '서', '북서'];
    var az = lv ? lv.az : 0, alt = lv ? lv.alt : 0;
    var dir = dirs[Math.round((((az % 360) + 360) % 360) / 45) % 8];
    x.textAlign = 'left';
    x.fillStyle = '#ffffff';
    x.font = '700 ' + Math.round(barH * 0.26) + 'px system-ui, -apple-system, sans-serif';
    x.fillText('PARALLAX · 내가 찍은 하늘', barH * 0.2, H - barH * 0.56);
    x.fillStyle = 'rgba(226,236,255,.88)';
    x.font = '600 ' + Math.round(barH * 0.16) + 'px system-ui, -apple-system, sans-serif';
    x.fillText((place ? place + ' · ' : '') + ds + ' ' + ts + ' KST · ' + dir + ' ' + Math.round(alt) + '° / 시야 ' + Math.round(lv ? lv.fov : 0) + '°',
      barH * 0.2, H - barH * 0.26);
    x.fillStyle = 'rgba(255,212,121,.85)';
    x.font = '600 ' + Math.round(barH * 0.13) + 'px system-ui, -apple-system, sans-serif';
    x.textAlign = 'right';
    x.fillText('lucasorange0302.github.io/parallax', W - barH * 0.2, H - barH * 0.26);
    return c.toDataURL('image/jpeg', 0.9);
  }

  function saveProof() {
    var url = proofDataUrl();
    if (!url) { toast('하늘 화면을 아직 그리지 못했습니다. 잠시 뒤 다시 눌러 주세요.'); return false; }
    try {
      var a = document.createElement('a');
      a.href = url;
      a.download = 'parallax-sky-' + today() + '.jpg';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } catch (e) { /* 다운로드가 막힌 브라우저는 아래 '올리기'로 안내합니다 */ }
    if (window.OneulBam && window.OneulBam.toast) {
      window.OneulBam.toast('지금 하늘을 인증 카드로 저장했습니다. 게시판에도 바로 올릴 수 있어요.');
    }
    return true;
  }

  function postProof() {
    var url = proofDataUrl();
    var go = function () {
      if (window.__views) window.__views.go('mysky');
      setTimeout(function () { openForm(url || ''); }, 220);
    };
    var a = auth();
    if (a && !a.isIn()) {
      a.requireLogin({ reason: '사진을 올리려면 로그인해 주세요.', then: go });
      if (window.__views) window.__views.go('mysky');
      return;
    }
    go();
  }

  /* ------------------------------------------------------------ 배선 */
  function wire() {
    var sec = $('#mysky');
    if (sec && !sec.dataset.wired) {
      sec.dataset.wired = '1';
      sec.addEventListener('click', function (e) {
        if (e.target.closest('[data-ms-new]')) {
          var a = auth();
          if (a && !a.isIn()) { a.requireLogin({ reason: '사진을 올리려면 로그인해 주세요.', then: function () { openForm(''); } }); return; }
          openForm(''); return;
        }
        var tag = e.target.closest('[data-ms-tag]');
        if (tag) { B.filter = tag.getAttribute('data-ms-tag'); render(); return; }
        var c = e.target.closest('[data-ms-open]');
        if (c) { openPost(c.getAttribute('data-ms-open')); return; }
      });
      var q = $('#msSearch');
      if (q) q.addEventListener('input', function () { B.q = q.value; render(); });
    }
    ['#msModal', '#msForm'].forEach(function (sel) {
      var box = $(sel);
      if (!box || box.dataset.wired) return;
      box.dataset.wired = '1';
      box.addEventListener('click', function (e) {
        if (e.target.closest('[data-ms-close]')) {
          if (sel === '#msForm') closeForm_(); else closePost();
          return;
        }
        var apv = e.target.closest('[data-ms-approve]');
        if (apv) {
          var apid = apv.getAttribute('data-ms-approve');
          var app = B.shared.filter(function (x) { return x.id === apid; })[0];
          if (app) approvePhoto(app);
          return;
        }
        var ed = e.target.closest('[data-ms-edit]');
        if (ed) {
          var id = ed.getAttribute('data-ms-edit');
          var p = B.shared.filter(function (x) { return x.id === id; })[0];
          if (p) { closePost(); openForm('', p); }
          return;
        }
        var del = e.target.closest('[data-ms-del]');
        if (del) {
          var id2 = del.getAttribute('data-ms-del');
          var sp = B.shared.filter(function (x) { return x.id === id2; })[0];
          if (sp) removeShared(sp); else removeLocal(id2);
        }
      });
    });
    var proof = $('#liveProofBtn');
    if (proof && !proof.dataset.wired) {
      proof.dataset.wired = '1';
      proof.addEventListener('click', function (e) { e.stopPropagation(); saveProof(); });
    }
    var toBoard = $('#liveProofBoard');
    if (toBoard && !toBoard.dataset.wired) {
      toBoard.dataset.wired = '1';
      toBoard.addEventListener('click', function (e) { e.stopPropagation(); postProof(); });
    }
    if (auth()) auth().onChange(function () { render(); });
  }

  function boot() {
    load(); wire(); render();
    fetchShared();
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var f = $('#msForm'), m = $('#msModal');
      if (f && !f.hidden) closeForm_();
      else if (m && !m.hidden) closePost();
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    add: function (p) { B.posts.push(p); save(); render(); },
    /* v3.115 — 개발자 전용 창에서 사진을 승인·삭제한 뒤 사진첩 화면을 다시 받아옵니다. */
    reload: function () { return fetchShared(); },
    list: function () {
      return visible().map(function (p) {
        return { id: p.id, title: p.title, target: p.target, date: p.date, time: p.time,
          place: p.place, gear: p.gear, nick: p.nick, memo: p.memo, sample: !!p.sample,
          img: String(p.img).slice(0, 30) };
      });
    },
    count: function () { return B.posts.length; },
    used: used,
    budget: BUDGET,
    open: function (id) { openPost(id); },
    /* v3.87 — 마이페이지에서 내 사진을 눌렀을 때. 목록(최신 60장)에 없으면 그 사진만 받아 옵니다. */
    openById: function (id) {
      if (!id) return;
      var key = String(id);
      var card = B.posts.concat(B.shared).filter(function (x) { return x.id === key || x.id === 'sb-' + key || x.rid === key; })[0];
      if (card) { openPost(card.id); return; }
      if (!sbOn()) { toast('인터넷에 연결되면 사진을 엽니다.'); return; }
      sbFetch(SB.url + '/rest/v1/sky_photos?select=id,created_at,title,target,shot_date,shot_time,place,gear,nick,memo,image_path,user_id,status&id=eq.' + encodeURIComponent(key),
        { headers: sbHeaders() })
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (rows) {
          if (rows && rows[0] && rows[0].image_path) { var p = fromShared(rows[0]); B.shared.unshift(p); openPost(p.id); }
          else toast('그 사진을 찾지 못했습니다. 「내가 찍은 하늘」에서 다시 열어 주세요.');
        }).catch(function () { toast('사진을 열지 못했습니다. 잠시 뒤 다시 시도해 주세요.'); });
    },
    form: function () { openForm(''); },
    proof: proofDataUrl,
    saveProof: saveProof,
    close: closePost
  };
})();
