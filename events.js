/* =========================================================================
   events.js — 🌗 주요 천문 이벤트 D-Day & 타임머신 점프 (v3.8)
   -------------------------------------------------------------------------
   · 자료는 사이트가 이미 쓰는 검증된 천문력(D.events = window.SKY_DATA.events)을
     그대로 씁니다 — KASI 월별 천문현상·IMO 유성우 달력·NASA GSFC 일식/월식 목록·
     NAOJ·AstroPixels 를 대조해 만든 목록이고, 각 항목에 출처가 붙어 있습니다.
   · 카드를 누르면 그날 밤(또는 본문에 적힌 극대 시각)으로 하늘 시각을 옮기고,
     유성우는 복사점, 월식·보름달은 달, 행성 이벤트는 그 행성 방향으로 시선을
     돌린 뒤 라이브 하늘 화면으로 넘어갑니다.
   ========================================================================= */
window.DDay = (function () {
  'use strict';

  var MAX_RAIL = 8;

  /* 유성우 복사점(적경 도, 적위 도) — 국제유성기구(IMO) 달력의 복사점 값입니다. */
  var RADIANT = {
    '쌍둥이자리': [112, 32], '작은곰자리': [217, 76], '사분의자리': [230, 49],
    '거문고자리': [271, 34], '물병자리 에타': [338, -1], '남쪽 물병자리 델타': [340, -16],
    '페르세우스자리': [48, 58], '마차부자리': [91, 39], '오리온자리': [95, 16],
    '사자자리': [152, 22]
  };
  var PLANET_KEY = [
    ['수성', 'mercury'], ['금성', 'venus'], ['화성', 'mars'], ['목성', 'jupiter'],
    ['토성', 'saturn'], ['천왕성', 'uranus'], ['해왕성', 'neptune']
  ];

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function todayKST() { return new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10); }
  function daysUntil(dateStr) {
    var a = todayKST().split('-').map(Number), b = dateStr.split('-').map(Number);
    return Math.round((Date.UTC(b[0], b[1] - 1, b[2]) - Date.UTC(a[0], a[1] - 1, a[2])) / 86400000);
  }
  function weekday(dateStr) {
    var p = dateStr.split('-').map(Number);
    return ['일', '월', '화', '수', '목', '금', '토'][new Date(Date.UTC(p[0], p[1] - 1, p[2])).getUTCDay()];
  }
  function icon(t) {
    return t === '유성우' ? '☄️' : t === '월식' ? '🌘' : t === '일식' ? '🌞'
      : t === '행성' ? '🪐' : t === '달' ? '🌕' : '🍂';
  }
  function ddayLabel(n) {
    if (n === 0) return '오늘';
    if (n === 1) return '내일';
    if (n < 0) return '지남';
    return 'D-' + n;
  }

  /* 본문·제목에 적힌 KST 시각을 그대로 쓰되, 밤 시간(17~05시)일 때만 씁니다. */
  function eventTime(e) {
    var txt = String(e.title || '') + ' ' + String(e.body || '');
    var m = /(\d{1,2}):(\d{2})\s*KST/.exec(txt) || /(\d{1,2}):(\d{2})/.exec(txt);
    if (m) {
      var h = Number(m[1]);
      if ((h >= 17 && h <= 23) || h <= 5) return pad2(h) + ':' + m[2];
    }
    return e.type === '유성우' ? '23:00' : '21:00';
  }

  function upcoming(n) {
    var ev = (window.SKY_DATA && window.SKY_DATA.events) || [];
    var t = todayKST().replace(/-/g, '');
    return ev.filter(function (e) { return Number(e.sort) >= Number(t); })
      .sort(function (a, b) { return a.sort - b.sort; })
      .slice(0, n || MAX_RAIL);
  }

  /* ------------------------------------------------------------ 카드 그리기 */
  /* v3.137 — 그 일정이 있는 **밤**의 관측 지수(0~100).
     자정을 넘긴 일정(00:35 등)은 **전날 밤**에 속하므로 날짜를 하루 앞당깁니다 —
     달력 칸도 17:00 → 다음 날 새벽을 그 날짜의 밤으로 셉니다. */
  function shiftDate(dateStr, n) {
    var p = String(dateStr).split('-').map(Number);
    return new Date(Date.UTC(p[0], p[1] - 1, p[2] + n)).toISOString().slice(0, 10);
  }
  function nightDate(e) {
    var h = Number(String(eventTime(e)).split(':')[0]);
    /* 00~05시 일정은 전날 밤에 속합니다(그 밤의 새벽). 낙·해·정오 일정은 그날 밤 그대로. */
    return h < 6 ? shiftDate(e.date, -1) : e.date;
  }
  function scoreOf(e) {
    try {
      if (window.OneulBam && window.OneulBam.nightScore) return window.OneulBam.nightScore(nightDate(e));
    } catch (err) { /* 계산할 수 없으면 지수 줄만 빼고 그립니다 */ }
    return null;
  }
  function nightLabel(dateStr) {
    var p = dateStr.split('-');
    return Number(p[1]) + '월 ' + Number(p[2]) + '일 밤';
  }
  function scoreHtml(e) {
    var sc = scoreOf(e);
    if (!sc) return '<span class="dd-rating is-none">관측 지수 계산 전</span>';
    var short = (window.OneulBam && OneulBam.scoreBasisShort) ? OneulBam.scoreBasisShort(sc) : '';
    var long = (window.OneulBam && OneulBam.scoreBasisLong) ? OneulBam.scoreBasisLong(sc, nightLabel(nightDate(e))) : '';
    return '<span class="dd-rating" title="' + esc(long) +
      ' · 카드를 누르면 그 일정 시각 하늘로 이동하며, 그때 오늘 밤 카드는 그 시각 한 시간 기준으로 보입니다.' +
      '" aria-label="' + esc(long) + '">' +
      '<span class="score-tier ' + sc.tier + '">' + sc.tierName + '</span> <b>' + sc.score + '점</b>' +
      (short ? ' <em>' + esc(short) + '</em>' : '') + '</span>';
  }
  function ariaFor(e) {
    var sc = scoreOf(e);
    return esc(e.title) + ' — ' + esc(e.date) + ' 밤 하늘로 이동' +
      (sc ? ', 그 밤 관측 지수 ' + sc.score + '점(' + sc.tierName + ')' : '');
  }

  function cardHtml(e, i) {
    var n = daysUntil(e.date);
    var p = e.date.split('-');
    return '<button class="dd-card' + (n === 0 ? ' is-today' : '') + '" type="button" data-dd="' + i + '" ' +
      'aria-label="' + ariaFor(e) + '">' +
      '<span class="dd-top"><span class="dd-badge" data-days="' + n + '">' + ddayLabel(n) + '</span>' +
      '<span class="dd-kind">' + icon(e.type) + ' ' + esc(e.type) + '</span>' +
      (e.visible ? '' : '<span class="dd-hide">한국에서 안 보임</span>') + '</span>' +
      '<strong class="dd-title">' + esc(e.title) + '</strong>' +
      '<span class="dd-meta">' + p[0] + '.' + p[1] + '.' + p[2] + ' (' + weekday(e.date) + ') · 달 ' + esc(e.moon) + '</span>' +
      scoreHtml(e) +
      '<span class="dd-go">그날 ' + eventTime(e) + ' 하늘로 →</span>' +
      '</button>';
  }

  var LIST = [];

  function render() {
    LIST = upcoming(MAX_RAIL);
    var today = $('#ddayRail'), cal = $('#ddayRailCal');
    var rail = LIST.length
      ? LIST.map(cardHtml).join('')
      : '<p class="dd-empty">앞으로 예정된 천문 일정이 없습니다.</p>';
    if (today) today.innerHTML = rail;
    if (cal) cal.innerHTML = rail;
    paintNote();
  }

  function paintNote() {
    var box = $('#ddayNote');
    if (!box) return;
    var nx = LIST[0];
    if (!nx) { box.textContent = ''; return; }
    var n = daysUntil(nx.date);
    box.innerHTML = '가장 가까운 일정 <b>' + esc(nx.title) + '</b> · ' + ddayLabel(n) + ' (' + esc(nx.date) + ')';
  }

  /* v3.137 — 예보가 도착하거나 관측지를 바꾸면 카드의 관측 지수만 다시 칠합니다.
     카드를 새로 그리면 가로 레일의 스크롤 위치가 처음으로 되돌아가므로, 점수 줄만 갈아 끼웁니다. */
  function repaint() {
    ['#ddayRail', '#ddayRailCal'].forEach(function (sel) {
      var el = $(sel);
      if (!el) return;
      Array.prototype.forEach.call(el.querySelectorAll('[data-dd]'), function (card) {
        var e = LIST[Number(card.getAttribute('data-dd'))];
        if (!e) return;
        var box = card.querySelector('.dd-rating');
        if (!box) return;
        box.outerHTML = scoreHtml(e);
        card.setAttribute('aria-label', ariaFor(e));
      });
    });
  }

  /* ---------------------------------------------------- 타임머신 점프 */
  /* v3.139 — 일정의 날짜·시각은 **그 순간의 달력 날짜**입니다(동지 12/22 05:50).
     「오늘 밤」은 18시 → 다음 날 06시라 12시 이전 시각은 그 밤의 다음 날 새벽으로
     해석되므로(app.js nightDateFor), 점프는 **밤 날짜**(위 nightDate)로 넘깁니다.
     그래야 화면 날짜(12/22 05:50)와 그 밤 점수(12/21 밤 · 카드와 같은 값)가 맞습니다. */
  function jump(i) {
    var e = LIST[i];
    if (!e) return;
    var time = eventTime(e);
    var hit = null;
    try {
      if (window.OneulBam && window.OneulBam.setViewDate) window.OneulBam.setViewDate(nightDate(e), time);
      var name = String(e.title);
      if (e.type === '유성우') {
        var key = Object.keys(RADIANT).filter(function (k) { return name.indexOf(k) >= 0; })[0];
        if (key && window.OneulBam && window.OneulBam.aimRaDec) {
          hit = RADIANT[key];
          window.OneulBam.aimRaDec(hit[0], hit[1], key + ' 유성우 복사점');
        }
      } else if (e.type === '월식' || e.type === '달') {
        if (window.OneulBam && window.OneulBam.aimAt) window.OneulBam.aimAt('moon', '');
      } else if (e.type === '행성') {
        var pk = PLANET_KEY.filter(function (p) { return name.indexOf(p[0]) >= 0; })[0];
        if (pk && window.OneulBam && window.OneulBam.aimAt) window.OneulBam.aimAt('planet', pk[1]);
      }
      if (window.__views) window.__views.go('live');
      if (!hit && window.OneulBam && window.OneulBam.toast) {
        window.OneulBam.toast('하늘 시각을 ' + e.date + ' ' + time + '(KST)로 옮겼습니다.');
      }
    } catch (err) {
      if (window.OneulBam && window.OneulBam.toast) window.OneulBam.toast('시간 이동에 실패했습니다: ' + (err && err.message));
    }
  }

  function wire() {
    [['#ddayRail', '#ddayRail'], ['#ddayRailCal', '#ddayRailCal']].forEach(function (pair) {
      var el = $(pair[0]);
      if (!el || el.dataset.wired) return;
      el.dataset.wired = '1';
      el.addEventListener('click', function (ev) {
        var c = ev.target.closest('[data-dd]');
        if (!c) return;
        jump(Number(c.getAttribute('data-dd')));
      });
    });
  }

  function boot() { wire(); render(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); });
  else setTimeout(boot, 0);

  return {
    render: render,
    repaint: repaint,
    jump: function (i) { jump(i); },
    list: function () {
      return LIST.map(function (e) {
        return { date: e.date, type: e.type, title: e.title, visible: !!e.visible,
          days: daysUntil(e.date), time: eventTime(e), moon: e.moon, source: e.source };
      });
    },
    todayKST: todayKST,
    daysUntil: daysUntil
  };
})();
