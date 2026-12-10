/* 🍪 우주 쿠키 · 🛰️ NASA·SpaceX 관측 자료관 · 🌌 전체 하늘 도감 · 🤖 AI 천문 도우미
   space-data.js / data-catalog.js 를 읽어 화면을 만든다. */
(function () {
  'use strict';

  var SD = window.SPACE_DATA || { COOKIES: [], GALLERY: [], CAT: {}, SRC: {} };
  var SC = window.SPACE_CATALOG || { items: [], meta: {} };
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  // 사진이 없을 때 <img> 에 남겨 두는 1×1 투명 GIF — 빈 src(깨진 이미지) 대신 씁니다.
  var BLANK_IMG = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nf(v, d) { return (v == null || !isFinite(v)) ? '—' : Number(v).toFixed(d == null ? 0 : d); }
  function store(k, v) {
    try {
      if (v === undefined) {
        var s = localStorage.getItem('ob.' + k);
        if (s == null) return null;
        var parsed = JSON.parse(s);
        // 이 저장소의 키(ai.provider·ai.model·ai.endpoint·ai.key.*)는 모두 문자열입니다.
        // 손상되어 객체·배열이 들어 있으면 없는 값으로 봅니다.
        if (parsed !== null && typeof parsed === 'object') return null;
        return parsed;
      }
      localStorage.setItem('ob.' + k, JSON.stringify(v));
    } catch (e) { }
    return null;
  }
  function josa(word, a, b) {
    var ch = String(word || '').charCodeAt(String(word || '').length - 1);
    if (ch < 0xac00 || ch > 0xd7a3) return a + '(' + b + ')';
    return (ch - 0xac00) % 28 === 0 ? b : a;
  }

  /* ======================================================================
     한국어 이름표 (v3.110)
     · CON_KO — IAU 88 별자리 약자 → 한국어 별자리 이름. Se1(뱀꼬리)·Se2(뱀머리)는
       IAU 에서 뱀자리(Ser) 하나이므로 둘 다 「뱀자리」입니다.
     · TYPE_KO — 카탈로그 종류 코드 → 한국어 이름.
     · displayId — 카탈로그 번호 표기를 읽기 좋게: NGC0891 → NGC 891, IC0434 → IC 434.
     app.js · live-find.js 도 이 표를 window.SPACE_LABELS 로 함께 씁니다.
     ====================================================================== */
  var CON_KO = {
    And: '안드로메다자리', Ant: '공기펌프자리', Aps: '극락조자리', Aqr: '물병자리',
    Aql: '독수리자리', Ara: '제단자리', Ari: '양자리', Aur: '마차부자리', Boo: '목동자리',
    Cae: '조각칼자리', Cam: '기린자리', Cnc: '게자리', CVn: '사냥개자리', CMa: '큰개자리',
    CMi: '작은개자리', Cap: '염소자리', Car: '용골자리', Cas: '카시오페이아자리', Cen: '켄타우루스자리',
    Cep: '케페우스자리', Cet: '고래자리', Cha: '카멜레온자리', Cir: '컴퍼스자리', Col: '비둘기자리',
    Com: '머리털자리', CrA: '남쪽왕관자리', CrB: '북쪽왕관자리', Crv: '까마귀자리', Crt: '컵자리',
    Cru: '남십자자리', Cyg: '백조자리', Del: '돌고래자리', Dor: '황새치자리', Dra: '용자리',
    Equ: '조랑말자리', Eri: '에리다누스자리', For: '화로자리', Gem: '쌍둥이자리', Gru: '두루미자리',
    Her: '헤르쿨레스자리', Hor: '시계자리', Hya: '바다뱀자리', Hyi: '물뱀자리', Ind: '인디언자리',
    Lac: '도마뱀자리', Leo: '사자자리', LMi: '작은사자자리', Lep: '토끼자리', Lib: '천칭자리',
    Lup: '늑대자리', Lyn: '살쾡이자리', Lyr: '거문고자리', Men: '테이블산자리', Mic: '현미경자리',
    Mon: '외뿔소자리', Mus: '파리자리', Nor: '직각자자리', Oct: '팔분의자리', Oph: '뱀주인자리',
    Ori: '오리온자리', Pav: '공작자리', Peg: '페가수스자리', Per: '페르세우스자리', Phe: '불사조자리',
    Pic: '화가자리', Psc: '물고기자리', PsA: '남쪽물고기자리', Pup: '고물자리', Pyx: '나침반자리',
    Ret: '그물자리', Sge: '화살자리', Sgr: '궁수자리', Sco: '전갈자리', Scl: '조각가자리',
    Sct: '방패자리', Ser: '뱀자리', Sex: '육분의자리', Tau: '황소자리', Tel: '망원경자리',
    Tri: '삼각형자리', TrA: '남쪽삼각형자리', Tuc: '큰부리새자리', UMa: '큰곰자리', UMi: '작은곰자리',
    Vel: '돛자리', Vir: '처녀자리', Vol: '날치자리', Vul: '여우자리',
    Se1: '뱀자리', Se2: '뱀자리'
  };
  var TYPE_KO = {
    G: '은하', GPair: '은하쌍', GTrpl: '은하삼중', GGroup: '은하군', OCl: '산개성단',
    GCl: '구상성단', PN: '행성상성운', Neb: '성운', EmN: '방출성운', RfN: '반사성운',
    HII: '전리수소영역', SNR: '초신성잔해', 'Cl+N': '성단+성운', DrkN: '암흑성운',
    '*Ass': '성협', star: '항성', dstar: '이중성', var: '변광성', exo: '외계행성계',
    planet: '행성', dwarf: '왜소행성', moon: '위성', sun: '항성', bh: '블랙홀',
    pulsar: '펄서', Other: '천체'
  };
  function conName(abbr) {
    if (!abbr) return '';
    return CON_KO[abbr] || abbr;
  }
  /** NGC0891 → NGC 891 · IC0434 → IC 434 · M4 → M4 · HIP1234 → HIP 1234 */
  function displayId(id) {
    var s = String(id == null ? '' : id);
    var m = s.match(/^(NGC|IC|HIP|HD|HR)(0*)(\d+)$/);
    if (m) return m[1] + ' ' + m[3];
    m = s.match(/^(M)(0*)(\d+)$/);
    if (m) return 'M' + m[3];
    return s;
  }
  window.SPACE_LABELS = { CON_KO: CON_KO, TYPE_KO: TYPE_KO, conName: conName, displayId: displayId };

  var STATE = { cookie: 0, cookieSeen: store('ck.seen') || [], catPage: 0, catPer: 40, lightbox: null, lbIndex: 0, lbList: [] };

  /* ======================================================================
     공통: 라이브뷰에서 찾기
     ====================================================================== */
  function aimAt(o) {
    if (!window.OneulBam) return;
    if (o.planet) { window.OneulBam.aimAt('planet', o.planet); closeAll(); return; }
    if (o.moon) { window.OneulBam.aimAt('moon', ''); closeAll(); return; }
    if (o.ra != null && o.dec != null) { window.OneulBam.aimRaDec(o.ra, o.dec, o.name || '천체'); closeAll(); return; }
    toastLocal('이 천체는 좌표가 없어 라이브뷰에서 찾을 수 없습니다.');
  }
  function toastLocal(msg) {
    var t = $('#spaceToast');
    if (!t) { t = document.createElement('div'); t.id = 'spaceToast'; t.className = 'space-toast'; document.body.appendChild(t); }
    t.textContent = msg;
    t.classList.add('is-on');
    clearTimeout(t._tm);
    t._tm = setTimeout(function () { t.classList.remove('is-on'); }, 2600);
  }

  /* ======================================================================
     플로팅 독 (모바일에서는 하단 바)
     ====================================================================== */
  function buildDock() {
    var dock = document.createElement('div');
    dock.className = 'space-dock';
    dock.id = 'spaceDock';
    dock.setAttribute('role', 'group');
    dock.setAttribute('aria-label', '우주 쿠키 · 관측 자료관 · AI 도우미');
    dock.innerHTML =
      '<button class="sd-btn" data-dock="cookie" aria-label="오늘의 우주 쿠키 열기"><span class="sd-ico" aria-hidden="true">🍪</span><span class="sd-txt">우주 쿠키</span></button>' +
      '<button class="sd-btn" data-dock="gallery" aria-label="NASA·SpaceX 관측 자료관으로 이동"><span class="sd-ico" aria-hidden="true">🛰️</span><span class="sd-txt">자료관</span></button>' +
      '<button class="sd-btn" data-dock="ai" aria-label="AI 천문 도우미 열기"><span class="sd-ico" aria-hidden="true">🤖</span><span class="sd-txt">AI 질문</span></button>';
    document.body.appendChild(dock);
    dock.addEventListener('click', function (e) {
      var b = e.target.closest('[data-dock]');
      if (!b) return;
      var k = b.getAttribute('data-dock');
      if (k === 'cookie') openCookie();
      else if (k === 'gallery') { closeAll(); var s = $('#spacearchive'); if (s) s.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
      else openAI();
    });
  }

  /* ======================================================================
     🍪 우주 쿠키 드로어
     ====================================================================== */
  var CK = {
    view: 'draw', manifest: null, total: 0, per: 200, lazy: false,
    chunks: {}, loading: {}, state: 'idle', cat: '',
    /* v3.84 — 2,000개 목록(manifest)이 아직 안 와 63개 안에서 임시로 뽑았을 때,
       목록이 도착하면 2,000개 전체에서 다시 뽑습니다. */
    freshOnReady: false,
    /* 고른 쿠키의 묶음을 받는 중에 「쿠키 뜯기」를 눌렀을 때, 다 받으면 결과를 엽니다. */
    pendingCrack: false
  };

  function buildCookie() {
    var d = document.createElement('div');
    d.className = 'space-drawer ck-drawer';
    d.id = 'cookieDrawer';
    d.hidden = true;
    d.setAttribute('role', 'dialog');
    d.setAttribute('aria-modal', 'true');
    d.setAttribute('aria-labelledby', 'ckTitle');
    d.innerHTML =
      '<div class="sd-backdrop" data-close="1"></div>' +
      '<div class="sd-panel ck-panel">' +
      '  <header class="sd-head">' +
      '    <div><p class="sd-eyebrow">NASA · SpaceX · 태양계 · 심우주</p><h3 id="ckTitle">🍪 오늘의 우주 쿠키</h3></div>' +
      '    <button class="sd-close" data-close="1" aria-label="닫기">×</button>' +
      '  </header>' +
      '  <div class="ck-body" id="ckBody"></div>' +
      '  <footer class="sd-foot"><span id="ckFoot">출처는 각 쿠키에 표시됩니다 · 수집 2026-11-26</span>' +
      '    <button class="mini-btn" data-ck="float-off">🍪 떠다니는 쿠키 숨기기</button>' +
      '    <button class="mini-btn" data-ck="all">전체 쿠키 모아보기</button></footer>' +
      '</div>';
    document.body.appendChild(d);

    d.addEventListener('click', function (e) {
      if (e.target.closest('[data-close]')) { closeAll(); return; }
      var act = e.target.closest('[data-ck]');
      if (!act) return;
      var a = act.getAttribute('data-ck');
      if (a === 'crack') crackCookie();
      else if (a === 'again') { CK.view = 'draw'; STATE.cookie = pickCookie(); renderCookie(); crackCookie(); }
      else if (a === 'all') { CK.view = 'list'; renderCookie(); }
      else if (a === 'back') { CK.view = 'draw'; renderCookie(); }
      else if (a === 'aim') aimAtCookie(currentCookie());
      else if (a === 'item') {
        /* v3.88 — 전체 목록에서 고른 쿠키는 바로 뜯어 결과(ckResult)를 보여 줍니다. */
        STATE.cookie = +act.getAttribute('data-i');
        CK.view = 'draw';
        renderCookie();
        if (currentCookie()) crackCookie();
      }
      else if (a === 'cat') { CK.cat = act.getAttribute('data-cat') || ''; CK.view = 'list'; renderCookie(); }
      else if (a === 'more') loadMoreCookieChunks();
      else if (a === 'allchunks') loadAllCookieChunks();
    });
    renderCookie();
    loadCookieManifest();
  }

  /* ---------- 쿠키 목록: 2,000개를 200개씩 보여 줍니다 ---------- */
  function loadCookieManifest() {
    if (CK.state !== 'idle') return;
    CK.state = 'loading';
    fetchJSON(CK_BASE + 'manifest.json').then(function (m) {
      CK.manifest = m;
      CK.total = m.total || 0;
      CK.per = m.perChunk || 200;
      CK.lazy = CK.total > SD.COOKIES.length;
      CK.state = 'ready';
      var foot = $('#ckFoot');
      if (foot) foot.textContent = '출처는 각 쿠키에 표시됩니다';
      if (CK.view === 'draw') {
        /* v3.84 — 63개 안에서 임시로 뽑아 둔 쿠키가 있으면 2,000개 전체에서 한 번 다시 뽑습니다. */
        if (CK.freshOnReady) { STATE.cookie = pickCookie(); CK.freshOnReady = false; }
        renderCookie();
      }
    }).catch(function () {
      CK.state = 'error';
      var foot = $('#ckFoot');
      if (foot) foot.textContent = '지금은 준비된 쿠키로 뜯습니다';
    });
  }

  function cookieCount() { return CK.lazy ? CK.total : SD.COOKIES.length; }

  function chunkOf(i) { return Math.floor(i / CK.per); }

  function cookieAt(i) {
    if (!CK.lazy) return SD.COOKIES[i] || null;
    var n = chunkOf(i);
    var list = CK.chunks[n];
    return (list && list[i % CK.per]) || null;
  }

  function currentCookie() {
    if (!CK.lazy) return SD.COOKIES[STATE.cookie] || SD.COOKIES[0] || null;
    return cookieAt(STATE.cookie);
  }

  function loadCookieChunk(n) {
    if (CK.chunks[n]) return Promise.resolve(CK.chunks[n]);
    if (CK.loading[n]) return CK.loading[n];
    var file = (CK.manifest && CK.manifest.chunks && CK.manifest.chunks[n])
      ? CK.manifest.chunks[n].file
      : 'k' + (n < 10 ? '0' + n : n) + '.json';
    CK.loading[n] = fetchJSON(CK_BASE + file).then(function (d) {
      CK.chunks[n] = (d && d.items) || [];
      delete CK.loading[n];
      return CK.chunks[n];
    }).catch(function (e) { delete CK.loading[n]; throw e; });
    return CK.loading[n];
  }

  function loadedCookieCount() {
    var n = 0;
    Object.keys(CK.chunks).forEach(function (k) { n += CK.chunks[k].length; });
    return n;
  }

  function loadMoreCookieChunks() {
    if (!CK.lazy) return;
    var next = -1;
    for (var i = 0; i < Math.ceil(CK.total / CK.per); i++) if (!CK.chunks[i]) { next = i; break; }
    if (next < 0) return;
    var body = $('#ckBody');
    var note = body && $('.ck-list-more', body);
    if (note) note.innerHTML = '<span class="ck-total">더 불러오는 중…</span>';
    loadCookieChunk(next).then(function () { renderCookie(); }).catch(function () { renderCookie(); });
  }

  function loadAllCookieChunks() {
    if (!CK.lazy) return;
    var total = Math.ceil(CK.total / CK.per);
    var seq = Promise.resolve();
    for (var i = 0; i < total; i++) {
      (function (n) {
        seq = seq.then(function () {
          if (CK.chunks[n]) return null;
          var body = $('#ckBody');
          var note = body && $('#ckLoadNote');
          if (note) note.textContent = '쿠키를 모으는 중…';
          return loadCookieChunk(n).then(function () { if (CK.view === 'list') renderCookie(); }).catch(function () { });
        });
      })(i);
    }
    seq.then(function () { renderCookie(); });
  }

  function pickCookie() {
    var n = cookieCount();
    if (!n) return 0;
    var seen = (STATE.cookieSeen || []).filter(function (i) { return i < n; });
    var left = [];
    for (var i = 0; i < n; i++) if (seen.indexOf(i) < 0) left.push(i);
    if (!left.length) { left = []; for (var j = 0; j < n; j++) left.push(j); }
    var pick = left[Math.floor(Math.random() * left.length)];
    seen.push(pick);
    if (seen.length > n) seen = [pick];
    STATE.cookieSeen = seen; store('ck.seen', seen);
    return pick;
  }

  function aimAtCookie(c) {
    if (!c || !c.aim) { toastLocal('이 쿠키에는 연결된 천체가 없습니다.'); return; }
    var a = c.aim;
    if (a.key === 'moon') return aimAt({ moon: true });
    if (a.key && !a.ra) return aimAt({ planet: String(a.key).toLowerCase(), name: a.name });
    return aimAt({ ra: a.ra, dec: a.dec, name: a.name });
  }

  function crackCookie() {
    var shell = $('#ckShell');
    /* 고른 쿠키가 든 묶음을 아직 받는 중이면, 다 받고 그려진 뒤에 결과를 엽니다(v3.84). */
    if (!shell) { CK.pendingCrack = true; return; }
    if (reduced) { showCookieResult(); return; }
    shell.classList.add('is-cracking');
    setTimeout(showCookieResult, 620);
  }

  function showCookieResult() {
    CK.pendingCrack = false;
    var r = $('#ckResult'), s = $('#ckShell');
    if (s) { s.classList.add('is-open'); s.classList.add('is-done'); }
    if (r) {
      r.hidden = false; r.classList.add('is-on');
      if (r.scrollIntoView) setTimeout(function () { r.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'nearest' }); }, 40);
    }
    var c = currentCookie();
    if (c && c.aim) {
      var b = $('[data-ck="aim"]', r || document);
      if (b) b.hidden = false;
    }
  }

  function renderCookie() {
    var body = $('#ckBody');
    if (!body) return;
    if (CK.view === 'list') { renderCookieList(body); return; }
    var n = cookieCount();
    if (!n) { body.innerHTML = '<p class="ck-empty">쿠키를 불러오지 못했습니다.</p>'; return; }
    if (STATE.cookie == null || STATE.cookie >= n) STATE.cookie = pickCookie();
    var c = currentCookie();
    if (!c) {
      // 고른 쿠키가 든 묶음만 받아 옵니다.
      body.innerHTML = '<div class="ck-loading"><span class="spin"></span>쿠키를 불러오는 중…</div>';
      loadCookieChunk(chunkOf(STATE.cookie)).then(function () { renderCookie(); })
        .catch(function () {
          CK.lazy = false;
          STATE.cookie = pickCookie();
          renderCookie();
        });
      return;
    }
    var cat = (SD.CAT[c.c] || { label: c.c, icon: '🍪' });
    var src = (SD.SRC[c.src] || { name: c.src, url: '#' });
    body.innerHTML =
      '<div class="ck-stage" id="ckShell">' +
      '  <div class="ck-halves" aria-hidden="true"><span class="ck-half l"></span><span class="ck-half r"></span></div>' +
      '  <button class="ck-btn" data-ck="crack" aria-label="쿠키를 뜯어 오늘의 우주 사실 보기">' +
      '    <span class="ck-emoji" aria-hidden="true">🍪</span>' +
      '    <span class="ck-btn-txt">쿠키 뜯기</span>' +
      '  </button>' +
      '  <p class="ck-hint">누르면 오늘의 우주 사실이 하나 나옵니다</p>' +
      '</div>' +
      '' +
      '<article class="ck-result" id="ckResult" hidden>' +
      '  <div class="ck-meta"><span class="ck-cat" data-c="' + esc(c.c) + '">' + cat.icon + ' ' + esc(cat.label) + '</span></div>' +
      '  <h4 class="ck-title">' + esc(c.t) + '</h4>' +
      '  <div class="ck-stat">' + esc(c.s) + '</div>' +
      '  <p class="ck-desc">' + esc(c.d) + '</p>' +
      '  <a class="ck-src" href="' + esc(src.url) + '" target="_blank" rel="noopener noreferrer">출처 · ' + esc(src.name) + ' ↗</a>' +
      '  <div class="ck-actions">' +
      '    <button class="btn btn-primary btn-sm" data-ck="again">🍪 다른 쿠키 뜯기</button>' +
      '    <button class="btn btn-ghost btn-sm" data-ck="all">전체 모아보기</button>' +
      '    <button class="btn btn-ghost btn-sm" data-ck="aim" hidden>🎯 관련 천체 찾기</button>' +
      '  </div>' +
      '</article>' +
      '<div class="ck-sky" id="ckSky"></div>' +
      '<div class="ck-recent" id="ckRecent"></div>';
    if (!reduced) {
      var shell = $('#ckShell');
      if (shell) { shell.classList.remove('is-open'); }
    }
    renderRecent(); renderSkyMini();
    /* 묶음을 받는 동안 누른 「쿠키 뜯기」·「다른 쿠키 뜯기」는 다 받은 지금 이어서 엽니다(v3.84). */
    if (CK.pendingCrack) { CK.pendingCrack = false; crackCookie(); }
    var foot = $('#ckFoot');
    if (foot) foot.textContent = '출처는 각 쿠키에 표시됩니다';
  }

  function renderRecent() {
    var box = $('#ckRecent');
    if (!box) return;
    var seen = (STATE.cookieSeen || []).slice(0, -1).slice(-3).reverse();
    var shown = [];
    seen.forEach(function (i) {
      var c = cookieAt(i);
      if (c) shown.push({ c: c, i: i });
    });
    if (shown.length) {
      box.innerHTML = '<p class="ck-recent-title">방금 뜯은 쿠키</p><div class="ck-recent-list">' + shown.map(function (x) {
        return '<button class="ck-recent-item" data-ck="item" data-i="' + x.i + '"><span>' + esc(x.c.t) + '</span><em>' + esc(x.c.s) + '</em></button>';
      }).join('') + '</div>';
      return;
    }
    box.innerHTML = '<p class="ck-recent-title">카테고리별로 모아보기</p><div class="ck-cat-row">' +
      '<button class="ck-cat" data-ck="cat" data-cat="" data-list="1">🍪 전체</button>' +
      Object.keys(SD.CAT).map(function (k) { return '<button class="ck-cat" data-c="' + k + '" data-ck="cat" data-cat="' + k + '" data-list="1">' + SD.CAT[k].icon + ' ' + esc(SD.CAT[k].label) + '</button>'; }).join('') + '</div>';
  }

  function renderSkyMini() {
    var box = $('#ckSky');
    if (!box) return;
    try {
      var st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
      var pl = (c.planets || []).filter(function (p) { return p.hor && p.hor.alt > 10 && p.mag != null && p.mag < 6.5; }).sort(function (a, b) { return a.mag - b.mag; })[0];
      box.innerHTML = '<p class="ck-recent-title">지금 하늘</p><div class="ck-sky-row">' +
        '<div><span>관측지</span><strong>' + esc(st.site.name) + '</strong></div>' +
        '<div><span>달</span><strong>' + esc(c.phase.name) + ' ' + Math.round(c.phase.illum * 100) + '%</strong></div>' +
        '<div><span>관측지수</span><strong>' + c.score + '/100</strong></div>' +
        (pl ? '<div><span>뜬 행성</span><strong>' + esc(pl.name) + ' ' + pl.hor.alt.toFixed(0) + '°</strong></div>' : '') +
        '</div>';
    } catch (e) { box.innerHTML = ''; }
  }

  function renderCookieList(body) {
    var cats = [['', '전체']].concat(Object.keys(SD.CAT).map(function (k) { return [k, SD.CAT[k].label]; }));
    var cur = CK.cat || '';
    var rows = [];
    var max = CK.lazy ? CK.total : SD.COOKIES.length;
    for (var i = 0; i < max; i++) {
      var c = cookieAt(i);
      if (!c) continue;
      if (cur && c.c !== cur) continue;
      rows.push({ c: c, i: i });
    }
    var loaded = CK.lazy ? loadedCookieCount() : SD.COOKIES.length;
    body.innerHTML =
      '<div class="ck-list-head"><button class="mini-btn" data-ck="back">← 뽑기로</button></div>' +
      '<div class="chip-row ck-chips">' + cats.map(function (p) {
        return '<button class="chip' + (cur === p[0] ? ' is-active' : '') + '" data-ck="cat" data-cat="' + esc(p[0]) + '">' + esc(p[1]) + '</button>';
      }).join('') + '</div>' +
      '<div class="ck-list">' + rows.map(function (x) {
        var cat = SD.CAT[x.c.c] || { label: x.c.c, icon: '🍪' };
        return '<button class="ck-item" data-ck="item" data-i="' + x.i + '">' +
          '<span class="ck-item-cat">' + cat.icon + ' ' + esc(cat.label) + '</span>' +
          '<strong>' + esc(x.c.t) + '</strong>' +
          '<span class="ck-item-stat">' + esc(x.c.s) + '</span></button>';
      }).join('') + '</div>' +
      (CK.lazy && loaded < max
        ? '<div class="ck-list-more"><button class="mini-btn" data-ck="more">다음 묶음 보기</button>' +
          '<button class="mini-btn" data-ck="allchunks">쿠키 모두 보기</button></div>'
        : '');
    var foot = $('#ckFoot');
    if (foot) foot.textContent = '출처는 각 쿠키에 표시됩니다';
  }

  function openCookie() {
    closeAll();
    var d = $('#cookieDrawer');
    if (!d) return;
    d.hidden = false;
    document.body.classList.add('space-lock');
    if (window.SkyHist) SkyHist.open('cookieDrawer', spaceClose);
    var ck = $('.sd-close', d); if (ck) ck.focus();
    if (CK.state === 'idle') loadCookieManifest();
    /* v3.84 — 남현님 제보 「서랍을 닫았다 다시 열어도 같은 쿠키만 나와요」.
       예전에는 한 번 뜯은 쿠키(STATE.cookie)를 그대로 두어 다시 열면 같은 쿠키가 또 나왔습니다.
       이제 열 때마다 뽑기 화면으로 돌아가 새 쿠키를 뽑습니다(『다른 쿠키 뜯기』는 그대로 동작).
       2,000개 목록을 아직 받는 중이면 63개 안에서 먼저 뽑아 보여 주고,
       목록이 도착하면 freshOnReady 로 2,000개 전체에서 한 번 더 뽑습니다. */
    CK.view = 'draw';
    STATE.cookie = pickCookie();
    CK.freshOnReady = !(CK.state === 'ready' && CK.lazy);
    renderCookie();
  }

  /* ======================================================================
     🛰️ NASA·SpaceX 관측 자료관 섹션
     ====================================================================== */
  /* ---------------------------------------------------------------
     v3.83 — 자료관 1만 장: 100장씩 100묶음 지연 로딩 + 열 때마다 섞기
     · 묶음 파일(c000.json …)은 처음에 두 묶음(200장)만 받고,
       화면 아래 sentinel 이 보이거나 [사진 더 보기]를 누르면 다음 묶음을 이어 받습니다.
     · 열 때마다 묶음 순서를 섞고(seed), [🔀 새로 섞기]로 즉시 다른 묶음으로 갈아탑니다.
     · 기관 필터·키워드 검색은 1만 장 전체를 훑어야 하므로, 작은 색인(index.json:
       [id, 제목, 기관, 묶음, 주제, 날짜])을 처음 한 번만 받아 거기서 찾습니다.
       (사진 원본·설명은 그 묶음을 열 때 받습니다.)
     --------------------------------------------------------------- */
  var SA = { man: null, chunks: {}, loaded: {}, order: [], filter: '', q: '',
             busy: false, idx: null, idxState: null, seed: 0, openId: null, io: null };
  var SA_BASE = 'assets/data/archive/';
  var INST_LABEL = { nasa: 'NASA', spacex: 'SpaceX', kari: '한국(KARI)', esa: 'ESA·ESO', jaxa: 'JAXA·기타', private: '민간 우주기업' };
  var SA_INIT = 2;          // 처음 받는 묶음 수 (100장 × 2)
  var SA_PAGE = 60;         // 검색·필터 결과를 한 번에 보여 주는 수

  function instOf(g) {
    if (g.inst) return g.inst;
    if (/falcon|starship|crew|dragon|spacex/i.test(g.mission + ' ' + g.title)) return 'spacex';
    return 'nasa';
  }
  function galSrc(g) { return g.url || ('assets/space/' + g.file); }
  function galFull(g) { return g.large || g.url || ('assets/space/' + (g.file || '')); }
  function instMatch(g, f) {
    if (!f) return true;
    var k = instOf(g);
    if (f === 'jaxa') return k === 'jaxa' || k === 'private';
    return k === f;
  }
  /* 묶음 파일 이름 — manifest 의 files 목록을 그대로 씁니다(없으면 c000 형식) */
  function saFile(n) {
    var m = SA.man;
    if (m && m.files && m.files[n]) return m.files[n];
    var s = String(n);
    while (s.length < 3) s = '0' + s;
    return 'c' + s + '.json';
  }
  /* NASA 이미지 주소 규칙 — 색인에는 사진 주소가 없으므로 id 로 만듭니다.
     (규칙과 다른 주소를 쓰는 큐레이션 사진은 색인에 u 를 따로 담아 둡니다.) */
  function saThumb(id) {
    var q = encodeURIComponent(id);
    return 'https://images-assets.nasa.gov/image/' + q + '/' + q + '~thumb.jpg';
  }
  function saRand(seed) {
    var t = (seed || 1) >>> 0;
    return function () {
      t += 0x6D2B79F5;
      var r = Math.imul(t ^ (t >>> 15), 1 | t);
      r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }
  function saShuffle(arr, rnd) {
    for (var i = arr.length - 1; i > 0; i--) {
      var j = Math.floor(rnd() * (i + 1));
      var t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  }
  function saTitle(e) {
    if (e.title) return e.title;
    return (e.obj || '우주') + ' · ' + (e.mission || 'NASA');
  }

  function buildGallerySection() {
    var main = $('main');
    if (!main) return;
    var sec = document.createElement('section');
    sec.className = 'section space-archive';
    sec.id = 'spacearchive';
    var tags = [['', '전체'], ['nasa', 'NASA'], ['spacex', 'SpaceX'], ['kari', '한국(KARI)'], ['esa', 'ESA·ESO'], ['jaxa', 'JAXA·기타']];
    sec.innerHTML =
      '<div class="wrap">' +
      '  <div class="section-head">' +
      '    <p class="eyebrow">자료관 · 실제 사진 10,000장</p>' +
      '    <h2>각국 우주기관이 보낸 <span class="grad">진짜 사진</span>으로 보는 우주</h2>' +
      '    <p class="section-sub">제임스 웹·허블, 누리호·다누리, 로제타·유클리드, 하야부사 2, 팰컨 9·스타십까지 — NASA 이미지 라이브러리에 공개된 실제 관측·임무 사진 <b>10,000장</b>을 모았습니다. 열 때마다 순서가 바뀌고, 화면을 내리면 다음 묶음이 이어서 불려 옵니다. 카드를 누르면 큰 사진과 설명이 함께 열립니다.</p>' +
      '  </div>' +
      '  <div class="sa-tools">' +
      '    <label class="sa-search"><span aria-hidden="true">🔍</span>' +
      '      <input type="search" id="saQ" placeholder="성운 · 화성 · Webb · rocket…" aria-label="자료관 사진 검색">' +
      '    </label>' +
      '    <button class="mini-btn sa-shuffle" id="saShuffle" type="button" title="다른 사진 묶음으로 다시 섞기">🔀 새로 섞기</button>' +
      '  </div>' +
      '  <div class="chip-row" id="saChips">' + tags.map(function (t) {
        return '<button class="chip' + (t[0] === '' ? ' is-active' : '') + '" data-sa="' + t[0] + '">' + t[1] + '</button>';
      }).join('') + '</div>' +
      '  <p class="result-count" id="saCount">—</p>' +
      '  <div class="sa-grid" id="saGrid"></div>' +
      '  <div class="sa-more">' +
      '    <button class="mini-btn" id="saMore" type="button">사진 더 보기</button>' +
      '    <span class="sa-more-note" id="saMoreNote"></span>' +
      '  </div>' +
      '  <div class="sa-sentinel" id="saSentinel" aria-hidden="true"></div>' +
      '  <p class="sa-note">사진은 NASA·ESA·ESO·JAXA·KARI와 SpaceX 등이 공개한 실제 촬영본입니다. 제목·설명은 원문(영어) 그대로이며, 저작자와 이용 조건은 각 사진의 원본 링크에 표시되어 있습니다.</p>' +
      '</div>';
    var cal = $('#calendar');
    if (cal && cal.parentNode) cal.parentNode.insertBefore(sec, cal);
    else main.appendChild(sec);

    sec.addEventListener('click', function (e) {
      var chip = e.target.closest('[data-sa]');
      if (chip) {
        $$('#saChips .chip').forEach(function (b) { b.classList.toggle('is-active', b === chip); });
        saSetFilter(chip.getAttribute('data-sa'));
        return;
      }
      if (e.target.closest('#saShuffle')) { saShuffleNow(); return; }
      if (e.target.closest('#saMore')) { saMore(); return; }
      var card = e.target.closest('[data-sa-open]');
      if (card) { saOpen(card.getAttribute('data-sa-open')); }
    });
    var q = $('#saQ');
    if (q) {
      var tm = 0;
      q.addEventListener('input', function () {
        clearTimeout(tm);
        tm = setTimeout(function () { saSetQuery(q.value); }, 260);
      });
    }
    sec.addEventListener('keydown', function (e) {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.closest('[data-sa-open]')) {
        e.preventDefault();
        saOpen(e.target.closest('[data-sa-open]').getAttribute('data-sa-open'));
      }
    });
    SA.seed = Math.floor(Math.random() * 1e9) + 1;
    saLoadManifest();
    saWireSentinel();
  }

  function saLoadManifest() {
    return fetchJSON(SA_BASE + 'manifest.json').then(function (m) {
      SA.man = m;
      SA.chunks = {}; SA.loaded = {}; SA.order = [];
      SA.seed = Math.floor(Math.random() * 1e9) + 1;
      return saLoadBunch(SA_INIT);
    }).catch(function (e) {
            var cnt = $('#saCount');
      if (cnt) cnt.textContent = '사진 목록을 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.';
    });
  }

  /* 묶음 순서 — seed 로 섞은 0..chunks-1 순열을 만들고, 아직 안 받은 앞쪽부터 받습니다. */
  function saChunkPlan() {
    var n = SA.man ? SA.man.chunks : 0;
    var ids = [];
    for (var i = 0; i < n; i++) ids.push(i);
    return saShuffle(ids, saRand(SA.seed));
  }

  function saLoadBunch(count) {
    if (!SA.man) return Promise.resolve();
    if (SA.busy) return Promise.resolve();
    SA.busy = true;
    saPaintMore();
    var plan = saChunkPlan();
    var left = plan.filter(function (n) { return !SA.loaded[n]; }).slice(0, count || 1);
    if (!left.length) { SA.busy = false; saPaintMore(); return Promise.resolve(); }
    var seq = Promise.resolve();
    left.forEach(function (n) {
      seq = seq.then(function () { return saLoadChunk(n); });
    });
    return seq.then(function () {
      SA.busy = false;
      saRebuildOrder();
      saRender();
      saPaintMore();
    }).catch(function () {
      SA.busy = false;
      saPaintMore();
      toastLocal('사진을 더 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    });
  }

  function saLoadChunk(n) {
    if (SA.chunks[n]) return Promise.resolve(SA.chunks[n]);
    if (SA.chunkBusy && SA.chunkBusy[n]) return SA.chunkBusy[n];
    SA.chunkBusy = SA.chunkBusy || {};
    SA.chunkBusy[n] = fetchJSON(SA_BASE + saFile(n)).then(function (d) {
      var items = (d && d.items) || [];
      SA.chunks[n] = items;
      SA.loaded[n] = 1;
      items.forEach(function (e) {
        if (SA.byId && SA.byId[e.i] != null) return;
        SA.byId = SA.byId || {};
        SA.byId[e.i] = SD.GALLERY.length;
        SD.GALLERY.push({
          id: e.i, chunk: n, file: '', url: e.u, large: e.l || e.u,
          title: e.t || '', en: e.e || '', mission: e.m || 'NASA',
          inst: e.g || 'nasa', date: e.y || '', obj: e.k || '', d: e.d || '',
          credit: e.c || 'NASA', src: e.s || '', nasa: /^[\w-]+$/.test(e.i) ? e.i : '', cur: !!e.cur
        });
      });
      delete SA.chunkBusy[n];
      return items;
    }).catch(function (e) { delete SA.chunkBusy[n]; throw e; });
    return SA.chunkBusy[n];
  }

  /* 지금까지 받은 사진들을 '묶음 순서 → 묶음 안 순서'로 다시 늘어놓습니다. */
  function saRebuildOrder() {
    var plan = saChunkPlan();
    var ids = [];
    plan.forEach(function (n) {
      (SA.chunks[n] || []).forEach(function (e) { ids.push(e.i); });
    });
    SA.order = ids;
  }

  function saLoadIndex() {
    if (SA.idxState) return SA.idxState;
    var cnt = $('#saCount');
    if (cnt) cnt.textContent = '1만 장 목록을 준비하는 중…';
    SA.idxState = fetchJSON(SA_BASE + (SA.man && SA.man.index ? SA.man.index : 'index.json')).then(function (d) {
      SA.idx = (d && d.items) || [];
      return SA.idx;
    }).catch(function () {
      SA.idxState = null;
      SA.idx = null;
      toastLocal('1만 장 목록을 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
      return null;
    });
    return SA.idxState;
  }

  function saSetFilter(f) {
    SA.filter = f || '';
    SA.q = '';
    var q = $('#saQ');
    if (q) q.value = '';
    if (SA.filter) {
      saLoadIndex().then(function () { saRender(); });
    } else {
      saRender();
    }
  }

  function saSetQuery(v) {
    SA.q = String(v || '').trim();
    if (SA.q) {
      saLoadIndex().then(function () { saRender(); });
    } else {
      saRender();
    }
  }

  function saShuffleNow() {
    /* 새 seed 로 섞었는데도 첫 묶음이 같으면 다시 뽑습니다 — '눌렀는데 그대로'로 보이지 않게. */
    var oldPlan = SA.man ? saChunkPlan()[0] : -1;
    for (var t = 0; t < 6; t++) {
      SA.seed = Math.floor(Math.random() * 1e9) + 1;
      if (!SA.man || saChunkPlan()[0] !== oldPlan) break;
    }
    SA.chunks = {}; SA.loaded = {}; SA.order = [];
    SA.filter = ''; SA.q = '';
    var q = $('#saQ');
    if (q) q.value = '';
    $$('#saChips .chip').forEach(function (b) { b.classList.toggle('is-active', b.getAttribute('data-sa') === ''); });
    var grid = $('#saGrid');
    if (grid) grid.innerHTML = '<p class="cat2-empty">새 사진 묶음을 고르는 중…</p>';
    saLoadBunch(SA_INIT);
  }

  function saMore() {
    if (SA.filter || SA.q) { saRender(true); return; }
    saLoadBunch(1);
  }

  function saPaintMore() {
    var btn = $('#saMore'), note = $('#saMoreNote');
    var total = SA.man ? SA.man.total : 0;
    var got = 0;
    for (var k in SA.loaded) if (SA.loaded[k]) got += (SA.chunks[k] || []).length;
    var searching = !!(SA.filter || SA.q);
    if (btn) {
      btn.hidden = false;
      btn.disabled = SA.busy;
      btn.textContent = SA.busy ? '불러오는 중…' : (searching ? '결과 더 보기' : '사진 더 보기');
    }
    if (note) {
      if (searching) note.textContent = '1만 장 전체에서 찾은 결과입니다';
      else note.textContent = got ? (got.toLocaleString('en-US') + ' / ' + total.toLocaleString('en-US') + '장 불러옴 · 아래로 내리면 이어서') : '사진을 불러오는 중…';
    }
  }

  /* 검색·기관 필터 — 색인에서 먼저 찾고, 화면에는 그 결과의 앞부분만 그립니다. */
  function saFind() {
    if (!SA.idx) return null;
    var q = SA.q.toLowerCase().replace(/\s+/g, '');
    var out = [];
    for (var i = 0; i < SA.idx.length; i++) {
      var e = SA.idx[i];
      var inst = e[2];
      if (SA.filter) {
        if (SA.filter === 'jaxa') { if (inst !== 'jaxa' && inst !== 'private') continue; }
        else if (inst !== SA.filter) continue;
      }
      if (q) {
        var hay = (e[0] + ' ' + (e[1] || '') + ' ' + (e[4] || '') + ' ' + (e[7] || '')).toLowerCase().replace(/\s+/g, '');
        if (hay.indexOf(q) < 0) continue;
      }
      out.push(e);
    }
    return out;
  }

  function saCard(e, loaded, mission, desc) {
    var inst = INST_LABEL[e[2]] || 'NASA';
    /* 제목이 사진 번호뿐인 NASA 자료가 많아, 그럴 땐 원문 설명 첫 문장을 제목 자리에 씁니다. */
    var cap = String(desc || '').replace(/\s+/g, ' ').trim();
    if (cap.length > 78) cap = cap.slice(0, 76).replace(/[\s,;.\-–—]+$/, '') + '…';
    var title = e[1] || cap || ((e[4] || '우주') + (mission ? ' · ' + mission : ' · ' + inst));
    var thumb = e[6] || saThumb(e[0]);
    return '<button class="sa-card" type="button" data-sa-open="' + esc(e[0]) + '" aria-label="' + esc(title) + ' 크게 보기">' +
      '<span class="sa-thumb"><img src="' + esc(thumb) + '" alt="' + esc(title) + '" loading="lazy" decoding="async"></span>' +
      '<span class="sa-body"><span class="sa-tag is-inst">' + esc(inst) + '</span>' +
      '<strong>' + esc(title) + '</strong>' +
      '<span class="sa-meta">' + esc(e[4] || '') + (e[5] ? ' · ' + esc(e[5]) : '') + (loaded ? '' : ' · 불러오는 중') + '</span></span></button>';
  }

  function saRender(more) {
    var grid = $('#saGrid');
    if (!grid) return;
    var rows, searching = !!(SA.filter || SA.q);
    if (searching) {
      if (!SA.idx) { saPaintMore(); return; }
      var found = saFind() || [];
      SA.result = found;
      SA.resultShown = more ? Math.min(found.length, (SA.resultShown || SA_PAGE) + SA_PAGE) : SA_PAGE;
      rows = found.slice(0, SA.resultShown);
      grid.innerHTML = rows.length ? rows.map(function (e) { return saCard(e, true); }).join('')
        : '<p class="cat2-empty">조건에 맞는 사진이 없습니다. 다른 낱말이나 기관을 골라 보세요.</p>';
      var cnt = $('#saCount');
      if (cnt) cnt.textContent = found.length.toLocaleString('en-US') + '장 찾음 · 지금 ' + rows.length + '장 표시';
      STATE.galVis = [];
      saBindThumbFallback();
      saPaintMore();
      return;
    }
    var ids = SA.order;
    var shown = [];
    for (var i = 0; i < ids.length; i++) {
      var idx = SA.byId[ids[i]];
      if (idx == null) continue;
      var g = SD.GALLERY[idx];
      shown.push({ g: g, e: [g.id, g.title, g.inst, g.chunk, g.obj, g.date, g.url] });
    }
    STATE.galVis = shown.map(function (x) { return SA.byId[x.g.id]; });
    grid.innerHTML = shown.map(function (x) { return saCard(x.e, true, x.g.mission, x.g.d); }).join('') ||
      '<p class="cat2-empty">사진을 불러오는 중…</p>';
    var c2 = $('#saCount');
    if (c2) c2.textContent = '10,000장 가운데 ' + shown.length.toLocaleString('en-US') + '장 · 🔀 새로 섞기로 다른 묶음';
    saBindThumbFallback();
    saPaintMore();
  }

  function saBindThumbFallback() {
    $$('#saGrid img').forEach(function (img) {
      if (img.dataset.fb0) return;
      img.dataset.fb0 = '1';
      img.addEventListener('error', function () {
        var card = img.closest('[data-sa-open]');
        var g = card ? SD.GALLERY[SA.byId[card.getAttribute('data-sa-open')]] : null;
        if (g && g.large && !img.dataset.fb) { img.dataset.fb = '1'; img.src = g.large; return; }
        if (g && g.id && !img.dataset.fb2) {
          img.dataset.fb2 = '1';
          img.src = 'https://images-assets.nasa.gov/image/' + encodeURIComponent(g.id) + '/' + encodeURIComponent(g.id) + '~small.jpg';
          return;
        }
        if (card && card.querySelector('.sa-thumb')) card.querySelector('.sa-thumb').classList.add('is-broken');
        img.remove();
      });
    });
  }

  /* 카드 누르기 — 아직 묶음을 안 받은 사진이면 그 묶음을 받아 엽니다. */
  function saOpen(id) {
    var idx = SA.byId ? SA.byId[id] : null;
    if (idx != null) {
      var vis = STATE.galVis && STATE.galVis.length ? STATE.galVis : [idx];
      STATE.lbList = vis;
      STATE.lbIndex = Math.max(0, vis.indexOf(idx));
      openLightbox();
      return;
    }
    var e = null;
    for (var i = 0; i < (SA.idx || []).length; i++) if (SA.idx[i][0] === id) { e = SA.idx[i]; break; }
    if (!e) return;
    toastLocal('사진을 불러오는 중…');
    saLoadChunk(e[3]).then(function () {
      var k = SA.byId[id];
      STATE.lbList = [k]; STATE.lbIndex = 0;
      openLightbox();
    }).catch(function () { toastLocal('사진을 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.'); });
  }

  function saWireSentinel() {
    var el = $('#saSentinel');
    if (!el || SA.io) return;
    if (!('IntersectionObserver' in window)) return;
    SA.io = new IntersectionObserver(function (ents) {
      ents.forEach(function (en) {
        if (en.isIntersecting && !SA.filter && !SA.q && !SA.busy) saLoadBunch(1);
      });
    }, { rootMargin: '400px 0px' });
    SA.io.observe(el);
  }

  function toastLocal(msg) {
    if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast(msg);
  }

  /* ======================================================================
     🖼 사진 + 정보 라이트박스
     ====================================================================== */
  function buildLightbox() {
    var m = document.createElement('div');
    m.className = 'space-modal';
    m.id = 'spaceModal';
    m.hidden = true;
    m.setAttribute('role', 'dialog');
    m.setAttribute('aria-modal', 'true');
    m.setAttribute('aria-labelledby', 'smTitle');
    m.innerHTML =
      '<div class="sm-backdrop" data-close="1"></div>' +
      '<div class="sm-card">' +
      '  <button class="sm-close" data-close="1" aria-label="닫기">×</button>' +
      '  <button class="sm-nav prev" data-lb="prev" aria-label="이전 사진">‹</button>' +
      '  <button class="sm-nav next" data-lb="next" aria-label="다음 사진">›</button>' +
      '  <div class="sm-media"><div class="sm-photo" id="smPhoto"></div><img id="smImg" alt="" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" hidden><p class="sm-credit" id="smCredit"></p></div>' +
      '  <div class="sm-info">' +
      '    <span class="sm-kind" id="smKind">NASA</span>' +
      '    <h3 id="smTitle">—</h3>' +
      '    <dl class="sm-facts" id="smFacts"></dl>' +
      '    <div class="sm-alias" id="smAlias" hidden></div>' +
      '    <p class="sm-desc" id="smDesc"></p>' +
      '    <div class="sm-actions" id="smActions"></div>' +
      '    <p class="sm-src" id="smSrc"></p>' +
      '  </div>' +
      '</div>';
    document.body.appendChild(m);
    m.addEventListener('click', function (e) {
      if (e.target.closest('[data-close]')) { closeAll(); return; }
      var nav = e.target.closest('[data-lb]');
      if (nav) { moveLightbox(nav.getAttribute('data-lb') === 'next' ? 1 : -1); return; }
      var aim = e.target.closest('[data-lb-aim]');
      if (aim) aimAt(JSON.parse(aim.getAttribute('data-lb-aim')));
    });
    /* 사진 영역을 좌우로 밀어도 이동 — 버튼이 가려지는 화면에서도 같은 동작 */
    var media = m.querySelector('.sm-media');
    var sw = { x: null, y: null };
    if (media) {
      media.addEventListener('touchstart', function (e) {
        if (!e.touches || e.touches.length !== 1) return;
        sw.x = e.touches[0].clientX; sw.y = e.touches[0].clientY;
      }, { passive: true });
      media.addEventListener('touchend', function (e) {
        if (sw.x == null || !e.changedTouches || !e.changedTouches.length) { sw.x = null; return; }
        var dx = e.changedTouches[0].clientX - sw.x;
        var dy = e.changedTouches[0].clientY - sw.y;
        sw.x = null; sw.y = null;
        if (Math.abs(dx) > 46 && Math.abs(dx) > Math.abs(dy) * 1.3) moveLightbox(dx < 0 ? 1 : -1);
      }, { passive: true });
    }
  }

  function findCatalogByName(name) {
    if (!name) return null;
    var clean = String(name).replace(/\(.*?\)/g, '').trim();
    var m = String(name).match(/\((M\d+)\)/);
    if (m) { var byM = SC.items.find(function (o) { return o.i === m[1]; }); if (byM) return byM; }
    return SC.items.find(function (o) { return o.ko === clean || o.en === clean || o.i === clean; }) || null;
  }

  function openLightbox() {
    var m = $('#spaceModal');
    if (!m) return;
    if (window.SkyHist) SkyHist.open('spaceModal', spaceClose);
    var list = STATE.lbList && STATE.lbList.length ? STATE.lbList : SD.GALLERY.map(function (g, i) { return i; });
    var gi = list[STATE.lbIndex];
    var g = SD.GALLERY[gi];
    if (!g) return;
    m.hidden = false;
    document.body.classList.add('space-lock');
    $('.sm-media', m).classList.remove('is-text');
    var pv = $('.sm-nav.prev', m), nx = $('.sm-nav.next', m);
    if (pv) pv.hidden = false;
    if (nx) nx.hidden = false;
    var img = $('#smImg');
    img.hidden = false;
    var ph0 = $('#smPhoto');
    if (ph0) { ph0.innerHTML = ''; ph0.hidden = true; }
    img.alt = g.title;
    img.src = galSrc(g);
    img.onerror = function () {
      if (g.nasa && !img.dataset.fb) { img.dataset.fb = '1'; img.src = 'https://images-assets.nasa.gov/image/' + g.nasa + '/' + g.nasa + '~large.jpg'; }
    };
    $('#smCredit').textContent = g.credit ? 'Credit: ' + g.credit : '';
    var inst = instOf(g);
    var isSp = inst === 'spacex';
    $('#smKind').textContent = INST_LABEL[inst] || 'NASA';
    $('#smKind').className = 'sm-kind' + (isSp ? ' spx' : '');
    $('#smTitle').textContent = g.title || ((g.obj || '우주') + ' · ' + (g.mission || 'NASA'));
    var rows = [['기관·미션', g.mission], ['촬영·공개일', g.date], ['대상', g.obj], ['거리', g.dist]];
    if (g.en) rows.push(['원제', g.en]);
    $('#smFacts').innerHTML = rows.map(function (r) {
      return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1] || '—') + '</dd></div>';
    }).join('');
    $('#smDesc').textContent = g.d;
    var cat = findCatalogByName(g.obj);
    var acts = '';
    if (cat && cat.ra != null) {
      acts += '<button class="btn btn-primary btn-sm" data-lb-aim=\'' + esc(JSON.stringify({ ra: cat.ra, dec: cat.dec, name: cat.ko })) + '\'>🎯 라이브뷰에서 찾기</button>';
    }
    if (g.nasa) acts += '<a class="btn btn-ghost btn-sm" href="https://images.nasa.gov/details/' + esc(g.nasa) + '" target="_blank" rel="noopener noreferrer">NASA 원본 페이지 ↗</a>';
    else if (g.src) acts += '<a class="btn btn-ghost btn-sm" href="' + esc(g.src) + '" target="_blank" rel="noopener noreferrer">원본·출처 열기 ↗</a>';
    if (g.file) acts += '<a class="btn btn-ghost btn-sm" href="assets/space/' + esc(g.file) + '" target="_blank" rel="noopener noreferrer" download>사진 내려받기 ↓</a>';
    else if (g.large || g.url) acts += '<a class="btn btn-ghost btn-sm" href="' + esc(galFull(g)) + '" target="_blank" rel="noopener noreferrer">큰 사진 열기 ↗</a>';
    $('#smActions').innerHTML = acts;
    $('#smSrc').textContent = (STATE.lbIndex + 1) + ' / ' + list.length + ' · NASA 공개 이미지 라이브러리' + (g.nasa ? ' (' + g.nasa + ')' : '');
    var cl = $('.sm-close', m); if (cl) cl.focus();
  }

  function moveLightbox(dir) {
    var list = STATE.lbList;
    if (!list || list.length < 2) return;
    STATE.lbIndex = (STATE.lbIndex + dir + list.length) % list.length;
    openLightbox();
  }

  /* ======================================================================
     🌌 전체 하늘 도감 (내장 2,589종 + 온라인 2만 3천여 종 지연 로딩)
     ====================================================================== */
  var CAT_BASE = 'assets/data/catalog/';
  var CK_BASE = 'assets/data/cookies/';
  var C2 = {
    q: '', type: '', con: '', sort: 'm', page: 0, per: 40,
    rows: [], byId: {}, index: null, manifest: null, indexState: null,
    chunks: {}, loading: {}, conList: []
  };

  function fetchJSON(url) {
    return new Promise(function (resolve, reject) {
      if (!window.fetch) { reject(new Error('지금은 목록을 받을 수 없습니다')); return; }
      var ctrl = null, timer = 0;
      var opts = {};
      if (window.AbortController) { ctrl = new AbortController(); opts.signal = ctrl.signal; }
      timer = setTimeout(function () { try { if (ctrl) ctrl.abort(); } catch (e) { } }, 12000);
      fetch(url, opts).then(function (r) {
        clearTimeout(timer);
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }).then(resolve).catch(function (e) { clearTimeout(timer); reject(e); });
    });
  }

  var TYPE_LABEL = {
    G: '은하', GPair: '은하쌍', GTrpl: '은하삼중', GGroup: '은하군', OCl: '산개성단', GCl: '구상성단',
    PN: '행성상성운', Neb: '성운', EmN: '방출성운', RfN: '반사성운', HII: '전리수소영역', SNR: '초신성잔해',
    'Cl+N': '성단+성운', DrkN: '암흑성운', '*Ass': '성협', star: '항성', var: '변광성', dstar: '이중성',
    Other: '기타 천체', exo: '외계행성계',
    planet: '행성', dwarf: '왜소행성', moon: '위성', sun: '항성', bh: '블랙홀', pulsar: '펄서'
  };
  var TYPE_GROUPS = [
    ['', '전체'], ['G', '은하'], ['Neb', '성운'], ['OCl', '산개성단'], ['GCl', '구상성단'],
    ['star', '항성'], ['var', '변광성'], ['solar', '태양계'], ['etc', '블랙홀·특이']
  ];

  function catTypeGroup(t) {
    if (t === 'solar') return ['planet', 'dwarf', 'moon', 'sun'];
    if (t === 'etc') return ['bh', 'pulsar', 'dstar', 'SNR'];
    if (t === 'Neb') return ['Neb', 'HII', 'RfN', 'EmN', 'DrkN', 'PN', 'SNR', 'Cl+N'];
    if (t === 'G') return ['G', 'GPair', 'GTrpl', 'GGroup'];
    if (t === 'star') return ['star', 'exo', 'dstar'];
    return [t];
  }

  function baseRow(o) {
    /* v3.110 — 카드에 보이는 이름(nm): 한국어 이름이 있으면 그것, 없으면 읽기 좋은 카탈로그 번호.
       (예전에는 ko 가 없으면 「NGC6121」처럼 붙어 나오거나 영문 번호만 보였습니다) */
    var ko = o.ko || '';
    var nm = /[가-힣]/.test(ko) ? ko : displayId(o.M || o.i);
    return { i: o.i, ko: ko, nm: nm, en: o.en || '', t: o.t, m: o.m, c: o.c, s: o.s,
             x: o.x || '', d: o.d, M: o.M || '', ch: -1, o: o };
  }

  function indexRow(r, pos, per) {
    /* v3.83 — 색인의 8번째 값은 적위(도). '한국에서 뜨지 않는 천체'를 목록에서 바로 표시합니다.
       v3.123 — 9번째 값 적경(도)도 함께 담습니다. v3.122 에서 색인에 ra 칸을 더해 놓고
       이 함수가 옮겨 담지 않아, 확장 도감 2만 6백 종은 「지금 방위·고도」·계절·「지금 높은 순」·
       「오늘 밤 지평선 위」가 모두 빠져 있었습니다(카드에는 방위 대신 「—」가 적혔습니다). */
    return { i: r[0], ko: r[0], nm: displayId(r[5] || r[0]), en: r[6] || '', t: r[1], m: r[2], c: r[3], s: r[4],
             M: r[5] || '', dec: (r[7] === '' || r[7] == null) ? null : Number(r[7]),
             ra: (r[8] === '' || r[8] == null) ? null : Number(r[8]),
             ch: Math.floor(pos / per), o: null };
  }

  /* v3.122 — 예전에는 이 함수가 「전체 도감」 구역을 따로 그렸습니다(검색창·필터 중복).
     이제 그 구역은 없어지고, 목록 UI 는 app.js 의 **통합 천체 도감**이 한 벌로 그립니다.
     여기서는 데이터(내장 2,589 + 확장 색인 2만 3천)와 상세 카드(청크)만 준비합니다. */
  function buildCatalogBlock() {
    if (!SC.items.length) return;
    // 내장 2,589종으로 즉시 시작합니다.
    C2.rows = SC.items.map(baseRow);
    C2.rows.forEach(function (r) { C2.byId[r.i] = r; });
    refreshConOptions();
    if (window.StarIndex) StarIndex.onReady(function (ok) {
      if (!ok) return;
      updateCatalogCount(C2.rows.length);
      catalogChanged();
    });
  }

  /** 도감 데이터가 늘었을 때(확장 색인·HYG 별) — 통합 도감이 다시 그리도록 알립니다. */
  function catalogChanged() {
    try { document.dispatchEvent(new CustomEvent('parallax:catalog')); } catch (e) { }
  }

  /** 통합 도감이 필요할 때 부르는 한 줄 — 확장 색인과 HYG 별 색인을 함께 받아 둡니다. */
  function ensureCatalog() {
    loadCatalogIndex();
    if (window.StarIndex) StarIndex.load();
    return true;
  }

  function findRow(id) {
    for (var i = 0; i < C2.rows.length; i++) if (C2.rows[i].i === id) return C2.rows[i];
    /* v3.121 — HYG 11만 6천 별 색인에서도 찾습니다. */
    if (window.StarIndex && StarIndex.ready) {
      var st = StarIndex.find(String(id || ''));
      if (st) return { i: st.i, ko: st.ko, nm: st.nm, en: st.en, t: st.t, m: st.m, c: st.c,
        s: null, M: '', ch: -1, dec: st.dec, o: st, star: true };
    }
    return null;
  }

  function refreshConOptions() {
    var set = {};
    C2.rows.forEach(function (r) { if (r.c) set[r.c] = 1; });
    /* v3.110 — 별자리 필터를 「Sco」 대신 「전갈자리」로 보여 줍니다(값은 약자 그대로). */
    C2.conList = Object.keys(set).sort(function (a, b) {
      return conName(a).localeCompare(conName(b), 'ko') || a.localeCompare(b);
    });
    var sel = $('#c2con');
    if (!sel) return;                       // v3.122 — 셀렉트는 app.js 통합 도감이 그립니다
    var cur = C2.con;
    sel.innerHTML = '<option value="">모든 별자리</option>' + C2.conList.map(function (c) {
      var nm = conName(c);
      return '<option value="' + esc(c) + '"' + (c === cur ? ' selected' : '') + '>' + esc(nm) + '</option>';
    }).join('');
  }

  function updateCatalogCount(n) {
    var stars = (window.StarIndex && StarIndex.ready) ? StarIndex.indexed() : 0;
    var all = n + stars;
    var badge = $('#c2total');
    if (badge) {
      badge.textContent = '전체 ' + all.toLocaleString('en-US') + '종';
      badge.title = '도감 ' + n.toLocaleString('en-US') + '종 + HYG 별 ' + stars.toLocaleString('en-US') +
        '종 (HYG 116,006별 중 이미 도감에 있는 별은 한 번만) — 검색하면 모두 찾을 수 있습니다';
    }
    var tot = document.querySelector('.views-meta-catalog, #tabCatalogMeta');
    if (tot) tot.textContent = all.toLocaleString('en-US');
  }

  /* 내장 도감의 별 이름 — 확장 목록의 「별 Vega」가 「베가」와 겹치면 카드는 내장 하나만 냅니다. */
  var BUILT_STAR_KEYS = null;
  function builtStarKeys() {
    if (BUILT_STAR_KEYS) return BUILT_STAR_KEYS;
    BUILT_STAR_KEYS = {};
    (SC.items || []).forEach(function (o) {
      if (o.k !== 's') return;
      [o.en, o.ko, o.i, o.en ? '별 ' + o.en : ''].forEach(function (v) {
        var k = qnorm(v);
        if (k) BUILT_STAR_KEYS[k] = o.i;
      });
    });
    return BUILT_STAR_KEYS;
  }

  function isStarRow(r) { return r && (r.t === 'star' || r.t === 'var' || r.t === 'dstar'); }

  function mergeIndex(idx) {
    var per = (C2.manifest && C2.manifest.chunkSize) || 800;
    var added = 0;
    var built = builtStarKeys();
    for (var p = 0; p < idx.items.length; p++) {
      var r = indexRow(idx.items[p], p, per);
      /* 내장 목록에 있으면 한국어 이름·설명을 그대로 씁니다 — 색인의 번호로 덮어쓰지 않습니다. */
      if (C2.byId[r.i]) continue;
      /* v3.121 — 별은 이름으로 중복을 제거합니다(「별 Vega」 vs 「베가」).
         같은 카드가 두 번 나오면 검색 결과가 지저분해집니다. */
      if (isStarRow(r)) {
        var dupKey = qnorm(r.en || '');
        if (dupKey && built[dupKey]) continue;
        if (built[qnorm(String(r.i).replace(/^별\s*/, ''))]) continue;
      }
      C2.rows.push(r);
      C2.byId[r.i] = r;
      added += 1;
    }
    refreshConOptions();
    updateCatalogCount(C2.rows.length);
    catalogChanged();
    renderCat2();
  }

  function loadCatalogIndex() {
    if (C2.indexState) return C2.indexState;
    C2.indexState = fetchJSON(CAT_BASE + 'manifest.json').then(function (man) {
      C2.manifest = man;
      return fetchJSON(CAT_BASE + 'index.json');
    }).then(function (idx) {
      C2.index = idx;
      mergeIndex(idx);
      return true;
    }).catch(function () {
      C2.indexState = null;
      /* 내장 목록은 그대로 쓸 수 있습니다 — 통합 도감이 그 사실을 안내합니다. */
      try { document.dispatchEvent(new CustomEvent('parallax:catalog-fail')); } catch (e) { }
      return false;
    });
    return C2.indexState;
  }

  function chunkFile(n) {
    if (C2.manifest && C2.manifest.chunks && C2.manifest.chunks[n]) return C2.manifest.chunks[n].file;
    return 'c' + (n < 10 ? '0' + n : n) + '.json';
  }

  function loadChunk(n) {
    if (C2.chunks[n]) return Promise.resolve(C2.chunks[n]);
    if (C2.loading[n]) return C2.loading[n];
    C2.loading[n] = fetchJSON(CAT_BASE + chunkFile(n)).then(function (d) {
      var items = (d && d.items) || [];
      C2.chunks[n] = items;
      items.forEach(function (o) {
        if (!SC.byId) SC.byId = {};
        if (!SC.byId[o.i]) { SC.byId[o.i] = o; SC.items.push(o); }
        var row = C2.byId[o.i];
        if (!row) return;
        /* v3.110 — 청크의 빈 값(ko·x·d·c)이 내장 목록의 한국어 이름·설명을 덮어쓰지 않게 합니다. */
        if (row.o) row.o = mergeItem(row.o, o); else row.o = o;
        row.ko = o.ko || row.ko;
        row.en = row.en || o.en;
        if (row.o) { row.x = row.o.x || row.x; if (row.d == null) row.d = row.o.d; }
        if (!/[가-힣]/.test(row.ko || '') && /[가-힣]/.test(row.o && row.o.ko || '')) {
          row.ko = row.o.ko; row.nm = row.o.ko;
        }
      });
      delete C2.loading[n];
      return items;
    }).catch(function (e) { delete C2.loading[n]; throw e; });
    return C2.loading[n];
  }

  /* 내장 항목(built)을 기준으로, 청크 항목(chunk)에만 있는 값을 더합니다.
     빈 값(null·'')으로는 절대 덮어쓰지 않습니다. */
  function mergeItem(built, chunk) {
    if (!built) return chunk;
    if (!chunk) return built;
    var out = {};
    var k;
    for (k in built) if (Object.prototype.hasOwnProperty.call(built, k)) out[k] = built[k];
    for (k in chunk) {
      if (!Object.prototype.hasOwnProperty.call(chunk, k)) continue;
      var v = chunk[k];
      var cur = out[k];
      if (cur == null || cur === '' || (k === 't' && !cur)) out[k] = v;
    }
    // 이름·설명은 한국어가 들어 있는 쪽을 남깁니다.
    if (!/[가-힣]/.test(out.ko || '') && /[가-힣]/.test((chunk && chunk.ko) || '')) out.ko = chunk.ko;
    if (!out.x && chunk.x) out.x = chunk.x;
    return out;
  }

  function findInChunk(n, id) {
    var list = C2.chunks[n] || [];
    for (var i = 0; i < list.length; i++) if (list[i].i === id) return list[i];
    return null;
  }

  function resolveObject(row, cb) {
    if (row.ch < 0 || C2.chunks[row.ch]) {
      var ci = row.ch < 0 ? null : findInChunk(row.ch, row.i);
      cb(mergeItem(row.o, ci));
      return;
    }
    toastLocal('상세 정보를 불러오는 중…');
    loadChunk(row.ch).then(function () { cb(mergeItem(row.o, findInChunk(row.ch, row.i))); })
      .catch(function () { toastLocal('상세 정보를 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.'); });
  }

  // 카드에 마우스를 올리면 실제 하늘 사진을 미리 받아 둔다(모달 열 때 바로 보임)
  function bindPhotoPrefetch() {
    var grid = $('#c2grid');
    if (!grid || !window.SkyPhoto) return;
    var tm = 0;
    function warm(e) {
      var card = e.target.closest ? e.target.closest('[data-c2]') : null;
      if (!card) return;
      clearTimeout(tm);
      tm = setTimeout(function () {
        var row = findRow(card.getAttribute('data-c2'));
        if (!row) return;
        resolveObject(row, function (o) { if (o) SkyPhoto.prefetch(o); });
      }, 120);
    }
    grid.addEventListener('mouseover', warm);
    grid.addEventListener('focusin', warm);
  }

  function debounce(fn, ms) {
    var t; return function (e) { clearTimeout(t); t = setTimeout(function () { fn(e); }, ms); };
  }

  function magOf(r) { return (r.m == null || r.m >= 90) ? 99 : r.m; }

  /* v3.121 — 천체 종류별 카드 포인트 색 (레드라이트에서는 CSS 가 붉은 계열로 바꿉니다). */
  function toneOf(t) {
    t = String(t || '');
    if (/^G/.test(t)) return 'galaxy';
    if (/Neb|HII|PN|RfN|EmN|DrkN|SNR|Cl\+N/.test(t)) return 'nebula';
    if (/OCl|GCl|\*Ass/.test(t)) return 'cluster';
    if (/star|var|dstar|exo/.test(t)) return 'star';
    if (/planet|dwarf|moon|sun/.test(t)) return 'solar';
    if (t === 'con') return 'con';
    if (t === 'meteor') return 'meteor';
    return 'etc';
  }

  /* 검색어 정리 — 공백을 지우고 소문자로. 「NGC 0891」·「NGC891」·「ngc891」을 같게 봅니다. */
  function qnorm(s) {
    return String(s == null ? '' : s).toLowerCase()
      .replace(/^(ngc|ic)0+(\d)/, '$1$2').replace(/^m0+(\d)/, 'm$1')
      .replace(/\s+/g, '');
  }

  /** 한 항목의 검색 열쇠들 — 카탈로그 번호 · 한국어 이름 · 영문 이름 · 메시에 번호 · 설명 */
  function rowKeys(o) {
    var keys = [o.i, o.M, o.nm, o.ko, o.en];
    /* v3.121 — 기존 도감 별의 다른 이름(HIP/HD·바이어·한글 별칭)과 별자리 이름·별칭. */
    if (window.StarIndex && StarIndex.ready) {
      keys = keys.concat(StarIndex.aliasesOf('e', o.i), StarIndex.aliasesOf('b', o.i));
    }
    if (o.c) {
      var A = window.CON_ALIAS && window.CON_ALIAS[o.c];
      if (A) keys = keys.concat([A.ko, A.en], A.a || []);
    }
    return keys.filter(Boolean).map(qnorm);
  }

  function isMessierQuery(q) {
    var n = qnorm(q);
    return n === '메시에' || n === 'messier' || n === 'm';   // 「메시에」만 친 경우
  }

  function messierNumber(q) {
    var n = qnorm(q);
    var m = n.match(/^(?:메시에|messier|m)(\d{1,3})$/);
    return m ? Number(m[1]) : null;
  }

  /* HYG 11만 6천 별 색인 결과 — 「HIP 1234」·「거문고자리」·별 이름으로 찾을 때.
     도감에 이미 있는 별은 색인에서 빠져 있어 카드가 두 번 나오지 않습니다. */
  function starRowsFor(q) {
    if (!q || !window.StarIndex || !StarIndex.ready) return [];
    return StarIndex.search(q, 60).map(function (st) {
      return { i: st.i, ko: st.ko, nm: st.nm, en: st.en, t: st.t, m: st.m, c: st.c,
        s: null, M: '', ch: -1, dec: st.dec, o: st, star: true };
    });
  }

  function catFiltered() {
    var groups = C2.type ? catTypeGroup(C2.type) : null;
    var q = C2.q;
    var nq = qnorm(q);
    var messAll = !!q && isMessierQuery(q);
    var messNo = q ? messierNumber(q) : null;
    var out = C2.rows.filter(function (o) {
      if (groups && groups.indexOf(o.t) < 0) return false;
      if (C2.con && o.c !== C2.con) return false;
      if (!q) return true;
      if (messNo != null) return !!o.M && Number(String(o.M).replace(/\D/g, '')) === messNo;
      if (messAll) {
        /* 「메시에」— 메시에 110종을 모두 보여 줍니다. 유형·별자리 필터도 함께 적용됩니다. */
        return !!o.M;
      }
      var keys = rowKeys(o);
      for (var i = 0; i < keys.length; i++) if (keys[i].indexOf(nq) >= 0) return true;
      /* 설명문 검색 — 이름은 몰라도 「말머리」·「장미」처럼 특징으로 찾을 때 */
      if (o.x && qnorm(o.x).indexOf(nq) >= 0) return true;
      return false;
    });
    /* 별 색인 결과 — 유형 필터가 항성 계열이거나 없을 때만 붙입니다. */
    if (q && (!groups || groups.indexOf('star') >= 0)) {
      var have = {};
      out.forEach(function (o) { have[o.i] = 1; });
      starRowsFor(q).forEach(function (r) { if (!have[r.i]) out.push(r); });
    }
    if (C2.sort === 'm') out.sort(function (a, b) { return (a.M ? 0 : 1) - (b.M ? 0 : 1) || magOf(a) - magOf(b); });
    else if (C2.sort === 'mag') out.sort(function (a, b) { return magOf(a) - magOf(b); });
    else if (C2.sort === 'name') out.sort(function (a, b) { return (a.nm || a.i).localeCompare(b.nm || b.i, 'ko'); });
    else out.sort(function (a, b) { return (b.s || 0) - (a.s || 0); });
    if (q) {
      /* 정확 일치 → 앞부분 일치 → 포함 순으로. 메시에 번호로 찾았으면 번호순. */
      if (messNo != null) {
        out.sort(function (a, b) { return Number(String(a.M).replace(/\D/g, '')) - Number(String(b.M).replace(/\D/g, '')); });
      } else if (messAll) {
        out.sort(function (a, b) { return Number(String(a.M).replace(/\D/g, '')) - Number(String(b.M).replace(/\D/g, '')); });
      } else {
        out.sort(function (a, b) {
          var ra = rankRow(a, nq), rb = rankRow(b, nq);
          return ra - rb || magOf(a) - magOf(b);
        });
      }
    }
    return out;
  }

  function rankRow(o, nq) {
    var keys = rowKeys(o);
    if (keys.indexOf(nq) >= 0) return 0;
    for (var i = 0; i < keys.length; i++) if (keys[i].indexOf(nq) === 0) return 1;
    for (var j = 0; j < keys.length; j++) if (keys[j].indexOf(nq) >= 0) return 2;
    return 3;
  }

  function canAim(o) {
    if (o.ch != null && o.ch >= 0) return o.t !== 'sun';
    var x = o.o || o;
    if (x.t === 'sun') return false;
    if (x.t === 'moon') return true;
    if (x.t === 'planet' || x.t === 'dwarf') return !!({ Mercury: 1, Venus: 1, Mars: 1, Jupiter: 1, Saturn: 1, Uranus: 1, Neptune: 1 })[x.en];
    return x.ra != null && x.dec != null;
  }

  function renderCat2() {
    var list = catFiltered();
    var pages = Math.max(1, Math.ceil(list.length / C2.per));
    if (C2.page >= pages) C2.page = pages - 1;
    if (C2.page < 0) C2.page = 0;
    var slice = list.slice(C2.page * C2.per, (C2.page + 1) * C2.per);
    var grid = $('#c2grid');
    if (!grid) return;                     // v3.122 — 목록 UI 는 app.js 통합 도감이 그립니다
    grid.innerHTML = slice.map(function (o) {
      var t = TYPE_KO[o.t] || TYPE_LABEL[o.t] || o.t;
      var nm = o.nm || displayId(o.i);
      return '<article class="c2-card" data-c2="' + esc(o.i) + '" data-tone="' + toneOf(o.t) + '" tabindex="0" role="button" aria-label="' + esc(nm) + ' 상세">' +
        '<div class="c2-top"><span class="c2-name">' + esc(nm) + '</span>' +
        (o.M ? '<span class="c2-m">' + esc(o.M) + '</span>' : '') + '</div>' +
        '<div class="c2-meta"><span class="c2-type">' + esc(t) + '</span>' +
        (o.c ? '<span>' + esc(conName(o.c)) + '</span>' : '') +
        '<span class="c2-mag">' + (o.m == null || o.m >= 90 ? '—' : (o.m > 0 ? '+' : '') + Number(o.m).toFixed(1) + '등') + '</span></div>' +
        (o.s ? '<div class="c2-size">겉보기 ' + (o.s >= 60 ? (o.s / 60).toFixed(1) + '°' : o.s.toFixed(0) + '′') + '</div>' : '') +
        c2GradeHtml(o) +
        (canAim(o) ? '<button class="mini-btn c2-aim" data-c2aim="' + esc(o.i) + '" aria-label="' + esc(nm) + ' 라이브뷰에서 찾기">🎯</button>' : '') +
        '</article>';
    }).join('') || '<p class="cat2-empty">조건에 맞는 천체가 없습니다. 필터를 바꿔 보세요.</p>';
    $('#c2count').textContent = list.length
      ? list.length.toLocaleString('en-US') + '종 중 ' + (C2.page * C2.per + 1) + '–' + Math.min(list.length, (C2.page + 1) * C2.per) + ' 표시'
      : '조건에 맞는 천체가 없습니다';
    $('#c2page').textContent = (C2.page + 1) + ' / ' + pages;
    $('#c2prev').disabled = C2.page === 0;
    $('#c2next').disabled = C2.page >= pages - 1;
    $$('#c2grid .c2-card').forEach(function (el) {
      el.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); el.click(); }
      });
    });
    // 다음 페이지의 묶음을 미리 받아 두면 페이지 이동이 매끄럽습니다.
    if (slice.length && slice[0].ch >= 0) loadChunk(slice[0].ch).catch(function () { });
  }

  function aimAtCatalog(o) {
    var nm = (o && (o.nm || (/[가-힣]/.test(o.ko || '') ? o.ko : displayId(o.i)))) || '천체';
    if (o.t === 'moon') return aimAt({ moon: true });
    if (o.t === 'sun') { toastLocal('태양은 라이브뷰에서 찾을 수 없습니다. ☀️ 태양 카드를 확인하세요. (직접 보면 위험합니다)'); return; }
    if (o.t === 'planet' || o.t === 'dwarf') {
      var pmap = { Mercury: 'mercury', Venus: 'venus', Mars: 'mars', Jupiter: 'jupiter', Saturn: 'saturn', Uranus: 'uranus', Neptune: 'neptune' };
      if (pmap[o.en]) return aimAt({ planet: pmap[o.en], name: nm });
    }
    if (o.ra == null || o.dec == null) { toastLocal('이 천체는 좌표가 없어 라이브뷰에서 찾을 수 없습니다.'); return; }
    aimAt({ ra: o.ra, dec: o.dec, name: nm });
  }

  function altitudeOf(o) {
    try {
      var st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
      var h = window.Astro.equatorialToHorizontal(o.ra / 15, o.dec, st.site.lat, st.site.lon, c.jd);
      return h;
    } catch (e) { return null; }
  }

  function openCatalogModal(o) {
    var m = $('#spaceModal');
    if (!m) return;
    STATE.lbList = []; STATE.lbIndex = 0;
    m.hidden = false;
    document.body.classList.add('space-lock');
    if (window.SkyHist) SkyHist.open('spaceModal', spaceClose);
    var h = altitudeOf(o);
    $('.sm-media', m).classList.remove('is-text');
    var imgEl = $('#smImg');
    imgEl.hidden = true;
    imgEl.src = BLANK_IMG;   // 사진 자리를 비울 때도 빈 src(=깨진 이미지)를 남기지 않습니다
    var ph = $('#smPhoto');
    if (ph) {
      ph.hidden = false;
      ph.innerHTML = '';
      if (window.SkyGallery) ph.appendChild(SkyGallery.create(o, { variant: 'modal' }));
      else if (window.SkyPhoto) ph.appendChild(SkyPhoto.figure(o, { variant: 'modal' }));
    }
    var pv2 = $('.sm-nav.prev', m), nx2 = $('.sm-nav.next', m);
    if (pv2) pv2.hidden = true;
    if (nx2) nx2.hidden = true;
    $('#smCredit').textContent = '';
    var nmMain = /[가-힣]/.test(o.ko || '') ? o.ko : displayId(o.i);
    $('#smKind').textContent = '천체 도감 · ' + (TYPE_KO[o.t] || TYPE_LABEL[o.t] || o.t);
    $('#smKind').className = 'sm-kind';
    /* v3.110 — 제목에 메시에 번호를 함께: 「전갈자리 구상성단 (M4)」 */
    $('#smTitle').textContent = nmMain + (o.M ? ' (' + displayId(o.M) + ')' : '') +
      (o.en && o.en !== o.ko && o.en !== nmMain ? ' · ' + o.en : '');
    /* v3.121 — 절대등급 M = m − 5(log10 d[pc] − 1). 거리(광년)가 있는 천체만 계산합니다. */
    var absM = null;
    if (typeof o.d === 'number' && o.d > 0 && o.m != null && o.m < 90) {
      var pc = o.d / 3.26156;
      absM = o.m - 5 * (Math.log10(pc) - 1);
    } else if (o.absm != null) {
      absM = o.absm;
    }
    var rows = [
      ['적경 (J2000)', o.ra != null ? fmtRA(o.ra) : '—'],
      ['적위 (J2000)', o.dec != null ? fmtDec(o.dec) : '—'],
      ['겉보기 등급', o.m == null || o.m >= 90 ? '—' : (o.m > 0 ? '+' : '') + o.m.toFixed(2) + '등'],
      ['절대 등급', absM == null ? '—' : (absM > 0 ? '+' : '') + absM.toFixed(2) + '등'],
      ['별자리', o.c ? conName(o.c) : '—'],
      ['거리', o.d ? (o.d >= 1000000 ? (o.d / 1000000).toFixed(2) + '백만 광년' : o.d >= 1000 ? Math.round(o.d).toLocaleString('en-US') + '광년' : o.d + '광년') : '—'],
      ['겉보기 크기', o.s ? (o.s >= 60 ? (o.s / 60).toFixed(2) + '°' : o.s.toFixed(1) + '′') : '—'],
      ['지금 고도', h ? (h.alt > 0 ? nf(h.alt, 0) + '° (' + dirName(h.az) + ')' : '지평선 아래 ' + nf(h.alt, 0) + '°') : '—']
    ];
    if (o.M) rows.unshift(['메시에 번호', displayId(o.M) + ' (메시에 ' + String(o.M).replace(/\D/g, '') + '번)']);
    var g2 = c2Grade(o);
    if (g2) {
      rows.push(['관측 난이도', '★'.repeat(g2.diff) + '☆'.repeat(Math.max(0, 5 - g2.diff)) + ' ' + (['', '아주 쉬움', '쉬움', '보통', '어려움', '매우 어려움'][g2.diff] || '')]);
      rows.push(['필요 장비', ['', '맨눈', '쌍안경', '소형 망원경', '중·대구경', '사진 · 관측 불가'][g2.equip] || '—']);
      if (g2.why) rows.push(['참고', g2.why]);
    }
    $('#smFacts').innerHTML = rows.map(function (r) { return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1]) + '</dd></div>'; }).join('');
    /* v3.121 — 「다른 이름」 — 한글·영문·바이어·HIP/HD 를 한곳에 모아 보여 줍니다(검색도 같은 이름으로 됩니다). */
    var aliasNames = [];
    if (o.ko && o.ko !== nmMain) aliasNames.push(o.ko);
    if (o.en && o.en !== nmMain && aliasNames.indexOf(o.en) < 0) aliasNames.push(o.en);
    if (window.StarIndex) {
      StarIndex.aliasesOf('b', o.i).concat(StarIndex.aliasesOf('e', o.i)).forEach(function (v) {
        if (v && v !== nmMain && aliasNames.indexOf(v) < 0) aliasNames.push(v);
      });
    }
    if (o.bf && aliasNames.indexOf(o.bf) < 0) aliasNames.push(o.bf);
    if (o.hip && aliasNames.indexOf('HIP ' + o.hip) < 0) aliasNames.push('HIP ' + o.hip);
    if (o.hd && aliasNames.indexOf('HD ' + o.hd) < 0) aliasNames.push('HD ' + o.hd);
    var aliasEl = document.getElementById('smAlias');
    if (aliasEl) {
      aliasEl.innerHTML = aliasNames.length
        ? '<span class="sma-label">다른 이름</span>' + aliasNames.map(function (v) { return '<span class="sma-chip">' + esc(v) + '</span>'; }).join('')
        : '';
      aliasEl.hidden = !aliasNames.length;
    }
    var desc = o.x || '';
    var tdesc = {
      G: '은하입니다. 수백만~수억 광년 밖의 거대한 별의 집합으로, 밝은 중심과 나선팔·먼지띠가 보입니다.',
      OCl: '산개성단입니다. 같은 가스 구름에서 태어난 젊은 별들이 느슨하게 모여 있습니다.',
      GCl: '구상성단입니다. 수십만 개의 늙은 별이 구형으로 빽빽하게 모여 있습니다.',
      PN: '행성상성운입니다. 태양 같은 별이 생애 끝에 뿜어낸 가스 껍질입니다.',
      HII: '전리수소영역입니다. 뜨거운 젊은 별이 수소 가스를 이온화해 붉게 빛납니다.',
      Neb: '성운입니다. 가스와 먼지가 모여 별이 태어나거나 별이 죽은 흔적을 보여 줍니다.',
      SNR: '초신성잔해입니다. 별이 폭발하고 남은 가스가 수천 년에 걸쳐 퍼지는 중입니다.',
      var: '변광성입니다. 밝기가 주기적으로 또는 불규칙하게 변합니다.',
      star: '항성입니다. 스스로 빛을 내는 별로, 겉보기 등급과 분광형을 함께 적었습니다.',
      moon: '위성입니다. 모행성 주위를 도는 천체입니다.',
      planet: '행성입니다. 위치가 매일 변하므로 이 도감에서는 이름과 특징을 기준으로 찾고, 라이브뷰에서 찾기는 실시간 위치로 합니다.',
      dwarf: '왜소행성입니다. 행성만큼 크지 않지만 자기 중력으로 둥근 모양을 유지합니다.',
      bh: '블랙홀입니다. 빛조차 빠져나오지 못하는 천체입니다.'
    };
    $('#smDesc').textContent = (desc ? desc + ' ' : '') + (tdesc[o.t] || '');
    var acts = '';
    if (o.ra != null && o.dec != null && o.t !== 'sun') {
      acts += '<button class="btn btn-primary btn-sm" data-lb-aim=\'' + esc(JSON.stringify({ ra: o.ra, dec: o.dec, name: nmMain })) + '\'>🎯 라이브뷰에서 찾기</button>';
    }
    /* v3.87 — 전체 하늘 도감에서도 같은 ⭐ 즐겨찾기 (계정에 저장) */
    if (window.SkyFav) {
      acts += SkyFav.button({
        id: 'wide:' + o.i, name: nmMain, sub: (TYPE_KO[o.t] || TYPE_LABEL[o.t] || o.t || '') + (o.c ? ' · ' + conName(o.c) : ''),
        kind: 'wide', ra: o.ra, dec: o.dec
      });
    }
    if (o.M) acts += '<a class="btn btn-ghost btn-sm" href="https://images.nasa.gov/search?q=' + encodeURIComponent(o.i) + '" target="_blank" rel="noopener noreferrer">NASA 사진 찾기 ↗</a>';
    $('#smActions').innerHTML = acts;
    $('#smSrc').textContent = '출처: OpenNGC·HYG·d3-celestial 공개 카탈로그 · 좌표 J2000';
    var cl = $('.sm-close', m); if (cl) cl.focus();
  }

  /* v3.83 — 관측 난이도(★)와 필요 장비. 기준표는 app.js 의 ObsGrade 한 곳에만 있습니다. */
  function c2Grade(o) {
    var G = window.OneulBam && window.OneulBam.obsGrade;
    if (!G) return null;
    try { return G({ type: o.t, mag: o.m, size: o.s, dec: o.dec }); } catch (e) { return null; }
  }
  function c2GradeHtml(o) {
    var g = c2Grade(o);
    if (!g) return '';
    return '<div class="c2-grade" title="' + esc(g.why || '') + '">' + '★'.repeat(g.diff) +
      '<span>' + esc((window.ObsGradeLabels || ['', '아주 쉬움', '쉬움', '보통', '어려움', '매우 어려움'])[g.diff] || '') +
      ' · ' + esc(['', '맨눈', '쌍안경', '소형 망원경', '중·대구경', '사진·관측 불가'][g.equip] || '') + '</span></div>';
  }

  function fmtRA(raDeg) {
    var h = raDeg / 15, hh = Math.floor(h), mm = Math.floor((h - hh) * 60), ss = Math.round((((h - hh) * 60) - mm) * 60);
    return hh + 'h ' + mm + 'm ' + ss + 's';
  }
  function fmtDec(dec) {
    var s = dec < 0 ? '−' : '+', a = Math.abs(dec), d = Math.floor(a), m = Math.round((a - d) * 60);
    return s + d + '° ' + m + '′';
  }
  function dirName(az) {
    var names = ['북', '북북동', '북동', '동북동', '동', '동남동', '남동', '남남동', '남', '남남서', '남서', '서남서', '서', '서북서', '북서', '북북서'];
    return names[Math.round(((az % 360) / 22.5)) % 16];
  }

  /* ======================================================================
     🤖 AI 천문 도우미
     ====================================================================== */
  var AI = {
    provider: store('ai.provider') || 'local',
    model: store('ai.model') || '',
    endpoint: store('ai.endpoint') || '',
    server: '',          // v3.72 — '/api/ask' 실제 AI 가 답하는지 ('ok' | 'off' | 'limit')
    msgs: [],
    busy: false
  };

  function aiKeyName(p) { return 'ai.key.' + p; }
  function aiKey(p) { return store(aiKeyName(p)) || ''; }

  function buildAI() {
    var d = document.createElement('div');
    d.className = 'space-drawer ai-drawer';
    d.id = 'aiDrawer';
    d.hidden = true;
    d.setAttribute('role', 'dialog');
    d.setAttribute('aria-modal', 'true');
    d.setAttribute('aria-labelledby', 'aiTitle');
    d.innerHTML =
      '<div class="sd-backdrop" data-close="1"></div>' +
      '<div class="sd-panel ai-panel">' +
      '  <header class="sd-head">' +
      '    <div><p class="sd-eyebrow">이 사이트의 하늘 정보로 답합니다</p><h3 id="aiTitle">🤖 AI 천문 도우미</h3></div>' +
      '    <div class="ai-head-actions"><span class="ai-badge" id="aiBadge">기본 도우미</span>' +
      '    <button class="sd-icon" id="aiGear" aria-label="AI 연결 설정" aria-expanded="false">⚙️</button>' +
      '    <button class="sd-close" data-close="1" aria-label="닫기">×</button></div>' +
      '  </header>' +
      '  <div class="ai-settings" id="aiSettings" hidden>' +
      '    <label class="field"><span class="field-label">제공자</span>' +
      '      <select id="aiProvider"><option value="local">기본 도우미 (키 필요 없음)</option><option value="gemini">Google Gemini</option><option value="openai">OpenAI</option><option value="custom">OpenAI 호환 (Ollama 등)</option></select></label>' +
      '    <label class="field" id="aiModelWrap"><span class="field-label">모델</span><input id="aiModel" placeholder="gemini-2.5-flash / gpt-4.1-mini" autocomplete="off"></label>' +
      '    <label class="field" id="aiEndpointWrap" hidden><span class="field-label">연결 주소(URL)</span><input id="aiEndpoint" placeholder="http://localhost:11434/v1/chat/completions" autocomplete="off"></label>' +
      '    <label class="field" id="aiKeyWrap"><span class="field-label">API 키</span><input id="aiKey" type="password" placeholder="AIza… / sk-…" autocomplete="off"></label>' +
      '    <div class="ai-set-actions"><button class="btn btn-primary btn-sm" id="aiSave">저장</button>' +
      '      <button class="btn btn-ghost btn-sm" id="aiTest">연결 테스트</button>' +
      '      <button class="btn btn-ghost btn-sm" id="aiClear">키 삭제</button></div>' +
      '    <p class="ai-note">🔒 입력한 키는 <strong>이 기기 안에만</strong> 보관되고 공개되는 곳이 없습니다. 질문을 보낼 때만 선택한 AI 서비스로 직접 전달됩니다. 공용 기기에서는 사용 뒤 <b>키 삭제</b>를 눌러 주세요.</p>' +
      '    <p class="ai-status" id="aiStatus" role="status"></p>' +
      '  </div>' +
      '  <div class="ai-log" id="aiLog" aria-live="polite"></div>' +
      '  <p class="ai-cool" id="aiCool" role="status" hidden></p>' +
      '  <form class="ai-form" id="aiForm">' +
      '    <textarea id="aiInput" rows="1" placeholder="천문 질문을 적어 주세요" aria-label="질문 입력"></textarea>' +
      '    <button class="btn btn-primary" id="aiSend" type="submit">보내기</button>' +
      '  </form>' +
      '</div>';
    document.body.appendChild(d);

    d.addEventListener('click', function (e) {
      if (e.target.closest('[data-close]')) { closeAll(); }
    });
    $('#aiGear').addEventListener('click', function () {
      var s = $('#aiSettings');
      s.hidden = !s.hidden;
      $('#aiGear').setAttribute('aria-expanded', String(!s.hidden));
      if (!s.hidden) syncAISettings();
    });
    $('#aiProvider').addEventListener('change', function () {
      var p = $('#aiProvider').value;
      var mi = $('#aiModel');
      if (mi) {
        // 다른 제공자의 기본 모델이 남아 있으면 그대로 저장되어 엉뚱한 모델명으로 요청됩니다.
        var cur = mi.value.trim();
        var otherDefault = ['gemini', 'openai', 'custom'].some(function (q) { return defaultModel(q) === cur; });
        if (!cur || otherDefault) mi.value = defaultModel(p);
      }
      // 제공자를 바꾸면 그 제공자에 저장해 둔 키를 보여 줍니다(다른 제공자의 키가 남지 않도록).
      var ki = $('#aiKey');
      if (ki) ki.value = p === 'local' ? '' : (aiKey(p) || '');
      syncAIPanels();
    });
    $('#aiSave').addEventListener('click', saveAISettings);
    $('#aiClear').addEventListener('click', function () {
      var p = $('#aiProvider').value;
      var had = p !== 'local' && !!aiKey(p);
      try { localStorage.removeItem('ob.' + aiKeyName(p)); } catch (e) { }
      var others = ['gemini', 'openai', 'custom'].filter(function (q) { return q !== p && !!aiKey(q); });
      // 지금 제공자에 저장된 키가 없으면 '키 삭제'는 남아 있는 모든 키를 지우는 뜻으로 봅니다.
      if (!had) {
        ['gemini', 'openai', 'custom'].forEach(function (q) { try { localStorage.removeItem('ob.' + aiKeyName(q)); } catch (e) { } });
      }
      $('#aiKey').value = '';
      $('#aiStatus').textContent = had
        ? '키를 삭제했습니다. 이제 기본 도우미로 답합니다.'
        : (others.length ? '저장된 키를 모두 삭제했습니다. 이제 기본 도우미로 답합니다.' : '저장된 키가 없습니다. 기본 도우미로 답합니다.');
      AI.provider = 'local'; store('ai.provider', 'local');
      $('#aiProvider').value = 'local';
      syncAIPanels(); syncAI();
    });
    $('#aiTest').addEventListener('click', testAI);
    $('#aiForm').addEventListener('submit', function (e) { e.preventDefault(); sendAI(); });
    $('#aiInput').addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendAI(); }
    });
    $('#aiInput').addEventListener('input', function (e) {
      e.target.style.height = 'auto';
      e.target.style.height = Math.min(120, e.target.scrollHeight) + 'px';
    });
    syncAI();
    greetAI();
  }

  function syncAIPanels() {
    var p = $('#aiProvider').value;
    $('#aiKeyWrap').hidden = p === 'local';
    $('#aiEndpointWrap').hidden = p !== 'custom';
    $('#aiModelWrap').hidden = p === 'local';
  }
  function syncAISettings() {
    $('#aiProvider').value = AI.provider || 'local';
    $('#aiModel').value = AI.model || defaultModel(AI.provider);
    $('#aiEndpoint').value = AI.endpoint || '';
    $('#aiKey').value = AI.provider === 'local' ? '' : aiKey(AI.provider);
    syncAIPanels();
    $('#aiStatus').textContent = AI.provider === 'local'
      ? '기본 도우미 — 패럴랙스의 하늘 정보를 근거로 서버 AI가 답합니다(하루 15회). 연결 테스트로 확인할 수 있어요.'
      : '키를 저장하면 질문이 선택한 AI 서비스로 전달됩니다.';
  }
  function defaultModel(p) {
    if (p === 'gemini') return 'gemini-2.5-flash';
    if (p === 'openai') return 'gpt-4.1-mini';
    if (p === 'custom') return 'llama3.1';
    return '';
  }
  function syncAI() {
    var badge = $('#aiBadge');
    if (!badge) return;
    var on = AI.provider !== 'local' && !!aiKey(AI.provider);
    /* v3.72 — 키 없이도 서버(/api/ask)의 실제 AI 가 답하면 '패럴랙스 AI' 로 표시합니다. */
    var lbl = on ? (AI.provider === 'gemini' ? 'Gemini 연결됨' : AI.provider === 'openai' ? 'OpenAI 연결됨' : '커스텀 연결됨')
      : (AI.server === 'ok' ? '패럴랙스 AI' : AI.server === 'limit' ? '오늘 한도 초과' : '기본 도우미');
    if (badge.textContent !== lbl) badge.textContent = lbl;
    badge.classList.toggle('is-api', on || AI.server === 'ok');
    AI.provider = on ? AI.provider : 'local';
  }
  function saveAISettings() {
    var p = $('#aiProvider').value;
    AI.model = $('#aiModel').value.trim();
    AI.endpoint = $('#aiEndpoint').value.trim();
    var k = $('#aiKey').value.trim();
    if (k) store(aiKeyName(p), k);
    store('ai.provider', p); store('ai.model', AI.model); store('ai.endpoint', AI.endpoint);
    AI.provider = p;
    if (p !== 'local' && !aiKey(p)) {
      $('#aiStatus').textContent = '키가 비어 있어 기본 도우미로 답합니다.';
      AI.provider = 'local'; store('ai.provider', 'local');
      $('#aiProvider').value = 'local';
      syncAIPanels();
    } else {
      $('#aiStatus').textContent = '저장했습니다. 키는 이 기기 밖으로 나가지 않습니다.';
    }
    syncAI();
  }

  function testAI() {
    var p = $('#aiProvider').value;
    var k = $('#aiKey').value.trim() || aiKey(p);
    // v3.72 — 기본 도우미(키 없음)는 서버 AI(/api/ask)로 연결을 확인합니다.
    if (p === 'local') {
      $('#aiStatus').textContent = '연결 확인 중… (하루 15회 중 1회 사용)';
      askServer('연결 확인. "연결됨"이라고만 답하세요.')
        .then(function (r) { AI.server = 'ok'; syncAI(); $('#aiStatus').textContent = '✅ AI 연결 성공 — ' + String(r.answer).slice(0, 60); })
        .catch(function (err) {
          AI.server = err && err.code === 429 ? 'limit' : 'off'; syncAI();
          $('#aiStatus').textContent = err && err.code === 429
            ? '🎫 오늘 무료 AI 한도를 다 썼습니다 — 내장 도우미로 답합니다.'
            : (err && err.code === 'static' ? '내장 도우미로 답합니다 (정적 호스팅이라 서버 AI 없음).'
              : '❌ AI 연결 실패 — ' + (err && err.message || '알 수 없음') + ' · 내장 도우미로 답합니다.');
        });
      return;
    }
    if (!k) { $('#aiStatus').textContent = 'API 키를 입력하세요.'; return; }
    if (p === 'custom') {
      var ep = $('#aiEndpoint').value.trim();
      if (!ep) { $('#aiStatus').textContent = '연결 주소를 입력하세요.'; return; }
      if (!/^https?:\/\/[^\s]+$/i.test(ep)) {
        $('#aiStatus').textContent = '❌ 주소는 http:// 또는 https://로 시작해야 합니다.';
        return;
      }
    }
    $('#aiStatus').textContent = '연결 확인 중…';
    apiChat(p, k, $('#aiModel').value.trim() || defaultModel(p), $('#aiEndpoint').value.trim(),
      [{ role: 'user', text: '연결 확인. "연결됨"이라고만 답하세요.' }], '간단히 답하세요.')
      .then(function (txt) { $('#aiStatus').textContent = '✅ 연결 성공 — ' + txt.slice(0, 60); })
      .catch(function (err) { $('#aiStatus').textContent = '❌ 실패 — ' + err.message; });
  }

  function greetAI() {
    var log = $('#aiLog');
    if (!log) return;
    log.innerHTML = '<div class="ai-msg bot"><div class="ai-bubble">안녕하세요! 패럴랙스의 <strong>AI 천문 도우미</strong>입니다.<br>' +
      '이 사이트의 <strong>오늘 밤 하늘 정보</strong>(관측지·시각·달·행성·도감)를 알고 답하고, AI 답변은 <strong>하루 15회까지 무료</strong>입니다. 무료 AI 제공자(Pollinations)가 요청을 거절(HTTP 429)하면 내장 도우미가 대신 답하고, 다시 되는 시각은 남은 초로 알려 드립니다. ⚙️에서 Gemini·OpenAI 키를 넣으면 더 자유로운 질문도 가능합니다.<br>' +
      '지금 상태: <span id="aiCtxLine">' + esc(contextLine()) + '</span></div></div>';
  }

  /* v3.105 — 「지금 상태」 줄은 인사말을 만들 때(페이지 시작 직후) 한 번 찍히고 끝이었습니다.
     구름·강수 자료는 조금 뒤에 도착해 관측지수가 바뀌는데(예: 73 → 6), 화면은 73 그대로,
     AI 에게는 6 이 가서 "AI 가 숫자를 틀렸다"처럼 보였습니다. 열 때·물을 때마다 다시 찍습니다. */
  function refreshCtxLine() {
    var el = document.getElementById('aiCtxLine');
    if (el) el.textContent = contextLine();
  }

  function contextLine() {
    try {
      var st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
      var ph = c.phase;
      return st.site.name + ' · ' + st.dateStr + ' ' + (st.timeStr || '지금') + ' · 달 ' + ph.name + ' ' + Math.round(ph.illum * 100) + '% · 관측지수 ' + c.score;
    } catch (e) { return '하늘 정보 준비 중'; }
  }

  function buildContext() {
    var st = window.OneulBam.state;
    var c = st.last || window.OneulBam.computeNight();
    var lines = [];
    lines.push('관측지: ' + st.site.name + ' (위도 ' + st.site.lat.toFixed(4) + ', 경도 ' + st.site.lon.toFixed(4) + ', Bortle ' + (st.site.bortle || '?') + ')');
    lines.push('날짜·시각: ' + st.dateStr + ' ' + (st.timeStr || new Date().toTimeString().slice(0, 5)) + ' KST');
    lines.push('달: ' + c.phase.name + ', 조명률 ' + Math.round(c.phase.illum * 100) + '%, 삭부터 ' + c.phase.age.toFixed(1) + '일');
    /* v3.109 — 앱은 오늘 밤 달 출몰까지 계산해 두고도 문맥에 없었습니다. 그래서 "오늘 밤 달 언제 떠?"
       에 "사이트 데이터에 없다"고 답했습니다. 밤새 달이 없는 밤(신월 무렵)은 그 사실을 적습니다. */
    var nn = c.night || {};
    lines.push('달 출몰(오늘 밤): ' + (nn.moonlessNight
      ? '이 밤 달 없음 (다음 월출 ' + window.Astro.fmtDateShort(nn.moonRise) + ' ' + window.Astro.fmtClock(nn.moonRise) + ')'
      : (nn.moonRise && nn.moonSet
        ? '월출 ' + window.Astro.fmtClock(nn.moonRise) + ' · 월몰 ' + window.Astro.fmtClock(nn.moonSet)
        : '자료 없음')));
    lines.push('관측지수: ' + c.score + '/100, 완전한 어둠 ' + (c.darkHours ? c.darkHours.toFixed(1) : '?') + '시간');
    /* v3.106 — 구름·비는 앱이 이미 계산해 두고도 AI 문맥에 없었습니다. 그래서 "오늘 구름 어때?"
       에 "사이트 데이터에 없다"고 답했습니다(관측지수 6/100 의 근거가 구름 86%·비인데도). */
    var cloudWhen = (c.cloudAt != null && c.cloud != null && c.cloudAt === c.cloud) ? '선택한 시각' : '관측 시간대';
    lines.push('구름·비(' + cloudWhen + '): ' + (c.cloud == null ? '자료 없음' : '구름 ' + Math.round(c.cloud) + '%')
      + (c.rain ? ' · 시간당 최대 강수 ' + (Number(c.rain.mmMax) || 0).toFixed(1) + 'mm · 강수확률 '
        + Math.round(Number(c.rain.prob) || 0) + '%' : ''));
    var pl = (c.planets || []).filter(function (p) { return p.hor && p.hor.alt > 0; }).sort(function (a, b) { return b.hor.alt - a.hor.alt; }).slice(0, 5);
    lines.push('지평선 위 행성: ' + (pl.length ? pl.map(function (p) { return p.name + ' 고도 ' + p.hor.alt.toFixed(0) + '° 방위 ' + p.hor.az.toFixed(0) + '° 등급 ' + (p.mag != null ? p.mag.toFixed(1) : '?'); }).join(' / ') : '없음'));
    /* v3.103 — 지평선 아래 행성도 함께 넘깁니다. 예전엔 위에 뜬 행성만 넣어서, 낮에 "토성 지금 어디"
       같은 질문에 "사이트 데이터에 토성 위치가 없다"고 답했습니다(실제로는 앱이 알고 있음). */
    var down = (c.planets || []).filter(function (p) { return !p.hor || p.hor.alt <= 0; })
      .sort(function (a, b) { return (b.hor ? b.hor.alt : -99) - (a.hor ? a.hor.alt : -99); }).slice(0, 5);
    lines.push('지평선 아래 행성: ' + (down.length ? down.map(function (p) {
      var hi = (p.nightInfo && isFinite(p.nightInfo.maxAlt)) ? ' 오늘 최고 ' + Math.round(p.nightInfo.maxAlt) + '°' : '';
      return p.name + ' 고도 ' + (p.hor ? Math.round(p.hor.alt) : '?') + '°' + hi;
    }).join(' / ') : '없음'));
    var picks = [];
    ['M42', 'M31', 'M45', 'M13', 'M8', 'M27', 'M57', 'M81'].forEach(function (id) {
      var o = SC.items.find(function (x) { return x.i === id; });
      if (!o) return;
      var h = altitudeOf(o);
      if (h && h.alt > 15) picks.push(o.ko + '(' + id + ') 고도 ' + h.alt.toFixed(0) + '°');
    });
    lines.push('지금 높이 뜬 대표 천체: ' + (picks.join(', ') || '없음'));
    lines.push('도감: ' + SC.meta.count + '종(은하·성운·성단·항성·태양계), 우주 쿠키 ' + SD.COOKIES.length + '개');
    return lines.join('\n');
  }

  function sendAI() {
    var inp = $('#aiInput');
    var q = (inp.value || '').trim();
    if (!q || AI.busy) return;
    refreshCtxLine();               // v3.105 — 답에 쓰이는 문맥과 화면 표시를 같은 시점 값으로
    inp.value = ''; inp.style.height = 'auto';
    addMsg('user', esc(q));
    AI.busy = true;
    var sendBtn = $('#aiSend'); if (sendBtn) sendBtn.disabled = true;
    var typing = addMsg('bot', '<span class="ai-typing"><i></i><i></i><i></i></span>', true);

    /* ⚙️ 에서 직접 넣은 키가 있으면 그 제공자를 그대로 씁니다(방문자의 선택). */
    if (AI.provider !== 'local' && aiKey(AI.provider)) {
      var history = AI.msgs.slice(-6).map(function (m) { return { role: m.role, text: m.text }; });
      history.push({ role: 'user', text: q });
      apiChat(AI.provider, aiKey(AI.provider), AI.model || defaultModel(AI.provider), AI.endpoint, history,
        '너는 대한민국 천체관측 사이트 "패럴랙스(PARALLAX)"의 천문 도우미다. 아래 사이트 데이터를 근거로 한국어로 친절하고 정확하게 답한다. 주어진 수치(관측지수·구름·달·고도)는 적힌 값을 그대로 인용하고 새로 계산하지 않는다. 모르면 모른다고 말한다. 답은 3~6문장으로 간결하게.\n\n[사이트 데이터]\n' + buildContext())
        .then(function (txt) {
          typing.innerHTML = '<div class="ai-bubble">' + esc(txt).replace(/\n/g, '<br>') + '</div>';
          AI.msgs.push({ role: 'user', text: q }, { role: 'assistant', text: txt });
        })
        .catch(function (err) {
          typing.innerHTML = '<div class="ai-bubble err">답변을 받지 못했습니다: ' + esc(err.message) +
            '<br><span class="ai-small">키와 모델을 확인하거나, 아래 기본 도우미의 답변을 참고하세요.</span></div>' + localAnswer(q);
          wireAnswer(typing);
        })
        .then(function () { AI.busy = false; if (sendBtn) sendBtn.disabled = false; });
      return;
    }

    /* v3.72 — 기본 모드: ① **방문자 브라우저에서 Pollinations 로 직접**(가장 빠르고, Vercel 서버 IP 하나의
       45초 한도를 여러 사람이 나눠 쓰지 않습니다) → ② 실패·차단(CORS·한도)이면 `/api/ask` 로 →
       ③ 그래도 실패하면 **내장 천문 도우미** 순서로 내려갑니다. */
    var finish = function () { AI.busy = false; if (sendBtn) sendBtn.disabled = false; };
    function answerWith(ans, provider) {
      aiBump();
      AI.server = 'ok';
      typing.innerHTML = '<div class="ai-bubble">' + esc(ans).replace(/\n/g, '<br>') + '</div>' +
        '<div class="ai-meta">🤖 AI 답변 · 오늘 ' + aiRemain() + '회 남음</div>';
      AI.msgs.push({ role: 'user', text: q }, { role: 'assistant', text: ans });
      syncAI();
      wireAnswer(typing);
      finish();
    }
    function fallbackTo(code, info) {
      AI.server = code === 429 ? 'limit' : 'off';
      var note = aiFallbackNote(code, info);
      typing.innerHTML = (note ? '<div class="ai-meta is-fallback">' + note + '</div>' : '') + localAnswer(q);
      syncAI();
      wireAnswer(typing);
      finish();
    }

    /* 이 기기에서 방금 거절당해 쉬는 중이면 요청을 보내지 않고 남은 초를 그대로 보여 줍니다. */
    var cooling = aiCoolRead();
    if (cooling) {
      fallbackTo('busy', { retryAfter: aiCoolLeft(cooling), status: cooling.status || 429, cached: true });
      return;
    }
    /* 하루 15회는 이 기기에서도 세어 둡니다(서버 한도와 별개로 화면 표시·남용 방지). */
    if (aiRemain() <= 0) { fallbackTo(429, { scope: 'device' }); return; }
    askDirect(q).then(function (ans) {
      aiCoolClear();
      answerWith(ans, 'direct');
    }, function (e1) {
      askServer(q).then(function (r) {
        aiCoolClear();
        answerWith(r.answer, 'server');
      }, function (e2) {
        /* 서버가 '그냥 실패(503·연결)'면 직접 호출이 받은 429(한도) 쪽이 더 정확한 이유입니다. */
        var c1 = e1 && e1.code, c2 = e2 && e2.code;
        var vague = !c2 || c2 === 'upstream' || c2 === 'empty' || c2 === 'empty-answer' ||
          c2 === 'network' || c2 === 'timeout' || c2 === 'static' || c2 === 503;
        var code = (vague && c1 === 'busy') ? 'busy' : c2;
        var info = (code === 'busy')
          ? { retryAfter: (e1 && e1.retryAfter) || 0, status: (e1 && e1.status) || 429, scope: 'provider' }
          : { retryAfter: (e2 && e2.retryAfter) || 0, status: (e2 && e2.status) || 0, scope: (e2 && e2.scope) || '' };
        /* 거절(429/402)이면 다시 될 때까지 이 브라우저에서 기다립니다.
           제공자의 Retry-After 가 있으면 그 초, 없으면 우리가 정한 30초 — 둘 다 화면에 적습니다. */
        if (code === 'busy' && info.scope !== 'device') {
          aiCoolSet(info.retryAfter || AI_COOL_DEFAULT, info);
        }
        fallbackTo(code, info);
      });
    });
  }

  /* ---------------------------------------------------------------- AI 공통 규칙
     /api/ask 서버와 같은 지시문입니다(브라우저에서 직접 부를 때도 같은 답이 나오게). */
  var AI_SYSTEM = [
    '너는 대한민국 천체관측 사이트 "패럴랙스(PARALLAX)"의 AI 천문 도우미다.',
    '규칙:',
    '1. 아래 [사이트 데이터]는 방문자가 지금 화면에서 보고 있는 하늘의 실제 계산값이다. 날짜·시각·위치·관측지수·구름·달·행성 수치를 우선 사용한다. "지평선 아래 행성"은 지금은 보이지 않는다는 뜻이니 그렇게 밝히고, 함께 적힌 오늘 최고 고도를 알려 준다. 관측지수·구름·달·고도 같은 수치는 적힌 값을 **그대로** 인용하고, 반올림하거나 새로 계산하거나 다른 숫자로 바꾸지 않는다(예: 73/100 을 4/100 이라고 쓰지 않는다).',
    '2. 한국어로 친절하고 정확하게, 3~6문장으로 간결하게 답한다. 중학생도 이해할 수 있는 말로 쓴다.',
    '3. 확실하지 않거나 사이트 데이터에 없는 값은 추측하지 말고 "확인할 수 없다"고 말한다.',
    '4. 마크다운 제목(#)·표·코드블록은 쓰지 않는다. 목록이 필요하면 "- " 로 짧게 쓴다.',
    '5. 패럴랙스의 기능(라이브 하늘 뷰, 2,500여 종 도감, 학습관, 우주 쿠키)을 안내할 수 있다.',
    '6. 위험하거나 관측과 무관한 요청(타인 비방, 불법, 개인정보)은 정중히 거절한다.'
  ].join('\n');
  var AI_DAILY = 15;
  /* v3.118 — 「무료 AI가 붐벼서」는 사실이 아닙니다. 실제로는 제공자가 **HTTP 429로 거절**한
     것이고, 다시 되는 시각은 Retry-After(초)로 옵니다. 그 값을 그대로 쓰고, 없으면
     이 브라우저에서만 30초 쉬었다가 다시 보냅니다(그 사실도 화면에 적습니다). */
  var AI_COOL_KEY = 'ob.ai.cool';
  var AI_COOL_DEFAULT = 30;            // 제공자가 대기 시간을 안 알려줬을 때 이 기기에서 쉬는 초
  function aiCoolRead() {
    try {
      var o = JSON.parse(localStorage.getItem(AI_COOL_KEY) || '{}');
      return (o && o.until > Date.now()) ? o : null;
    } catch (e) { return null; }
  }
  function aiCoolLeft(c) {
    c = c || aiCoolRead();
    return c ? Math.max(0, Math.ceil((c.until - Date.now()) / 1000)) : 0;
  }
  function aiCoolSet(sec, info) {
    sec = Math.max(1, Math.round(Number(sec) || 0));
    var o = { until: Date.now() + sec * 1000, sec: sec, at: Date.now(),
      status: (info && info.status) || 0, source: (info && info.source) || '' };
    try { localStorage.setItem(AI_COOL_KEY, JSON.stringify(o)); } catch (e) { }
    aiCoolTick();
  }
  function aiCoolClear() { try { localStorage.removeItem(AI_COOL_KEY); } catch (e) { } aiCoolTick(); }
  function fmtLeft(sec) {
    sec = Math.max(0, Math.round(sec));
    if (sec < 60) return sec + '초';
    var m = Math.floor(sec / 60), s2 = sec % 60;
    if (sec < 3600) return m + '분' + (s2 ? ' ' + s2 + '초' : '');
    var h = Math.floor(sec / 3600); m = Math.floor((sec % 3600) / 60);
    return h + '시간' + (m ? ' ' + m + '분' : '');
  }
  /* 다음 0시(KST)까지 남은 초 — 무료 AI 하루 한도가 다시 채워지는 시각입니다. */
  function kstMidnightLeft() {
    var now = Date.now(), k = now + 9 * 3600000;
    var next = Math.ceil(k / 86400000) * 86400000 - 9 * 3600000;
    return Math.max(1, Math.round((next - now) / 1000));
  }
  /* 응답 헤더 Retry-After(초 또는 날짜) → 초. 없으면 본문의 retry_after. */
  function readRetryAfter(r, j) {
    var v = 0;
    try {
      var h = (r && r.headers && r.headers.get) ? r.headers.get('Retry-After') : '';
      if (h) {
        if (/^\s*\d+\s*$/.test(String(h))) v = Number(h);
        else { var t = Date.parse(h); if (t) v = Math.round((t - Date.now()) / 1000); }
      }
    } catch (e) { }
    if (!v && j) v = Number(j.retry_after || j.retryAfter || (j.error && j.error.retry_after) || 0);
    return Math.max(0, Math.round(v || 0));
  }
  var coolTimer = null;
  function aiCoolTick() {
    var el = document.getElementById('aiCool');
    var send = document.getElementById('aiSend');
    var c = aiCoolRead(), left = aiCoolLeft(c);
    if (left > 0) {
      if (el) {
        el.hidden = false;
        el.textContent = '⏳ 무료 AI가 요청을 거절(HTTP ' + (c.status || 429) + ') — ' +
          fmtLeft(left) + ' 뒤 다시 이용할 수 있습니다.';
      }
      if (send) { send.disabled = true; send.textContent = left + '초'; }
      if (!coolTimer) {
        coolTimer = setInterval(function () {
          if (aiCoolLeft() > 0) aiCoolTick();
          else { clearInterval(coolTimer); coolTimer = null; aiCoolTick(); }
        }, 1000);
      }
    } else {
      if (coolTimer) { clearInterval(coolTimer); coolTimer = null; }
      if (el) { el.hidden = true; el.textContent = ''; }
      if (send && !AI.busy) { send.disabled = false; send.textContent = '보내기'; }
    }
  }
  function aiDay() { var d = new Date(Date.now() + 9 * 3600000); return d.toISOString().slice(0, 10); }
  function aiUsed() {
    try {
      var o = JSON.parse(localStorage.getItem('ob.ai.usage') || '{}');
      return (o && o.day === aiDay()) ? (parseInt(o.n, 10) || 0) : 0;
    } catch (e) { return 0; }
  }
  function aiBump() {
    try { localStorage.setItem('ob.ai.usage', JSON.stringify({ day: aiDay(), n: aiUsed() + 1 })); } catch (e) { /* 저장 못해도 무관 */ }
  }
  function aiRemain() { return Math.max(0, AI_DAILY - aiUsed()); }

  /* 방문자 브라우저 → Pollinations 직접 호출 (키 없음·CORS 허용 확인됨).
     code: 'busy'(무료 한도 402/429) · 'cors'(차단·오프라인) · 'empty' · 'timeout'
     ※ 실패하면 호출부가 /api/ask 로 내려갑니다. */
  function askDirect(q) {
    return new Promise(function (resolve, reject) {
      var ctx = '';
      try { ctx = String(buildContext()).slice(0, 1200); } catch (e) { ctx = ''; }
      var payload = JSON.stringify({
        model: 'openai',
        messages: [
          { role: 'system', content: AI_SYSTEM + '\n\n[사이트 데이터]\n' + ctx },
          { role: 'user', content: String(q).slice(0, 400) }
        ],
        max_tokens: 700, temperature: 0.4, referrer: 'parallax'
      });
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 25000);
      fetch('https://text.pollinations.ai/openai', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload,
        signal: ctrl ? ctrl.signal : undefined
      }).then(function (r) {
        clearTimeout(timer);
        return r.text().then(function (t) {
          var j = null;
          try { j = JSON.parse(t); } catch (e) { j = null; }
          if (r.status === 402 || r.status === 429) {
            var e1 = new Error('busy'); e1.code = 'busy';
            e1.status = r.status;                       // 402(결제 필요) / 429(요청 한도)
            e1.retryAfter = readRetryAfter(r, j);        // 제공자가 알려준 대기 초(없으면 0)
            throw e1;
          }
          if (!r.ok) { var e2 = new Error('http ' + r.status); e2.code = 'http-' + r.status; e2.status = r.status; throw e2; }
          var msg = j && j.choices && j.choices[0] && j.choices[0].message;
          var ans = msg && typeof msg.content === 'string' ? msg.content.trim() : '';
          if (!ans) { var e3 = new Error('empty'); e3.code = 'empty'; throw e3; }
          resolve(ans);
        });
      }).catch(function (e) {
        clearTimeout(timer);
        if (e && e.name === 'AbortError') { var t1 = new Error('timeout'); t1.code = 'timeout'; reject(t1); return; }
        if (e && e.code == null) e.code = 'cors';
        reject(e);
      });
    });
  }

  /* v3.72 — '/api/ask' 호출. 왜 실패했는지(code)를 붙여 돌려줍니다.
     code: 429(한도) · 503(서버·모델 문제) · 'static'(정적 호스팅 404/405) · 'empty'(응답 이상) · 'network' · 'timeout' */
  function askServer(q) {
    return new Promise(function (resolve, reject) {
      var payload;
      try {
        payload = JSON.stringify({ question: String(q).slice(0, 400), context: String(buildContext()).slice(0, 1200) });
      } catch (e) { payload = JSON.stringify({ question: String(q).slice(0, 400), context: '' }); }
      var ctrl = window.AbortController ? new AbortController() : null;
      /* v3.72 — 서버가 재시도까지 하면 25초쯤 걸릴 수 있어 32초까지 기다립니다. */
      var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 32000);
      fetch('/api/ask', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload,
        signal: ctrl ? ctrl.signal : undefined
      }).then(function (r) {
        clearTimeout(timer);
        return r.text().then(function (t) {
          var j = null;
          try { j = JSON.parse(t); } catch (e) { j = null; }
          if (r.status === 429) {
            var e1 = new Error('limit'); e1.code = 429; e1.status = 429;
            e1.retryAfter = readRetryAfter(r, j);
            e1.scope = (j && j.scope) || 'ip';
            throw e1;
          }
          if (r.status === 404 || r.status === 405 || r.status === 501) { var e2 = new Error('static'); e2.code = 'static'; throw e2; }
          if (!r.ok) {
            /* v3.72 — 503 이면 본문의 error(busy/upstream/empty-answer)를 그대로 코드로 씁니다. */
            var code = (r.status === 503 && j && j.error) ? j.error : r.status;
            var e3 = new Error('http ' + r.status); e3.code = code; e3.status = r.status;
            e3.retryAfter = readRetryAfter(r, j);
            throw e3;
          }
          if (!j || !j.answer) { var e4 = new Error('empty'); e4.code = 'empty'; throw e4; }
          resolve({ answer: String(j.answer), left: j.left });
        });
      }).catch(function (e) {
        clearTimeout(timer);
        if (e && e.name === 'AbortError') { var t1 = new Error('timeout'); t1.code = 'timeout'; reject(t1); return; }
        if (e && e.code == null) e.code = 'network';
        reject(e);
      });
    });
  }

  /* AI 가 답하지 못한 이유를 **사실대로** 적습니다.
     · 코드 429/402 = 제공자가 요청을 거절한 것(한도 초과). 다시 되는 시각은 Retry-After(초)로
       오면 그 값을, 없으면 우리가 정한 이 기기 대기(AI_COOL_DEFAULT초)를 적습니다.
     · 429(하루 15회)는 기기 한도와 IP 한도를 구분하고, 초기화는 0시(KST)입니다.
     · 그 밖(빈 답·연결 실패)은 확인된 상태 코드만 적고 추측하지 않습니다. */
  function aiFallbackNote(code, info) {
    info = info || {};
    var st = info.status ? '(HTTP ' + info.status + ')' : '';
    if (code === 429) {
      if (info.scope === 'device') {
        return '🎫 이 기기에서 오늘 무료 AI 한도(15회)를 다 썼습니다. 매일 0시(KST)에 다시 채워집니다 — ' +
          fmtLeft(kstMidnightLeft()) + ' 뒤(00:00) 다시 이용할 수 있습니다. 그동안 내장 도우미가 답합니다.';
      }
      var sec = info.retryAfter || kstMidnightLeft();
      return '🎫 오늘 이 인터넷 주소(IP)의 무료 AI 한도(15회)를 다 썼습니다. 0시(KST)에 초기화됩니다 — ' +
        fmtLeft(sec) + ' 뒤 다시 이용할 수 있습니다. 그동안 내장 도우미가 답합니다.';
    }
    if (code === 'busy') {
      var left = info.retryAfter || aiCoolLeft();
      var reason = '무료 AI 제공자(Pollinations)가 요청을 거절했습니다' + (st || '(HTTP 429)');
      if (info.cached) {
        return '⏳ ' + reason + ' — 이 브라우저는 ' + fmtLeft(left) + ' 더 기다립니다. ' +
          fmtLeft(left) + ' 뒤 다시 이용할 수 있습니다. 그동안 내장 도우미가 답합니다.';
      }
      if (info.retryAfter) {
        return '🤖 ' + reason + '. 제공자가 알려준 대기 시간은 ' + fmtLeft(info.retryAfter) +
          ' — ' + fmtLeft(left) + ' 뒤 다시 이용할 수 있습니다. 그동안 내장 도우미가 답합니다.';
      }
      return '🤖 ' + reason + '. 대기 시간은 안내되지 않아 이 브라우저에서 ' + AI_COOL_DEFAULT +
        '초간 요청을 보내지 않습니다 — ' + fmtLeft(left || AI_COOL_DEFAULT) +
        ' 뒤 다시 이용할 수 있습니다. 그동안 내장 도우미가 답합니다.';
    }
    if (code === 'upstream' || code === 503) {
      return '🤖 AI 제공자가 답하지 못했습니다' + (st || '(HTTP 503)') + '. 내장 도우미가 답합니다.';
    }
    if (code === 'empty' || code === 'empty-answer') {
      return '🤖 AI가 빈 답을 보내 와서 내장 도우미가 답합니다.';
    }
    return '';   // 정적 호스팅·오프라인·시간 초과 — 조용히 내장 도우미로
  }

  function addMsg(who, html, noPush) {
    var log = $('#aiLog');
    var div = document.createElement('div');
    div.className = 'ai-msg ' + who;
    div.innerHTML = '<div class="ai-bubble">' + html + '</div>';
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }
  function wireAnswer(root) {
    $$('[data-ai-aim]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        var o = JSON.parse(b.getAttribute('data-ai-aim'));
        aimAt(o);
      });
    });
    $$('[data-ai-open]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        var id = b.getAttribute('data-ai-open');
        var o = SC.items.find(function (x) { return x.i === id; });
        if (o) openCatalogModal(o);
      });
    });
    var log = $('#aiLog'); if (log) log.scrollTop = log.scrollHeight;
  }

  function apiChat(provider, key, model, endpoint, history, system) {
    return new Promise(function (resolve, reject) {
      var url, body, headers = { 'Content-Type': 'application/json' };
      if (provider === 'gemini') {
        url = 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model || 'gemini-2.5-flash') + ':generateContent?key=' + encodeURIComponent(key);
        body = {
          systemInstruction: { parts: [{ text: system }] },
          contents: history.map(function (m) { return { role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: m.text }] }; }),
          generationConfig: { temperature: 0.4, maxOutputTokens: 700 }
        };
      } else {
        url = provider === 'openai' ? 'https://api.openai.com/v1/chat/completions' : (endpoint || '');
        if (!url) { reject(new Error('연결 주소가 비어 있습니다')); return; }
        // 주소를 확인하지 않으면 'not-a-url' 같은 입력이 이 사이트 주소로 요청되어
        // API 키가 엉뚱한 곳으로 전송될 수 있습니다.
        if (!/^https?:\/\/[^\s]+$/i.test(url)) {
          reject(new Error('연결 주소가 올바르지 않습니다. http:// 또는 https://로 시작하는 주소를 넣어 주세요'));
          return;
        }
        if (location.protocol === 'https:' && url.indexOf('http://') === 0) {
          reject(new Error('이 화면은 보안 연결(https)이라 http:// 주소로는 연결할 수 없습니다. https 주소를 넣어 주세요'));
          return;
        }
        headers.Authorization = 'Bearer ' + key;
        body = {
          model: model || 'gpt-4.1-mini',
          messages: [{ role: 'system', content: system }].concat(history.map(function (m) { return { role: m.role === 'assistant' ? 'assistant' : 'user', content: m.text }; })),
          temperature: 0.4, max_tokens: 700
        };
      }
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 45000);
      fetch(url, { method: 'POST', headers: headers, body: JSON.stringify(body), signal: ctrl ? ctrl.signal : undefined })
        .then(function (r) {
          clearTimeout(timer);
          return r.text().then(function (t) {
            var j;
            try { j = JSON.parse(t); } catch (e) { j = null; }
            if (!r.ok) {
              var msg = (j && (j.error && (j.error.message || j.error))) ||
                (t ? '돌아온 내용: ' + t.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 120) : '');
              throw new Error(r.status + (msg ? ' ' + msg : ''));
            }
            if (!j) throw new Error('답변을 이해하지 못했습니다');
            var out = '';
            if (provider === 'gemini') {
              out = ((j.candidates || [])[0] || {}).content ? j.candidates[0].content.parts.map(function (p) { return p.text || ''; }).join('') : '';
            } else {
              out = ((j.choices || [])[0] || {}).message ? j.choices[0].message.content : '';
            }
            if (!out) throw new Error('답변이 비어 있습니다');
            resolve(out.trim());
          });
        })
        .catch(function (e) {
          clearTimeout(timer);
          if (e.name === 'AbortError') reject(new Error('45초 안에 답이 오지 않았습니다'));
          else if (String(e.message).indexOf('Failed to fetch') >= 0) reject(new Error('연결하지 못했습니다. 키와 연결 주소를 확인해 주세요'));
          else reject(e);
        });
    });
  }

  /* ------------------------------- 기본 도우미 ------------------------------- */
  function localAnswer(q) {
    var s = q.toLowerCase();
    var parts = [];

    // 1) 행성 이름이 있으면 실시간 위치로 답한다
    var pk = planetMention(q);
    if (pk) return planetAnswer(pk);
    // 2) 천체 이름/번호가 있으면 먼저 찾아 준다
    var hitObj = objectMention(q);
    if (hitObj) return objectAnswer(hitObj, /어떻게|찾|어디|보이/.test(q));

    var intent = detectIntent(s);

    if (intent === 'recommend') {
      var st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
      var picks = [];
      SC.items.forEach(function (o) {
        if (o.m == null || o.m > 6.5 || o.ra == null || o.t === 'star') return;
        if (['M42', 'M31', 'M45', 'M8', 'M13', 'M27', 'M57', 'M81', 'M44', 'M11', 'M17', 'M16', 'M20'].indexOf(o.i) < 0) return;
        var h = altitudeOf(o); if (h && h.alt > 12) picks.push({ o: o, alt: h.alt, az: h.az });
      });
      picks.sort(function (a, b) { return b.alt - a.alt; });
      parts.push('<div class="ai-bubble"><strong>' + esc(st.site.name) + ' ' + esc(st.dateStr) + ' ' + esc(st.timeStr || '지금') + '</strong> 기준입니다.<br>달은 <strong>' + esc(c.phase.name) + ' ' + Math.round(c.phase.illum * 100) + '%</strong>, 관측지수 <strong>' + c.score + '/100</strong>입니다.');
      var pl = (c.planets || []).filter(function (p) { return p.hor && p.hor.alt > 5 && p.mag != null && p.mag < 6.5; }).sort(function (a, b) { return a.mag - b.mag; }).slice(0, 3);
      var sunUp = c.sunHor && c.sunHor.alt > 0;
      if (sunUp) parts.push('<span class="ai-small">☀️ 지금은 해가 떠 있어 맨눈 관측은 어렵습니다. 아래는 ‘지금 하늘’의 위치이고, 밤에 볼 대상은 화면 위 시각을 22:00으로 바꾸면 보입니다.</span>');
      if (pl.length) parts.push('지금 떠 있는 행성: ' + pl.map(function (p) { return '<strong>' + esc(p.name) + '</strong> ' + p.hor.alt.toFixed(0) + '°'; }).join(', ') + '.');
      if (picks.length) {
        parts.push('지금 높이 있는 대표 천체:<div class="ai-chips">' + picks.slice(0, 4).map(function (x) {
          return '<button class="ai-chip" data-ai-open="' + esc(x.o.i) + '">' + esc(x.o.ko) + ' ' + x.alt.toFixed(0) + '°</button>';
        }).join('') + '</div>');
      } else {
        parts.push('지금은 밝은 딥스카이가 낮게 떠 있습니다. 시각을 22시로 바꾸거나 라이브 하늘 뷰에서 남쪽을 확인해 보세요.');
      }
      var ck = SD.COOKIES[Math.floor(Math.random() * SD.COOKIES.length)];
      parts.push('<div class="ai-cookie">🍪 <strong>' + esc(ck.t) + '</strong> — ' + esc(ck.s) + '</div>');
      parts.push('</div>');
      return parts.join('');
    }
    if (intent === 'moon') {
      var st2 = window.OneulBam.state, c2 = st2.last || window.OneulBam.computeNight();
      var ph = c2.phase, mn = c2.night || {};
      /* v3.109 — 달 질문에 "오늘 밤 언제 뜨나"까지 답합니다. 밤새 달이 없는 밤은 그 사실을 적습니다. */
      var moonWhen = mn.moonlessNight
        ? ' 오늘 밤은 밤새 달이 지평선 아래입니다 — 다음 월출 ' + window.Astro.fmtDateKorean(mn.moonRise) + ' ' + window.Astro.fmtClock(mn.moonRise) + '.'
        : (mn.moonRise && mn.moonSet
          ? ' 오늘 밤 월출 ' + window.Astro.fmtClock(mn.moonRise) + ' · 월몰 ' + window.Astro.fmtClock(mn.moonSet) + '.'
          : '');
      return '<div class="ai-bubble">지금 달은 <strong>' + esc(ph.name) + '</strong>, 조명률 <strong>' + Math.round(ph.illum * 100) + '%</strong>, 삭부터 <strong>' + ph.age.toFixed(1) + '일</strong> 지났습니다. 거리 ' + Math.round(ph.distanceKm).toLocaleString('en-US') + ' km, 지금 고도 <strong>' + c2.moonHor.alt.toFixed(0) + '°</strong>(' + dirName(c2.moonHor.az) + ')입니다.' + esc(moonWhen) +
        '<br><span class="ai-small">달이 밝을수록 은하수·성운은 보기 어려워집니다. 대신 크레이터·달의 바다를 보거나 행성 관측을 하세요.</span></div>';
    }
    if (intent === 'meteor') {
      var mets = SD.COOKIES.filter(function (c) { return c.c === 'tip' && /유성우|ZHR/.test(c.t); });
      return '<div class="ai-bubble"><strong>IMO 2026 유성우 달력</strong>에서 정리한 내용입니다.<div class="ai-chips">' +
        mets.slice(0, 5).map(function (m) { return '<button class="ai-chip" data-ai-cookie="' + esc(m.t) + '">' + esc(m.t) + '</button>'; }).join('') +
        '</div><span class="ai-small">유성우는 복사점이 높이 뜬 새벽 1~4시가 가장 좋고, 달이 없는 밤을 골라야 합니다. 사이트의 🌠 유성우 카드에서 극대까지 남은 날짜를 확인하세요.</span></div>';
    }

    // 키워드 검색: 도감 → 쿠키 → 안내
    var key = q.replace(/[?？!。.]/g, ' ').trim();
    var hits = searchCatalog(key);
    if (hits.length) {
      return '<div class="ai-bubble"><strong>"' + esc(key) + '"</strong> 검색 결과 ' + hits.length + '건입니다.<div class="ai-results">' +
        hits.slice(0, 6).map(function (h) {
          var o = h.o, alt = altitudeOf(o);
          return '<div class="ai-result"><button class="ai-res-name" data-ai-open="' + esc(o.i) + '">' + esc(o.ko) + (o.M ? ' <em>' + esc(o.M) + '</em>' : '') + '</button>' +
            '<span class="ai-res-meta">' + esc(TYPE_LABEL[o.t] || o.t) + (o.c ? ' · ' + esc(o.c) : '') + (o.m != null && o.m < 90 ? ' · ' + o.m.toFixed(1) + '등' : '') +
            (alt ? ' · 지금 ' + alt.alt.toFixed(0) + '°' : '') + '</span>' +
            (o.ra != null ? '<button class="mini-btn" data-ai-aim=\'' + esc(JSON.stringify({ ra: o.ra, dec: o.dec, name: o.ko })) + '\'>🎯</button>' : '') + '</div>';
        }).join('') + '</div><span class="ai-small">카드를 누르면 상세 정보가 열립니다.</span></div>';
    }
    var ckHits = SD.COOKIES.filter(function (c) { return (c.t + ' ' + c.d + ' ' + c.s).toLowerCase().indexOf(key.toLowerCase()) >= 0; });
    if (ckHits.length) {
      return '<div class="ai-bubble">우주 쿠키에서 <strong>' + ckHits.length + '개</strong>를 찾았습니다.' +
        ckHits.slice(0, 4).map(function (c) { return '<div class="ai-cookie">🍪 <strong>' + esc(c.t) + '</strong> — ' + esc(c.s) + '<br><span class="ai-small">' + esc(c.d) + '</span></div>'; }).join('') + '</div>';
    }
    return '<div class="ai-bubble">기본 도우미는 <strong>이 사이트에 담긴 정보</strong>(도감 ' + SC.meta.count + '종, 우주 쿠키 ' + SD.COOKIES.length + '개, 오늘 밤 계산값)만으로 답합니다. "' + esc(q) + '"에 대한 자료를 찾지 못했습니다.<br>' +
      '<span class="ai-small">천체 이름(M42, 안드로메다, 베가…)이나 "오늘 뭐 보지", "달", "유성우"처럼 물어보세요. 더 자유로운 질문은 ⚙️에서 API 키를 넣으면 됩니다.</span></div>';
  }

  function searchCatalog(q) {
    var t = q.toLowerCase().replace(/\s+/g, '');
    if (t.length < 2) return [];
    var scored = [];
    SC.items.forEach(function (o) {
      var id = o.i.toLowerCase().replace(/\s+/g, '');
      var ko = o.ko.toLowerCase().replace(/\s+/g, '');
      var en = (o.en || '').toLowerCase().replace(/\s+/g, '');
      var sc = 0;
      if (id === t || ko === t) sc = 100;
      else if (id.indexOf(t) === 0 || ko.indexOf(t) === 0) sc = 80;
      else if (id.indexOf(t) >= 0 || ko.indexOf(t) >= 0 || en.indexOf(t) >= 0) sc = 50;
      if (sc) scored.push({ o: o, s: sc - (o.m == null ? 0 : Math.min(20, o.m)) });
    });
    scored.sort(function (a, b) { return b.s - a.s; });
    return scored.slice(0, 12);
  }

  function detectIntent(s) {
    if (/유성우|별똥별|페르세우스|쌍둥이자리\s*유성|리리드|사분의자리/.test(s)) return 'meteor';
    if (/추천|뭐\s*보|뭘\s*보|볼만|오늘\s*밤|지금.*(보|관측)|관측.*좋/.test(s)) return 'recommend';
    if (/(^|[^이번지난다음한])달(은|이|의|을|도|이\s|\s|$)|월령|위상|보름달|초승달|상현달|하현달/.test(s)) return 'moon';
    return '';
  }

  var PLANET_KO = { '수성': 'mercury', '금성': 'venus', '화성': 'mars', '목성': 'jupiter', '토성': 'saturn', '천왕성': 'uranus', '해왕성': 'neptune' };
  function planetMention(q) {
    for (var k in PLANET_KO) if (q.indexOf(k) >= 0) return PLANET_KO[k];
    var en = { mercury: 'mercury', venus: 'venus', mars: 'mars', jupiter: 'jupiter', saturn: 'saturn', uranus: 'uranus', neptune: 'neptune' };
    var low = q.toLowerCase();
    for (var e in en) if (new RegExp('\\b' + e + '\\b').test(low)) return en[e];
    return null;
  }

  function planetAnswer(key) {
    try {
      var st = window.OneulBam.state, c = st.last || window.OneulBam.computeNight();
      var p = window.Astro.planetPos(key, c.jd);
      var h = window.Astro.equatorialToHorizontal(p.raH, p.decD, st.site.lat, st.site.lon, c.jd);
      var ni = window.Astro.objectNight(p.raH, p.decD, st.site.lat, st.site.lon, st.dateStr);
      var A = window.Astro;
      var up = h.alt > 0;
      var dir = dirName(h.az);
      var line = up
        ? '<strong>' + esc(p.name) + '</strong>' + josa(p.name, '은', '는') + ' 지금 <strong>' + dir + ' ' + h.alt.toFixed(0) + '°</strong>에 떠 있습니다.'
        : '<strong>' + esc(p.name) + '</strong>' + josa(p.name, '은', '는') + ' 지금 지평선 아래(' + h.alt.toFixed(0) + '°)에 있습니다.';
      var when = ni && !ni.neverUp ? '<br>오늘 ' + esc(st.site.name) + ' 기준 <strong>' + A.fmtClock(ni.riseJd) + '에 뜨고 ' + A.fmtClock(ni.maxJd) + '에 가장 높이(' + ni.maxAlt.toFixed(0) + '°), ' + A.fmtClock(ni.setJd) + '에 집니다.' : '';
      return '<div class="ai-bubble">' + line + when +
        '<br>겉보기 등급 <strong>' + (p.mag != null ? p.mag.toFixed(1) : '—') + '등</strong>, 시지름 ' + (p.diamArcsec != null ? p.diamArcsec.toFixed(1) + '″' : '—') + ', 조명률 ' + (p.illum != null ? Math.round(p.illum * 100) + '%' : '—') + ' (위상각 ' + (p.phaseD != null ? p.phaseD.toFixed(0) + '°' : '—') + ').' +
        '<div class="ai-chips"><button class="ai-chip" data-ai-aim=\'' + esc(JSON.stringify({ planet: key, name: p.name })) + '\'>🎯 ' + esc(p.name) + ' 찾기</button></div>' +
        '<span class="ai-small">라이브 하늘 뷰에서 그 방향으로 시선이 맞춰집니다.</span></div>';
    } catch (e) {
      return '<div class="ai-bubble">행성 위치를 계산하지 못했습니다. 페이지를 새로고침해 보세요.</div>';
    }
  }

  function objectMention(q) {
    var m = q.match(/\bM\s?(\d{1,3})\b/i);
    if (m) {
      var o = SC.items.find(function (x) { return x.i === 'M' + parseInt(m[1], 10); });
      if (o) return o;
    }
    var n = q.match(/\bNGC\s?(\d{1,4})\b/i);
    if (n) {
      var o2 = SC.items.find(function (x) { return x.i.replace(/\s/g, '') === 'NGC' + n[1]; });
      if (o2) return o2;
    }
    // 이름 부분 일치 — '안드로메다는'처럼 조사가 붙어도 찾는다
    var best = null, qq = q.replace(/\s/g, '').toLowerCase();
    var ALIAS = { '안드로메다': 'M31', '오리온성운': 'M42', '플레이아데스': 'M45', '게성운': 'M1', '솜브레로': 'M104', '소용돌이은하': 'M51' };
    for (var a in ALIAS) if (qq.indexOf(a) >= 0) { var ao = SC.items.find(function (x) { return x.i === ALIAS[a]; }); if (ao) return ao; }
    SC.items.forEach(function (o) {
      var ko = o.ko.replace(/\s/g, ''), en = (o.en || '').replace(/\s/g, '');
      if (ko.length < 2) return;
      var prefix = ko.length >= 5 ? ko.slice(0, ko.length - 2) : ko;
      if (qq.indexOf(ko.toLowerCase()) >= 0 || (prefix.length >= 3 && qq.indexOf(prefix.toLowerCase()) >= 0) ||
          (en.length > 2 && qq.indexOf(en.toLowerCase()) >= 0)) {
        if (!best || (o.M ? 1 : 0) > (best.M ? 1 : 0)) best = o;
      }
    });
    return best;
  }

  function objectAnswer(o, howto) {
    var h = altitudeOf(o);
    var alt = h ? (h.alt > 0 ? '지금 <strong>' + dirName(h.az) + ' ' + h.alt.toFixed(0) + '°</strong>에 떠 있습니다.' : '지금은 지평선 아래(' + h.alt.toFixed(0) + '°)입니다.') : '';
    var meta = esc(TYPE_LABEL[o.t] || o.t) + (o.c ? ' · ' + esc(o.c) + '자리' : '') + (o.m != null && o.m < 90 ? ' · ' + o.m.toFixed(1) + '등' : '') + (o.d ? ' · ' + (o.d >= 1e6 ? (o.d / 1e6).toFixed(1) + '백만 광년' : Math.round(o.d).toLocaleString('en-US') + '광년') : '');
    var tip = howto || /찾|어떻게|어디/.test('') ? findTip(o) : '';
    return '<div class="ai-bubble"><strong>' + esc(o.ko) + '</strong>' + (o.M ? ' (' + esc(o.M) + ')' : '') + ' — ' + meta + '.<br>' + alt +
      (o.x ? '<br>' + esc(o.x) : '') +
      (tip ? '<br><span class="ai-small">' + tip + '</span>' : '') +
      '<div class="ai-chips"><button class="ai-chip" data-ai-open="' + esc(o.i) + '">상세 정보</button>' +
      (o.ra != null ? '<button class="ai-chip" data-ai-aim=\'' + esc(JSON.stringify({ ra: o.ra, dec: o.dec, name: o.ko })) + '\'>🎯 라이브뷰 찾기</button>' : '') +
      '</div></div>';
  }

  var HOP = {
    M42: '오리온자리 세 별(삼태성) 아래로 늘어진 검(칼) 부분 한가운데에 흐릿한 빛덩어리가 M42입니다. 맨눈으로도 보입니다.',
    M31: '안드로메다자리 β(미라크)에서 μ·ν 별을 지나 두 단계 올라가면 흐릿한 타원이 보입니다. 맨눈으로도 가능한 어두운 곳에서 보세요.',
    M45: '황소자리 알데바란 오른쪽 위에 작은 국자 모양으로 모인 6~7개의 별이 플레이아데스입니다.',
    M13: '헤르쿨레스자리의 네 별(사각형) 중 하나인 η별과 ζ별 사이를 1/3쯤 따라가면 보입니다.',
    M8: '궁수자리 찻주전자 손잡이 위쪽, 은하수 띠 안에 흐릿한 빛덩어리로 보입니다.'
  };
  function findTip(o) {
    if (HOP[o.i]) return HOP[o.i];
    if (o.t === 'moon') return '달은 가장 밝아서 찾기 쉽습니다. 남쪽 하늘에서 밝은 원반을 찾으세요.';
    if (o.t === 'planet') return '행성은 깜빡이지 않고 일정한 밝기로 빛납니다. 그 별자리에서 가장 밝은 점을 찾으세요.';
    if (o.t === 'G' || o.t === 'GCl' || o.t === 'OCl') return '먼저 주변 별자리를 찾고, 카드의 좌표로 별을 따라가며 찾으세요. 쌍안경이면 충분한 대상도 많습니다.';
    if (o.t === 'star' || o.t === 'var') return '별자리 그림에서 가장 밝은 별을 기준으로 각거리를 따라가면 찾을 수 있습니다. 라이브뷰의 🔍 천체 찾기에서 이름으로 찾으면 방향이 바로 나옵니다.';
    return '밝은 별을 길잡이로 삼아 조금씩 이동하며 찾으세요. 달이 없는 밤과 광공해가 적은 곳이 유리합니다.';
  }

  /* ======================================================================
     공통 닫기 / 키보드
     ====================================================================== */
  /* v3.88 — 우주 쿠키 · AI 도우미 · 사진 라이트박스의 기록 관리를 hist.js(SkyHist) 로 통합했습니다.
     (예전에는 사진 라이트박스만 LB_HIST 로 따로 쌓아, 쿠키·AI 는 뒤로 가기로 닫히지 않았습니다)
     SkyHist 가 부르는 닫기 콜백은 **화면만** 닫고, ✕·배경·Escape 로 직접 닫을 때만
     closeAll() 이 기록 칸을 정리합니다. */
  var SPACE_KEYS = ['cookieDrawer', 'aiDrawer', 'spaceModal'];

  function spaceClose(fromHistory) {
    SPACE_KEYS.forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.hidden = true;
    });
    document.body.classList.remove('space-lock');
    // 닫을 때 저장하지 않은 키가 입력칸에 남아 있지 않게 하고, 설정 패널·⚙ 상태를 접습니다.
    var key = document.getElementById('aiKey');
    if (key && AI.provider !== 'local') key.value = aiKey(AI.provider);
    else if (key) key.value = '';
    var settings = document.getElementById('aiSettings');
    if (settings) settings.hidden = true;
    var gear = document.getElementById('aiGear');
    if (gear) gear.setAttribute('aria-expanded', 'false');
    if (document.getElementById('aiStatus')) $('#aiStatus').textContent = '';
  }

  function closeAll(fromHistory) {
    spaceClose(true);
    if (fromHistory !== true && window.SkyHist) SkyHist.dismissTop(SPACE_KEYS);
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (!$('#spaceModal').hidden) { closeAll(); return; }
      if (!$('#cookieDrawer').hidden || !$('#aiDrawer').hidden) closeAll();
    }
    if (!$('#spaceModal').hidden) {
      if (e.key === 'ArrowRight') moveLightbox(1);
      if (e.key === 'ArrowLeft') moveLightbox(-1);
    }
  });

  function openAI() {
    closeAll();
    var d = $('#aiDrawer');
    if (!d) return;
    d.hidden = false;
    refreshCtxLine();               // v3.105 — 늦게 도착한 구름·강수로 바뀐 관측지수를 다시 찍습니다
    aiCoolTick();                   // v3.118 — 무료 AI 한도로 쉬는 중이면 남은 초를 바로 보여 줍니다
    document.body.classList.add('space-lock');
    if (window.SkyHist) SkyHist.open('aiDrawer', spaceClose);
    setTimeout(function () { var i = $('#aiInput'); if (i) i.focus(); }, 60);
  }

  /* ======================================================================
     시작
     ====================================================================== */
  function init() {
    if (!SD.COOKIES.length) return;
    buildDock();
    buildCookie();
    buildCookieFloat();
    buildGallerySection();
    buildLightbox();
    buildCatalogBlock();
    buildAI();
    STATE.cookie = pickCookie();
    CK.freshOnReady = true;   // v3.84 — 2,000개 목록이 도착하면 그 전체에서 다시 뽑습니다.
    renderCookie();
  }

  /* ======================================================================
     🍪 둥둥 떠다니는 우주 쿠키 (v3.83 → v3.87)
     · 화면 가장자리에 반쯤 걸친 40px 쿠키가 **무중력 우주를 떠다니듯** 초당 14~20px 로
       천천히 흐르고, 천천히 돌면서 살짝 오르내립니다.
     · 상단 헤더 아래 ~ 하단 탭바 위, 좌우 화면 끝에 부딪히면 속도 벡터를 반전해
       자연스럽게 튕겨 나옵니다(튕길 때 각도·회전 방향도 조금씩 달라집니다).
     · 버튼·입력칸 위를 지나갈 때는 살짝 더 투명해져 조작을 방해하지 않습니다.
     · localStorage('bw.cookie.hidden.v1') 로 「숨기기」 상태를 기억하고,
       쿠키 서랍과 ☰ 더보기에서 언제든 다시 켜고 끌 수 있습니다.
     · prefers-reduced-motion 이면 움직이지 않고, 버튼과 겹치지 않는 자리에 서 있습니다.
     ====================================================================== */
  var CF = null;
  var CFM = { x: 0, y: 0, vx: 16, vy: -9, rot: 0, spin: 7, raf: 0, last: 0, chk: 0, inited: false, over: false, overT: 0, clearT: 0,
    tx: [], txAt: 0, tOver: false };
  var CF_KEY = 'bw.cookie.hidden.v1';
  var CF_SEL = 'button, a, input, select, textarea, [role="button"]';
  /* v3.127 — 제목 상자. v3.126까지 쿠키는 버튼·입력칸만 피했기 때문에 화면 위쪽의
     큰 제목(히어로 「대한민국 어디서든, 오늘 밤 하늘을 10초 만에.」) 위를 지나며
     글자를 가리는 순간이 있었습니다. 제목만 벽으로 세웁니다 —
     문단·카드 글까지 모두 벽으로 두면 좁은 화면에서 쿠키가 버튼·입력칸이 몰린 띠에
     갇혀 그 위에서만 떠다니게 되어(실측: 12초 동안 이동 7px·흐림 100%), 오히려 더 가립니다. */
  var CF_TEXT_SEL = 'h1,h2';

  function cfHidden() { try { return localStorage.getItem(CF_KEY) === '1'; } catch (e) { return false; } }
  function cfSetHidden(hide, quiet) {
    try { localStorage.setItem(CF_KEY, hide ? '1' : '0'); } catch (e) { }
    cfApplyHidden();
    if (!quiet) toastLocal(hide
      ? '🍪 떠다니는 쿠키를 숨겼습니다. ☰ 더보기 → 「떠다니는 우주 쿠키」에서 다시 켤 수 있어요.'
      : '🍪 떠다니는 우주 쿠키를 다시 켰습니다.');
  }
  function cfPaintToggle() {
    var st = document.getElementById('cookieFloatState');
    var btn = document.getElementById('cookieFloatToggle');
    var on = !cfHidden();
    if (st) st.textContent = on ? '켜짐' : '꺼짐';
    if (btn) {
      btn.setAttribute('aria-checked', on ? 'true' : 'false');
      btn.classList.toggle('is-off', !on);
    }
    var off = document.querySelector('[data-ck="float-off"]');
    if (off) off.textContent = on ? '🍪 떠다니는 쿠키 숨기기' : '🍪 떠다니는 쿠키 다시 켜기';
  }
  function cfApplyHidden() {
    cfPaintToggle();
    if (!CF) return;
    if (cfHidden()) {
      CF.classList.add('is-hidden');
      cfStop();
    } else {
      CF.classList.remove('is-hidden');
      if (!CFM.inited) cfStart();
      else cfKick();
    }
  }

  function cfReduced() {
    try { return !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
  }
  function cfSize() {
    var w = (CF && CF.offsetWidth) || 40, h = (CF && CF.offsetHeight) || 40;
    return { w: w, h: h };
  }
  /* 움직일 수 있는 울타리 — 헤더(고정/sticky) 아래 ~ 하단 탭바 위, 화면 좌우 끝. */
  function cfBounds() {
    var W = window.innerWidth || 360, H = window.innerHeight || 640;
    var sz = cfSize();
    var top = 8, bottom = H - sz.h - 8;
    var head = document.getElementById('siteHeader');
    if (head) {
      var hr = head.getBoundingClientRect();
      if (hr.height && hr.top <= 2) top = Math.round(hr.height) + 8;
    }
    var tab = document.getElementById('tabBar');
    if (tab) {
      var tr = tab.getBoundingClientRect();
      if (tr.height > 10 && tr.bottom >= H - 4) bottom = Math.round(tr.top) - sz.h - 8;
    }
    if (bottom < top + 10) bottom = Math.max(top + 10, H - sz.h - 8);
    return { left: 0, right: Math.max(0, W - sz.w), top: top, bottom: bottom, w: sz.w, h: sz.h };
  }
  /* 지금 화면의 버튼·입력칸·조작 요소들 */
  function cfBlocks() {
    var out = [], els = document.querySelectorAll(CF_SEL);
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (!e || e === CF || (CF && CF.contains(e)) || e.disabled) continue;
      if (e.closest && e.closest('#cookieFloat')) continue;
      var cs;
      try { cs = getComputedStyle(e); } catch (err) { continue; }
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) continue;
      var r = e.getBoundingClientRect();
      if (r.width < 3 || r.height < 3) continue;
      if (r.right <= 0 || r.left >= (window.innerWidth || 0) || r.bottom <= 0 || r.top >= (window.innerHeight || 0)) continue;
      out.push(r);
    }
    return out;
  }
  /* 지금 화면에서 읽어야 하는 글자 상자(제목·문단·목록) — 쿠키가 비켜 지나갈 자리입니다. */
  function cfTextBoxes() {
    var out = [], els = document.querySelectorAll(CF_TEXT_SEL), W = window.innerWidth || 0, H = window.innerHeight || 0;
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (!e || (CF && CF.contains(e))) continue;
      var cs;
      try { cs = getComputedStyle(e); } catch (err) { continue; }
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) continue;
      if (e.closest && e.closest('[hidden]')) continue;
      var t = (e.textContent || '').trim();
      if (!t) continue;
      var r = e.getBoundingClientRect();
      if (r.width < 20 || r.height < 8) continue;
      if (r.right <= 0 || r.left >= W || r.bottom <= 0 || r.top >= H) continue;
      out.push({ left: r.left, top: r.top, right: r.right, bottom: r.bottom });
    }
    return out;
  }
  function cfRefreshText(now, force) {
    if (!force && now - CFM.txAt < 240) return;
    CFM.txAt = now;
    CFM.tx = cfTextBoxes();
  }
  /* 글자 상자에 닿으면 가장 얕게 겹친 축으로 밀어내고 그 축의 속도만 뒤집습니다.
     한 프레임에 최대 2px — 14~20px/s로 움직이는 쿠키가 벽에 닿는 순간은 0.4px 남짓이라
     실제로는 미끄러지듯 옆으로 흐르고, 자리 이동·스크롤로 깊이 들어간 경우에만 천천히 빠져나옵니다. */
  function cfSlideText(instant) {
    if (!CF) return;
    var tx = CFM.tx || [];
    if (!tx.length) return;
    var sz = cfSize(), m = 6, W = window.innerWidth || 0, H = window.innerHeight || 0;
    for (var pass = 0; pass < 2; pass++) {
      var moved = false;
      for (var i = 0; i < tx.length; i++) {
        var b = tx[i];
        if (CFM.x + sz.w + m <= b.left || CFM.x - m >= b.right ||
            CFM.y + sz.h + m <= b.top || CFM.y - m >= b.bottom) continue;
        /* 제목 상자는 화면 폭을 거의 다 씁니다 — 좌우로 비켜설 자리가 없으면 위아래로 빠져나갑니다.
           (좌우로만 밀면 화면 끝에 걸려 제목 위에 그대로 붙어 있게 됩니다. 실측으로 확인) */
        var esc = [];
        if (b.left - m - sz.w >= 0) esc.push({ d: (CFM.x + sz.w) - (b.left - m), ax: 'L' });
        if (b.right + m + sz.w <= W) esc.push({ d: (b.right + m) - CFM.x, ax: 'R' });
        if (b.top - m - sz.h >= 0) esc.push({ d: (CFM.y + sz.h) - (b.top - m), ax: 'T' });
        if (b.bottom + m + sz.h <= H) esc.push({ d: (b.bottom + m) - CFM.y, ax: 'B' });
        if (!esc.length) continue;               /* 어느 쪽으로도 못 비켜서면(화면을 덮는 상자) 그대로 둡니다 */
        esc.sort(function (p, q) { return p.d - q.d; });
        var min = instant ? esc[0].d : Math.min(esc[0].d, 2), ax = esc[0].ax;
        if (ax === 'L') { CFM.x -= min; if (CFM.vx > 0) CFM.vx = -Math.abs(CFM.vx); }
        else if (ax === 'R') { CFM.x += min; if (CFM.vx < 0) CFM.vx = Math.abs(CFM.vx); }
        else if (ax === 'T') { CFM.y -= min; if (CFM.vy > 0) CFM.vy = -Math.abs(CFM.vy); }
        else { CFM.y += min; if (CFM.vy < 0) CFM.vy = Math.abs(CFM.vy); }
        moved = true;
      }
      /* 밀어낸 자리가 화면 밖으로 나가지 않게 */
      if (CFM.x < 0) { CFM.x = 0; CFM.vx = Math.abs(CFM.vx); }
      if (CFM.x > W - sz.w) { CFM.x = Math.max(0, W - sz.w); CFM.vx = -Math.abs(CFM.vx); }
      if (CFM.y < 0) { CFM.y = 0; CFM.vy = Math.abs(CFM.vy); }
      if (CFM.y > H - sz.h) { CFM.y = Math.max(0, H - sz.h); CFM.vy = -Math.abs(CFM.vy); }
      if (!moved) break;
    }
  }
  /* 지금 글자 위에 걸쳐 있나 — 걸친 동안만 살짝 옅게(설계: 완전히 사라지지 않음) */
  function cfCheckText() {
    if (!CF) return;
    var sz = cfSize(), over = false;
    var box = { left: CFM.x, top: CFM.y, right: CFM.x + sz.w, bottom: CFM.y + sz.h };
    var tx = CFM.tx || [];
    for (var i = 0; i < tx.length; i++) { if (cfHit(box, tx[i], 0)) { over = true; break; } }
    if (over !== CFM.tOver) {
      CFM.tOver = over;
      CF.classList.toggle('is-text', over);
    }
  }
  function cfHit(a, b, m) {
    return !(a.right + m <= b.left || a.left - m >= b.right || a.bottom + m <= b.top || a.top - m >= b.bottom);
  }
  function cfFits(x, y, w, h, blocks, m) {
    var box = { left: x, top: y, right: x + w, bottom: y + h };
    for (var i = 0; i < blocks.length; i++) if (cfHit(box, blocks[i], m == null ? 8 : m)) return false;
    return true;
  }
  /* 처음 자리 — 버튼·글자와 겹치지 않는 가장자리 높이를 고릅니다(움직이지 않는 설정·시작점). */
  function cfFindFree() {
    var b = cfBounds(), blocks = cfBlocks().concat(cfTextBoxes());
    var sides = Math.random() < 0.5 ? ['left', 'right'] : ['right', 'left'];
    var ys = [];
    var prefA = Math.round(b.top + (b.bottom - b.top) * 0.25);
    var prefB = Math.round(b.top + (b.bottom - b.top) * 0.65);
    for (var y = prefA; y <= prefB; y += 6) ys.push(y);
    for (var y2 = b.top; y2 <= b.bottom; y2 += 6) ys.push(y2);
    for (var s = 0; s < sides.length; s++) {
      var side = sides[s];
      var x = side === 'left' ? 0 : b.right;
      for (var i = 0; i < ys.length; i++) {
        if (cfFits(x, ys[i], b.w, b.h, blocks, 8)) return { x: x, y: ys[i], side: side };
      }
    }
    return null;
  }
  function cfApplyPos() {
    if (!CF) return;
    /* v3.89 — 픽셀 단위로 반올림하면 1px 씩 툭툭 건너뛰어 경계에서 떨려 보입니다.
       자리·회전 모두 소수 둘째 자리까지 그대로 씁니다(회전은 누적 각도 그대로 —
       359°→0° 로 감기며 튀지 않게). */
    CF.style.transform = 'translate3d(' + CFM.x.toFixed(2) + 'px,' + CFM.y.toFixed(2) + 'px,0)';
    var btn = CF.querySelector('.cookie-float-btn');
    if (btn) btn.style.transform = 'rotate(' + CFM.rot.toFixed(2) + 'deg)';
  }
  /* 쿠키 밑에 있는 것이 버튼·입력칸이면 살짝 투명하게.
     v3.89 — 제보 ① 「버튼 위를 지나가면 불투명해지지만 눌리긴 눌려」: 흐려진(is-over) 상태에서는
              CSS 가 .cookie-float-btn 에 pointer-events:none 을 걸어 아래 버튼이 그대로 눌립니다.
           제보 ② 「버튼이랑 애매하게 걸쳐놓으면 너무 떨려」: 회전 중인 DOM 의
              getBoundingClientRect()+elementsFromPoint 를 180ms 마다 다시 재면 경계에서
              켜짐/꺼짐이 반복됐습니다. 이제 움직이는 좌표(CFM.x·y)의 고정 박스와
              버튼 목록(cfBlocks)으로만 판정하고, 진입은 즉시·해제는 여유 마진 + 350ms 유지로
              막아 경계에 걸쳐도 깜빡이지 않습니다. */
  function cfCheckOver() {
    if (!CF) return;
    var sz = cfSize();
    var box = { left: CFM.x, top: CFM.y, right: CFM.x + sz.w, bottom: CFM.y + sz.h };
    var blocks = cfBlocks();
    var m = CFM.over ? 10 : 0;              /* 해제는 10px 여유 — 경계에서 켜짐/꺼짐 반복 방지 */
    var over = false;
    for (var i = 0; i < blocks.length; i++) {
      if (cfHit(box, blocks[i], m)) { over = true; break; }
    }
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    if (over) {
      CFM.clearT = 0;
      if (!CFM.over) {
        CFM.over = true;
        CFM.overT = now;
        CF.classList.add('is-over');
      }
    } else if (CFM.over) {
      /* 빠져나간 뒤 350ms 동안은 그대로 유지 — 경계에 걸쳤다가 조금 움직여도 깜빡이지 않습니다. */
      if (!CFM.clearT) CFM.clearT = now;
      if (now - CFM.clearT >= 350) {
        CFM.over = false;
        CFM.clearT = 0;
        CF.classList.remove('is-over');
      }
    }
  }
  function cfNudge() {
    /* 벽에 부딪힐 때마다 조금씩 각도·회전을 바꿔 같은 길을 되풀이하지 않게 합니다. */
    CFM.spin = (Math.random() < 0.5 ? -1 : 1) * (5 + Math.random() * 6);
    var sp = Math.hypot(CFM.vx, CFM.vy) || 16;
    var ang = Math.atan2(CFM.vy, CFM.vx) + (Math.random() - 0.5) * 0.5;
    CFM.vx = Math.cos(ang) * sp;
    CFM.vy = Math.sin(ang) * sp;
  }
  function cfTick(now) {
    CFM.raf = 0;
    if (!CF) return;
    if (document.hidden) return;                 /* 화면이 가려지면 멈추고, 보이면 다시 켭니다 */
    if (CF.classList.contains('is-hidden') || !CF.getClientRects().length) { CFM.last = 0; cfKick(); return; }
    var dt = CFM.last ? Math.min(0.06, (now - CFM.last) / 1000) : 0.016;
    CFM.last = now;
    var b = cfBounds();
    CFM.x += CFM.vx * dt;
    CFM.y += CFM.vy * dt;
    if (CFM.x <= b.left) { CFM.x = b.left; CFM.vx = Math.abs(CFM.vx); cfNudge(); }
    else if (CFM.x >= b.right) { CFM.x = b.right; CFM.vx = -Math.abs(CFM.vx); cfNudge(); }
    if (CFM.y <= b.top) { CFM.y = b.top; CFM.vy = Math.abs(CFM.vy); cfNudge(); }
    else if (CFM.y >= b.bottom) { CFM.y = b.bottom; CFM.vy = -Math.abs(CFM.vy); cfNudge(); }
    CFM.rot += CFM.spin * dt;
    cfRefreshText(now);
    cfSlideText();
    cfApplyPos();
    if (now - CFM.chk > 180) { CFM.chk = now; cfCheckOver(); cfCheckText(); }
    cfKick();
  }
  function cfKick() {
    if (CFM.raf) return;
    if (!CF || cfHidden() || cfReduced()) return;
    CFM.raf = requestAnimationFrame(cfTick);
  }
  function cfStop() {
    if (CFM.raf) { try { cancelAnimationFrame(CFM.raf); } catch (e) { } }
    CFM.raf = 0;
    CFM.last = 0;
  }
  function cfStart(rebirth) {
    if (!CF) return;
    if (CFM.fixT) { clearInterval(CFM.fixT); CFM.fixT = 0; }
    CFM.inited = true;
    CFM.x = 0; CFM.y = 0;
    CF.style.left = '0px';
    CF.style.top = '0px';
    CF.style.right = 'auto';
    CF.style.bottom = 'auto';
    var b = cfBounds();
    if (rebirth || !CFM.x) {
      var free = cfFindFree();
      CFM.x = free ? free.x : (Math.random() < 0.5 ? 0 : b.right);
      CFM.y = free ? free.y : Math.round(b.top + (b.bottom - b.top) * (0.3 + Math.random() * 0.3));
    }
    var sp = 14 + Math.random() * 6;              /* 초당 14~20px — 아주 천천히 */
    var ang = (Math.random() < 0.5 ? 0 : Math.PI) + (Math.random() - 0.5) * 1.1;
    CFM.vx = Math.cos(ang) * sp;
    CFM.vy = Math.sin(ang) * sp * 0.75;
    CFM.rot = Math.random() * 360;
    CFM.spin = (Math.random() < 0.5 ? -1 : 1) * (5 + Math.random() * 6);
    CFM.over = false; CFM.overT = 0; CFM.clearT = 0;
    CF.classList.remove('is-over');
    cfRefreshText(0, true);
    cfSlideText();
    cfApplyPos();
    cfCheckText();
    if (cfReduced()) {                            /* 움직임 최소화 — 제자리에 둡니다 */
      /* v3.127 — 제자리에 두는 설정에서도 제목과 겹치지 않아야 합니다.
         (처음 그릴 때 제목이 아직 없을 수 있어, 곧바로 한 번 + 0.9초마다 자리를 다시 맞춥니다) */
      cfRefreshText(0, true);
      cfSlideText(true);
      cfApplyPos();
      cfCheckOver();
      cfCheckText();
      if (!CFM.fixT) {
        CFM.fixT = setInterval(function () {
          if (!CF || cfHidden()) return;
          cfRefreshText(0, true);
          cfSlideText(true);
          cfApplyPos();
          cfCheckText();
        }, 900);
      }
      return;
    }
    cfKick();
  }
  function buildCookieFloat() {
    if (CF || document.getElementById('cookieFloat')) { CF = document.getElementById('cookieFloat'); }
    if (!CF) {
      var el = document.createElement('div');
      el.className = 'cookie-float';
      el.id = 'cookieFloat';
      el.innerHTML = '<button class="cookie-float-btn" type="button" aria-label="오늘의 우주 쿠키 열기" title="오늘의 우주 쿠키">' +
        '<span aria-hidden="true">🍪</span></button>';
      document.body.appendChild(el);
      CF = el;
      el.addEventListener('click', function (e) {
        e.stopPropagation();
        openCookie();
      });
    }
    cfStart(true);
    cfApplyHidden();
    /* 화면(탭)을 바꾸거나 창 크기가 바뀌면 울타리·자리를 다시 잡습니다. */
    window.addEventListener('hashchange', function () { setTimeout(function () { cfReclip(); }, 280); });
    window.addEventListener('resize', function () {
      clearTimeout(cfPlace._t);
      cfPlace._t = setTimeout(cfReclip, 240);
    });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) cfKick(); else cfStop();
    });
    try {
      if (window.matchMedia) {
        var mq = matchMedia('(prefers-reduced-motion: reduce)');
        if (mq.addEventListener) mq.addEventListener('change', function () { cfStart(true); });
      }
    } catch (e) { }
    /* 서랍·모달이 열려 화면을 덮으면 CSS 가 숨기고, 닫히면 다시 뜨게 합니다. */
    if (window.MutationObserver) {
      var mo = new MutationObserver(function () { cfApplyHidden(); });
      ['cookieDrawer', 'aiDrawer', 'spaceModal'].forEach(function (id) {
        var d = document.getElementById(id);
        if (d) mo.observe(d, { attributes: true, attributeFilter: ['hidden'] });
      });
    }
  }
  function cfReclip() {
    var b = cfBounds();
    var nx = Math.min(Math.max(b.left, CFM.x), Math.max(b.left, b.right));
    var ny = Math.min(Math.max(b.top, CFM.y), Math.max(b.top, b.bottom));
    if (nx !== CFM.x || ny !== CFM.y) { CFM.x = nx; CFM.y = ny; cfApplyPos(); }
  }
  function cfPlace() {
    if (!CF) return;
    cfStart(true);
    cfApplyHidden();
  }

  /* 서랍·더보기의 「떠다니는 쿠키」 켜기/끄기 — 어디서든 같은 처리 */
  document.addEventListener('click', function (e) {
    if (!e.target || !e.target.closest) return;
    if (e.target.closest('[data-ck="float-off"]')) {
      cfSetHidden(!cfHidden());
      return;
    }
    if (e.target.closest('#cookieFloatToggle')) {
      cfSetHidden(!cfHidden());
      return;
    }
  });

  window.SpaceUI = {
    openCookie: openCookie,
    placeCookieFloat: cfPlace,
    /* v3.87 — 검증·화면에서 쓰는 쿠키 상태(자리·속도·겹침·숨김). */
    cookieFloat: function () {
      var b = CF ? CF.getBoundingClientRect() : null;
      return {
        on: !cfHidden(), hidden: !!(CF && CF.classList.contains('is-hidden')),
        over: !!(CF && CF.classList.contains('is-over')),
        x: Math.round(CFM.x), y: Math.round(CFM.y),
        vx: +CFM.vx.toFixed(2), vy: +CFM.vy.toFixed(2), rot: +CFM.rot.toFixed(1),
        textOver: !!CFM.tOver, texts: (CFM.tx || []).length,
        w: b ? Math.round(b.width) : 0, h: b ? Math.round(b.height) : 0,
        rect: b ? { left: Math.round(b.left), top: Math.round(b.top), right: Math.round(b.right), bottom: Math.round(b.bottom) } : null,
        bounds: cfBounds()
      };
    },
    setCookieFloatHidden: function (h) { cfSetHidden(!!h); },
    /* v3.127 — 검증용: 지금 화면의 글자 상자(쿠키가 비켜 지나갈 자리) */
    cookieTextBoxes: function () { return cfTextBoxes(); },
    moveCookieFloat: function (x, y) { CFM.x = Number(x) || 0; CFM.y = Number(y) || 0; cfApplyPos(); cfCheckOver(); },
    /* v3.122 — 통합 도감 쪽에 넘기는 문 — 목록 데이터·상세 카드·사진 미리 받기. */
    catalogAllRows: function () { return C2.rows; },
    ensureCatalog: ensureCatalog,
    catalogChanged: catalogChanged,
    conList: function () { return C2.conList; },
    prefetchId: function (id) {
      var row = findRow(String(id || ''));
      if (!row || !window.SkyPhoto) return;
      resolveObject(row, function (o) { if (o) SkyPhoto.prefetch(o); });
    },
    openAI: openAI,
    // 전체 도감(내장 2,589종 + 확장) 항목의 상세 카드를 id로 엽니다 — 도감 퀴즈 결과 등에서 사용
    openCatalogObject: function (id) {
      var row = findRow(String(id || ''));
      if (!row) {
        /* v3.121 — HYG 11만 6천 별 색인(HIP/HD/HYG 번호)의 별도 같은 카드로 엽니다. */
        if (window.StarIndex && StarIndex.ready) {
          var st = StarIndex.find(String(id || ''));
          if (st) { openCatalogModal(st); return true; }
        }
        return false;
      }
      resolveObject(row, function (o) { if (o) openCatalogModal(o); });
      return true;
    },
    /* v3.110 — 라이브뷰 「천체 찾기」가 쓰는 검색·찾기.
       내장 2,589종 + (불러온 경우) 확장 2만 3천여 종에서 이름·번호로 찾습니다. */
    searchCatalog: function (q, limit) {
      var nq = qnorm(q);
      if (!nq) return [];
      var lim = limit || 40;
      var messAll = isMessierQuery(q), messNo = messierNumber(q);
      var hits = [];
      for (var i = 0; i < C2.rows.length; i++) {
        var o = C2.rows[i];
        var rank;
        if (messNo != null) {
          if (!o.M || Number(String(o.M).replace(/\D/g, '')) !== messNo) continue;
          rank = 0;
        } else if (messAll) {
          if (!o.M) continue;
          rank = 0;
        } else {
          rank = rankRow(o, nq);
          if (rank > 2) continue;
        }
        hits.push({ o: o, rank: rank });
      }
      /* v3.121 — HYG 11만 6천 별 색인에서도 찾습니다(번호·이름). */
      if (window.StarIndex && StarIndex.ready) {
        StarIndex.search(q, lim).forEach(function (st) {
          hits.push({ o: { i: st.i, nm: st.nm, en: st.en, M: '', t: st.t, c: st.c, m: st.m, ch: -1, star: true }, rank: 0 });
        });
      }
      hits.sort(function (a, b) {
        if (messAll || messNo != null) {
          return Number(String(a.o.M || 0).replace(/\D/g, '')) - Number(String(b.o.M || 0).replace(/\D/g, ''));
        }
        return a.rank - b.rank || magOf(a.o) - magOf(b.o);
      });
      return hits.slice(0, lim).map(function (h) {
        var o = h.o;
        return {
          id: o.i, name: o.nm || displayId(o.i), en: o.en || '', M: o.M || '',
          t: o.t, c: o.c || '', m: o.m, rank: h.rank, rep: o.ch < 0,
          type: TYPE_KO[o.t] || TYPE_LABEL[o.t] || o.t || ''
        };
      });
    },
    /* 라이브뷰에서 고른 전체 도감 항목으로 시선을 돌립니다(좌표·상세는 청크에서 풀어서). */
    aimCatalogId: function (id, cb) {
      var row = findRow(String(id || ''));
      if (!row) { if (cb) cb(false); return false; }
      resolveObject(row, function (o) {
        if (!o) { if (cb) cb(false); return; }
        aimAtCatalog(o);
        if (cb) cb(true);
      });
      return true;
    },
    /* 확장 목록을 미리 받아 둡니다(라이브뷰 검색이 2만 3천여 종 + HYG 11만 6천 별까지 찾도록). */
    loadIndex: function () {
      if (window.StarIndex) StarIndex.load();
      return loadCatalogIndex();
    },
    starsIndexed: function () { return window.StarIndex ? StarIndex.indexed() : 0; },
    catalogCount: function () { return C2.rows.length; },
    openGallery: function () {
      closeAll();
      var s = $('#spacearchive');
      if (s) s.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(init, 0); });
  else setTimeout(init, 0);
})();
