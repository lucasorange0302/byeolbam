/* =========================================================================
   auth.js — 🔐 패럴랙스 계정 (v3.85)
   -------------------------------------------------------------------------
   · 패럴랙스는 **읽기·관측·검색·공감은 로그인 없이** 그대로 쓸 수 있고,
     **글·댓글·사진을 남길 때만** 이메일/비밀번호 계정이 필요합니다.
   · Supabase Auth(plwiefzmfqsriohzpd) 의 Email provider 를 그대로 씁니다.
       회원가입  POST /auth/v1/signup          { email, password, data:{ nick } }
       로그인    POST /auth/v1/token?grant_type=password
       갱신      POST /auth/v1/token?grant_type=refresh_token
       로그아웃  POST /auth/v1/logout
     Confirm email 이 꺼져 있어 회원가입 응답에 바로 세션이 옵니다.
     (혹시 켜져 있으면 '이메일함에서 인증 링크를 눌러 주세요'로 안내합니다.)
   · 세션(access_token·refresh_token·만료·user)은 localStorage 에만 저장하고,
     만료 1분 전부터는 조용히 refresh 해서 게시판·사진첩 요청에 늘 유효한
     Bearer 토큰을 붙입니다. 토큰이 없으면 anon 키로 읽기만 합니다.
   · 화면: 공유 게시판·「내가 찍은 하늘」 위에 로그인 상태 배지를 붙이고,
     쓰기 동작에서 로그인이 필요하면 로그인/바로 회원가입 모달을 띄웁니다.
     로그인 뒤에는 하려던 동작(opts.then)이 그대로 이어집니다.
   ========================================================================= */
window.SkyAuth = (function () {
  'use strict';

  var SB = {
    url: 'https://plwiefzmfqsfsriohzpd.supabase.co',
    key: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsd2llZnptZnFzZnNyaW9oenBkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NzIzMDEsImV4cCI6MjExMTQ0ODMwMX0.YAIBoLDJXtyMeLP_m1EaoSkPgBakinksFDrDEL1mIJM',
    store: 'bw.auth.session.v1',
    timeout: 12000,
    pwMin: 6
  };
  /* 남현님 전용 개발자(관리자) 계정 — 이 이메일로 로그인했을 때만 관리 권한을 줍니다.
     비밀번호는 코드에 두지 않습니다(모달에서 직접 입력 · Supabase Auth 가 확인). */
  var ADMIN_EMAIL = 'lucasorange@naver.com';

  var S = {
    sess: null,          // { access_token, refresh_token, expires_at, user:{id,email,nick} }
    listeners: [],
    refreshing: null,
    booted: null,
    mode: 'login',
    pending: null,       // { resolve, then, reason }
    busy: false,
    recovery: null,      // 비밀번호 재설정 링크로 받은 임시 세션(v3.117)
    returnMode: 'login'  // 재설정 화면에서 「로그인으로 돌아가기」가 갈 곳
  };
  var SECRET = { need: 15, gap: 2000, n: 0, last: 0 };
  function isAdminEmail(e) { return String(e || '').trim().toLowerCase() === ADMIN_EMAIL; }

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function online() {
    try { return /^https?:/.test(location.protocol) && !!window.fetch; } catch (e) { return false; }
  }

  /* --------------------------------------------------------------- 저장소 */
  function readStore() {
    try {
      var raw = localStorage.getItem(SB.store);
      if (!raw) return null;
      var o = JSON.parse(raw);
      if (!o || !o.access_token || !o.user || !o.user.id) return null;
      return {
        access_token: String(o.access_token),
        refresh_token: String(o.refresh_token || ''),
        expires_at: Number(o.expires_at) || 0,
        user: {
          id: String(o.user.id),
          email: String(o.user.email || ''),
          nick: String(o.user.nick || '').slice(0, 16),
          /* v3.87 — 계정에 붙는 정보(닉네임·즐겨찾기 등)는 Supabase user_metadata 에 있습니다. */
          meta: (o.user.meta && typeof o.user.meta === 'object' && !Array.isArray(o.user.meta)) ? o.user.meta : {}
        }
      };
    } catch (e) { return null; }
  }
  function writeStore(s) {
    try {
      if (!s) localStorage.removeItem(SB.store);
      else localStorage.setItem(SB.store, JSON.stringify(s));
    } catch (e) { /* 저장이 막힌 브라우저에서는 이번 방문 동안만 로그인 상태가 유지됩니다 */ }
  }

  /* ------------------------------------------------------------- REST 통신 */
  function api(path, opts) {
    opts = opts || {};
    var h = { apikey: SB.key, 'Content-Type': 'application/json', Accept: 'application/json' };
    if (opts.headers) for (var k in opts.headers) h[k] = opts.headers[k];
    var o = { method: opts.method || 'GET', headers: h };
    if (opts.body != null) o.body = typeof opts.body === 'string' ? opts.body : JSON.stringify(opts.body);
    var send = function () { return fetch(SB.url + path, o); };
    if (!window.AbortController) return send().then(read);
    var ctrl = new AbortController();
    var t = setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout);
    o.signal = ctrl.signal;
    return fetch(SB.url + path, o).then(function (r) { clearTimeout(t); return read(r); },
      function (e) { clearTimeout(t); throw e; });
  }
  function read(r) {
    return r.text().then(function (t) {
      var j = null;
      try { j = t ? JSON.parse(t) : null; } catch (e) { j = { message: t }; }
      return { ok: r.ok, status: r.status, json: j };
    });
  }

  /* 응답 → 세션 모양으로 */
  function norm(j, fallbackEmail) {
    if (!j) return null;
    var u = j.user || null;
    if (!u && j.id && (j.email || j.phone)) u = j;
    if (!u || !u.id) return null;
    var meta = u.user_metadata || {};
    return {
      access_token: String(j.access_token || ''),
      refresh_token: String(j.refresh_token || ''),
      expires_at: Date.now() + (Number(j.expires_in) || 3600) * 1000,
      user: {
        id: String(u.id),
        email: String(u.email || fallbackEmail || ''),
        nick: String(meta.nick || meta.name || '').slice(0, 16),
        meta: meta
      }
    };
  }

  /* 응답 본문의 오류 낱말 — code·error_code 까지 함께 봅니다.
     (v3.141 — GoTrue 는 `{"code":"same_password","error_code":"same_password","msg":"…"}` 처럼
      기계용 코드와 사람용 문장을 같이 주는데, 예전에는 문장 쪽만 읽어 코드만 있는 응답을 놓쳤습니다) */
  function errRaw(r) {
    var j = (r && r.json) || {};
    return String([j.error_code, j.code, j.error_description, j.msg, j.message, j.error]
      .filter(Boolean).join(' ')).toLowerCase();
  }

  /* 재설정 링크가 만료·소진되어 새 메일이 필요한 응답인지 */
  function needNewLink(r) {
    if (!r) return false;
    if (r.status === 401 || r.status === 403) return true;
    return /session_not_found|session missing|invalid jwt|jwt expired|token.*(expired|invalid)/.test(errRaw(r));
  }

  /* Supabase 오류 문구 → 한국어 안내 */
  function errText(r) {
    var raw = errRaw(r);
    if (r && r.status === 0) return '인터넷 연결을 확인해 주세요.';
    if (/same_password|different from the old/.test(raw)) return '이전과 같은 비밀번호로는 바꿀 수 없습니다. 다른 새 비밀번호를 적어 주세요.';
    if (/session_not_found|session missing|invalid jwt|jwt expired|token.*(expired|invalid)/.test(raw)) return '재설정 링크가 만료되었거나 이미 사용되었습니다. 「메일 다시 받기」로 새 링크를 받아 주세요.';
    if (/already registered|already been registered|user already exists/.test(raw)) return '이미 가입된 이메일입니다. 「로그인」 탭에서 들어와 주세요.';
    if (/invalid login credentials|invalid_grant|invalid credentials/.test(raw)) return '이메일 또는 비밀번호가 맞지 않습니다.';
    if (/email not confirmed/.test(raw)) return '이메일 인증이 아직 끝나지 않았습니다. 메일함의 인증 링크를 먼저 눌러 주세요.';
    if (/email address .*invalid|invalid email|unable to validate email/.test(raw)) return '이메일 주소 형식이 올바르지 않습니다.';
    if (/password should be at least|password is too short|weak.?password/.test(raw)) return '비밀번호는 ' + SB.pwMin + '자 이상으로 정해 주세요.';
    if (/signups? not allowed|signup is disabled|email signups are disabled/.test(raw)) return '지금은 이메일 회원가입이 잠겨 있습니다. 잠시 뒤 다시 시도해 주세요.';
    if (/rate limit|too many requests|over_email_send_rate_limit|for security purposes/.test(raw)) return '요청이 너무 잦습니다. 잠시(1분) 뒤 다시 시도해 주세요.';
    if (/captcha/.test(raw)) return '잠시 뒤 다시 시도해 주세요. (보안 확인이 필요합니다)';
    return '지금 처리하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.';
  }

  /* --------------------------------------------------------------- 세션 */
  function emit() {
    var list = S.listeners.slice();
    for (var i = 0; i < list.length; i++) { try { list[i](user()); } catch (e) { } }
  }
  function setSession(s) {
    S.sess = s;
    writeStore(s);
    paint();
    emit();
  }
  function clearSession() {
    S.sess = null;
    writeStore(null);
    paint();
    emit();
  }

  function refresh() {
    if (S.refreshing) return S.refreshing;
    var s = S.sess;
    if (!s || !s.refresh_token) return Promise.resolve(null);
    S.refreshing = api('/auth/v1/token?grant_type=refresh_token', {
      method: 'POST', body: { refresh_token: s.refresh_token }
    }).then(function (r) {
      if (!r.ok) throw new Error('refresh ' + r.status);
      var n = norm(r.json, s.user.email);
      if (!n || !n.access_token) throw new Error('refresh empty');
      if (!n.user.nick) n.user.nick = s.user.nick;
      setSession(n);
      return n;
    }).catch(function () {
      clearSession();
      return null;
    }).then(function (x) { S.refreshing = null; return x; });
    return S.refreshing;
  }

  /* 앱을 열 때: 저장된 세션을 읽고, 만료가 가까우면 미리 갱신합니다. */
  function boot() {
    if (S.booted) return S.booted;
    S.sess = readStore();
    S.booted = Promise.resolve().then(function () {
      if (!S.sess) return null;
      if (S.sess.refresh_token && S.sess.expires_at - Date.now() < 120000) return refresh();
      return S.sess;
    }).then(function () {
      paint();
      if (S.sess) emit();
      return S.sess;
    });
    return S.booted;
  }

  function user() { return (S.sess && S.sess.user) ? S.sess.user : null; }
  function isIn() { return !!user(); }
  function isAdmin() { var u = user(); return !!(u && isAdminEmail(u.email)); }
  function nick() { var u = user(); return u ? (u.nick || String(u.email || '').split('@')[0] || '회원') : ''; }

  /* 쓰기 요청에 붙일 토큰 — 만료가 가까우면 갱신해서 돌려줍니다. */
  function token() {
    return boot().then(function () {
      var s = S.sess;
      if (!s || !s.access_token) return SB.key;
      if (s.expires_at - Date.now() > 60000) return s.access_token;
      if (!s.refresh_token) return s.access_token;
      return refresh().then(function (n) { return (n && n.access_token) ? n.access_token : SB.key; });
    });
  }

  /* --------------------------------------------------------------- 가입/로그인 */
  function signUp(email, pw, nk) {
    return api('/auth/v1/signup', {
      method: 'POST',
      body: { email: email, password: pw, data: { nick: nk || '' } }
    }).then(function (r) {
      if (!r.ok) throw new Error(errText(r));
      var s = norm(r.json, email);
      if (!s || !s.access_token) return { needConfirm: true };
      if (!s.user.nick) s.user.nick = nk || '';
      setSession(s);
      return { needConfirm: false, user: s.user };
    });
  }

  function signIn(email, pw) {
    return api('/auth/v1/token?grant_type=password', {
      method: 'POST', body: { email: email, password: pw }
    }).then(function (r) {
      if (!r.ok) throw new Error(errText(r));
      var s = norm(r.json, email);
      if (!s || !s.access_token) throw new Error('로그인 정보를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
      setSession(s);
      return s.user;
    });
  }

  function signOut() {
    var s = S.sess;
    var done = function () { clearSession(); };
    if (!s || !s.access_token || !online()) { done(); return Promise.resolve(true); }
    return api('/auth/v1/logout', {
      method: 'POST', headers: { Authorization: 'Bearer ' + s.access_token }, body: {}
    }).then(done, done).then(function () { return true; });
  }

  /* ------------------------------------------------------- 계정 정보 바꾸기
     v3.87 — 닉네임·즐겨찾기처럼 **계정에 붙어 다니는 정보**는 Supabase Auth 의
     user_metadata 에 둡니다. PUT /auth/v1/user { data:{...} } 는 기존 metadata 에
     넘긴 키만 덮어쓰므로(병합), 닉네임을 바꿔도 즐겨찾기는 그대로 남습니다.
     성공하면 이 기기의 저장 세션(bw.auth.session.v1)도 바로 맞춰, 새로고침 없이
     화면·다른 기기(다음 로그인)에서 같은 값이 보이게 합니다. */
  function updateProfile(data) {
    var s = S.sess;
    if (!s || !s.access_token) return Promise.reject(new Error('로그인하면 계정에 저장할 수 있습니다.'));
    if (!online()) return Promise.reject(new Error('인터넷에 연결되면 저장할 수 있습니다.'));
    var send = function () {
      return api('/auth/v1/user', {
        method: 'PUT',
        headers: { Authorization: 'Bearer ' + S.sess.access_token },
        body: { data: data || {} }
      });
    };
    var ready = (s.expires_at - Date.now() < 60000 && s.refresh_token) ? refresh() : Promise.resolve(s);
    return ready.then(send).then(function (r) {
      if (r.status === 401 && S.sess && S.sess.refresh_token) {
        return refresh().then(function (n) { return n ? send() : r; });
      }
      return r;
    }).then(function (r) {
      if (!r.ok) throw new Error(errText(r));
      var server = (r.json && r.json.user_metadata) || {};
      var u = S.sess.user;
      var merged = {};
      var k;
      for (k in (u.meta || {})) merged[k] = u.meta[k];
      for (k in server) merged[k] = server[k];
      for (k in (data || {})) merged[k] = data[k];   /* 응답에 빠진 키도 반영 */
      u.meta = merged;
      if (merged.nick) u.nick = String(merged.nick).slice(0, 16);
      writeStore(S.sess);
      paint();
      emit();
      return u;
    });
  }

  function meta() { var u = user(); return (u && u.meta && typeof u.meta === 'object') ? u.meta : {}; }

  /* ------------------------------------------------------------- 로그인 배지 */
  var BARS = [['board', '.bd-bar'], ['mysky', '.ms-bar']];

  function paint() {
    for (var i = 0; i < BARS.length; i++) {
      var sec = document.getElementById(BARS[i][0]);
      if (!sec) continue;
      var bar = $(BARS[i][1], sec);
      if (!bar || !bar.parentNode) continue;
      var el = sec.querySelector('.au-bar');
      if (!el) {
        el = document.createElement('div');
        el.className = 'au-bar';
        el.setAttribute('data-au-bar', BARS[i][0]);
        bar.parentNode.insertBefore(el, bar);
      }
      var u = user();
      var adm = isAdmin();
      var html = u
        ? '<span class="au-who">👤 <b>' + esc(nick()) + '</b><span class="au-mail">' + esc(u.email || '') + '</span></span>' +
          (adm ? '<span class="au-adm">🛡️ 개발자</span>' : '') +
          '<button class="mini-btn au-out" type="button" data-au-out="1">로그아웃</button>'
        : '<span class="au-who au-guest">👤 로그인 없이 읽기·관측·검색은 그대로 쓸 수 있어요</span>' +
          '<button class="mini-btn au-in" type="button" data-au-in="1">로그인 · 회원가입</button>';
      if (el.innerHTML !== html) el.innerHTML = html;
      el.classList.toggle('is-in', !!u);
    }
    paintMoreAccount();
    paintAdminFlag();
  }

  /* ☰ 더보기 안 「내 계정」 — 로그인 전에는 로그인/회원가입, 로그인 뒤에는
     닉네임·이메일·역할과 로그아웃을 그 자리에서 보여 줍니다(v3.87). */
  function paintMoreAccount() {
    var box = document.getElementById('moreAccount');
    if (!box) return;
    var u = user(), adm = isAdmin();
    var html;
    if (!u) {
      html = '<p class="ma-guest">로그인 없이도 읽기·관측·검색은 그대로입니다.</p>' +
        '<button class="mini-btn ma-in" type="button" data-au-in="1">로그인 · 회원가입</button>';
    } else {
      html = '<div class="ma-who"><b>' + esc(nick()) + '</b>' +
        (adm ? '<span class="au-adm">🛡️ 개발자</span>' : '') +
        '<span class="ma-mail">' + esc(u.email || '') + '</span></div>' +
        '<button class="mini-btn" type="button" data-au-out="1">로그아웃</button>';
    }
    if (box.innerHTML !== html) box.innerHTML = html;
    box.classList.toggle('is-in', !!u);
    var note = document.getElementById('moreAccountNote');
    if (note) note.textContent = u ? (nick() + ' · 내 정보 관리') : '로그인 / 내 정보 관리';
  }

  /* 상단(브랜드 옆)에만 보이는 개발자 배지 */
  function paintAdminFlag() {
    var brand = document.querySelector('.site-header .brand');
    var old = document.getElementById('auAdminFlag');
    if (!brand) { if (old) old.remove(); return; }
    if (isAdmin()) {
      if (!old) {
        old = document.createElement('span');
        old.id = 'auAdminFlag';
        old.className = 'au-admin-flag';
        old.textContent = '🛡️ 개발자';
        brand.parentNode.insertBefore(old, brand.nextSibling);
      }
    } else if (old) old.remove();
  }

  /* ------------------------------------------------------------- 로그인 모달 */
  /* v3.117 — 비밀번호 칸 오른쪽 눈 모양 버튼. 누르면 작성 중인 비밀번호가 보이고,
     다시 누르면 가려집니다. 탭을 바꾸거나 창을 다시 열면 늘 가림 상태로 돌아갑니다. */
  var EYE_ON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1.9 12S5.5 5.7 12 5.7 22.1 12 22.1 12 18.5 18.3 12 18.3 1.9 12 1.9 12z"></path><circle cx="12" cy="12" r="3.1"></circle></svg>';
  var EYE_OFF = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1.9 12S5.5 5.7 12 5.7c1.4 0 2.8.3 4 .9"></path><path d="M20 9.3c1.2.8 2.1 1.8 2.1 2.7 0 0-3.6 6.3-10.1 6.3-1.3 0-2.6-.3-3.8-.8"></path><path d="M9.9 9.9a3.1 3.1 0 0 0 4.2 4.2"></path><path d="M3 3l18 18"></path></svg>';

  function pwInput() { return document.getElementById('auPw'); }
  function pwToggle() { return document.getElementById('auPwToggle'); }

  /* inputId·btnId 를 주지 않으면 로그인 창의 #auPw / #auPwToggle 을 씁니다.
     새 비밀번호 설정 창은 #auNewPw / #auNewPwToggle 로 같은 함수를 다시 씁니다. */
  function setPwVisible(show, inpId, btnId) {
    var inp = document.getElementById(inpId || 'auPw');
    var btn = document.getElementById(btnId || 'auPwToggle');
    var on = show === true;
    if (inp) inp.setAttribute('type', on ? 'text' : 'password');
    if (btn) {
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.setAttribute('aria-label', on ? '비밀번호 숨기기' : '비밀번호 보기');
      btn.setAttribute('title', on ? '비밀번호 숨기기' : '비밀번호 보기');
      btn.innerHTML = on ? EYE_OFF : EYE_ON;
    }
    return on;
  }

  function togglePw(btn) {
    btn = btn || pwToggle();
    if (!btn) return;
    var inp = document.getElementById(btn.getAttribute('data-pw-toggle') || 'auPw');
    if (!inp) return;
    var on = inp.getAttribute('type') !== 'text';
    var s = 0, e = 0, focused = false;
    try {
      focused = document.activeElement === inp;
      s = inp.selectionStart == null ? inp.value.length : inp.selectionStart;
      e = inp.selectionEnd == null ? inp.value.length : inp.selectionEnd;
    } catch (err) { s = e = inp.value.length; }
    setPwVisible(on, inp.id, btn.id);
    /* 커서 위치를 그대로 두고 이어서 칠 수 있게 합니다. */
    if (focused) {
      try { inp.focus(); inp.setSelectionRange(s, e); } catch (err2) { }
    }
  }

  /* ------------------------------------------------- 비밀번호 재설정 (v3.117)
     「비밀번호를 잊으셨나요?」 → POST /auth/v1/recover 로 재설정 메일.
     메일 링크로 돌아오면(#access_token…&type=recovery · ?code… · ?token_hash…)
     주소창의 토큰을 곧바로 지우고 「새 비밀번호 설정」 창을 띄웁니다.
     PUT /auth/v1/user { password } 로 바꾼 뒤 그 세션으로 바로 로그인시킵니다. */
  var RECOVER_MSG = '입력하신 이메일로 비밀번호 재설정 링크를 보냈습니다. 메일함(스팸함 포함)에서 링크를 눌러 새 비밀번호를 설정해 주세요.';

  function pvParam(qs) {
    var o = {};
    if (!qs) return o;
    try {
      new URLSearchParams(qs).forEach(function (v, k) { o[k] = v; });
    } catch (e) {
      var parts = String(qs).split('&');
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split('=');
        if (!kv[0]) continue;
        try { o[decodeURIComponent(kv[0])] = decodeURIComponent(String(kv[1] || '').replace(/\+/g, ' ')); } catch (e2) { }
      }
    }
    return o;
  }

  function redirectTo() {
    try { return location.origin + location.pathname; } catch (e) { return ''; }
  }

  /* Supabase(supabase-js) 기본값과 같은 implicit 방식 — code_challenge 없이 보내면
     메일 링크가 #access_token=…&type=recovery 로 돌아옵니다. 어느 브라우저에서 열어도 됩니다.
     (PKCE ?code= 링크가 오면 아래 captureRecovery 가 이 브라우저에 남은 verifier 로 교환합니다.) */
  function requestRecovery(email) {
    var to = redirectTo();
    var q = to ? '?redirect_to=' + encodeURIComponent(to) : '';
    return api('/auth/v1/recover' + q, { method: 'POST', body: { email: email } });
  }

  /* 주소창에서 토큰·코드를 즉시 지웁니다(뒤로 가기 기록에도 남기지 않음). */
  function cleanAuthUrl() {
    try {
      var sp = new URLSearchParams(location.search);
      ['code', 'access_token', 'refresh_token', 'token_hash', 'type', 'error', 'error_code', 'error_description']
        .forEach(function (k) { sp.delete(k); });
      var qs = sp.toString();
      history.replaceState(null, '', location.pathname + (qs ? '?' + qs : ''));
    } catch (e) {
      try { history.replaceState(null, '', location.pathname); } catch (e2) { }
    }
  }

  function userFrom(j, fallbackEmail) {
    if (!j || !j.id) return null;
    var meta = j.user_metadata || {};
    return {
      id: String(j.id),
      email: String(j.email || fallbackEmail || ''),
      nick: String(meta.nick || meta.name || '').slice(0, 16),
      meta: meta
    };
  }

  function paintRecMail() {
    var el = document.getElementById('auRecMail');
    if (!el) return;
    var m = (S.recovery && S.recovery.user && S.recovery.user.email) || '';
    el.textContent = m;
    el.hidden = !m;
  }

  function tplReset(email) {
    return '<div class="bd-bg" data-au-close="1"></div>' +
      '<div class="bd-card au-card" role="dialog" aria-modal="true" aria-labelledby="auTitle">' +
      '  <button class="bd-x" type="button" data-au-close="1" aria-label="닫기">×</button>' +
      '  <p class="au-eyebrow">🔐 비밀번호 재설정</p>' +
      '  <h3 class="au-title" id="auTitle">비밀번호를 잊으셨나요?</h3>' +
      '  <p class="au-sub">가입한 이메일을 적어 주시면 <b>새 비밀번호를 정할 수 있는 링크</b>를 보내 드립니다.</p>' +
      '  <label class="field"><span class="field-label">이메일</span>' +
      '    <input type="email" id="auEmail" inputmode="email" autocomplete="email" maxlength="120" placeholder="example@email.com" value="' + esc(email || '') + '"></label>' +
      '  <p class="au-ok" id="auOk" role="status" hidden></p>' +
      '  <p class="au-err" id="auErr" role="alert" hidden></p>' +
      '  <div class="bd-form-acts">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="auResetSend">재설정 메일 보내기</button>' +
      '    <button class="mini-btn" type="button" id="auResetBack">로그인으로 돌아가기</button>' +
      '  </div>' +
      '  <p class="au-foot">메일이 오지 않으면 스팸함을 확인해 주세요. 가입되지 않은 주소에도 같은 안내가 나옵니다 — 어떤 이메일이 가입됐는지 알려 주지 않기 위해서입니다.</p>' +
      '</div>';
  }

  function tplSetPw() {
    var mail = (S.recovery && S.recovery.user && S.recovery.user.email) || '';
    return '<div class="bd-bg" data-au-close="1"></div>' +
      '<div class="bd-card au-card" role="dialog" aria-modal="true" aria-labelledby="auTitle">' +
      '  <button class="bd-x" type="button" data-au-close="1" aria-label="닫기">×</button>' +
      '  <p class="au-eyebrow">🔐 계정 복구</p>' +
      '  <h3 class="au-title" id="auTitle">새 비밀번호를 정해 주세요</h3>' +
      '  <p class="au-sub">메일의 링크로 들어오셨습니다. 새 비밀번호를 정하면 바로 로그인됩니다.' +
      /* v3.141 — 이메일은 늘 다음 줄에 굵게. `#access_token` 복구 경로에서는 모달을 열 때
         S.recovery.user 가 아직 비어 있어, 예전에는 <span> 으로 그린 뒤 paintRecMail 이 글자만 채워
         「로그인됩니다.mangoyellow12@naver.com」처럼 붙어 보였습니다. */
      '<br><b id="auRecMail"' + (mail ? '' : ' hidden') + '>' + esc(mail) + '</b></p>' +
      '  <div class="field au-pw-field"><label class="field-label" for="auNewPw">새 비밀번호</label>' +
      '    <span class="au-pw-wrap"><input type="password" id="auNewPw" autocomplete="new-password" maxlength="72" placeholder="6자 이상">' +
      '    <button type="button" class="au-pw-toggle" id="auNewPwToggle" data-pw-toggle="auNewPw" aria-label="비밀번호 보기" aria-pressed="false" title="비밀번호 보기">' + EYE_ON + '</button></span></div>' +
      '  <div class="field au-pw-field"><label class="field-label" for="auNewPw2">새 비밀번호 확인</label>' +
      '    <span class="au-pw-wrap"><input type="password" id="auNewPw2" autocomplete="new-password" maxlength="72" placeholder="한 번 더 적어 주세요">' +
      '    <button type="button" class="au-pw-toggle" id="auNewPw2Toggle" data-pw-toggle="auNewPw2" aria-label="비밀번호 보기" aria-pressed="false" title="비밀번호 보기">' + EYE_ON + '</button></span></div>' +
      '  <p class="au-err" id="auErr" role="alert" hidden></p>' +
      '  <div class="bd-form-acts">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="auPwSave">비밀번호 변경하기</button>' +
      '    <button class="mini-btn" type="button" id="auPwAgain" hidden>메일 다시 받기</button>' +
      '    <button class="mini-btn" type="button" data-au-close="1">나중에</button>' +
      '  </div>' +
      '  <p class="au-foot">바꾸면 이 기기에서는 바로 로그인된 상태가 됩니다. 다른 기기에서는 새 비밀번호로 다시 로그인해 주세요.</p>' +
      '</div>';
  }

  function openPanel(html, focusId) {
    boot();
    var d = ensureEl();
    d.innerHTML = html;
    d.hidden = false;
    document.body.classList.add('au-open');
    if (window.SkyHist) SkyHist.open('authModal', close);
    setTimeout(function () {
      var e = focusId ? document.getElementById(focusId) : null;
      if (e) { try { e.focus(); } catch (err) { } }
    }, 70);
  }

  function openReset(msg, email) {
    S.returnMode = (S.mode === 'admin') ? 'admin' : 'login';
    S.mode = 'reset';
    openPanel(tplReset(email || ''), 'auEmail');
    if (msg) fail(msg);
  }

  function openSetPw() {
    S.mode = 'setpw';
    openPanel(tplSetPw(), 'auNewPw');
  }

  function submitReset() {
    if (S.busy) return;
    var email = String(($('#auEmail') || {}).value || '').trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) { fail('이메일 주소를 정확히 적어 주세요.'); return; }
    if (!online()) { fail('인터넷에 연결되면 보낼 수 있습니다.'); return; }
    var btn = $('#auResetSend');
    var label = btn ? btn.textContent : '';
    S.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = '보내는 중…'; }
    fail('');
    var ok = document.getElementById('auOk');
    if (ok) { ok.hidden = true; ok.textContent = ''; }
    requestRecovery(email).then(function (r) {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      /* 가입되지 않은 주소(404·422)도 같은 안내 — 어떤 이메일이 가입됐는지 알려 주지 않습니다. */
      if (!r.ok && ![404, 422].includes(r.status)) { fail(errText(r)); return; }
      if (btn) btn.disabled = true;
      if (ok) { ok.hidden = false; ok.textContent = RECOVER_MSG; }
    }, function () {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      fail('인터넷 연결을 확인한 뒤 다시 시도해 주세요.');
    });
  }

  function submitNewPw() {
    if (S.busy) return;
    var rec = S.recovery;
    var p1 = String(($('#auNewPw') || {}).value || '');
    var p2 = String(($('#auNewPw2') || {}).value || '');
    if (!rec || !rec.access_token) { fail('재설정 링크로 다시 들어와 주세요.'); return; }
    if (p1.length < SB.pwMin) { fail('비밀번호는 ' + SB.pwMin + '자 이상으로 정해 주세요.'); return; }
    if (p1 !== p2) { fail('두 칸에 적은 비밀번호가 같지 않습니다. 다시 확인해 주세요.'); return; }
    if (!online()) { fail('인터넷에 연결되면 바꿀 수 있습니다.'); return; }
    var btn = $('#auPwSave');
    var label = btn ? btn.textContent : '';
    S.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = '바꾸는 중…'; }
    fail('');
    api('/auth/v1/user', {
      method: 'PUT',
      headers: { Authorization: 'Bearer ' + rec.access_token },
      body: { password: p1 }
    }).then(function (r) {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      if (!r.ok) {
        var again = document.getElementById('auPwAgain');
        if (needNewLink(r)) {
          fail(errText(r));
          if (again) again.hidden = false;
        } else fail(errText(r));
        return;
      }
      var u = userFrom(r.json, (rec.user && rec.user.email) || '') || rec.user;
      S.recovery = null;
      if (u) setSession({ access_token: rec.access_token, refresh_token: rec.refresh_token || '', expires_at: rec.expires_at, user: u });
      close();
      toast(u ? '비밀번호를 바꿨습니다. ' + (nick() || '회원') + '님, 바로 로그인된 상태입니다.' : '비밀번호를 바꿨습니다. 새 비밀번호로 로그인해 주세요.');
      if (!u) open('login', '새 비밀번호로 로그인해 주세요.');
    }, function () {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      fail('인터넷 연결을 확인한 뒤 다시 시도해 주세요.');
    });
  }

  /* 메일 링크로 돌아왔을 때 — 주소의 복구 토큰을 읽습니다. */
  function captureRecovery() {
    var h = pvParam(String(location.hash || '').replace(/^#\/?/, ''));
    var q = pvParam(String(location.search || '').replace(/^\?/, ''));
    var type = h.type || q.type || '';
    var tok = h.access_token || q.access_token || '';
    var code = q.code || h.code || '';
    var th = q.token_hash || h.token_hash || '';
    var errDesc = h.error_description || h.error || q.error_description || q.error || '';
    var looks = !!(tok || code || th || (errDesc && /recovery|expired|invalid|otp/i.test(String(type) + ' ' + errDesc)));
    if (!looks) return false;
    /* 민감한 토큰은 화면을 그리기 전에 주소창에서 먼저 지웁니다. */
    cleanAuthUrl();

    if (errDesc) {
      openReset('재설정 링크가 만료되었거나 이미 사용되었습니다. 아래에 이메일을 적어 다시 받아 주세요.');
      return true;
    }
    if (type && type !== 'recovery' && tok) return true;   /* 가입 확인 등 다른 링크 — 주소만 정리 */

    if (tok) {
      var sess = {
        access_token: tok, refresh_token: h.refresh_token || q.refresh_token || '',
        expires_at: Date.now() + (Number(h.expires_in || q.expires_in) || 3600) * 1000, user: null
      };
      S.recovery = sess;
      openSetPw();
      api('/auth/v1/user', { headers: { Authorization: 'Bearer ' + tok } }).then(function (r) {
        if (!r.ok) return;
        var u = userFrom(r.json, '');
        if (!u) return;
        sess.user = u;
        paintRecMail();
      }, function () { });
      return true;
    }
    if (th) {
      api('/auth/v1/verify', { method: 'POST', body: { type: 'recovery', token: th } }).then(function (r) {
        var s = r.ok ? norm(r.json, '') : null;
        if (!s || !s.access_token) { openReset('이 링크는 이미 사용되었거나 만료되었습니다. 아래에서 다시 받아 주세요.'); return; }
        S.recovery = s;
        openSetPw();
      }, function () { openReset('링크를 확인하지 못했습니다. 잠시 뒤 다시 시도해 주세요.'); });
      return true;
    }
    if (code) {
      var ver = '';
      try { ver = localStorage.getItem('bw.auth.pkce.v1') || ''; } catch (e) { }
      if (!ver) { openReset('이 링크는 이 브라우저에서 열 수 없습니다. 아래에서 재설정 메일을 다시 받아 주세요.'); return true; }
      api('/auth/v1/token?grant_type=pkce', { method: 'POST', body: { auth_code: code, code_verifier: ver } }).then(function (r) {
        var s = r.ok ? norm(r.json, '') : null;
        if (!s || !s.access_token) { openReset('링크가 만료되었거나 이미 사용되었습니다. 다시 받아 주세요.'); return; }
        try { localStorage.removeItem('bw.auth.pkce.v1'); } catch (e) { }
        S.recovery = s;
        openSetPw();
      }, function () { openReset('링크를 확인하지 못했습니다. 잠시 뒤 다시 시도해 주세요.'); });
      return true;
    }
    return true;
  }

  function tpl(mode, reason) {
    var admin = mode === 'admin';
    var login = mode !== 'signup';
    return '<div class="bd-bg" data-au-close="1"></div>' +
      '<div class="bd-card au-card' + (admin ? ' au-admin-card' : '') + '" role="dialog" aria-modal="true" aria-labelledby="auTitle">' +
      '  <button class="bd-x" type="button" data-au-close="1" aria-label="닫기">×</button>' +
      '  <p class="au-eyebrow">' + (admin ? '🛡️ 관리자 전용' : '🔐 패럴랙스 계정') + '</p>' +
      '  <h3 class="au-title" id="auTitle">' + (admin ? '🛡️ 개발자 로그인' : (login ? '로그인' : '이메일로 바로 가입합니다')) + '</h3>' +
      '  <p class="au-sub">' + (reason ? esc(reason) + '<br>' : '') +
      (admin
        ? '  패럴랙스를 만든 사람만 들어오는 자리입니다. 개발자 계정으로 로그인하면 <b>다른 사람의 글·댓글·사진도</b> 관리할 수 있습니다.'
        : '  읽기·관측·검색·공감은 로그인 없이 그대로 쓸 수 있어요. <b>글·댓글·사진을 남길 때만</b> 계정이 필요합니다.') + '</p>' +
      (admin ? '' :
        '  <div class="au-tabs" role="tablist" aria-label="로그인 또는 회원가입">' +
        '    <button class="au-tab' + (login ? ' is-active' : '') + '" type="button" role="tab" aria-selected="' + login + '" data-au-tab="login">로그인</button>' +
        '    <button class="au-tab' + (login ? '' : ' is-active') + '" type="button" role="tab" aria-selected="' + (!login) + '" data-au-tab="signup">바로 회원가입</button>' +
        '  </div>') +
      '  <label class="field"><span class="field-label">이메일</span>' +
      '    <input type="email" id="auEmail" inputmode="email" autocomplete="email" maxlength="120" placeholder="' + (admin ? ADMIN_EMAIL : 'example@email.com') + '" value="' + (admin ? ADMIN_EMAIL : '') + '"></label>' +
      '  <div class="field au-pw-field"><label class="field-label" for="auPw">비밀번호</label>' +
      '    <span class="au-pw-wrap"><input type="password" id="auPw" autocomplete="' + (login ? 'current-password' : 'new-password') + '" maxlength="72" placeholder="' + (login ? '비밀번호' : '6자 이상') + '">' +
      '    <button type="button" class="au-pw-toggle" id="auPwToggle" data-pw-toggle="auPw" aria-label="비밀번호 보기" aria-pressed="false" title="비밀번호 보기">' + EYE_ON + '</button></span></div>' +
      (login ? '  <p class="au-aux"><button class="link-btn" type="button" id="auForgot">비밀번호를 잊으셨나요?</button></p>' : '') +
      '  <label class="field au-nick-field"' + ((login || admin) ? ' hidden' : '') + '><span class="field-label">닉네임 <em>게시판에 보일 이름</em></span>' +
      '    <input type="text" id="auNick" maxlength="16" autocomplete="nickname" placeholder="예: 별보는중학생"></label>' +
      '  <p class="au-err" id="auErr" role="alert" hidden></p>' +
      '  <div class="bd-form-acts">' +
      '    <button class="btn btn-primary btn-sm" type="button" id="auSubmit">' + (admin ? '개발자 로그인' : (login ? '로그인' : '가입하고 시작하기')) + '</button>' +
      (admin ? '    <button class="mini-btn" type="button" id="auJoin">처음이면 가입</button>' : '') +
      '    <button class="mini-btn" type="button" data-au-close="1">나중에</button>' +
      '  </div>' +
      '  <p class="au-foot">' + (admin
        ? '비밀번호는 코드에 저장하지 않습니다. Supabase Auth 가 직접 확인합니다.'
        : '비밀번호는 Supabase에 암호화해 보관하며 패럴랙스는 볼 수 없습니다. 이메일은 닉네임과 함께 게시판에 표시되지 않습니다.') + '</p>' +
      '</div>';
  }

  function ensureEl() {
    var d = document.getElementById('authModal');
    if (d) return d;
    d = document.createElement('div');
    d.className = 'bd-modal au-modal';
    d.id = 'authModal';
    d.hidden = true;
    document.body.appendChild(d);
    d.addEventListener('click', function (e) {
      var tg = e.target.closest('[data-pw-toggle]');
      if (tg) { togglePw(tg); return; }
      if (e.target.closest('#auForgot')) { openReset('', String((($('#auEmail') || {}).value) || '').trim()); return; }
      if (e.target.closest('#auResetSend')) { submitReset(); return; }
      if (e.target.closest('#auResetBack')) { open(S.returnMode === 'admin' ? 'admin' : 'login', ''); return; }
      if (e.target.closest('#auPwSave')) { submitNewPw(); return; }
      if (e.target.closest('#auPwAgain')) { openReset('', (S.recovery && S.recovery.user && S.recovery.user.email) || ''); return; }
      if (e.target.closest('[data-au-close]')) { close(); return; }
      var tab = e.target.closest('[data-au-tab]');
      if (tab) { switchTab(tab.getAttribute('data-au-tab')); return; }
      if (e.target.closest('#auJoin')) { submit(true); return; }
      if (e.target.closest('#auSubmit')) { submit(false); return; }
    });
    d.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter') return;
      var id = e.target.id;
      if (id === 'auNewPw' || id === 'auNewPw2') { e.preventDefault(); submitNewPw(); return; }
      if (S.mode === 'reset' && id === 'auEmail') { e.preventDefault(); submitReset(); return; }
      if (id === 'auEmail' || id === 'auPw' || id === 'auNick') {
        e.preventDefault();
        submit(false);
      }
    });
    return d;
  }

  function open(mode, reason) {
    boot();
    var d = ensureEl();
    S.mode = mode === 'signup' ? 'signup' : (mode === 'admin' ? 'admin' : 'login');
    d.innerHTML = tpl(S.mode, reason || '');
    d.hidden = false;
    document.body.classList.add('au-open');
    /* v3.88 — 뒤로 가기 한 번에 로그인 창이 닫힙니다. */
    if (window.SkyHist) SkyHist.open('authModal', close);
    setTimeout(function () {
      var e = $('#auEmail');
      if (e) { try { e.focus(); } catch (err) { } }
      if (S.mode === 'admin') { var p = $('#auPw'); if (p && !p.value) { try { p.focus(); } catch (err2) { } } }
    }, 70);
  }

  function close(fromHistory) {
    var d = document.getElementById('authModal');
    if (d) { d.hidden = true; d.innerHTML = ''; }
    document.body.classList.remove('au-open');
    if (S.pending) { var p = S.pending; S.pending = null; p.resolve(null); }
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('authModal');
  }

  function switchTab(mode) {
    var d = document.getElementById('authModal');
    if (!d) return;
    var toSignup = mode === 'signup';
    S.mode = toSignup ? 'signup' : 'login';
    var tabs = d.querySelectorAll('[data-au-tab]');
    for (var i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute('data-au-tab') === S.mode;
      tabs[i].classList.toggle('is-active', on);
      tabs[i].setAttribute('aria-selected', on ? 'true' : 'false');
    }
    var title = $('#auTitle', d);
    if (title) title.textContent = toSignup ? '이메일로 바로 가입합니다' : '글을 쓰려면 로그인이 필요합니다';
    var nf = d.querySelector('.au-nick-field');
    if (nf) nf.hidden = !toSignup;
    var sub = $('#auSubmit', d);
    if (sub) sub.textContent = toSignup ? '가입하고 시작하기' : '로그인';
    var pw = $('#auPw', d);
    if (pw) { pw.setAttribute('autocomplete', toSignup ? 'new-password' : 'current-password'); pw.placeholder = toSignup ? '6자 이상' : '비밀번호'; }
    /* 탭을 바꾸면 다시 가림 상태로 — 방금 적은 비밀번호가 화면에 남지 않게 합니다. */
    setPwVisible(false);
    fail('');
  }

  function fail(msg) {
    var e = $('#auErr');
    if (!e) return;
    if (!msg) { e.hidden = true; e.textContent = ''; return; }
    e.hidden = false;
    e.textContent = msg;
  }

  function submit(asSignup) {
    if (S.busy) return;
    var admin = S.mode === 'admin';
    var email = String(($('#auEmail') || {}).value || '').trim();
    var pw = String(($('#auPw') || {}).value || '');
    var nk = String(($('#auNick') || {}).value || '').trim().slice(0, 16);
    if (admin && !isAdminEmail(email)) { fail('개발자 계정(' + ADMIN_EMAIL + ')으로 로그인해 주세요.'); return; }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) { fail('이메일 주소를 정확히 적어 주세요.'); return; }
    if (pw.length < SB.pwMin) { fail('비밀번호는 ' + SB.pwMin + '자 이상으로 정해 주세요.'); return; }
    if (!online()) { fail('인터넷에 연결되면 로그인할 수 있습니다.'); return; }

    var signup = asSignup === true ? true : (S.mode === 'signup');
    var btn = $('#auSubmit');
    var label = btn ? btn.textContent : '';
    S.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = signup ? '가입하는 중…' : '로그인하는 중…'; }
    fail('');

    var job = signup ? signUp(email, pw, nk || (admin ? '개발자' : '')) : signIn(email, pw);
    job.then(function (res) {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      if (res && res.needConfirm) {
        fail('가입은 접수됐지만 이메일 인증이 필요합니다. 메일함의 인증 링크를 누른 뒤 「로그인」해 주세요.');
        switchTab('login');
        return;
      }
      var u = user();
      if (admin && !isAdminEmail(u && u.email)) {
        /* 개발자 계정이 아니면 그 세션을 그대로 두지 않고 되돌립니다. */
        signOut();
        fail('이 계정은 개발자 권한이 없습니다. ' + ADMIN_EMAIL + ' 계정으로 로그인해 주세요.');
        return;
      }
      var d = document.getElementById('authModal');
      if (d) { d.hidden = true; d.innerHTML = ''; }
      document.body.classList.remove('au-open');
      toast(admin
        ? '🛡️ 개발자 모드로 들어왔습니다. 이제 모든 글·댓글·사진을 관리할 수 있어요.'
        : (nick() || '회원') + '님, 반갑습니다! 이제 글·댓글·사진을 남길 수 있어요.');
      var p = S.pending;
      S.pending = null;
      if (p) {
        p.resolve(u);
        if (p.then) { try { p.then(u); } catch (e) { } }
      }
    }).catch(function (e) {
      S.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = label; }
      fail(String((e && e.message) || '지금 처리하지 못했습니다. 잠시 뒤 다시 시도해 주세요.'));
    });
  }

  /* 쓰기 동작 앞에서 부르는 문 — 이미 로그인했으면 그대로 통과합니다. */
  function requireLogin(opts) {
    opts = opts || {};
    return boot().then(function () {
      if (user()) {
        if (opts.then) { try { opts.then(user()); } catch (e) { } }
        return user();
      }
      return new Promise(function (resolve) {
        S.pending = { resolve: resolve, then: opts.then, reason: opts.reason || '' };
        open('login', opts.reason || '');
      });
    });
  }

  function isMine(uid) {
    var u = user();
    return !!(u && uid && String(u.id) === String(uid));
  }

  /* ------------------------------------------------------- 숨은 개발자 입구
     v3.87 — 입구를 **☰ 더보기 메뉴 맨 아래 「패럴랙스 v3.8x」 버전 글자**로 옴겼습니다.
     (예전에는 푸터 오른쪽 아래의 글자 없는 투명 영역이었습니다.)
     버전 글자를 2초 안에 15번 연속 누르면 개발자 로그인 모달이 열립니다.
     일반 방문자에게는 그냥 버전 표시로 보입니다. */
  var secretMounted = false, secretTries = 0;
  function closeMoreMenu() {
    var menu = document.getElementById('moreMenu');
    var btn = document.getElementById('btnMore');
    if (menu) menu.hidden = true;
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }
  function mountSecret() {
    if (secretMounted) return;
    var el = document.getElementById('appVer');
    /* 메뉴가 아직 없으면(다른 판·초기화 순서) 잠깐 기다렸다 다시 찾습니다. */
    if (!el) {
      if (secretTries++ < 40) setTimeout(mountSecret, 250);
      return;
    }
    secretMounted = true;
    el.classList.add('au-ver-secret');
    el.setAttribute('data-au-secret', '1');
    var lastHit = 0, lastTouch = 0;
    /* v3.86 — 빠른 연타를 세지 못하던 문제.
       예전에는 150ms 안에 들어온 두 번째 탭을 "터치+클릭 중복"으로 보고 버렸습니다. 그래서
       초당 7~8번 빠르게 두드리면 절반이 버려져, 화면 안내("2초 안에 15번")대로 15번을 눌러도
       개발자 로그인이 열리지 않았습니다(120ms 간격 15번 → 안 열림 · 160ms 간격 → 열림).
       이제 **탭 하나는 touchend 에서 바로 세고**, 그 탭에 뒤따라오는 click 만 400ms 안에서
       걸러 냅니다. 같은 순간에 겹친 이벤트(40ms 안)만 중복으로 봅니다. */
    function hit(viaTouch) {
      var t = Date.now();
      if (!viaTouch && t - lastTouch < 400) return;   /* 터치 뒤 따라오는 click 은 같은 탭 */
      if (t - lastHit < 40) return;                   /* 같은 순간에 겹친 이벤트만 중복 */
      if (t - SECRET.last > SECRET.gap) SECRET.n = 0;
      SECRET.last = t;
      lastHit = t;
      SECRET.n += 1;
      if (SECRET.n >= SECRET.need) {
        SECRET.n = 0;
        closeMoreMenu();          /* 모달이 더보기 메뉴 위에 또렷이 보이도록 */
        open('admin', '');
      }
    }
    el.addEventListener('click', function () { hit(false); });
    el.addEventListener('touchend', function (e) {
      if (e.cancelable) e.preventDefault();
      lastTouch = Date.now();
      hit(true);
    }, { passive: false });
  }

  /* ------------------------------------------------------------------ 배선 */
  document.addEventListener('click', function (e) {
    if (e.target.closest('[data-au-in]')) { open('login', ''); return; }
    var out = e.target.closest('[data-au-out]');
    if (out) {
      if (!window.confirm('로그아웃할까요? 글·댓글·사진을 다시 남기려면 로그인해야 합니다.')) return;
      signOut().then(function () { toast('로그아웃했습니다.'); });
    }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var d = document.getElementById('authModal');
    if (d && !d.hidden) close();
  });
  try {
    window.addEventListener('storage', function (e) {
      if (e && e.key === SB.store) { S.sess = readStore(); paint(); emit(); }
    });
  } catch (e) { }
  try {
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState !== 'visible') return;
      if (S.sess && S.sess.refresh_token && S.sess.expires_at - Date.now() < 120000) refresh();
    });
  } catch (e) { }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      setTimeout(function () { boot(); mountSecret(); captureRecovery(); }, 0);
    });
  } else setTimeout(function () { boot(); mountSecret(); captureRecovery(); }, 0);

  return {
    SB_URL: SB.url,
    SB_KEY: SB.key,
    ADMIN_EMAIL: ADMIN_EMAIL,
    boot: boot,
    user: user,
    isIn: isIn,
    isAdmin: isAdmin,
    userId: function () { var u = user(); return u ? u.id : ''; },
    nick: nick,
    email: function () { var u = user(); return u ? u.email : ''; },
    token: token,
    anonKey: function () { return SB.key; },
    signUp: signUp,
    signIn: signIn,
    signOut: signOut,
    updateProfile: updateProfile,
    meta: meta,
    requireLogin: requireLogin,
    open: open,
    openAdmin: function (reason) { open('admin', reason || ''); },
    close: close,
    onChange: function (fn) { if (typeof fn === 'function') S.listeners.push(fn); },
    isMine: isMine,
    paint: paint
  };
})();
