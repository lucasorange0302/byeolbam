/* =========================================================================
   sitefind.js — 🔎 기능 찾기 (v3.130)
   -------------------------------------------------------------------------
   "기능이 너무 많은데, 어디에 있는지 모르겠다"는 말에서 만들었습니다.
   ☰ 더보기 맨 위의 한 칸에 낱말을 넣으면, 그 기능이 있는 화면과 한 줄 설명을
   바로 찾아 줍니다(누르면 그 화면으로 이동).

   · 화면 19개 + 화면 안의 자주 찾는 기능(지금 볼 수 있는 것·위성 통과·용어사전 등)
     + 바로 실행하는 것(우주 쿠키·AI 도우미·레드라이트·앱 설치·공유)
   · 찾는 말은 이름 · 설명 · 동의어(예: 구름=날씨, 명소=관측지)를 모두 봅니다.
   · 이름이 먼저, 그다음 동의어, 마지막에 설명 순서로 정렬합니다.
   · 결과가 없으면 사용 설명서로 가는 길을 함께 보여 줍니다.
   ========================================================================= */
window.SkyFind = (function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };

  /* i 아이콘 · t 이름 · s 한 줄 설명 · h 갈 화면(#해시) · a 실행 · k 찾는 말 */
  var F = [
    { i: '🌙', t: '오늘 밤', s: '관측 지수 · 구름 · 추천 천체', h: '#today',
      k: '오늘밤 오늘 지금 밤 날씨 구름 비 맑음 관측지수 추천 볼것 달 월령 행성 운량 예보' },
    { i: '🖼', t: '오늘 밤 카드', s: '요약과 밤의 띠를 그림(1080×1350)으로 저장·공유', h: '#today', a: 'nightcard',
      k: '카드 그림 이미지 저장 공유 카톡 카카오톡 인스타 png 사진 저장하기 공유하기 밤의 띠 타임라인 달 위상' },
    { i: '🧭', t: '라이브 하늘', s: '폰을 든 채로 별 찾기 · 센서 추적', h: '#live',
      k: '라이브 실시간 나침반 센서 자이로 방위 고도 하늘 별찾기 증강 시선 별자리 그림 실루엣 유성우 동양별자리 문화' },
    { i: '🔭', t: '지금 볼 수 있는 것', s: '라이브 하늘 ⚙ 조작 맨 위 — 지금 떠 있는 대상', h: '#live',
      k: '지금 볼 것 뭐보지 뭘보지 오늘 뭐 보지 추천 대상 떠있는 유성우 달 행성 성운 성단' },
    { i: '🛰', t: '위성 통과 (ISS)', s: '라이브 하늘 🛰 버튼 — 국제우주정거장 지나가는 시각', h: '#live',
      k: '위성 아이에스에스 iss 톈궁 허블 통과 지나가는 국제우주정거장' },
    { i: '🔎', t: '천체 찾기 · 라이브뷰에서 찾기', s: '이름으로 찾아 화살표 따라가기', h: '#live',
      k: '찾기 검색 화살표 따라가기 조준 목표' },
    { i: '🌏', t: '별자리 문화 — 서양 ↔ 동양', s: 'IAU 88별자리 ↔ 천상열차분야지도 312성좌 (라이브·지도·도감)', h: '#live',
      k: '동양별자리 서양별자리 문화 전환 토글 삼원 28수 천상열차분야지도 자미원 태미원 천시원 청룡 현무 백호 주작 신화 유래' },
    { i: '🗺', t: '전천 지도', s: '밤하늘 전체 한 장 · 재생 · 24시간 다이얼', h: '#skymap',
      k: '지도 전천 전체 한장 재생 타임랩스 다이얼 시각 시간 넘기기 동양별자리 문화' },
    { i: '🌌', t: '천체 도감', s: '천체 13만 5천 종 · 별자리 88', h: '#catalog',
      k: '도감 별 성운 성단 은하 메시에 검색 천체 사전' },
    { i: '🏅', t: '퀴즈', s: '도감 안 「퀴즈」 탭 — 5~100문제 · 온라인 랭킹', h: '#catalog', a: 'quiztab',
      k: '퀴즈 문제 시험 공부 테스트 랭킹 점수' },
    { i: '📅', t: '관측 일정 · 밤하늘 달력', s: '2026~2027 천문 일정 · 한 달 관측 지수', h: '#calendar',
      k: '일정 달력 캘린더 달 밝기 관측 지수 점수 좋은 날 어두운 밤 보름달 삭 망 유성우 일식 월식 dday 디데이 행사 월별' },
    { i: '🏕', t: '관측 명소 34곳', s: '광공해 등급 · 오늘 밤 구름 · 예약 안내', h: '#sites',
      k: '명소 관측지 어디서 볼까 광공해 보틀 bortle 캠핑 예약 떠나기 근처' },
    { i: '🗺️', t: '전국 관측 지수 지도', s: '시·도 17 · 명소 34곳 오늘 밤 관측 지수를 지도에서', h: '#sites',
      k: '지도 전국 지역 시도 지역별 관측 지수 점수 한눈에 비교 색 지도로 보기 어디가 맑아 내 지역' },
    { i: '✅', t: '준비 · 기록', s: '22항목 체크리스트 · 관측 로그', h: '#plan',
      k: '준비 준비물 체크리스트 로그 기록 일지 장비 챙길' },
    { i: '🧮', t: '촬영 · 광학 계산기', s: '노출 · NPF · 화각 · 배율 · 한계등급', h: '#lab',
      k: '계산기 노출 npf 500룰 화각 배율 한계등급 망원경 카메라 렌즈 촬영' },
    { i: '📖', t: '초보자 가이드', s: '첫 관측 7단계', h: '#guide',
      k: '초보 입문 처음 시작 방법 가이드 어떻게' },
    { i: '🔤', t: '용어사전', s: '적위 · Bortle · 시상 등 89개', h: '#glossary',
      k: '용어 사전 뜻 의미 적위 시상 보틀 별등급' },
    { i: '🔬', t: '원리', s: '암순응 · 광학 · 시상', h: '#science',
      k: '원리 과학 암순응 광학 시상 왜 어떻게 작동' },
    { i: '🎓', t: '천문 학습관', s: '교육과정 실험 · Q&A · 천문학사', h: '#learn',
      k: '학습 교육과정 공부 실험 천문학사 중학생 학교 수업' },
    { i: '🏆', t: '천체 기록관', s: '제일 큰 · 밝은 · 먼 것 28종', h: '#records',
      k: '기록 최고 가장 큰 밝은 먼 별 은하 순위' },
    { i: '📰', t: '우주 뉴스', s: '관측 · 로켓 발사 소식', h: '#news',
      k: '뉴스 소식 로켓 발사 탐사 기사 최신' },
    { i: '🛰️', t: 'NASA 자료관', s: '세계 우주기관 사진 1만 장', h: '#spacearchive',
      k: '자료관 사진 나사 nasa 허블 제임스웹 갤러리 이미지' },
    { i: '📸', t: '내가 찍은 하늘', s: '내 사진으로 채우는 사진첩', h: '#mysky',
      k: '내사진 찍은 하늘 사진첩 업로드 올리기' },
    { i: '💬', t: '공유 게시판', s: '관측 후기 · 질문 · 장비 이야기', h: '#board',
      k: '게시판 질문 후기 이야기 글쓰기 커뮤니티' },
    { i: '👤', t: '로그인 · 마이페이지', s: '계정 · 즐겨찾기 · 내 활동 · 비밀번호 찾기', h: '#mypage',
      k: '로그인 마이페이지 계정 비밀번호 찾기 재설정 즐겨찾기 회원 탈퇴' },
    { i: '📢', t: '공지사항 · 업데이트 기록', s: '버전별로 무엇이 달라졌나', h: '#notices',
      k: '공지 업데이트 버전 변경 기록 새기능 무엇이달라졌나' },
    { i: '📘', t: '사용 설명서', s: '기능 안내 · 버튼 조작 사전', h: '#manual',
      k: '설명서 도움말 매뉴얼 사용법 버튼 조작 방법' },
    { i: '🍪', t: '우주 쿠키', s: '하루 한 조각 우주 상식', a: 'cookie',
      k: '쿠키 상식 오늘의 사실 재미' },
    { i: '🤖', t: 'AI 도우미', s: '이 사이트의 하늘 정보로 답합니다', a: 'ai',
      k: 'ai 도우미 질문 챗봇 물어보기 인공지능' },
    { i: '🔴', t: '레드라이트 모드', s: '암순응을 지키는 붉은 화면', a: 'red',
      k: '레드 빨강 붉은 암순응 야간 눈 보호 모드' },
    { i: '📲', t: '앱으로 설치', s: '홈 화면에 추가 · 주소창 없이', a: 'install',
      k: '설치 앱 홈화면 추가 pwa 바로가기' },
    { i: '🔗', t: '오늘 밤 플랜 공유', s: '카카오톡 · 문자로 복사', a: 'share',
      k: '공유 보내기 카톡 카카오톡 문자 복사 링크' },
    { i: '💬', t: '사용자 피드백', s: '오류 · 건의 보내기', a: 'feedback',
      k: '피드백 건의 의견 오류 버그 알려주기 문의' }
  ];

  var ST = { q: '', rows: [], act: -1 };

  function norm(s) { return String(s || '').toLowerCase().replace(/\s+/g, ''); }

  function score(f, q) {
    var t = norm(f.t), k = norm(f.k), s = norm(f.s), h = norm((f.h || '').replace('#', ''));
    if (t === q) return 100;
    var p = 0;
    if (t.indexOf(q) === 0) p = 80;
    else if (t.indexOf(q) > 0) p = 62;
    else if (k.indexOf(q) >= 0) p = 44;
    else if (s.indexOf(q) >= 0) p = 30;
    else if (h.indexOf(q) >= 0) p = 20;
    if (!p) return 0;
    /* 여러 낱말로 찾으면(예: "명소 구름") 둘 다 맞는 쪽을 위로 */
    var words = String(f.t + ' ' + f.s + ' ' + f.k).toLowerCase().split(/[\s·,]+/);
    var extra = 0;
    q.split(/\s+/).forEach(function (w) {
      if (!w) return;
      if (words.some(function (x) { return x.indexOf(w) >= 0; })) extra += 2;
    });
    return p + extra;
  }

  function search(q) {
    var n = norm(q);
    if (!n) return [];
    var out = [];
    F.forEach(function (f, i) {
      var sc = score(f, n);
      if (sc > 0) out.push({ f: f, sc: sc, i: i });
    });
    out.sort(function (a, b) { return b.sc - a.sc || a.i - b.i; });
    return out.slice(0, 7);
  }

  function esc(x) {
    return String(x == null ? '' : x).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function menu() { return $('#moreMenu'); }
  function close() {
    var m = menu(), b = $('#btnMore');
    if (!m) return;
    m.hidden = true;
    m.classList.remove('is-kb', 'is-typing');
    m.style.removeProperty('--kb');
    if (b) b.setAttribute('aria-expanded', 'false');
    var tab = $('#tabMore');
    if (tab) tab.setAttribute('aria-expanded', 'false');
    try { if (window.SkyHist) SkyHist.dismiss('moreMenu'); } catch (e) { }
  }

  function run(f) {
    if (f.a) {
      close();
      if (f.a === 'cookie' && window.SpaceUI) SpaceUI.openCookie();
      else if (f.a === 'ai' && window.SpaceUI) SpaceUI.openAI();
      else if (f.a === 'feedback' && window.Feedback) window.Feedback.open();
      else if (f.a === 'red') { var r = $('#btnRed'); if (r) r.click(); }
      else if (f.a === 'install') { var p = $('#btnInstall'); if (p) p.click(); }
      else if (f.a === 'share') { var sh = $('#btnShareTop'); if (sh) sh.click(); }
      else if (f.a === 'nightcard') {
        if (window.__views) window.__views.go('today');
        setTimeout(function () { if (window.NightCard) NightCard.open(); }, 140);
      }
      else if (f.a === 'quiztab') {
        if (window.__views) window.__views.go('catalog');
        setTimeout(function () {
          var t = document.querySelector('.cat-tab[data-cat-tab="quiz"]');
          if (t) t.click();
        }, 140);
      }
      reset();
      return;
    }
    var h = f.h || '#today';
    close();
    if (location.hash === h) {
      /* 같은 화면이면 해시가 바뀌지 않아 아무 일도 일어나지 않습니다 — 직접 한 번 더 갑니다. */
      if (window.__views) window.__views.go(h.slice(1));
    } else {
      location.hash = h;
    }
    reset();
  }

  function render() {
    var box = $('#siteFindList'), note = $('#siteFindNote'), m = menu();
    if (!box || !note || !m) return;
    var q = ST.q.trim();
    if (!q) {
      m.classList.remove('is-finding');
      box.hidden = true;
      note.hidden = true;
      box.innerHTML = '';
      return;
    }
    m.classList.add('is-finding');
    ST.rows = search(q);
    note.hidden = false;
    if (ST.rows.length) {
      note.textContent = ST.rows.length + '개 — 눌러서 바로 갑니다';
    } else {
      note.innerHTML = '「' + esc(q) + '」에 맞는 기능이 없습니다 — ' +
        '<a href=\"#manual\">사용 설명서에서 전체 목록 보기</a>';
    }
    box.hidden = ST.rows.length === 0;
    box.innerHTML = ST.rows.map(function (r, n) {
      var f = r.f;
      return '<a class="mf-item" href="#" data-mf="' + n + '">' +
        '<span class="mf-ico" aria-hidden="true">' + f.i + '</span>' +
        '<span class="mf-txt"><b>' + esc(f.t) + '</b><small>' + esc(f.s) + '</small></span>' +
        (f.a ? '<span class="mf-tag">바로 실행</span>' : '') + '</a>';
    }).join('');
    ST.act = -1;
  }

  function reset() {
    var inp = $('#siteFind');
    if (inp) inp.value = '';
    ST.q = '';
    render();
  }

  function wire() {
    var inp = $('#siteFind');
    if (!inp || inp.getAttribute('data-wired') === '1') return;
    inp.setAttribute('data-wired', '1');
    var box = $('#siteFindList'), clr = $('#siteFindClear');

    inp.addEventListener('input', function () {
      ST.q = inp.value;
      if (clr) clr.hidden = !inp.value;
      render();
    });
    inp.addEventListener('keydown', function (e) {
      var items = box ? Array.prototype.slice.call(box.querySelectorAll('.mf-item')) : [];
      if (e.key === 'Escape') {
        if (inp.value) { e.preventDefault(); reset(); if (clr) clr.hidden = true; }
        return;
      }
      if (!items.length) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        ST.act = e.key === 'ArrowDown'
          ? (ST.act + 1) % items.length
          : (ST.act <= 0 ? items.length - 1 : ST.act - 1);
        items.forEach(function (a, n) { a.classList.toggle('is-act', n === ST.act); });
        items[ST.act].scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter') {
        e.preventDefault();
        var pick = items[ST.act >= 0 ? ST.act : 0];
        if (pick) pick.click();
      }
    });
    if (clr) {
      clr.addEventListener('click', function () {
        reset();
        clr.hidden = true;
        inp.focus();
      });
    }
    if (box) {
      box.addEventListener('click', function (e) {
        var a = e.target.closest('.mf-item');
        if (!a) return;
        var n = Number(a.getAttribute('data-mf'));
        var r = ST.rows[n];
        if (!r) return;
        e.preventDefault();
        e.stopPropagation();
        run(r.f);
      });
    }
    /* v3.131 — 폰에서 검색 칸을 누르면 올라온 키보드가 결과를 가리던 문제.
       visualViewport 로 지금 보이는 높이를 재서, 키보드가 올라오면 메뉴를 화면 위쪽에
       붙이고 결과를 키보드 위까지만(max-height) 보여 줍니다. */
    function visibleH() {
      var vv = window.visualViewport;
      return vv ? vv.height + (vv.offsetTop || 0) : window.innerHeight;
    }
    function adapt() {
      var m = menu();
      if (!m || m.hidden) return;
      var kb = Math.max(0, window.innerHeight - visibleH());
      m.classList.toggle('is-kb', kb > 90);
      m.style.setProperty('--kb', Math.round(kb) + 'px');
    }
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', adapt);
      window.visualViewport.addEventListener('scroll', adapt);
    }
    window.addEventListener('orientationchange', function () { setTimeout(adapt, 260); });
    inp.addEventListener('focus', function () {
      var m = menu(); if (m) m.classList.add('is-typing');
      /* 키보드가 다 올라온 뒤에 재고, 검색 칸이 화면 안에 있게 한 번 더 맞춥니다. */
      setTimeout(function () {
        adapt();
        try { inp.scrollIntoView({ block: 'nearest' }); } catch (e) { }
      }, 220);
    });
    inp.addEventListener('blur', function () {
      var m = menu(); if (m) m.classList.remove('is-typing');
      setTimeout(adapt, 140);
    });
    /* 결과를 누르면 키보드를 내리고 이동합니다(키보드가 화면 전환을 가리지 않게). */
    if (box) {
      box.addEventListener('click', function () { try { inp.blur(); } catch (e) { } }, true);
    }

    /* 메뉴가 닫히면 검색어를 지워, 다음에 열 때 목차가 그대로 보이게 합니다. */
    var m = menu();
    if (m && window.MutationObserver) {
      new MutationObserver(function () { if (m.hidden && ST.q) reset(); })
        .observe(m, { attributes: true, attributeFilter: ['hidden'] });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  return { search: search, features: F, state: ST, wire: wire };
})();
