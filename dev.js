/* =========================================================================
   dev.js — 🛡️ 개발자 전용 창 (v3.115)
   -------------------------------------------------------------------------
   관리자 계정(lucasorange@naver.com)으로 로그인했을 때만 열리는 운영 대시보드입니다.
   일반 방문자에게는 ☰ 더보기 메뉴에 항목 자체가 만들어지지 않고, 함수를 직접
   불러도 열리지 않습니다(열기 직전 SkyAuth.isAdmin() 확인 · 서버 RPC 는 JWT 이메일 확인).

     탭 1  승인 대기   게시판 글·댓글·사진첩 사진을 한 목록으로 → 그 자리에서 승인/삭제
     탭 2  접속 통계   일별 방문자·페이지뷰(14/30일) · 시간대 히트맵 · 기기 도넛 · 기능 순위
     탭 3  회원 명단   닉네임·이메일·가입일·최근 활동 + 글/댓글/사진 수 + 총 회원 수
     탭 4  상태·디버그  앱·SW 버전, 뷰포트, 캐시, /api/gaia · /api/sat · Supabase 응답 시간,
                        센서·위치·localStorage 점검과 초기화

   기록(텔레메트리)
     · 방문: 이 브라우저 세션에서 한 번, 화면 판(mobile/tablet/desktop)과 함께 1행
     · 기능: 화면 전환·주요 창을 세션당 한 번씩 (도수 대신 '얼마나 많은 세션이 썼는가')
     · 개발자 계정의 방문은 기본으로 기록하지 않습니다(내 시험이 통계를 흐리지 않게).
       상태·디버그 탭에서 켤 수 있습니다.
     · 실패는 조용히 넘깁니다 — 표가 아직 없어도 사이트는 그대로 동작합니다.

   서버 쪽 준비: supabase/dev_console_v3115.sql (SQL Editor 에 붙여 넣고 Run)
   ========================================================================= */
window.ParallaxDev = (function () {
  'use strict';

  var SB = {
    url: (window.SkyAuth && window.SkyAuth.SB_URL) || 'https://plwiefzmfqsfsriohzpd.supabase.co',
    key: (window.SkyAuth && window.SkyAuth.SB_KEY) || '',
    bucket: 'sky-photos',
    timeout: 12000
  };
  var VID_KEY = 'bw.vid.v1';   /* 익명 방문자 UUID — 일별/누적 UV 집계용 */
  var SID_KEY = 'bw.dev.sid';
  var LOGADMIN_KEY = 'bw.dev.logAdmin';
  var EV_SEEN = 'bw.dev.ev.';      // sessionStorage 접두
  var VISIT_SEEN = 'bw.dev.seen.'; // sessionStorage 접두
  /* v3.118 — 자동 검사가 남긴 표본. 세션·방문자 키가 이 접두사로 시작하면 통계에서 빼고,
     관리자가 눌렀을 때만 지웁니다(자동 삭제 없음). */
  var SAMPLE_PREFIX = ['probe', 'test', 'qa', 'sample', 'autotest', 'e2e', 'playwright'];
  function isSampleKey(v) {
    var s = String(v || '').toLowerCase();
    for (var i = 0; i < SAMPLE_PREFIX.length; i++) {
      if (s.indexOf(SAMPLE_PREFIX[i] + '-') === 0 || s.indexOf(SAMPLE_PREFIX[i] + '_') === 0) return true;
    }
    return false;
  }
  function sampleOrFilter() {
    var parts = [];
    SAMPLE_PREFIX.forEach(function (p) {
      parts.push('session_id.like.' + p + '*', 'visitor_key.like.' + p + '*');
    });
    return '(' + parts.join(',') + ')';
  }

  var TABS = [
    ['pending', '⏳', '승인 대기'],
    ['stats', '📈', '접속 통계'],
    ['members', '👥', '회원 명단'],
    ['status', '🩺', '상태·디버그']
  ];

  var FEATURE_KR = {
    live: '라이브 하늘', today: '오늘 밤', skymap: '전천 지도', catalog: '도감',
    archive: '자료관', spacearchive: '자료관', mysky: '사진첩', board: '게시판', mypage: '마이페이지',
    calendar: '관측 일정', sites: '관측 명소', calc: '계산기', lab: '계산기', guide: '가이드',
    science: '원리 깊이', learn: '학습관', records: '기록관', news: '뉴스',
    plan: '체크리스트', manual: '사용 설명서',
    quiz: '퀴즈', ai: 'AI 도우미', cookie: '우주 쿠키', share: '공유',
    feedback: '피드백', install: '앱 설치', search: '검색', objcard: '천체 카드',
    gaia_lookup: 'Gaia 정밀 조회'
  };
  /* 화면(view) 이름 → 기록 이름 (서버·차트에서 쓰는 짧은 이름) */
  var VIEW_EVENT = { spacearchive: 'archive', lab: 'calc' };
  var DEVICE_KR = { mobile: '모바일', tablet: '태블릿', desktop: '데스크톱', unknown: '알 수 없음' };

  var S = {
    open: false, tab: 'pending', built: false,
    pending: { state: 'idle', posts: [], comments: [], photos: [], err: '', at: 0, busy: {} },
    stats: { state: 'idle', days: 14, data: null, err: '', at: 0, busy: false },
    samples: { state: 'idle', visits: [], events: [], err: '', at: 0, busy: false, purge: '' },
    members: { state: 'idle', rows: [], all: [], total: 0, q: '', err: '', at: 0, busy: false },
    apis: { state: 'idle', rows: [], at: 0 },
    menuTries: 0, flashing: 0
  };

  /* ------------------------------------------------------------- 작은 도우미 */
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(m) { if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(m); }
  function auth() { return window.SkyAuth || null; }
  function isAdminNow() { try { var a = auth(); return !!(a && a.isAdmin && a.isAdmin()); } catch (e) { return false; } }
  function online() { try { return /^https?:/.test(location.protocol) && !!window.fetch; } catch (e) { return false; } }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function kstNow() { return new Date(Date.now() + 9 * 3600000); }
  function kstDay(ms) { return new Date((ms || Date.now()) + 9 * 3600000).toISOString().slice(0, 10); }
  function fmtKst(iso) {
    var t = typeof iso === 'number' ? iso : Date.parse(iso || '');
    if (!t) return '—';
    var d = new Date(t + 9 * 3600000);
    return (d.getUTCMonth() + 1) + '.' + pad2(d.getUTCDate()) + ' ' + pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes());
  }
  function hmKst(iso) {
    var t = typeof iso === 'number' ? iso : Date.parse(iso || '');
    if (!t) return '—';
    var d = new Date(t + 9 * 3600000);
    return pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes()) + ':' + pad2(d.getUTCSeconds());
  }
  function ago(iso) {
    var t = Date.parse(iso || '');
    if (!t) return '—';
    var diff = Date.now() - t;
    if (diff < 60000) return '방금';
    if (diff < 3600000) return Math.floor(diff / 60000) + '분 전';
    if (diff < 86400000) return Math.floor(diff / 3600000) + '시간 전';
    if (diff < 604800000) return Math.floor(diff / 86400000) + '일 전';
    return fmtKst(iso);
  }
  function num(n) { var v = Number(n); return isFinite(v) ? v : 0; }
  function comma(n) { return num(n).toLocaleString('ko-KR'); }
  function bytes(n) {
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1048576).toFixed(2) + ' MB';
  }
  function featureName(id) { return FEATURE_KR[id] || id || '—'; }
  function deviceName(id) { return DEVICE_KR[id] || id || '알 수 없음'; }
  function layoutNow() {
    var l = document.documentElement.getAttribute('data-layout');
    if (l === 'mobile' || l === 'desktop') return l;
    var w = window.innerWidth || 0;
    return w <= 520 ? 'mobile' : (w <= 1024 ? 'tablet' : 'desktop');
  }

  /* ------------------------------------------------------- Supabase REST/RPC */
  function rpc(name, body, withAuth) {
    if (!online()) return Promise.reject(new Error('offline'));
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var a = auth();
    var tokP = (withAuth && a) ? a.token() : Promise.resolve(SB.key);
    return tokP.then(function (tok) {
      var h = {
        apikey: SB.key,
        Authorization: 'Bearer ' + (tok || SB.key),
        'Content-Type': 'application/json',
        Accept: 'application/json'
      };
      if (body == null) h['Prefer'] = 'return=minimal';
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout) : 0;
      var opt = { method: 'POST', headers: h, body: body == null ? '{}' : JSON.stringify(body) };
      if (ctrl) opt.signal = ctrl.signal;
      return fetch(SB.url + '/rest/v1/rpc/' + name, opt).then(function (r) {
        if (timer) clearTimeout(timer);
        var ms = ((window.performance && performance.now) ? performance.now() : Date.now()) - t0;
        return r.text().then(function (txt) {
          var j = null;
          try { j = txt ? JSON.parse(txt) : null; } catch (e) { j = { message: txt }; }
          return { ok: r.ok, status: r.status, json: j, ms: ms };
        });
      }, function (e) {
        if (timer) clearTimeout(timer);
        throw e;
      });
    });
  }

  function rest(path, opts) {
    opts = opts || {};
    var a = auth();
    var tokP = (opts.auth && a) ? a.token() : Promise.resolve(SB.key);
    return tokP.then(function (tok) {
      var h = {
        apikey: SB.key,
        Authorization: 'Bearer ' + (tok || SB.key),
        Accept: 'application/json'
      };
      if (opts.headers) for (var k in opts.headers) h[k] = opts.headers[k];
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout) : 0;
      var o = { method: opts.method || 'GET', headers: h };
      if (opts.body != null) o.body = opts.body;
      if (ctrl) o.signal = ctrl.signal;
      return fetch(SB.url + '/rest/v1/' + path, o).then(function (r) {
        if (timer) clearTimeout(timer);
        return r;
      }, function (e) {
        if (timer) clearTimeout(timer);
        throw e;
      });
    });
  }

  /* ------------------------------------------------------------- 텔레메트리 */
  function uid() {
    try { if (window.crypto && crypto.randomUUID) return crypto.randomUUID(); } catch (e) { }
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0, v = c === 'x' ? r : (r & 0x3 | 0x8);
      return v.toString(16);
    });
  }
  function visitorId() {
    try {
      var v = localStorage.getItem(VID_KEY);
      if (!v || v.length < 8) { v = uid(); localStorage.setItem(VID_KEY, v); }
      return v;
    } catch (e) { return 'no-store'; }
  }
  function sessionId() {
    try {
      var v = sessionStorage.getItem(SID_KEY);
      if (!v) { v = uid(); sessionStorage.setItem(SID_KEY, v); }
      return v;
    } catch (e) { return 'no-session'; }
  }
  function logAdminOn() {
    try { return localStorage.getItem(LOGADMIN_KEY) === '1'; } catch (e) { return false; }
  }
  function telemetryAllowed() {
    if (!online()) return false;
    /* 자동 검사(Playwright 등)의 방문은 통계를 흐리지 않게 남기지 않습니다.
       v3.118 — webdriver 플래그를 지우는 검사 도구도 있어 UA·주소 표식까지 봅니다. */
    try { if (navigator.webdriver) return false; } catch (e) { }
    try {
      var ua = navigator.userAgent || '';
      if (/HeadlessChrome|Playwright|Puppeteer|PhantomJS|\bHeadless\b/i.test(ua)) return false;
    } catch (e2) { }
    try {
      if (localStorage.getItem('bw.dev.noTelemetry') === '1') return false;   // 검사 도구가 직접 끄는 스위치
      if (/[?&](probe|autotest)=/.test(location.search) || /^#(probe|autotest)/.test(location.hash)) return false;
    } catch (e3) { }
    if (isAdminNow() && !logAdminOn()) return false;
    return true;
  }
  /* 표에 한 행 쓰기 — 익명 방문자도 INSERT 가 허용된 표입니다(RLS: insert only). */
  function insertRow(table, row) {
    if (!online()) return Promise.resolve(null);
    return rest(table, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Prefer: 'return=minimal' },
      body: JSON.stringify(row)
    }).then(function (r) {
      if (!r.ok && r.status !== 201 && r.status !== 204) throw new Error('HTTP ' + r.status);
      return r.status;
    });
  }
  /* 화면 판 — 기록 표의 device_type(실제 기기)과 screen_mode(고른 판)를 함께 남깁니다. */
  function deviceType() {
    var w = window.innerWidth || 0;
    var ua = navigator.userAgent || '';
    var touch = (navigator.maxTouchPoints || 0) > 0;
    if (/iPad|Tablet/i.test(ua) || (touch && w >= 700 && w <= 1180)) return 'tablet';
    if (w <= 520) return 'mobile';
    return touch && w < 1024 ? 'tablet' : 'desktop';
  }
  function screenMode() {
    var l = document.documentElement.getAttribute('data-layout');
    if (l === 'mobile' || l === 'desktop') return l;
    return deviceType() === 'desktop' ? 'desktop' : 'mobile';
  }
  function currentTab() {
    try {
      if (window.__views && window.__views.current) return String(window.__views.current() || 'live');
      return String((location.hash || '#live').replace('#', '') || 'live');
    } catch (e) { return 'live'; }
  }
  function myUserId() {
    try { var a = auth(); var u = a && a.user && a.user(); return u ? String(u.id) : null; } catch (e) { return null; }
  }
  /* 방문 1행 — 이 탭 세션에서 한 번(새로고침은 세션 유지 → 다시 세지 않음) */
  function logVisit() {
    if (!telemetryAllowed()) return;
    try {
      if (sessionStorage.getItem(VISIT_SEEN + '1')) return;
      sessionStorage.setItem(VISIT_SEEN + '1', '1');
    } catch (e) { }
    insertRow('site_visits', {
      session_id: sessionId(),
      visitor_key: visitorId(),
      device_type: deviceType(),
      screen_mode: screenMode(),
      tab: currentTab(),
      user_id: myUserId()
    }).catch(function () { /* 표·권한이 없거나 오프라인 — 사이트는 그대로 */ });
  }
  /* 화면·기능 1행 — 세션당 같은 이름 한 번 */
  function logFeatureUse(name, kind) {
    if (!name || !telemetryAllowed()) return;
    try {
      if (sessionStorage.getItem(EV_SEEN + name)) return;
      sessionStorage.setItem(EV_SEEN + name, '1');
    } catch (e) { }
    insertRow('site_events', {
      session_id: sessionId(),
      event_type: kind || 'feature',
      event_name: String(name).slice(0, 40),
      device_type: deviceType()
    }).catch(function () { });
  }

  function wireTelemetry() {
    if (window.__devTelemetry) return;
    window.__devTelemetry = true;
    /* 로그인 상태를 먼저 읽은 뒤 방문을 남깁니다 — 개발자 계정의 방문을 빼기 위해서입니다. */
    var ready = (auth() && auth().boot) ? auth().boot() : Promise.resolve();
    ready.then(function () { logVisit(); }, function () { logVisit(); });
    if (auth()) auth().onChange(function () { paintMenu(); });
    document.addEventListener('parallax:view', function (e) {
      var n = e && e.detail && e.detail.name;
      if (n) logFeatureUse(VIEW_EVENT[n] || n, 'tab');
    });
    document.addEventListener('click', function (e) {
      var o = e.target.closest && e.target.closest('[data-open]');
      if (!o) return;
      var id = o.getAttribute('data-open');
      if (id === 'ai' || id === 'cookie' || id === 'share' || id === 'feedback') logFeatureUse(id, 'feature');
    }, true);
    /* Gaia 정밀 조회(/api/gaia)는 화면 전환이 아니라 '기능'으로 한 번 셉니다.
       fetch 를 감싸되 결과·오류·타임아웃은 손대지 않습니다. */
    try {
      if (window.fetch && !window.__devFetchWrapped) {
        window.__devFetchWrapped = true;
        var of = window.fetch;
        window.fetch = function (input) {
          try {
            var u = typeof input === 'string' ? input : (input && input.url) || '';
            if (u.indexOf('/api/gaia') >= 0) logFeatureUse('gaia_lookup', 'feature');
          } catch (e) { }
          return of.apply(this, arguments);
        };
      }
    } catch (e2) { }
  }

  /* ------------------------------------------------------- 메뉴 · 배지 그리기 */
  function paintMenu() {
    var grp = $('#moreMenu .more-account');
    if (!grp) { if (S.menuTries++ < 40) setTimeout(paintMenu, 250); return; }
    var old = document.getElementById('moreDevLink');
    if (!isAdminNow()) { if (old) old.remove(); return; }
    if (old) return;
    var link = document.getElementById('moreMypageLink');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.id = 'moreDevLink';
    btn.className = 'more-item more-dev';
    btn.setAttribute('role', 'menuitem');
    btn.innerHTML = '<span class="mi-ico" aria-hidden="true">🛡️</span>' +
      '<span class="mi-txt"><b>개발자 전용 창</b><small>승인 · 통계 · 회원 · 상태</small></span>' +
      '<span class="mi-badge" id="devMenuBadge" hidden>0</span>';
    if (link && link.parentNode === grp && link.nextSibling) grp.insertBefore(btn, link.nextSibling);
    else if (link && link.parentNode === grp) grp.appendChild(btn);
    else grp.insertBefore(btn, grp.querySelector('.more-account-body') || null);
    refreshBadge();
  }
  function refreshBadge() {
    var b = document.getElementById('devMenuBadge');
    if (!b || !isAdminNow()) return;
    rpc('pending_moderation_count', null, true).then(function (r) {
      if (!r.ok || !r.json) return;
      var n = num(r.json.board_posts) + num(r.json.board_comments) + num(r.json.sky_photos);
      b.hidden = n <= 0;
      b.textContent = n > 99 ? '99+' : String(n);
    }).catch(function () { });
  }

  /* --------------------------------------------------------------- 열기/닫기 */
  function open(tab) {
    var a = auth();
    if (!a) return false;
    /* 화면 표시 전에 한 번, boot 뒤에 한 번 더 확인합니다. */
    if (!a.isAdmin()) { toast('🛡️ 개발자 전용 창은 개발자 계정으로 로그인했을 때만 열 수 있습니다.'); return false; }
    if (!S.built) build();
    var box = document.getElementById('devModal');
    if (!box) return false;
    closeMore();
    S.open = true;
    S.tab = tab || S.tab || 'pending';
    box.hidden = false;
    document.body.classList.add('dev-open');
    render();
    if (window.SkyHist) SkyHist.open('devModal', close);
    loadTab(S.tab);
    refreshBadge();
    /* KPI(가입 회원·오늘 접속)를 첫 화면부터 채우기 위해 통계·명단을 조용히 미리 받아 둡니다. */
    if (S.members.state !== 'ready') loadMembers(true);
    if (S.stats.state === 'idle') loadStats();
    /* boot 가 끝난 뒤에도 다시 확인 — 저장된 세션이 만료·다른 계정이면 즉시 닫습니다. */
    if (a.boot) a.boot().then(function () { if (S.open && !a.isAdmin()) { close(); toast('개발자 계정 세션이 아닙니다.'); } });
    return true;
  }

  function close(fromHistory) {
    var box = document.getElementById('devModal');
    if (box) { box.hidden = true; }
    S.open = false;
    document.body.classList.remove('dev-open');
    if (fromHistory !== true && window.SkyHist) SkyHist.dismiss('devModal');
  }

  function closeMore() {
    var m = document.getElementById('moreMenu'), b = document.getElementById('btnMore');
    if (m) m.hidden = true;
    if (b) b.setAttribute('aria-expanded', 'false');
  }

  function build() {
    if (S.built || document.getElementById('devModal')) { S.built = true; return; }
    var box = document.createElement('div');
    box.className = 'dev-modal';
    box.id = 'devModal';
    box.hidden = true;
    box.innerHTML =
      '<div class="dev-bg" data-dev-close="1"></div>' +
      '<div class="dev-card" role="dialog" aria-modal="true" aria-labelledby="devTitle">' +
      '  <header class="dev-head">' +
      '    <div class="dev-head-txt">' +
      '      <p class="dev-eyebrow">🛡️ 관리자 전용 · lucasorange@naver.com</p>' +
      '      <h2 class="dev-title" id="devTitle">파랄랙스 개발자 창</h2>' +
      '      <p class="dev-sub" id="devSub">운영 대시보드 · 승인 · 통계 · 회원 · 상태</p>' +
      '    </div>' +
      '    <button class="dev-x" type="button" data-dev-close="1" aria-label="닫기">×</button>' +
      '  </header>' +
      '  <div class="dev-kpis" id="devKpis"></div>' +
      '  <nav class="dev-tabs" id="devTabs" role="tablist" aria-label="개발자 창 탭"></nav>' +
      '  <div class="dev-body" id="devBody"></div>' +
      '  <footer class="dev-foot"><span id="devFootNote">Supabase plwiefzmfqsfsriohzpd · 관리자 계정 전용</span>' +
      '    <span class="dev-foot-ver" id="devFootVer"></span></footer>' +
      '</div>';
    document.body.appendChild(box);
    S.built = true;
    box.addEventListener('click', onBoxClick);
    box.addEventListener('input', onBoxInput);
    box.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
  }

  /* ------------------------------------------------------------- 탭 · 이벤트 */
  function render() {
    var tabs = document.getElementById('devTabs');
    if (!tabs) return;
    var pend = num(S.pending.posts.length) + num(S.pending.comments.length) + num(S.pending.photos.length);
    tabs.innerHTML = TABS.map(function (t) {
      var on = S.tab === t[0];
      var badge = t[0] === 'pending' && pend ? '<span class="dev-tab-n">' + pend + '</span>' : '';
      return '<button class="dev-tab' + (on ? ' is-active' : '') + '" type="button" role="tab" aria-selected="' + on + '" data-dev-tab="' + t[0] + '">' +
        '<span aria-hidden="true">' + t[1] + '</span>' + t[2] + badge + '</button>';
    }).join('');
    renderKpis();
    var body = document.getElementById('devBody');
    if (!body) return;
    if (S.tab === 'pending') body.innerHTML = viewPending();
    else if (S.tab === 'stats') body.innerHTML = viewStats();
    else if (S.tab === 'members') body.innerHTML = viewMembers();
    else { body.innerHTML = viewStatus(); fillCaches(); fillPerm(); }
    var fv = document.getElementById('devFootVer');
    if (fv) fv.textContent = appVersion();
  }

  function appVersion() {
    var el = document.getElementById('appVer');
    var t = el ? String(el.textContent || '').trim() : '';
    if (t && /v\d/.test(t)) return t;
    try { if (window.OneulBam && OneulBam.version) return 'PARALLAX ' + OneulBam.version; } catch (e) { }
    return 'PARALLAX';
  }

  function renderKpis() {
    var box = document.getElementById('devKpis');
    if (!box) return;
    var d = S.stats.data;
    var pend = num(S.pending.posts.length) + num(S.pending.comments.length) + num(S.pending.photos.length);
    var pendReady = S.pending.state === 'ready';
    var statReady = S.stats.state === 'ready' && d;
    var dirCount = (S.members.state === 'ready') ? S.members.all.length : null;
    var cards = [
      ['오늘 접속', statReady ? comma(d.todayV) : '—', statReady ? '순방문 ' + comma(d.todayU) + '명' : 'KST 기준'],
      ['누적 접속', statReady ? comma(d.totalV) : '—', statReady ? '순방문 ' + comma(d.totalU) + '명' : '전체 기간'],
      ['오늘 순방문', statReady ? comma(d.todayU) : '—', '중복 방문자 제외'],
      ['가입 회원', dirCount != null ? comma(dirCount) : '—', '계정 목록 기준'],
      ['승인 대기', pendReady ? comma(pend) : '—', '글 · 댓글 · 사진'],
      ['지금 판', appVersion().replace('PARALLAX ', ''), 'sw ' + swVersionText()]
    ];
    box.innerHTML = cards.map(function (c) {
      return '<div class="dev-kpi"><span class="dev-kpi-label">' + esc(c[0]) + '</span>' +
        '<b class="dev-kpi-value">' + esc(c[1]) + '</b>' +
        '<small class="dev-kpi-note">' + esc(c[2]) + '</small></div>';
    }).join('');
  }

  function swVersionText() {
    var sw = navigator.serviceWorker;
    if (!sw || !sw.controller) return '미등록';
    return '활성';
  }

  function loadTab(tab) {
    if (tab === 'pending') loadPending();
    else if (tab === 'stats') {
      loadStats();
      /* 커뮤니티 활동 요약은 회원 명단(글·사진 수)에서 만듭니다 — 한 번만 받아 둡니다. */
      if (S.members.state !== 'ready') loadMembers(true);
    } else if (tab === 'members') loadMembers();
    else render();
  }

  function onBoxClick(e) {
    if (e.target.closest('[data-dev-close]')) { close(); return; }
    var t = e.target.closest('[data-dev-tab]');
    if (t) {
      S.tab = t.getAttribute('data-dev-tab');
      render();
      loadTab(S.tab);
      return;
    }
    var rg = e.target.closest('[data-dev-refresh]');
    if (rg) {
      var what = rg.getAttribute('data-dev-refresh');
      if (what === 'pending') loadPending(true);
      else if (what === 'stats') loadStats(true);
      else if (what === 'members') loadMembers(true);
      else if (what === 'all') { loadPending(true); loadStats(true); if (S.tab === 'members') loadMembers(true); }
      return;
    }
    var days = e.target.closest('[data-dev-days]');
    if (days) {
      S.stats.days = Number(days.getAttribute('data-dev-days')) || 14;
      S.samples.at = 0; S.samples.state = 'idle';
      render(); loadStats(true);
      return;
    }
    var act = e.target.closest('[data-dev-act]');
    if (act) {
      var parts = String(act.getAttribute('data-dev-act')).split(':');
      moderate(parts[0], parts[1], parts[2] || '', act);
      return;
    }
    var api = e.target.closest('#devApiRun');
    if (api) { runApiTests(); return; }
    var cc = e.target.closest('#devCacheClear');
    if (cc) { clearCaches(); return; }
    var sp = e.target.closest('#devSamplePurge');
    if (sp) { purgeSamples(); return; }
    var sr = e.target.closest('#devSampleReload');
    if (sr) { loadSamples(true); render(); return; }
    var rs = e.target.closest('#devReset');
    if (rs) { resetSettings(); return; }
    var lg = e.target.closest('#devLogAdmin');
    if (lg) {
      try { localStorage.setItem(LOGADMIN_KEY, logAdminOn() ? '0' : '1'); } catch (er) { }
      render();
      toast(logAdminOn() ? '개발자 방문도 통계에 기록합니다.' : '개발자 방문은 통계에서 뺍니다.');
      return;
    }
  }

  function onBoxInput(e) {
    if (e.target && e.target.id === 'devMemberQ') {
      S.members.q = String(e.target.value || '').trim();
      clearTimeout(S.members.tm);
      S.members.tm = setTimeout(function () { loadMembers(true); }, 280);
    }
  }

  /* ------------------------------------------------------- 탭 1 · 승인 대기 */
  function loadPending(force) {
    if (S.pending.state === 'loading') return;
    if (!force && S.pending.state === 'ready' && Date.now() - S.pending.at < 30000) return;
    S.pending.state = 'loading';
    S.pending.err = '';
    renderKpis();
    var body = document.getElementById('devBody');
    if (body && S.tab === 'pending') body.innerHTML = viewPending();

    var postsP = rest('board_posts?select=id,created_at,category,title,body,nick,user_id,status&status=eq.pending&order=created_at.desc&limit=100', { auth: true });
    var cmtsP = rest('board_comments?select=id,created_at,post_id,nick,body,user_id,status&status=eq.pending&order=created_at.desc&limit=100', { auth: true });
    var photosP = rest('sky_photos?select=id,created_at,title,target,nick,memo,image_path,user_id,status&status=eq.pending&order=created_at.desc&limit=100', { auth: true });

    Promise.all([jget(postsP), jget(cmtsP), jget(photosP)]).then(function (res) {
      S.pending.posts = res[0] || [];
      S.pending.comments = res[1] || [];
      S.pending.photos = res[2] || [];
      S.pending.state = 'ready';
      S.pending.at = Date.now();
      render();
      /* 댓글이 달린 글 제목을 덧붙여 맥락을 보여 줍니다. */
      attachCommentTitles();
    }).catch(function (e) {
      S.pending.state = 'err';
      S.pending.err = String((e && e.message) || e);
      render();
    });
  }

  function jget(p) {
    return p.then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  function attachCommentTitles() {
    var ids = {};
    S.pending.comments.forEach(function (c) { if (c.post_id) ids[c.post_id] = 1; });
    var list = Object.keys(ids).slice(0, 25);
    if (!list.length) return;
    rest('board_posts?select=id,title&id=in.(' + list.map(encodeURIComponent).join(',') + ')')
      .then(jget)
      .then(function (rows) {
        var map = {};
        (rows || []).forEach(function (r) { map[r.id] = r.title; });
        S.pending.comments.forEach(function (c) { if (map[c.post_id]) c.post_title = map[c.post_id]; });
        var body = document.getElementById('devBody');
        if (body && S.tab === 'pending') body.innerHTML = viewPending();
      }).catch(function () { });
  }

  function viewPending() {
    if (S.pending.state === 'loading' && !S.pending.posts.length && !S.pending.comments.length && !S.pending.photos.length) {
      return '<div class="dev-loading"><span class="dev-spin" aria-hidden="true"></span> 대기 목록을 불러오는 중…</div>';
    }
    if (S.pending.state === 'err') {
      return '<div class="dev-empty"><b>대기 목록을 불러오지 못했습니다.</b>' +
        '<p>개발자 계정 세션과 Supabase 연결을 확인해 주세요. (' + esc(S.pending.err) + ')</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="pending">다시 시도</button></div>';
    }
    var posts = S.pending.posts, cmts = S.pending.comments, photos = S.pending.photos;
    var total = posts.length + cmts.length + photos.length;
    var head = '<div class="dev-row dev-row-between dev-sec-head">' +
      '<div class="dev-chips">' +
      '<span class="dev-chip">📝 글 <b>' + posts.length + '</b></span>' +
      '<span class="dev-chip">💬 댓글 <b>' + cmts.length + '</b></span>' +
      '<span class="dev-chip">📸 사진 <b>' + photos.length + '</b></span>' +
      '</div>' +
      '<div class="dev-row-gap">' +
      '<span class="dev-when">' + (S.pending.at ? hmKst(S.pending.at) + ' 기준' : '') + '</span>' +
      '<button class="mini-btn" type="button" data-dev-refresh="pending">↻ 새로고침</button>' +
      '</div></div>';

    if (!total) {
      return head + '<div class="dev-empty dev-empty-ok"><b>✅ 승인을 기다리는 글이 없습니다</b>' +
        '<p>새 글·댓글·사진이 올라오면 여기에서 한 번에 승인할 수 있습니다.</p></div>';
    }

    var out = [head];
    if (posts.length) {
      out.push('<h3 class="dev-h3">📝 게시글 <span>' + posts.length + '</span></h3>');
      out.push(posts.map(function (p) {
        return itemCard('post', p.id, {
          badge: '게시글 · ' + esc(p.category || '자유'),
          nick: p.nick, at: p.created_at,
          title: p.title, body: p.body
        });
      }).join(''));
    }
    if (cmts.length) {
      out.push('<h3 class="dev-h3">💬 댓글 <span>' + cmts.length + '</span></h3>');
      out.push(cmts.map(function (c) {
        return itemCard('comment', c.id, {
          badge: '댓글', nick: c.nick, at: c.created_at,
          title: c.post_title ? '↳ ' + c.post_title : '게시글에 남긴 댓글',
          body: c.body
        });
      }).join(''));
    }
    if (photos.length) {
      out.push('<h3 class="dev-h3">📸 하늘 사진 <span>' + photos.length + '</span></h3>');
      out.push(photos.map(function (p) {
        var img = p.image_path ? SB.url + '/storage/v1/object/public/' + SB.bucket + '/' + encodeURIComponent(p.image_path) : '';
        return itemCard('photo', p.id, {
          badge: '사진 · ' + esc(p.target || '하늘'),
          nick: p.nick, at: p.created_at,
          title: p.title, body: p.memo, img: img, path: p.image_path || ''
        });
      }).join(''));
    }
    return out.join('');
  }

  function itemCard(kind, id, o) {
    var key = kind + ':' + id;
    var busy = S.pending.busy[key];
    var img = o.img
      ? '<img class="dev-thumb lazy" loading="lazy" src="' + esc(o.img) + '" alt="' + esc(o.title || '사진') + '" data-dev-img="1">'
      : '';
    return '<article class="dev-item' + (img ? ' has-img' : '') + '">' +
      img +
      '<div class="dev-item-main">' +
      '<div class="dev-item-top"><span class="dev-badge">' + o.badge + '</span>' +
      '<span class="dev-nick">👤 ' + esc(o.nick || '익명') + '</span>' +
      '<span class="dev-when">' + esc(ago(o.at)) + '</span></div>' +
      (o.title ? '<h4 class="dev-item-title">' + esc(o.title) + '</h4>' : '') +
      (o.body ? '<p class="dev-item-body">' + esc(String(o.body).slice(0, 400)) + '</p>' : '') +
      '<div class="dev-item-acts">' +
      '<button class="dev-btn dev-btn-ok" type="button" data-dev-act="' + kind + ':' + esc(id) + ':approve"' + (busy ? ' disabled' : '') + '>✅ 승인</button>' +
      '<button class="dev-btn dev-btn-del" type="button" data-dev-act="' + kind + ':' + esc(id) + ':delete"' + (busy ? ' disabled' : '') + '>🗑️ 삭제</button>' +
      (busy ? '<span class="dev-busy">처리 중…</span>' : '') +
      '</div></div></article>';
  }

  function moderate(kind, id, action, btn) {
    if (!id) return;
    if (!isAdminNow()) { toast('개발자 계정이 아닙니다.'); return; }
    var key = kind + ':' + id;
    if (S.pending.busy[key]) return;
    if (action === 'delete' && !window.confirm('이 ' + (kind === 'post' ? '글' : kind === 'comment' ? '댓글' : '사진') + '을(를) 지울까요? 되돌릴 수 없습니다.')) return;
    S.pending.busy[key] = true;
    if (btn) { btn.disabled = true; }
    var job;
    if (action === 'approve') {
      var table = kind === 'post' ? 'board_posts' : kind === 'comment' ? 'board_comments' : 'sky_photos';
      job = rest(table + '?id=eq.' + encodeURIComponent(id), {
        method: 'PATCH', auth: true,
        headers: { 'Content-Type': 'application/json', Prefer: 'return=minimal' },
        body: JSON.stringify({ status: 'approved' })
      }).then(function (r) {
        if (!r.ok && r.status !== 204) throw new Error('HTTP ' + r.status);
      });
    } else {
      job = deleteItem(kind, id, btn);
    }
    job.then(function () {
      removeLocal(kind, id);
      delete S.pending.busy[key];
      toast(action === 'approve' ? '✅ 승인했습니다. 이제 모두에게 공개됩니다.' : '🗑️ 삭제했습니다.');
      render();
      refreshBadge();
      reloadPublic();
    }).catch(function (e) {
      delete S.pending.busy[key];
      toast('처리하지 못했습니다. (' + String((e && e.message) || e) + ')');
      render();
    });
  }

  function deleteItem(kind, id, btn) {
    if (kind === 'photo') {
      var path = '';
      S.pending.photos.forEach(function (p) { if (String(p.id) === String(id)) path = p.image_path || ''; });
      var stP = path ? storageDelete(path) : Promise.resolve(null);
      return stP.then(function (r) {
        if (r && !r.ok && r.status !== 204 && r.status !== 404) throw new Error('storage HTTP ' + r.status);
        return deleteRow('sky_photos', id);
      });
    }
    if (kind === 'post') {
      /* 댓글이 남아 외래키로 막히면 댓글을 먼저 정리하고 다시 지웁니다(게시판과 같은 규칙). */
      return deleteRow('board_posts', id).catch(function () {
        return rest('board_comments?post_id=eq.' + encodeURIComponent(id), { method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' } })
          .then(function () { return deleteRow('board_posts', id); });
      });
    }
    return deleteRow('board_comments', id);
  }
  /* Storage 파일 지우기 — /rest/v1/ 이 아닌 /storage/v1/ 경로라 따로 부릅니다. */
  function storageDelete(path) {
    var a = auth();
    var tokP = (a && a.token) ? a.token() : Promise.resolve(SB.key);
    return tokP.then(function (tok) {
      var h = { apikey: SB.key, Authorization: 'Bearer ' + (tok || SB.key) };
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout) : 0;
      var o = { method: 'DELETE', headers: h };
      if (ctrl) o.signal = ctrl.signal;
      return fetch(SB.url + '/storage/v1/object/' + SB.bucket + '/' + encodeURIComponent(path), o).then(function (r) {
        if (timer) clearTimeout(timer);
        return r;
      }, function (e) { if (timer) clearTimeout(timer); throw e; });
    });
  }

  function deleteRow(table, id) {
    return rest(table + '?id=eq.' + encodeURIComponent(id), {
      method: 'DELETE', auth: true, headers: { Prefer: 'return=minimal' }
    }).then(function (r) {
      if (!r.ok && r.status !== 204) throw new Error('HTTP ' + r.status);
    });
  }
  function removeLocal(kind, id) {
    var k = String(id);
    if (kind === 'post') S.pending.posts = S.pending.posts.filter(function (p) { return String(p.id) !== k; });
    else if (kind === 'comment') S.pending.comments = S.pending.comments.filter(function (c) { return String(c.id) !== k; });
    else S.pending.photos = S.pending.photos.filter(function (p) { return String(p.id) !== k; });
  }
  function reloadPublic() {
    try { if (window.ShareBoard && ShareBoard.reload) ShareBoard.reload(); } catch (e) { }
    try { if (window.SkyBoard && SkyBoard.reload) SkyBoard.reload(); } catch (e) { }
  }

  /* ------------------------------------------------------- 탭 2 · 접속 통계 */
  function loadStats(force) {
    if (S.stats.busy) return;
    if (!force && S.stats.state === 'ready' && Date.now() - S.stats.at < 60000) return;
    S.stats.busy = true;
    S.stats.state = 'loading';
    var body = document.getElementById('devBody');
    if (body && S.tab === 'stats') body.innerHTML = viewStats();
    rpc('dev_dashboard_stats', { days_back: S.stats.days }, true).then(function (r) {
      S.stats.busy = false;
      if (!r.ok) {
        var msg = String((r.json && (r.json.message || r.json.hint)) || '');
        S.stats.state = /forbidden/i.test(msg) ? 'forbidden' : 'err';
        S.stats.err = /forbidden/i.test(msg) ? 'forbidden' : ('HTTP ' + r.status + ' · ' + msg);
        render();
        return;
      }
      S.stats.data = normalizeStats(r.json);
      S.stats.state = 'ready';
      S.stats.at = Date.now();
      render();
      /* v3.118 — 합계에서 뺄 검사 표본을 따로 확인합니다(관리자 SELECT). */
      loadSamples(false);
    }).catch(function (e) {
      S.stats.busy = false;
      S.stats.state = 'err';
      S.stats.err = String((e && e.message) || e);
      render();
    });
  }

  /* dev_dashboard_stats(days_back) 응답 → 화면 모양
     { total_v, total_u, today_v, today_u,
       daily:[{day,v,u}], hourly:[{hr,v}], devices:[{k,c}], features:[{k,c}] } */
  function normalizeStats(j) {
    j = j || {};
    return {
      days: S.stats.days,
      totalV: num(j.total_v), totalU: num(j.total_u),
      todayV: num(j.today_v), todayU: num(j.today_u),
      daily: (Array.isArray(j.daily) ? j.daily : []).map(function (d) {
        return { day: String(d.day || '').slice(0, 10), v: num(d.v), u: num(d.u) };
      }),
      hourly: (Array.isArray(j.hourly) ? j.hourly : []).map(function (h) {
        return { hr: num(h.hr), v: num(h.v) };
      }),
      devices: (Array.isArray(j.devices) ? j.devices : []).map(function (d) {
        return { k: String(d.k || 'unknown'), c: num(d.c) };
      }),
      features: (Array.isArray(j.features) ? j.features : []).map(function (f) {
        return { k: String(f.k || '—'), c: num(f.c) };
      })
    };
  }

  /* 빈 날짜를 0으로 채워 연속된 그래프를 만듭니다. */
  function fillDaily(daily, days, todayStr) {
    var map = {};
    daily.forEach(function (d) { if (d && d.day) map[d.day] = d; });
    var arr = [];
    var base = Date.parse((todayStr || kstDay()) + 'T00:00:00+09:00');
    for (var i = days - 1; i >= 0; i--) {
      /* v3.116 — KST 자정(base)을 UTC 로 찍으면 하루 전 날짜가 됩니다.
         +9시간을 더해 KST 날짜 문자열을 만들고, 요일도 그 날짜에서 셉니다. */
      var iso = new Date(base - i * 86400000 + 9 * 3600000).toISOString().slice(0, 10);
      var d = map[iso] || {};
      arr.push({
        day: iso, label: Number(iso.slice(5, 7)) + '/' + Number(iso.slice(8, 10)),
        v: num(d.v), u: num(d.u), wd: new Date(iso + 'T00:00:00Z').getUTCDay()
      });
    }
    return arr;
  }
  function fillHourly(hourly) {
    var map = {};
    hourly.forEach(function (h) { map[num(h.hr)] = num(h.v); });
    var arr = [];
    for (var i = 0; i < 24; i++) arr.push({ hr: i, v: map[i] || 0 });
    return arr;
  }
  /* 요일별 접속 — daily 를 요일로 묶어 평균·합계를 봅니다(히트맵 대신 쓰는 도표). */
  function weekdayBars(daily) {
    var names = ['일', '월', '화', '수', '목', '금', '토'];
    var sum = [0, 0, 0, 0, 0, 0, 0], cnt = [0, 0, 0, 0, 0, 0, 0];
    daily.forEach(function (d) {
      var wd = typeof d.wd === 'number' ? d.wd : new Date(d.day + 'T00:00:00+09:00').getUTCDay();
      sum[wd] += d.v; cnt[wd] += 1;
    });
    return names.map(function (n, i) {
      return { label: n, v: sum[i], avg: cnt[i] ? sum[i] / cnt[i] : 0 };
    });
  }

  /* ------------------------------------------- 검사 표본 빼기 (v3.118)
     RPC dev_dashboard_stats 는 기간 합계를 한 번에 돌려주므로 표본만 뺄 수 없습니다.
     관리자 세션은 site_visits·site_events 를 직접 읽을 수 있어(RLS: 관리자 SELECT),
     probe-* · test-* 같은 표본 행만 받아 합계·일별·시간대·기기·기능에서 뺍니다.
     읽지 못하면 원래 숫자를 그대로 보여 주고 상태만 남깁니다(사이트·통계는 그대로). */
  function periodStartIso(days) {
    var start = Date.now() - ((Math.max(1, days) - 1) * 86400000);
    var k = kstDay(start) + 'T00:00:00+09:00';
    return new Date(Date.parse(k)).toISOString();
  }
  function sampleCount() { return S.samples.visits.length + S.samples.events.length; }
  function loadSamples(force) {
    var st = S.samples;
    if (st.busy || !online()) return;
    if (!force && st.state === 'ready' && Date.now() - st.at < 120000) return;
    st.busy = true;
    st.state = 'loading';
    var since = encodeURIComponent(periodStartIso(S.stats.days));
    var or = encodeURIComponent(sampleOrFilter());
    var jobs = [
      ['site_visits', 'select=created_at,device_type,visitor_key,session_id'],
      ['site_events', 'select=created_at,event_name,session_id']
    ].map(function (t) {
      return rest(t[0] + '?' + t[1] + '&created_at=gte.' + since + '&or=' + or + '&limit=1000', { auth: true })
        .then(function (r) {
          if (r.status === 401 || r.status === 403) return { err: 'forbidden' };
          if (!r.ok) return { err: 'HTTP ' + r.status };
          return r.json().then(function (j) { return { rows: Array.isArray(j) ? j : [] }; },
            function () { return { err: 'json' }; });
        }, function (e) { return { err: String((e && e.message) || e) }; });
    });
    Promise.all(jobs).then(function (res) {
      st.busy = false;
      var bad = res.filter(function (x) { return x.err; })[0];
      if (bad) { st.state = 'err'; st.err = bad.err; }
      else {
        st.visits = res[0].rows || [];
        st.events = res[1].rows || [];
        st.state = 'ready'; st.err = '';
        st.at = Date.now();
      }
      if (S.tab === 'stats') render();
    });
  }
  /* 표본 행을 빼는 계산 — 원래 객체는 건드리지 않고 복사본을 돌려줍니다. */
  function adjustStats(d) {
    var st = S.samples;
    if (!d || st.state !== 'ready' || !sampleCount()) return d;
    var today = kstDay();
    var byDay = {}, dayU = {}, byHour = {}, byDev = {}, keyDay = {}, keyToday = {};
    st.visits.forEach(function (r) {
      var t = Date.parse(r.created_at || '');
      if (!t) return;
      var day = kstDay(t), hr = new Date(t + 9 * 3600000).getUTCHours();
      var key = String(r.visitor_key || r.session_id || day + hr + Math.random());
      byDay[day] = (byDay[day] || 0) + 1;
      byHour[hr] = (byHour[hr] || 0) + 1;
      var dev = r.device_type || 'unknown';
      byDev[dev] = (byDev[dev] || 0) + 1;
      if (!(key in keyDay)) { keyDay[key] = day; dayU[day] = (dayU[day] || 0) + 1; }
      if (day === today && !(key in keyToday)) { keyToday[key] = 1; }
    });
    var feat = {};
    st.events.forEach(function (r) {
      var k = String(r.event_name || '—');
      feat[k] = (feat[k] || 0) + 1;
    });
    var uTotal = Object.keys(keyDay).length, uToday = Object.keys(keyToday).length;
    var clamp0 = function (v) { return Math.max(0, v); };
    return {
      days: d.days,
      totalV: clamp0(d.totalV - st.visits.length), totalU: clamp0(d.totalU - uTotal),
      todayV: clamp0(d.todayV - (byDay[today] || 0)), todayU: clamp0(d.todayU - uToday),
      daily: d.daily.map(function (x) {
        return { day: x.day, v: clamp0(x.v - (byDay[x.day] || 0)), u: clamp0(x.u - (dayU[x.day] || 0)) };
      }),
      hourly: d.hourly.map(function (x) { return { hr: x.hr, v: clamp0(x.v - (byHour[x.hr] || 0)) }; }),
      devices: d.devices.map(function (x) { return { k: x.k, c: clamp0(x.c - (byDev[x.k] || 0)) }; }),
      features: d.features.map(function (x) { return { k: x.k, c: clamp0(x.c - (feat[x.k] || 0)) }; }),
      keyDay: keyDay, dayU: dayU, byDev: byDev, byHour: byHour
    };
  }
  function sampleSql() {
    var q1 = "delete from public.site_visits\n  where session_id like 'probe-%' or visitor_key like 'probe-%'\n     or session_id like 'test-%'  or visitor_key like 'test-%';";
    var q2 = "delete from public.site_events\n  where session_id like 'probe-%' or session_id like 'test-%';";
    return '<pre class="dev-sql">' + esc(q1 + '\n' + q2) + '</pre>';
  }
  function sampleNote() {
    var st = S.samples, n = sampleCount();
    if (st.state === 'loading') return '<p class="dev-cap dev-sample">검사 표본을 확인하는 중…</p>';
    if (st.state === 'err') {
      return '<p class="dev-cap dev-sample">검사 표본 목록을 읽지 못했습니다(' + esc(st.err) + '). ' +
        '숫자는 서버 RPC 그대로입니다 — 관리자 로그인이면 다시 확인해 주세요.</p>';
    }
    if (!n) return '<p class="dev-cap dev-sample">검사 표본(probe-* · test-*)은 없습니다. 자동 검사는 기록 단계에서도 걸러집니다.</p>';
    var extra = '';
    if (st.purge === 'deleted') extra = ' 표본을 지웠습니다.';
    else if (st.purge === 'none') extra = ' 서버 권한상 지우지 못했습니다 — 아래 SQL을 Supabase SQL Editor에서 실행해 주세요.';
    else if (st.purge && st.purge.indexOf('forbidden') === 0) extra = ' 관리자 세션이 아니라 지울 수 없습니다.';
    else if (st.purge && st.purge.indexOf('error') === 0) extra = ' 지우기 실패(' + esc(st.purge.slice(6)) + ').';
    return '<div class="dev-sample"><p><b>검사 표본 ' + comma(n) + '건</b>을 위 숫자에서 뺐습니다' +
      '(방문 ' + comma(st.visits.length) + ' · 기능 ' + comma(st.events.length) + ').' + extra + '</p>' +
    (st.purge === 'none' ? sampleSql() : '') +
      '<div class="dev-acts"><button class="dev-btn dev-btn-del" type="button" id="devSamplePurge"' + (st.busy ? ' disabled' : '') + '>🗑 표본 지우기</button>' +
      '<button class="dev-btn" type="button" id="devSampleReload">↻ 다시 확인</button></div></div>';
  }
  function purgeSamples() {
    var st = S.samples;
    if (st.busy) return;
    var n = sampleCount();
    if (!n) { toast('지울 검사 표본이 없습니다.'); return; }
    if (!window.confirm('검사 표본 ' + n + '건을 Supabase에서 지울까요? 되돌릴 수 없습니다.')) return;
    st.busy = true; st.purge = '';
    if (S.tab === 'stats') render();
    var since = encodeURIComponent(periodStartIso(S.stats.days));
    var or = encodeURIComponent(sampleOrFilter());
    Promise.all(['site_visits', 'site_events'].map(function (t) {
      return rest(t + '?created_at=gte.' + since + '&or=' + or, {
        method: 'DELETE', auth: true, headers: { Prefer: 'return=representation' }
      }).then(function (r) {
        if (r.status === 401 || r.status === 403) throw new Error('forbidden');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json().then(function (j) { return Array.isArray(j) ? j.length : 0; });
      });
    })).then(function (ns) {
      st.busy = false;
      var total = num(ns[0]) + num(ns[1]);
      if (!total) { st.purge = 'none'; render(); return; }
      st.purge = 'deleted';
      st.visits = []; st.events = []; st.state = 'ready'; st.at = Date.now();
      toast('검사 표본 ' + total + '건을 지웠습니다.');
      loadStats(true);
    }, function (e) {
      st.busy = false;
      st.purge = (String((e && e.message) || e) === 'forbidden') ? 'forbidden' : 'error:' + String((e && e.message) || e);
      render();
    });
  }

  function viewStats() {
    var d = adjustStats(S.stats.data);
    if (S.stats.state === 'forbidden') {
      return '<div class="dev-empty"><b>관리자 세션이 아니라 통계를 받지 못했습니다.</b>' +
        '<p>서버 함수 <code>dev_dashboard_stats</code> 가 <code>forbidden</code> 을 돌려줬습니다. ' +
        '개발자 계정(<code>lucasorange@naver.com</code>)으로 다시 로그인해 주세요.</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="stats">다시 확인</button></div>';
    }
    if (['loading', 'idle'].indexOf(S.stats.state) >= 0 && !d) {
      return '<div class="dev-loading"><span class="dev-spin" aria-hidden="true"></span> 접속 통계를 불러오는 중…</div>';
    }
    if (S.stats.state === 'err') {
      return '<div class="dev-empty"><b>통계를 불러오지 못했습니다.</b>' +
        '<p>' + esc(S.stats.err || '연결을 확인해 주세요.') + '</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="stats">다시 시도</button></div>';
    }
    if (!d) {
      return '<div class="dev-empty"><b>아직 기록이 없습니다.</b><p>방문이 쌓이면 그래프가 그려집니다.</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="stats">새로고침</button></div>';
    }
    var days = S.stats.days;
    var daily = fillDaily(d.daily, days);
    var hourly = fillHourly(d.hourly);
    var maxDay = daily.reduce(function (m, x) { return Math.max(m, x.v, x.u); }, 0);
    var sumV = daily.reduce(function (a, x) { return a + x.v; }, 0);
    var sumU = daily.reduce(function (a, x) { return a + x.u; }, 0);

    var head = '<div class="dev-row dev-row-between dev-sec-head">' +
      '<div class="dev-seg" role="group" aria-label="기간">' +
      [7, 14, 30].map(function (n) {
        return '<button class="dev-seg-btn' + (days === n ? ' is-active' : '') + '" type="button" data-dev-days="' + n + '">' + n + '일</button>';
      }).join('') + '</div>' +
      '<div class="dev-row-gap"><span class="dev-when">' + (S.stats.at ? hmKst(S.stats.at) + ' 갱신' : '') + '</span>' +
      '<button class="mini-btn" type="button" data-dev-refresh="stats">↻ 새로고침</button></div></div>';

    var summary = '<div class="dev-mini-kpis">' +
      miniKpi('기간 접속', comma(sumV), sumU ? '순방문 ' + comma(sumU) : days + '일 합계') +
      miniKpi('하루 평균 접속', (sumV / days).toFixed(1), '방문 기록') +
      miniKpi('오늘 접속', comma(d.todayV), '순방문 ' + comma(d.todayU)) +
      miniKpi('누적 접속', comma(d.totalV), '순방문 ' + comma(d.totalU)) +
      '</div>';

    var dailyCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>일별 접속 · 순방문자 추이</h3>' +
      '<div class="dev-legend"><span><i class="lg-bar"></i>접속(방문)</span><span><i class="lg-line"></i>순방문자(UV)</span></div></div>' +
      svgBarLine(daily, { barKey: 'v', lineKey: 'u' }) +
      '<p class="dev-cap">막대 = 그날 접속 수 · 선 = 서로 다른 방문자(UV). ' +
      '가장 높은 날 접속 <b>' + comma(maxDay) + '</b>.</p></section>';

    var hourCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>시간대별 접속 패턴</h3><span class="dev-hint">0~23시 KST · ' + days + '일 합계</span></div>' +
      svgHourly(hourly) +
      '<p class="dev-cap">' + peakHourText(hourly) + '</p></section>';

    var weekCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>요일별 접속</h3><span class="dev-hint">최근 ' + days + '일</span></div>' +
      svgWeekday(weekdayBars(daily)) +
      '<p class="dev-cap">어느 요일에 사람이 모이는지 봅니다. 새 기능·공지는 그 요일 전에 준비하는 편이 좋습니다.</p></section>';

    var devCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>기기 · 화면 비율</h3><span class="dev-hint">방문 기록 기준</span></div>' +
      svgDonut(deviceSegments(d.devices)) +
      '</section>';

    var featCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>인기 탭 · 기능 사용 순위</h3><span class="dev-hint">세션당 1회 집계</span></div>' +
      svgFeatureBars(d.features) +
      '<p class="dev-cap">낮은 항목은 숨기거나 순서를 바꾸는 판단에 쓰세요. 상위 16개까지 표시합니다.</p></section>';

    var rowsAll = S.members.all || [];
    var postSum = rowsAll.reduce(function (a, m) { return a + num(m.posts); }, 0);
    var photoSum = rowsAll.reduce(function (a, m) { return a + num(m.photos); }, 0);
    var commCard = '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>커뮤니티 · 회원 활동</h3>' +
      '<span class="dev-hint">' + (rowsAll.length ? '회원 ' + comma(rowsAll.length) + '명 기준' : '명단 준비 중') + '</span></div>' +
      svgSimpleBars([
        { label: '가입 회원', v: rowsAll.length, color: CH.bar2 },
        { label: '회원이 쓴 글', v: postSum, color: CH.bar },
        { label: '회원이 올린 사진', v: photoSum, color: CH.bar },
        { label: '승인 대기 글', v: S.pending.posts.length || 0, color: '#ff7a6e' },
        { label: '승인 대기 댓글', v: S.pending.comments.length || 0, color: '#ff7a6e' },
        { label: '승인 대기 사진', v: S.pending.photos.length || 0, color: '#ff7a6e' }
      ]) +
      '<p class="dev-cap">승인 대기 숫자가 회원 활동에 비해 크면 검토가 밀린 것입니다 — 승인 대기 탭에서 바로 정리할 수 있습니다.</p></section>';

    return head + summary + sampleNote() + dailyCard + hourCard +
      '<div class="dev-grid2">' + weekCard + devCard + '</div>' +
      '<div class="dev-grid2">' + featCard + commCard + '</div>' +
      '<p class="dev-muted dev-foot-note">개발자 계정의 방문은 기본으로 집계에서 빠집니다(상태·디버그 탭에서 변경). ' +
      '봇·자동 검사(navigator.webdriver · HeadlessChrome · Playwright UA)도 남기지 않고, ' +
      '이미 쌓인 표본(probe-* · test-*)은 위에서 걸러 보여 줍니다.</p>';
  }

  function miniKpi(label, value, note) {
    return '<div class="dev-mini-kpi"><span>' + esc(label) + '</span><b>' + esc(value) + '</b><small>' + esc(note) + '</small></div>';
  }
  function peakHourText(hourly) {
    var best = { hr: -1, v: -1 };
    hourly.forEach(function (h) { if (h.v > best.v) best = h; });
    if (best.hr < 0 || best.v <= 0) return '아직 시간대 기록이 없습니다.';
    return '가장 붐비는 시간은 <b>' + best.hr + '시</b> (' + comma(best.v) + '회). ' +
      '이 시간에 승인·공지를 올리면 눈에 닿기 쉽습니다.';
  }
  function deviceSegments(devices) {
    var colors = { mobile: '#7ee0c0', tablet: '#8ab6ff', desktop: '#ffd479', unknown: '#6b7791' };
    return (devices || []).map(function (x) {
      return { name: deviceName(x.k), key: x.k, n: num(x.c), color: colors[x.k] || colors.unknown };
    });
  }

  /* ------------------------------------------------------- 탭 3 · 회원 명단 */
  function loadMembers(force) {
    if (S.members.busy) return;
    if (!force && S.members.state === 'ready' && Date.now() - S.members.at < 60000) return;
    S.members.busy = true;
    S.members.state = 'loading';
    var body = document.getElementById('devBody');
    if (body && S.tab === 'members') body.innerHTML = viewMembers();
    rpc('dev_user_directory', {}, true).then(function (r) {
      S.members.busy = false;
      if (!r.ok) {
        var msg = String((r.json && (r.json.message || r.json.hint)) || '');
        S.members.state = /forbidden/i.test(msg) ? 'forbidden' : 'err';
        S.members.err = /forbidden/i.test(msg) ? 'forbidden' : ('HTTP ' + r.status + ' · ' + msg);
        render();
        return;
      }
      var rows = Array.isArray(r.json) ? r.json : ((r.json && r.json.rows) || []);
      S.members.all = rows;
      S.members.total = rows.length;
      S.members.state = 'ready';
      S.members.at = Date.now();
      applyMemberFilter();
      render();
    }).catch(function (e) {
      S.members.busy = false;
      S.members.state = 'err';
      S.members.err = String((e && e.message) || e);
      render();
    });
  }

  function applyMemberFilter() {
    var q = String(S.members.q || '').toLowerCase();
    var all = S.members.all || [];
    S.members.rows = !q ? all.slice() : all.filter(function (m) {
      return String(m.nick || '').toLowerCase().indexOf(q) >= 0 ||
        String(m.email || '').toLowerCase().indexOf(q) >= 0;
    });
  }

  function viewMembers() {
    if (S.members.state === 'forbidden') {
      return '<div class="dev-empty"><b>관리자 세션이 아니라 명단을 받지 못했습니다.</b>' +
        '<p>서버 함수 <code>dev_user_directory</code> 가 <code>forbidden</code> 을 돌려줬습니다. ' +
        '개발자 계정으로 다시 로그인해 주세요.</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="members">다시 확인</button></div>';
    }
    if (['loading', 'idle'].indexOf(S.members.state) >= 0 && !S.members.rows.length) {
      return '<div class="dev-loading"><span class="dev-spin" aria-hidden="true"></span> 회원 명단을 불러오는 중…</div>';
    }
    if (S.members.state === 'err') {
      return '<div class="dev-empty"><b>회원 명단을 불러오지 못했습니다.</b>' +
        '<p>' + esc(S.members.err || '연결을 확인해 주세요.') + '</p>' +
        '<button class="mini-btn" type="button" data-dev-refresh="members">다시 시도</button></div>';
    }
    var rows = S.members.rows || [];
    var all = S.members.all || [];
    var postSum = all.reduce(function (a, m) { return a + num(m.posts); }, 0);
    var photoSum = all.reduce(function (a, m) { return a + num(m.photos); }, 0);
    var head = '<div class="dev-row dev-row-between dev-sec-head">' +
      '<div class="dev-chips"><span class="dev-chip">👥 총 회원 <b>' + comma(all.length) + '</b></span>' +
      '<span class="dev-chip">📝 회원 글 <b>' + comma(postSum) + '</b></span>' +
      '<span class="dev-chip">📸 회원 사진 <b>' + comma(photoSum) + '</b></span></div>' +
      '<div class="dev-row-gap"><input type="search" id="devMemberQ" class="dev-search" placeholder="닉네임 · 이메일 검색" value="' + esc(S.members.q) + '" aria-label="회원 검색">' +
      '<button class="mini-btn" type="button" data-dev-refresh="members">↻</button></div></div>';

    if (!rows.length) {
      return head + '<div class="dev-empty"><b>' + (S.members.q ? '조건에 맞는 회원이 없습니다.' : '아직 가입한 회원이 없습니다.') + '</b>' +
        '<p>' + (S.members.q ? '검색어를 지워 보세요.' : '첫 회원이 가입하면 여기에서 활동을 볼 수 있습니다.') + '</p></div>';
    }
    var cards = rows.map(function (m) {
      var nick = m.nick || String(m.email || '').split('@')[0] || '회원';
      var acts = num(m.posts) + num(m.photos);
      return '<article class="dev-mem">' +
        '<div class="dev-mem-top"><b>' + esc(nick) + '</b>' +
        '<span class="dev-mem-mail">' + esc(m.email || '이메일 없음') + '</span></div>' +
        '<div class="dev-mem-meta">' +
        '<span>가입 ' + esc(fmtKst(m.created_at || m.joined)) + '</span>' +
        '<span>최근 로그인 ' + esc(ago(m.last_sign_in_at || m.lastSeen)) + '</span>' +
        '</div>' +
        '<div class="dev-mem-counts">' +
        '<span>📝 글 <b>' + comma(m.posts) + '</b></span>' +
        '<span>📸 사진 <b>' + comma(m.photos) + '</b></span>' +
        '<span class="dev-mem-sum">활동 ' + comma(acts) + '건</span>' +
        '</div></article>';
    }).join('');
    return head + '<div class="dev-mem-list">' + cards + '</div>' +
      '<p class="dev-muted dev-foot-note">정렬: 최근 로그인 순 · 최대 200명. 이메일은 관리자에게만 보입니다.</p>';
  }

  /* --------------------------------------------------- 탭 4 · 상태 · 디버그 */
  function viewStatus() {
    var st = liveState();
    return '<div class="dev-status">' +
      statusCardApp(st) +
      statusCardApi() +
      statusCardSensor(st) +
      statusCardStorage() +
      '</div>';
  }

  function statusCardApp(st) {
    var swTxt = '지원 안 함';
    if (navigator.serviceWorker) swTxt = navigator.serviceWorker.controller ? '활성(제어 중)' : '등록됨 · 대기';
    return '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>앱 · 서비스 워커</h3><span class="dev-hint">' + esc(st.screen) + '</span></div>' +
      '<dl class="dev-dl">' +
      dlRow('앱 판', appVersion()) +
      dlRow('화면 모드', st.layout + ' (' + st.w + '×' + st.h + ' · DPR ' + st.dpr + ')') +
      dlRow('서비스 워커', swTxt) +
      dlRow('캐시', '<span data-dev-cache>확인 중…</span>') +
      dlRow('실행 형태', st.standalone ? '앱(홈 화면)' : '브라우저 탭') +
      '</dl>' +
      '<div class="dev-acts"><button class="dev-btn" type="button" id="devCacheClear">🧹 캐시 비우기 &amp; 새로고침</button></div>' +
      '</section>';
  }

  function statusCardApi() {
    var rows = S.apis.rows;
    var body;
    if (!rows.length) {
      body = '<p class="dev-muted">버튼을 누르면 <code>/api/gaia</code> · <code>/api/sat</code> · Supabase 를 실제로 호출해 응답 코드와 걸린 시간을 잽니다.</p>';
    } else {
      body = svgLatency(rows) + '<p class="dev-cap">' + apiSummary(rows) + '</p>';
    }
    return '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>API 연결 점검</h3>' +
      '<span class="dev-hint">' + (S.apis.at ? hmKst(S.apis.at) + ' 측정' : '미측정') + '</span></div>' +
      body +
      '<div class="dev-acts"><button class="dev-btn dev-btn-ok" type="button" id="devApiRun">▶ 전체 점검 실행</button></div>' +
      '</section>';
  }

  function statusCardSensor(st) {
    var g = st.geo;
    return '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>센서 · 위치 · 저장소</h3></div>' +
      '<dl class="dev-dl">' +
      dlRow('관측 지역', esc(g.name || '—') + (g.lat != null ? ' · ' + Number(g.lat).toFixed(4) + ', ' + Number(g.lon).toFixed(4) : '')) +
      dlRow('위치 소스', '<span class="dev-pill dev-pill-' + esc(g.source) + '">' + esc({ gps: 'GPS(자동)', manual: '직접 지정', default: '기본값' }[g.source] || g.source) + '</span>') +
      dlRow('위치 권한', '<span id="devPermCell">' + esc(st.perm) + '</span>') +
      dlRow('방향 센서', st.orient + (st.live ? ' · 방위 ' + Math.round(st.live.az) + '° · 고도 ' + Math.round(st.live.alt) + '°' : '')) +
      dlRow('저장소', 'localStorage ' + st.store.count + '키 · ' + bytes(st.store.bytes)) +
      '</dl>' +
      '<div class="dev-acts">' +
      '<button class="dev-btn" type="button" id="devLogAdmin">' + (logAdminOn() ? '✅ 개발자 방문도 기록 중' : '🚫 개발자 방문은 기록 안 함') + '</button>' +
      '<button class="dev-btn dev-btn-del" type="button" id="devReset">♻ 설정 초기화</button>' +
      '</div>' +
      '<p class="dev-cap">설정 초기화는 이 브라우저의 <code>bw.*</code> 값(관측지 · 글자 크기 · 딥스카이 · 환영 표시 등)을 지웁니다. ' +
      '로그인은 유지됩니다.</p>' +
      '</section>';
  }

  function statusCardStorage() {
    var st = liveState();
    var rows = st.store.list.slice(0, 10).map(function (k) {
      return '<div class="dev-key"><span class="dev-key-name">' + esc(k.key) + '</span>' +
        '<span class="dev-key-size">' + bytes(k.size) + '</span></div>';
    }).join('');
    return '<section class="dev-card2">' +
      '<div class="dev-card2-head"><h3>localStorage 키</h3><span class="dev-hint">' + st.store.count + '개 · ' + bytes(st.store.bytes) + '</span></div>' +
      (rows || '<p class="dev-muted">저장된 값이 없습니다.</p>') +
      '</section>';
  }

  function dlRow(k, v) {
    return '<div class="dev-dl-row"><dt>' + esc(k) + '</dt><dd>' + v + '</dd></div>';
  }

  function liveState() {
    var site = {};
    try {
      var s = (window.OneulBam && OneulBam.state && OneulBam.state.site) || {};
      site = {
        name: s.name || '—', lat: s.lat, lon: s.lon,
        source: s.gps ? 'gps' : (s.name === '사용자 지정' ? 'manual' : 'default')
      };
    } catch (e) { site = { name: '—', source: 'default' }; }
    var live = null;
    try {
      if (window.LiveSky && LiveSky.state) {
        var l = LiveSky.state();
        live = { az: num(l.az), alt: num(l.alt), sensor: !!l.sensor, gyro: !!l.gyro };
      }
    } catch (e2) { }
    var caches = [];
    var store = { count: 0, bytes: 0, list: [] };
    try {
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i);
        var v = localStorage.getItem(k) || '';
        var size = k.length + v.length;
        store.count++;
        store.bytes += size;
        store.list.push({ key: k, size: size });
      }
      store.list.sort(function (a, b) { return b.size - a.size; });
    } catch (e4) { }
    var perm = '확인 중';
    try { if (!navigator.geolocation) perm = '지원 안 함'; } catch (e5) { }
    var orient = '없음';
    try {
      if ('DeviceOrientationEvent' in window) {
        orient = (typeof DeviceOrientationEvent.requestPermission === 'function') ? '지원(iOS · 눌러야 허용)' : '지원';
      }
    } catch (e6) { }
    var standalone = false;
    try {
      standalone = navigator.standalone === true ||
        (window.matchMedia && (matchMedia('(display-mode: standalone)').matches || matchMedia('(display-mode: fullscreen)').matches));
    } catch (e7) { }
    return {
      layout: layoutNow(),
      screen: layoutNow() === 'mobile' ? '📱 모바일 화면' : (layoutNow() === 'tablet' ? '📲 태블릿 화면' : '🖥️ 데스크톱 화면'),
      w: window.innerWidth || 0, h: window.innerHeight || 0,
      dpr: (window.devicePixelRatio || 1).toFixed(2),
      caches: caches, standalone: standalone,
      geo: site, live: live, perm: perm, orient: orient, store: store
    };
  }
  function setText(id, t) {
    var el = document.getElementById(id);
    if (el) el.textContent = t;
  }

  /* 캐시 이름·위치 권한은 비동기 — 상태 탭이 그려진 뒤 채워 넣습니다. */
  function fillCaches() {
    if (!window.caches) { setTextByAttr('data-dev-cache', '지원 안 함'); return; }
    caches.keys().then(function (names) {
      setTextByAttr('data-dev-cache', names && names.length ? names.join(' · ') : '없음');
    }).catch(function () { setTextByAttr('data-dev-cache', '확인 실패'); });
  }
  function fillPerm() {
    try {
      if (!navigator.geolocation) { setText('devPermCell', '지원 안 함'); return; }
      if (!navigator.permissions || !navigator.permissions.query) { setText('devPermCell', '확인 불가'); return; }
      navigator.permissions.query({ name: 'geolocation' }).then(function (p) {
        setText('devPermCell', { granted: '허용', denied: '차단', prompt: '물어봄' }[p.state] || p.state);
      }).catch(function () { setText('devPermCell', '확인 불가'); });
    } catch (e) { setText('devPermCell', '확인 불가'); }
  }
  function setTextByAttr(attr, t) {
    var el = document.querySelector('[' + attr + ']');
    if (el) el.textContent = t;
  }

  function clearCaches() {
    if (!window.confirm('저장된 오프라인 캐시를 모두 지우고 새로고침할까요? 다음 접속에서 다시 받습니다.')) return;
    var jobs = [];
    if (window.caches) {
      jobs.push(caches.keys().then(function (names) {
        return Promise.all(names.map(function (n) { return caches.delete(n); }));
      }));
    }
    if (navigator.serviceWorker && navigator.serviceWorker.getRegistrations) {
      jobs.push(navigator.serviceWorker.getRegistrations().then(function (rs) {
        return Promise.all(rs.map(function (r) { return r.update().catch(function () { }); }));
      }));
    }
    Promise.all(jobs).then(function () {
      toast('캐시를 비웠습니다. 새로고침합니다.');
      setTimeout(function () { location.reload(); }, 400);
    }).catch(function () { location.reload(); });
  }

  function resetSettings() {
    var keep = 'bw.auth.session.v1';
    var keys = [], i;
    try { for (i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i)); } catch (e) { keys = []; }
    var targets = keys.filter(function (k) { return k && k !== keep && k.indexOf('bw.') === 0; });
    if (!targets.length) { toast('지울 설정이 없습니다.'); return; }
    if (!window.confirm('이 브라우저의 설정 ' + targets.length + '개(' + targets.slice(0, 4).join(', ') +
      (targets.length > 4 ? ' 외' : '') + ')를 지우고 처음 상태로 열까요? 로그인은 유지됩니다.')) return;
    try { targets.forEach(function (k) { localStorage.removeItem(k); }); } catch (e2) { }
    try { sessionStorage.clear(); } catch (e3) { }
    location.reload();
  }

  /* ---------------------------------------------------------- API 점검 */
  function runApiTests() {
    if (S.apis.state === 'running') return;
    S.apis.state = 'running';
    var btn = document.getElementById('devApiRun');
    if (btn) { btn.disabled = true; btn.textContent = '측정 중…'; }
    var list = [
      { id: 'gaia', label: '/api/gaia', url: '/api/gaia?ra=83.8221&dec=-5.3911&r=0.35&max=60&lo=14&hi=20.8&diag=1' },
      { id: 'sat', label: '/api/sat', url: '/api/sat' },
      { id: 'sb', label: 'Supabase RPC', sb: true }
    ];
    var rows = [];
    var chain = Promise.resolve();
    list.forEach(function (t) {
      chain = chain.then(function () {
        return probe(t).then(function (r) { rows.push(r); }, function (e) {
          rows.push({ id: t.id, label: t.label, ok: false, status: 0, ms: 0, note: String((e && e.message) || e) });
        });
      });
    });
    chain.then(function () {
      S.apis.state = 'done';
      S.apis.rows = rows;
      S.apis.at = Date.now();
      render();
    });
  }

  function probe(t) {
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    var p;
    if (t.sb) {
      p = rpc('pending_moderation_count', null, true).then(function (r) {
        return { ok: r.ok, status: r.status, ms: r.ms, note: r.ok ? '대기 ' + (num(r.json && r.json.board_posts) + num(r.json.board_comments) + num(r.json && r.json.sky_photos)) + '건' : '' };
      });
    } else {
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) { } }, SB.timeout) : 0;
      var opt = { cache: 'no-store' };
      if (ctrl) opt.signal = ctrl.signal;
      p = fetch(t.url, opt).then(function (r) {
        if (timer) clearTimeout(timer);
        var ms = ((window.performance && performance.now) ? performance.now() : Date.now()) - t0;
        var note = '';
        if (t.id === 'gaia' && r.ok) {
          return r.clone().json().then(function (j) {
            var src = j.src ? ' · ' + j.src : '';
            return { ok: true, status: r.status, ms: ms, note: (j.rel || '') + src + ' · 별 ' + (j.n != null ? j.n : '?') + '개' };
          })
            .catch(function () { return { ok: true, status: r.status, ms: ms, note: '' }; });
        }
        if (t.id === 'sat' && r.ok) {
          return r.clone().json().then(function (j) { return { ok: true, status: r.status, ms: ms, note: (j.sats ? j.sats.length : 0) + '기' }; })
            .catch(function () { return { ok: true, status: r.status, ms: ms, note: '' }; });
        }
        return { ok: r.ok, status: r.status, ms: ms, note: r.ok ? '' : 'HTTP ' + r.status };
      }, function (e) {
        if (timer) clearTimeout(timer);
        throw e;
      });
    }
    return p.then(function (r) {
      return { id: t.id, label: t.label, ok: !!r.ok, status: r.status, ms: Math.round(r.ms), note: r.note || '' };
    });
  }

  function apiSummary(rows) {
    var good = rows.filter(function (r) { return r.ok; }).length;
    var slow = rows.filter(function (r) { return r.ok && r.ms > 1500; }).length;
    return good + '/' + rows.length + ' 정상' + (slow ? ' · 느린 응답 ' + slow + '개(1.5초 초과)' : '') +
      '. GitHub Pages 판은 <code>/api/*</code> 가 없어 404 가 정상입니다.';
  }

  /* ==================================================================
     차트 — 바깥 라이브러리 없이 SVG 로 그립니다 (다크 테마 · 반응형)
     ================================================================== */
  var CH = { W: 760, bar: '#7ee0c0', bar2: '#8ab6ff', line: '#ffd479', grid: 'rgba(255,255,255,.08)', txt: '#9aa6c0' };

  function niceMax(v) {
    if (v <= 0) return 4;
    var p = Math.pow(10, Math.floor(Math.log10(v)));
    var n = v / p;
    var step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 4 ? 4 : n <= 5 ? 5 : 10;
    return step * p;
  }
  function svgOpen(h) {
    return '<svg class="dev-svg" viewBox="0 0 ' + chartW() + ' ' + h + '" role="img" preserveAspectRatio="xMidYMid meet">';
  }
  /* 좁은 화면에서는 viewBox 자체를 좁혀 글자가 작아지지 않게 합니다(760 → 380). */
  function chartW() {
    try { return (window.innerWidth || 760) <= 620 ? 380 : 760; } catch (e) { return 760; }
  }
  function isNarrow() { return chartW() < 500; }

  function svgBarLine(rows, opt) {
    var W = chartW(), nar = isNarrow();
    var H = nar ? 196 : 232;
    var pad = { l: nar ? 30 : 44, r: nar ? 8 : 14, t: 14, b: 26 };
    var n = Math.max(1, rows.length);
    var iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    var max = 1;
    rows.forEach(function (r) { max = Math.max(max, num(r[opt.barKey]), num(r[opt.lineKey])); });
    max = niceMax(max);
    var step = iw / n;
    var bw = Math.max(2, Math.min(28, step * 0.58));
    var s = [svgOpen(H)];
    for (var g = 0; g <= 4; g++) {
      var y = pad.t + ih - (ih * g / 4);
      s.push('<line x1="' + pad.l + '" y1="' + y.toFixed(1) + '" x2="' + (W - pad.r) + '" y2="' + y.toFixed(1) + '" stroke="' + CH.grid + '"/>');
      s.push('<text x="' + (pad.l - 6) + '" y="' + (y + 4).toFixed(1) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' + Math.round(max * g / 4) + '</text>');
    }
    rows.forEach(function (r, i) {
      var v = num(r[opt.barKey]);
      var hh = ih * (v / max);
      var x = pad.l + step * i + (step - bw) / 2;
      var y2 = pad.t + ih - hh;
      if (v > 0) s.push('<rect x="' + x.toFixed(1) + '" y="' + y2.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1, hh).toFixed(1) + '" rx="2" fill="' + CH.bar + '" opacity="0.82"><title>' + esc(r.label) + ' · 접속 ' + v + '</title></rect>');
    });
    var pts = rows.map(function (r, i) {
      var x = pad.l + step * i + step / 2;
      var y = pad.t + ih - ih * (num(r[opt.lineKey]) / max);
      return x.toFixed(1) + ',' + y.toFixed(1);
    });
    s.push('<polyline points="' + pts.join(' ') + '" fill="none" stroke="' + CH.line + '" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" opacity="0.95"/>');
    rows.forEach(function (r, i) {
      var x = pad.l + step * i + step / 2;
      var y = pad.t + ih - ih * (num(r[opt.lineKey]) / max);
      s.push('<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="2.4" fill="' + CH.line + '"><title>' + esc(r.label) + ' · 순방문자 ' + num(r[opt.lineKey]) + '</title></circle>');
    });
    var every = Math.ceil(n / (nar ? 5 : 8));
    rows.forEach(function (r, i) {
      if (i % every !== 0 && i !== n - 1) return;
      var x = pad.l + step * i + step / 2;
      s.push('<text x="' + x.toFixed(1) + '" y="' + (H - 8) + '" fill="' + CH.txt + '" font-size="10" text-anchor="middle">' + esc(r.label) + '</text>');
    });
    s.push('</svg>');
    return s.join('');
  }

  function svgHourly(hourly) {
    var W = chartW(), nar = isNarrow();
    var H = nar ? 168 : 190;
    var pad = { l: nar ? 26 : 40, r: nar ? 8 : 12, t: 14, b: 24 };
    var iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    var peak = hourly.reduce(function (b, h) { return h.v > b.v ? h : b; }, { hr: -1, v: 0 });
    var max = niceMax(hourly.reduce(function (m, h) { return Math.max(m, h.v); }, 0));
    var step = iw / 24, bw = step * 0.58;
    var s = [svgOpen(H)];
    for (var g = 0; g <= 4; g++) {
      var y = pad.t + ih - ih * g / 4;
      s.push('<line x1="' + pad.l + '" y1="' + y.toFixed(1) + '" x2="' + (W - pad.r) + '" y2="' + y.toFixed(1) + '" stroke="' + CH.grid + '"/>');
      s.push('<text x="' + (pad.l - 5) + '" y="' + (y + 4).toFixed(1) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' + Math.round(max * g / 4) + '</text>');
    }
    hourly.forEach(function (h, i) {
      var hv = ih * (h.v / max);
      var x = pad.l + step * i + (step - bw) / 2;
      var y = pad.t + ih - hv;
      var isPeak = h.hr === peak.hr && h.v > 0;
      var night = (h.hr >= 19 || h.hr <= 5);
      if (h.v > 0) s.push('<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1, hv).toFixed(1) + '" rx="2" fill="' + (isPeak ? CH.line : (night ? CH.bar2 : CH.bar)) + '" opacity="' + (isPeak ? '1' : '0.82') + '"><title>' + h.hr + '시 · 접속 ' + h.v + '회</title></rect>');
      if (i % (nar ? 6 : 3) === 0) s.push('<text x="' + (pad.l + step * i + step / 2).toFixed(1) + '" y="' + (H - 7) + '" fill="' + CH.txt + '" font-size="10" text-anchor="middle">' + h.hr + '</text>');
    });
    if (peak.v > 0) {
      var px = pad.l + step * peak.hr + step / 2;
      s.push('<text x="' + Math.min(W - pad.r - 12, Math.max(pad.l + 12, px)).toFixed(1) + '" y="' + (pad.t + ih - ih * (peak.v / max) - 5).toFixed(1) + '" fill="' + CH.line + '" font-size="10" font-weight="700" text-anchor="middle">피크 ' + peak.hr + '시</text>');
    }
    s.push('</svg>');
    return s.join('');
  }

  function svgWeekday(bars) {
    var W = chartW(), nar = isNarrow();
    var H = nar ? 160 : 176;
    var pad = { l: nar ? 26 : 40, r: nar ? 8 : 12, t: 16, b: 24 };
    var iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    var max = niceMax(bars.reduce(function (m, b) { return Math.max(m, b.v); }, 0));
    var step = iw / 7, bw = Math.min(nar ? 30 : 46, step * 0.55);
    var s = [svgOpen(H)];
    for (var g = 0; g <= 4; g++) {
      var y = pad.t + ih - ih * g / 4;
      s.push('<line x1="' + pad.l + '" y1="' + y.toFixed(1) + '" x2="' + (W - pad.r) + '" y2="' + y.toFixed(1) + '" stroke="' + CH.grid + '"/>');
      s.push('<text x="' + (pad.l - 5) + '" y="' + (y + 4).toFixed(1) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' + Math.round(max * g / 4) + '</text>');
    }
    var peak = bars.reduce(function (b, x) { return x.v > b.v ? x : b; }, { v: 0 });
    bars.forEach(function (b, i) {
      var hv = ih * (b.v / max);
      var x = pad.l + step * i + (step - bw) / 2;
      var y = pad.t + ih - hv;
      var hot = b.v === peak.v && b.v > 0;
      if (b.v > 0) s.push('<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1, hv).toFixed(1) + '" rx="4" fill="' + (hot ? CH.line : CH.bar) + '" opacity="' + (hot ? '1' : '0.8') + '"><title>' + esc(b.label) + '요일 · 접속 ' + b.v + '회 · 하루 평균 ' + b.avg.toFixed(1) + '</title></rect>');
      s.push('<text x="' + (pad.l + step * i + step / 2).toFixed(1) + '" y="' + (H - 7) + '" fill="' + CH.txt + '" font-size="10" text-anchor="middle">' + esc(b.label) + '</text>');
    });
    s.push('</svg>');
    return s.join('');
  }

  /* 커뮤니티 · 회원 활동 요약 — 값이 작은 묶음도 한눈에 비교합니다. */
  function svgSimpleBars(items) {
    var W = chartW(), nar = isNarrow();
    var rowH = 26;
    var H = Math.max(96, items.length * rowH + 12);
    var pad = { l: nar ? 84 : 122, r: nar ? 40 : 74, t: 6, b: 6 };
    var iw = W - pad.l - pad.r;
    var max = items.reduce(function (m, x) { return Math.max(m, x.v); }, 0) || 1;
    var s = [svgOpen(H)];
    items.forEach(function (it, i) {
      var y = pad.t + i * rowH;
      var w = iw * (it.v / max);
      s.push('<text x="' + (pad.l - 6) + '" y="' + (y + 15) + '" fill="#eef2fb" font-size="10.5" text-anchor="end">' + esc(it.label) + '</text>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 5) + '" width="' + iw + '" height="14" rx="7" fill="rgba(255,255,255,.05)"/>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 5) + '" width="' + Math.max(2, w).toFixed(1) + '" height="14" rx="7" fill="' + (it.color || CH.bar) + '" opacity="0.85"><title>' + esc(it.label) + ' ' + comma(it.v) + '</title></rect>');
      s.push('<text x="' + (W - 6) + '" y="' + (y + 16) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' + comma(it.v) + '</text>');
    });
    s.push('</svg>');
    return s.join('');
  }

  function svgDonut(segs) {
    var W = chartW(), nar = isNarrow();
    var total = segs.reduce(function (a, b) { return a + b.n; }, 0);
    var H = nar ? 176 : 210;
    var cx = nar ? 78 : 150, cy = H / 2, r = nar ? 42 : 66, sw = nar ? 18 : 26;
    var s = [svgOpen(H)];
    if (!total) {
      s.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="' + CH.grid + '" stroke-width="' + sw + '"/>');
      s.push('<text x="' + cx + '" y="' + (cy + 5) + '" fill="' + CH.txt + '" font-size="11" text-anchor="middle">기록 없음</text>');
      s.push('</svg>');
      return s.join('') + '<p class="dev-cap">방문이 쌓이면 모바일 / 태블릿 / 데스크톱 비율이 표시됩니다.</p>';
    }
    var C = 2 * Math.PI * r;
    var acc = 0;
    segs.forEach(function (g) {
      var frac = g.n / total;
      var len = C * frac;
      s.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="' + g.color + '" stroke-width="' + sw + '" ' +
        'stroke-dasharray="' + len.toFixed(2) + ' ' + (C - len).toFixed(2) + '" ' +
        'stroke-dashoffset="' + (-acc).toFixed(2) + '" transform="rotate(-90 ' + cx + ' ' + cy + ')" opacity="0.9"><title>' +
        esc(g.name) + ' ' + comma(g.n) + ' (' + Math.round(frac * 100) + '%)</title></circle>');
      acc += len;
    });
    s.push('<text x="' + cx + '" y="' + (cy - 1) + '" fill="#eef2fb" font-size="' + (nar ? 16 : 22) + '" font-weight="700" text-anchor="middle">' + comma(total) + '</text>');
    s.push('<text x="' + cx + '" y="' + (cy + (nar ? 14 : 18)) + '" fill="' + CH.txt + '" font-size="' + (nar ? 9 : 11) + '" text-anchor="middle">방문 기록</text>');
    var lx = nar ? 148 : 285;
    var ly = nar ? 40 : 44;
    var gap = nar ? 28 : 30;
    segs.forEach(function (g) {
      s.push('<rect x="' + lx + '" y="' + ly + '" width="10" height="10" rx="3" fill="' + g.color + '"/>');
      s.push('<text x="' + (lx + 16) + '" y="' + (ly + 9) + '" fill="#eef2fb" font-size="' + (nar ? 10 : 12) + '">' + esc(g.name) + '</text>');
      s.push('<text x="' + (W - 6) + '" y="' + (ly + 9) + '" fill="' + CH.txt + '" font-size="' + (nar ? 10 : 12) + '" text-anchor="end">' +
        Math.round(g.n / total * 100) + '% · ' + comma(g.n) + '</text>');
      ly += gap;
    });
    s.push('</svg>');
    return s.join('');
  }

  function svgFeatureBars(list) {
    var items = (list || []).slice(0, 16);
    var W = chartW(), nar = isNarrow();
    var rowH = 26;
    var H = Math.max(120, items.length * rowH + 18);
    var pad = { l: nar ? 86 : 128, r: nar ? 58 : 80, t: 8, b: 8 };
    var iw = W - pad.l - pad.r;
    var max = items.reduce(function (m, x) { return Math.max(m, num(x.c)); }, 0) || 1;
    var total = items.reduce(function (a, b) { return a + num(b.c); }, 0) || 1;
    var s = [svgOpen(H)];
    if (!items.length) {
      s.push('<text x="' + (W / 2) + '" y="' + (H / 2) + '" fill="' + CH.txt + '" font-size="11" text-anchor="middle">아직 사용 기록이 없습니다</text>');
      s.push('</svg>');
      return s.join('');
    }
    items.forEach(function (it, i) {
      var y = pad.t + i * rowH;
      var w = iw * (num(it.c) / max);
      var pct = Math.round(num(it.c) / total * 100);
      s.push('<text x="' + (pad.l - 6) + '" y="' + (y + 15) + '" fill="#eef2fb" font-size="10.5" text-anchor="end">' + esc(featureName(it.k)) + '</text>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 5) + '" width="' + iw + '" height="14" rx="7" fill="rgba(255,255,255,.05)"/>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 5) + '" width="' + Math.max(2, w).toFixed(1) + '" height="14" rx="7" fill="' + (i < 3 ? CH.line : CH.bar) + '" opacity="0.85"><title>' + esc(featureName(it.k)) + ' ' + comma(it.c) + '회</title></rect>');
      s.push('<text x="' + (W - 6) + '" y="' + (y + 16) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' + comma(it.c) + ' · ' + pct + '%</text>');
    });
    s.push('</svg>');
    return s.join('');
  }

  function svgLatency(rows) {
    var W = chartW(), nar = isNarrow();
    var rowH = 34, H = 16 + rows.length * rowH;
    var pad = { l: nar ? 84 : 116, r: nar ? 76 : 96, t: 8, b: 8 };
    var iw = W - pad.l - pad.r;
    var max = Math.max(300, rows.reduce(function (m, r) { return Math.max(m, num(r.ms)); }, 0));
    var s = [svgOpen(H)];
    rows.forEach(function (r, i) {
      var y = pad.t + i * rowH;
      var w = iw * Math.min(1, num(r.ms) / max);
      var color = !r.ok ? '#ff7a6e' : (num(r.ms) > 1500 ? '#ffd479' : '#7ee0c0');
      s.push('<text x="' + (pad.l - 6) + '" y="' + (y + 16) + '" fill="#eef2fb" font-size="10.5" text-anchor="end">' + esc(r.label) + '</text>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 6) + '" width="' + iw + '" height="14" rx="7" fill="rgba(255,255,255,.05)"/>');
      s.push('<rect x="' + pad.l + '" y="' + (y + 6) + '" width="' + Math.max(3, w).toFixed(1) + '" height="14" rx="7" fill="' + color + '" opacity="0.88"><title>' + esc(r.label) + ' ' + comma(r.ms) + 'ms · HTTP ' + r.status + (r.note ? ' · ' + esc(r.note) : '') + '</title></rect>');
      s.push('<text x="' + (W - 6) + '" y="' + (y + 17) + '" fill="' + CH.txt + '" font-size="10" text-anchor="end">' +
        (r.ok ? r.status + ' · ' + comma(r.ms) + 'ms' : 'HTTP ' + (r.status || 'ERR') + ' 실패') + '</text>');
    });
    s.push('</svg>');
    var notes = rows.filter(function (r) { return r.note; }).map(function (r) {
      return esc(r.label) + ' ' + esc(r.note);
    });
    return s.join('') + (notes.length ? '<p class="dev-cap">' + notes.join(' · ') + '</p>' : '');
  }

  /* ------------------------------------------------------------------ 배선 */
  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('#moreDevLink')) { open('pending'); return; }
    /* 상단 🛡️ 개발자 배지 — 눌러도 같은 창 (관리자일 때만 배지가 존재) */
    if (e.target.closest && e.target.closest('#auAdminFlag')) { open('pending'); return; }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var box = document.getElementById('devModal');
    if (box && !box.hidden) close();
  });
  window.addEventListener('hashchange', function () {
    if (S.open && !isAdminNow()) close();
  });
  try {
    window.addEventListener('storage', function (e) {
      if (e && String(e.key || '').indexOf('bw.auth') === 0) {
        paintMenu();
        if (S.open && !isAdminNow()) close();
      }
    });
  } catch (e) { }

  function boot() {
    wireTelemetry();
    paintMenu();
    if (auth() && auth().onChange) auth().onChange(function () { paintMenu(); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    open: open,
    close: close,
    isAdmin: isAdminNow,
    logVisit: logVisit,
    logFeatureUse: logFeatureUse,
    /* 검증용 — 화면 없이 데이터 모양만 확인합니다(관리자 확인을 그대로 거칩니다). */
    _state: function () { return S; }
  };
})();
