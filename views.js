/* =========================================================================
   views.js — 앱형 화면 구조 (2026-11)
   · 라이브 하늘을 기본 화면으로, 나머지 기능은 각각 독립된 화면(view)으로 전환
   · 해시 딥링크(#today #skymap #live #catalog #constellations #spacearchive
     #sites #glossary #lab #guide #calendar #science #plan)를 화면으로 매핑
   · 화면을 벗어나면 라이브 하늘 캔버스·센서 루프를 멈추고, 돌아오면 재개
   ========================================================================= */
(function () {
  var VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'mypage', 'calendar',
    'sites', 'lab', 'guide', 'science', 'learn', 'records', 'news', 'plan', 'manual'];
  var META = {
    live: ['🧭', '라이브 하늘', '지금 이 방향의 하늘'],
    today: ['🌙', '오늘 밤', '관측 지수 · 구름 · 행성'],
    skymap: ['🗺', '전천 지도', '하늘 전체 한 장'],
    catalog: ['🔭', '도감', '천체 13만 5천 · 별자리 88'],
    spacearchive: ['🛰', '자료관', '세계 우주기관 사진'],
    mysky: ['📸', '내가 찍은 하늘', '내 사진으로 채우는 게시판'],
    board: ['💬', '공유 게시판', '관측 후기 · 질문 · 장비'],
    mypage: ['👤', '마이페이지', '내 계정 · 즐겨찾기 · 내 활동'],
    calendar: ['📅', '관측 일정', '2026~2027 천문 캘린더'],
    sites: ['🏕', '관측 명소', '전국 34곳'],
    lab: ['🧮', '계산기', '노출 · 배율 · 거리'],
    guide: ['📖', '가이드', '초보자 · 용어사전'],
    science: ['🔬', '원리', '암순응 · 광학 · 시상'],
    learn: ['🎓', '학습관', '교육과정 · 실험 · 천문학사'],
    records: ['🏆', '최고 기록관', '제일 큰 것 · 제일 밝은 것'],
    news: ['📰', '뉴스', '천문학 · 우주탐사'],
    plan: ['✅', '체크리스트', '관측 준비 · 로그'],
    manual: ['📘', '사용 설명서', '기능 안내 · 버튼 조작 사전']
  };
  var MAP = {
    today: 'today', live: 'live', skymap: 'skymap', catalog: 'catalog',
    constellations: 'catalog', spacearchive: 'spacearchive', mysky: 'mysky', board: 'board', mypage: 'mypage', calendar: 'calendar',
    sites: 'sites', lab: 'lab', guide: 'guide', glossary: 'guide',
    science: 'science', learn: 'learn', records: 'records', news: 'news', plan: 'plan', plan_: 'plan',
    manual: 'manual'
  };
  var DEFAULT = 'live';

  function sections() {
    return Array.prototype.slice.call(document.querySelectorAll('main > section[data-view]'));
  }
  function viewOf(hash) {
    var h = String(hash || '').replace(/^#/, '');
    return MAP[h] || null;
  }
  function sectionFor(name) {
    return document.querySelector('main > section[data-view="' + name + '"]');
  }

  var current = null;
  var historyOK = true;

  /* ── 화면 전환 스크롤 고정 (v3.82) ─────────────────────────────────────────
     제보: "창을 막 넘길 때 가끔 화면이 아래에 최대한 내려가 있는 상태로 열려(주로 라이브뷰)".
     화면을 바꾸면 문서 높이가 확 줄거나(라이브 하늘 = 100dvh) 늘어나는데, iOS Safari 는 그
     리플로우가 끝난 뒤 scrollY 를 새 문서 높이에 맞춰 '다시 물려 버립니다'. 전환 직후 한 번
     scrollTo(0,0) 만 해 두면, 그 뒤 클램프가 덮어써서 맨 아래에 남습니다.
     그래서 같은 순간 + 다음 두 프레임 + 140ms 뒤에 한 번 더 0 으로 못박고,
     손으로 스크롤을 시작하면(touchstart·wheel·keydown) 즉시 포기합니다. */
  try { if ('scrollRestoration' in history) history.scrollRestoration = 'manual'; } catch (e) { }
  var topToken = 0, topTimer = 0;
  function scrollTopNow() {
    try { window.scrollTo({ top: 0, left: 0, behavior: 'auto' }); }
    catch (e) { try { window.scrollTo(0, 0); } catch (e2) { } }
    try { document.documentElement.scrollTop = 0; } catch (e) { }
    try { if (document.body) document.body.scrollTop = 0; } catch (e) { }
  }
  function userTookOver() {
    topToken++;
    if (topTimer) { clearTimeout(topTimer); topTimer = 0; }
  }
  ['touchstart', 'wheel', 'keydown'].forEach(function (t) {
    window.addEventListener(t, userTookOver, { passive: true });
  });
  function hardTop() {
    var token = ++topToken;
    var apply = function () { if (token === topToken) scrollTopNow(); };
    apply();
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(function () {
        apply();
        requestAnimationFrame(apply);
      });
    }
    if (topTimer) clearTimeout(topTimer);
    topTimer = setTimeout(apply, 140);
  }

  function setActive(name) {
    var links = document.querySelectorAll('.main-nav .nav-link');
    Array.prototype.forEach.call(links, function (a) {
      var on = a.getAttribute('data-nav') === name ||
        (name === 'spacearchive' && false);
      a.classList.toggle('is-active', on);
      if (on) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    });
    var side = document.querySelectorAll('.app-side [data-view]');
    Array.prototype.forEach.call(side, function (b) {
      var on = b.getAttribute('data-view') === name;
      b.classList.toggle('is-active', on);
      if (on) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    var tabs = document.querySelectorAll('#tabBar [data-nav]');
    Array.prototype.forEach.call(tabs, function (t) {
      var on = t.getAttribute('data-nav') === name;
      t.classList.toggle('is-active', on);
      if (on) t.setAttribute('aria-current', 'page'); else t.removeAttribute('aria-current');
    });
  }

  /* 화면 안 앵커(#glossary 같은 한 절)로 내려갈 곳이 있으면 그 요소를 돌려줍니다.
     화면(section) 자체를 가리키는 해시는 앵커가 아닙니다 — 그건 '그 화면의 맨 위'입니다. */
  function anchorEl(hashKey) {
    if (!hashKey) return null;
    var el = document.getElementById(hashKey === 'glossary' ? 'glossaryPanel' : hashKey);
    if (!el || (el.getClientRects && !el.getClientRects().length)) return null;
    if (el.hasAttribute('data-view')) return null;
    return el;
  }
  function scrollToAnchor(hashKey) {
    var el = anchorEl(hashKey);
    if (!el) return false;
    var head = document.getElementById('siteHeader');
    var top = el.getBoundingClientRect().top + window.scrollY -
      (head ? head.offsetHeight : 0) - 12;
    window.scrollTo({ top: Math.max(0, top), behavior: 'auto' });
    return true;
  }

  function show(name, hashKey, push) {
    if (VIEWS.indexOf(name) < 0) name = DEFAULT;
    var list = sections();
    if (!list.length) return;
    var changed = name !== current;
    list.forEach(function (sec) {
      var on = sec.getAttribute('data-view') === name;
      sec.classList.toggle('is-active', on);
      sec.hidden = !on;
    });
    current = name;
    document.documentElement.setAttribute('data-screen', name);
    document.body.setAttribute('data-screen', name);
    /* v3.115 — 화면이 바뀔 때마다 알립니다. 개발자 전용 창(dev.js)이 이 사건을
       받아 "어떤 화면이 실제로 쓰이는지"를 세션당 한 번 기록합니다.
       (다른 모듈은 이 사건을 쓰지 않으므로 없어도 그대로 동작합니다) */
    try { document.dispatchEvent(new CustomEvent('parallax:view', { detail: { name: name } })); } catch (e0) { }
    setActive(name);
    /* 화면이 바뀌면 언제나 맨 위에서 열립니다(내부 앵커 딥링크만 예외).
       같은 화면을 다시 누른 경우에도 맨 위로 — 탭바의 '지금 화면 다시 누르기' 관례입니다. */
    var anchored = false;
    if (changed) {
      anchored = scrollToAnchor(hashKey);
      if (!anchored) hardTop();
    } else if (hashKey) {
      anchored = scrollToAnchor(hashKey);
      if (!anchored) hardTop();
    }

    if (window.LiveSky) {
      if (name === 'live') window.LiveSky.resume();
      else window.LiveSky.pause();
    }
    /* v3.87 — 마이페이지는 열 때마다 내 글·사진·댓글을 다시 받아옵니다. */
    if (name === 'mypage' && window.SkyMypage && window.SkyMypage.enter) window.SkyMypage.enter();
    if (push) {
      var key = hashKey || name;
      /* v3.88 — 창(모달·서랍)이 열린 채로 화면을 옮기면, 그 창을 닫고
         방금 쌓아 둔 기록 칸을 새 화면이 그대로 이어받습니다(replaceState).
         쌓지 않고 push 하면 「뒤로」가 한 번 더 필요해집니다. */
      var reuse = false;
      try { if (window.SkyHist && window.SkyHist.takeForNav) reuse = window.SkyHist.takeForNav(); } catch (e0) { }
      try {
        if (reuse) history.replaceState({ view: name }, '', '#' + key);
        else history.pushState({ view: name }, '', '#' + key);
      } catch (e) { historyOK = false; try { location.hash = key; } catch (e2) { } }
    }
    // 화면 전환 뒤 도감 탭 등이 자기 크기를 다시 재도록
    window.dispatchEvent(new Event('resize'));
    /* 높이가 바뀐 뒤(iOS 는 다음 프레임에 문서를 다시 물립니다) 앵커 위치를 한 번 더 맞춥니다. */
    if (anchored && typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(function () { scrollToAnchor(hashKey); });
    }
  }

  function go(id) {
    var name = MAP[id] || DEFAULT;
    show(name, id, true);
  }
  window.__views = { go: go, show: show, current: function () { return current; } };
  window.__VIEWS_MODE__ = true;

  /* ---------------------------------------------------------- 딥링크/뒤로 */
  function fromLocation(push) {
    var key = (location.hash || '').replace('#', '');
    var name = MAP[key] || DEFAULT;
    show(name, key || null, push);
  }
  /* v3.88 — 뒤로 가기는 **열려 있는 창을 먼저 닫습니다**.
     SkyHist 가 창을 닫았으면(true) 화면 전환은 하지 않고 보던 화면을 그대로 둡니다. */
  window.addEventListener('popstate', function () {
    try { if (window.SkyHist && window.SkyHist.onPop && window.SkyHist.onPop()) return; } catch (e) { }
    fromLocation(false);
  });
  window.addEventListener('hashchange', function () {
    var key = (location.hash || '').replace('#', '');
    if (!key) return;
    var name = MAP[key];
    if (name && name !== current) show(name, key, false);
  });

  /* ------------------------------------------------------------- 클릭 가로채기 */
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a) return;
    var target = a.getAttribute('href').slice(1);
    if (!target) return;
    // 화면 밖(다른 사이트) 링크는 그대로
    var name = MAP[target] || null;
    var el = document.getElementById(target);
    if (!name && !el) return;
    e.preventDefault();
    e.stopPropagation();
    if (name) {
      go(target);
      // 메뉴 닫기
      var menu = document.getElementById('moreMenu');
      if (menu && !menu.hidden) {
        menu.hidden = true;
        var btn = document.getElementById('btnMore');
        if (btn) btn.setAttribute('aria-expanded', 'false');
      }
    } else if (el) {
      var view = el.closest('section[data-view]');
      if (view) show(view.getAttribute('data-view'), target, true);
    }
  }, true);

  /* ------------------------------------------- 📘 사용 설명서 카드 (v3.96)
     설명서 안의 「우주 쿠키 · AI 도우미」는 그 자리에서 창을 열고,
     「더보기」 카드는 머리말의 ☰ 메뉴를 그대로 엽니다(메뉴는 SkyHist 가 기록을 맡습니다). */
  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var m = e.target.closest('#manual [data-manual-more]');
    if (m) {
      e.preventDefault();
      /* app.js 의 「바깥을 누르면 메뉴 닫기」 감시가 **같은 클릭**을 보고 방금 연 메뉴를 닫아 버립니다.
         (설명서 카드는 메뉴 바깥 요소라서요.) 그래서 이 클릭은 여기서 멈춥니다. */
      e.stopImmediatePropagation();
      var b = document.getElementById('btnMore');
      if (b) b.click();
      return;
    }
    var act = e.target.closest('#manual [data-open]');
    if (!act) return;
    var k = act.getAttribute('data-open');
    if (!window.SpaceUI) return;
    e.preventDefault();
    if (k === 'cookie') window.SpaceUI.openCookie();
    else if (k === 'ai') window.SpaceUI.openAI();
  });

  /* --------------------------------------------------- 데스크톱 좌측 레일 */
  function buildSideRail() {
    if (document.querySelector('.app-side')) return;
    var side = document.createElement('aside');
    side.className = 'app-side';
    side.id = 'appSide';
    side.setAttribute('aria-label', '화면 목록');
    var html = '<p class="as-title">화면</p>';
    VIEWS.forEach(function (v) {
      html += '<button type="button" class="as-item" data-view="' + v + '">' +
        '<span class="as-ico" aria-hidden="true">' + META[v][0] + '</span>' +
        '<span class="as-txt"><b>' + META[v][1] + '</b><small>' + META[v][2] + '</small></span></button>';
    });
    html += '<p class="as-title">바로 열기</p>' +
      '<button type="button" class="as-item as-quick" data-open="cookie"><span class="as-ico" aria-hidden="true">🍪</span><span class="as-txt"><b>우주 쿠키</b><small>오늘의 우주 사실</small></span></button>' +
      '<button type="button" class="as-item as-quick" data-view="spacearchive"><span class="as-ico" aria-hidden="true">🛰</span><span class="as-txt"><b>🛰️ 자료관</b><small>세계 우주기관 사진</small></span></button>' +
      '<button type="button" class="as-item as-quick" data-view="mysky"><span class="as-ico" aria-hidden="true">📸</span><span class="as-txt"><b>📸 내가 찍은 하늘</b><small>사진 올리고 구경하기</small></span></button>' +
      '<button type="button" class="as-item as-quick" data-view="board"><span class="as-ico" aria-hidden="true">💬</span><span class="as-txt"><b>💬 공유 게시판</b><small>관측 후기 · 질문 나누기</small></span></button>' +
      '<button type="button" class="as-item as-quick" data-open="ai"><span class="as-ico" aria-hidden="true">🤖</span><span class="as-txt"><b>AI 도우미</b><small>이 사이트의 하늘 정보로 답변</small></span></button>';
    side.innerHTML = html;
    var main = document.querySelector('main');
    main.parentNode.insertBefore(side, main);
    side.addEventListener('click', function (e) {
      var item = e.target.closest('[data-view]');
      if (item) { go(item.getAttribute('data-view')); return; }
      var q = e.target.closest('[data-open]');
      if (q) {
        var k = q.getAttribute('data-open');
        if (window.SpaceUI) { if (k === 'cookie') SpaceUI.openCookie(); else SpaceUI.openAI(); }
      }
    });
  }
  if (document.documentElement.getAttribute('data-layout') === 'desktop') buildSideRail();

  /* ------------------------------------------------- 라이브 하늘 조작 시트 */
  function wireLive() {
    var tools = document.getElementById('liveToolsBtn');
    var panel = document.querySelector('#live .live-panel');
    /* v3.88 — 조작 시트도 뒤로 가기 한 번에 닫힙니다(화면만 닫는 콜백). */
    function closeLiveControls(fromHistory) {
      if (panel) panel.classList.remove('is-controls-open');
      if (tools) { tools.setAttribute('aria-expanded', 'false'); tools.textContent = '⚙ 조작'; }
      if (fromHistory !== true && window.SkyHist) window.SkyHist.dismiss('liveControls');
    }
    if (tools && panel && !tools.dataset.wired) {
      tools.dataset.wired = '1';
      tools.addEventListener('click', function (e) {
        e.stopPropagation();
        var open = panel.classList.toggle('is-controls-open');
        tools.setAttribute('aria-expanded', open ? 'true' : 'false');
        tools.textContent = open ? '✕ 닫기' : '⚙ 조작';
        if (window.SkyHist) {
          if (open) {
            /* 같은 자리를 쓰는 라이브 카드들은 접습니다. */
            try { if (window.SatSky && SatSky.closePanel) SatSky.closePanel(); } catch (e1) { }
            try { if (window.FovGuide && FovGuide.closeCard) FovGuide.closeCard(); } catch (e2) { }
            try { if (window.SkyLiveFav && SkyLiveFav.closeCard) SkyLiveFav.closeCard(); } catch (e3) { }
            try { if (window.OneulBam && OneulBam.liveTimeCard) OneulBam.liveTimeCard(false); } catch (e4) { }
            window.SkyHist.open('liveControls', closeLiveControls);
          } else {
            window.SkyHist.dismiss('liveControls');
          }
        }
      });
    }
    var ctrl = document.getElementById('liveControls');
    if (ctrl && !ctrl.querySelector('.lc-close')) {
      var close = document.createElement('button');
      close.type = 'button';
      close.className = 'lc-close';
      close.id = 'liveControlsClose';
      close.textContent = '✕ 조작 닫기';
      close.addEventListener('click', function () { closeLiveControls(); });
      ctrl.insertBefore(close, ctrl.firstChild);
    }
    var cal2 = document.getElementById('liveCalBtnQ');
    if (cal2 && !cal2.dataset.wired) {
      cal2.dataset.wired = '1';
      cal2.addEventListener('click', function (e) {
        e.stopPropagation();
        var b = document.getElementById('liveCalBtn');
        if (b) b.click();
      });
    }
    var chip = document.getElementById('liveSensorChip');
    if (chip && !chip.dataset.wired) {
      chip.dataset.wired = '1';
      chip.setAttribute('role', 'button');
      chip.setAttribute('tabindex', '0');
      chip.title = '탭하면 센서를 켜거나 끕니다';
      chip.addEventListener('click', function (e) {
        e.stopPropagation();
        var b = document.getElementById('liveSensorBtn');
        if (b) b.click();
      });
      chip.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); chip.click(); }
      });
    }
  }

  /* ------------------------------------ 하단 탭바 좌우 스와이프 (v3.121)
     남현님 요청 「하단 탭바 위에서만 스와이프로 오늘 밤↔지도↔라이브↔도감 전환」.
     · 탭바(#tabBar) 안에서 시작한 손가락만 받습니다 — 라이브 하늘 캔버스 드래그와 겹치지 않습니다.
     · 가로 이동이 46px을 넘고 세로보다 클 때만 전환, 그 아래는 평소 탭으로 동작합니다.
     · 탭바에는 스크롤할 내용이 없어 가로 이동 중 기본 스크롤만 막습니다. */
  function wireTabSwipe() {
    var bar = document.getElementById('tabBar');
    if (!bar || bar.dataset.swipe) return;
    bar.dataset.swipe = '1';
    var ORDER = ['today', 'skymap', 'live', 'catalog'];
    var sx = 0, sy = 0, active = false;
    function neighbor(dir) {
      var i = ORDER.indexOf(current);
      if (i < 0) i = dir > 0 ? 0 : ORDER.length - 1;
      else i = Math.max(0, Math.min(ORDER.length - 1, i + dir));
      var target = ORDER[i];
      if (target !== current) go(target);
    }
    bar.addEventListener('touchstart', function (e) {
      if (!e.touches || e.touches.length !== 1) { active = false; return; }
      sx = e.touches[0].clientX; sy = e.touches[0].clientY; active = true;
    }, { passive: true });
    bar.addEventListener('touchmove', function (e) {
      if (!active || !e.touches || e.touches.length !== 1) return;
      var dx = e.touches[0].clientX - sx, dy = e.touches[0].clientY - sy;
      if (Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy)) {
        bar.classList.add('is-swiping');
        if (e.cancelable) e.preventDefault();
      }
    }, { passive: false });
    bar.addEventListener('touchend', function (e) {
      bar.classList.remove('is-swiping');
      if (!active) return;
      active = false;
      var t = (e.changedTouches && e.changedTouches[0]) || null;
      if (!t) return;
      var dx = t.clientX - sx, dy = t.clientY - sy;
      if (Math.abs(dx) < 46 || Math.abs(dx) < Math.abs(dy) * 1.4) return;
      neighbor(dx < 0 ? 1 : -1);      // 왼쪽으로 밀면 다음 탭
    }, { passive: true });
    bar.addEventListener('touchcancel', function () { active = false; bar.classList.remove('is-swiping'); });
  }

  /* ------------------------------------------------------------- 초기화 */
  function init() {
    // space-ui가 만든 자료관 섹션도 하나의 화면으로
    var sa = document.getElementById('spacearchive');
    if (sa && !sa.getAttribute('data-view')) sa.setAttribute('data-view', 'spacearchive');
    // 화면 후보를 다시 모아 숨김 상태 정리
    var list = sections();
    list.forEach(function (s) { if (!s.classList.contains('is-active')) s.hidden = true; });
    document.documentElement.classList.add('has-views');
    wireLive();
    wireTabSwipe();
    var key = (location.hash || '').replace('#', '');
    show(MAP[key] || DEFAULT, key || null, false);
    document.addEventListener('visibilitychange', function () {
      if (!window.LiveSky) return;
      if (document.hidden) window.LiveSky.pause();
      else if (current === 'live') window.LiveSky.resume();
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { setTimeout(init, 0); });
  } else {
    setTimeout(init, 0);
  }
})();
