/* =========================================================================
   eastern.js — 🌏 동양(천상열차분야지도) 별자리 문화 전환 (v3.140)

   · 데이터: data-eastern.js (window.SKY_EASTERN) — tools/gen_eastern_data.py 가
     Stellarium 공식 skycultures/korean 원본에서 만든 것. 손으로 고치지 않습니다.
   · 이 파일은 상태(localStorage)와 조회 도우미만 담당합니다.
       서양(IAU 88)  ←→  동양(삼원·28수·성좌 312)
   · 화면은 도감의 「✨ 별자리」 탭과 상세 창의 「별자리의 유래」 두 곳에서만 씁니다.
     전천 지도(#skymap)·라이브 뷰(#live)의 별자리 표시는 그대로 서양 IAU 입니다.
   ========================================================================= */
window.Eastern = (function () {
  'use strict';

  var KEY = 'bw.culture.v1';                 // 'west' (기본) | 'east'
  var S = { on: false, list: null, byId: null, byWest: null };

  try { S.on = localStorage.getItem(KEY) === 'east'; } catch (e) { }

  var GROUPS = {
    all: '전체', three: '삼원', mansion: '28수', major: '주요 성좌',
    jami: '자미원', taemi: '태미원', cheonsi: '천시원',
    qinglong: '청룡', xuanwu: '현무', baihu: '백호', zhuque: '주작'
  };
  var DIR_CODE = { '청룡': 'qinglong', '현무': 'xuanwu', '백호': 'baihu', '주작': 'zhuque' };
  var DIR_FULL = { '청룡': '동방 청룡', '현무': '북방 현무', '백호': '서방 백호', '주작': '남방 주작' };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function seasonOf(m) {
    return m >= 3 && m <= 5 ? '봄' : m >= 6 && m <= 8 ? '여름' : m >= 9 && m <= 11 ? '가을' : '겨울';
  }

  /* 적경(도) → "05h 12m" · 적위(도) → "+45° 12′" */
  function fmtRA(deg) {
    var h = ((deg % 360) + 360) % 360 / 15, hh = Math.floor(h), mm = Math.round((h - hh) * 60);
    if (mm === 60) { hh = (hh + 1) % 24; mm = 0; }
    return (hh < 10 ? '0' : '') + hh + 'h ' + (mm < 10 ? '0' : '') + mm + 'm';
  }
  function fmtDec(dec) {
    var s = dec >= 0 ? '+' : '−', a = Math.abs(dec), dd = Math.floor(a), mm = Math.round((a - dd) * 60);
    if (mm === 60) { dd += 1; mm = 0; }
    return s + dd + '° ' + (mm < 10 ? '0' : '') + mm + '′';
  }

  function prepare() {
    if (S.list) return S.list;
    var D = window.SKY_EASTERN;
    if (!D) return (S.list = []);
    var westKo = {};
    try {
      ((window.SKY_DATA && window.SKY_DATA.constellations) || []).forEach(function (c) { westKo[c.abbr] = c.name; });
    } catch (e) { }
    var g = D.groups || {};
    S.byId = {}; S.byWest = {};
    S.list = D.cons.map(function (c) {
      var info = g[c.g] || {};
      var three = info.kind === '삼원';
      var o = {
        id: c.i, name: c.n, hanja: c.h, en: c.e, g: c.g, rank: c.r || 3,
        ra: c.ra, dec: c.dec, raH: c.ra / 15, decD: c.dec,
        segs: (c.p || []).reduce(function (n, p) { return n + Math.max(0, p.length - 1); }, 0),
        polylines: c.p || [], stars: c.m || 0,
        bright: c.b || '', brightMag: c.bm, west: c.w || '',
        month: c.mo || 1, season: seasonOf(c.mo || 1),
        note: c.d || '',
        gk: three ? '삼원' : '28수',
        gname: info.ko || '', ghanja: info.hj || '', gen: info.en || '',
        dir: info.dir || '', dirHanja: info.dirHj || '',
        groupLabel: three ? ('삼원 · ' + (info.ko || ''))
          : ('28수 · ' + (DIR_FULL[info.dir] || info.dir || '') + ' · ' + (info.ko || '')),
        westKo: westKo[c.w] || ''
      };
      if (c.i === '10B') o.stars = 0;
      S.byId[c.i] = o;
      if (c.w) (S.byWest[c.w] = S.byWest[c.w] || []).push(o);
      return o;
    });
    Object.keys(S.byWest).forEach(function (ab) {
      S.byWest[ab].sort(function (a, b) { return a.rank - b.rank; });
    });
    return S.list;
  }

  /* 카드·상세에 쓰는 설명 — 손으로 적은 유래가 없으면 데이터에서 만든 사실 문장. */
  function describe(c) {
    if (c.note) return c.note;
    var head = c.groupLabel + '에 속한 성좌입니다.';
    var parts = [];
    if (c.stars) parts.push('별 ' + c.stars + '개를 ' + c.segs + '개 선으로 이어 그립니다.');
    if (c.bright) parts.push('가장 밝은 별은 ' + c.bright + (c.brightMag != null ? ' (' + (c.brightMag > 0 ? '+' : '') + Number(c.brightMag).toFixed(1) + '등)' : '') + '입니다.');
    if (c.westKo) parts.push('서양 별자리로는 ' + c.westKo + ' 일대에 놓입니다.');
    return head + ' ' + parts.join(' ');
  }

  function search(q, group) {
    var list = prepare();
    var nq = String(q || '').trim().toLowerCase();
    var g = group || 'all';
    return list.filter(function (c) {
      if (g === 'three' && c.gk !== '삼원') return false;
      if (g === 'mansion' && c.gk !== '28수') return false;
      if (g === 'major' && c.rank > 2) return false;
      if (['jami', 'taemi', 'cheonsi'].indexOf(g) >= 0 && c.g !== g) return false;
      if (['qinglong', 'xuanwu', 'baihu', 'zhuque'].indexOf(g) >= 0 && DIR_CODE[c.dir] !== g) return false;
      if (!nq) return true;
      /* v3.142 — 유래 글(note)은 검색 대상에서 뺐습니다. 유래가 길어지면서 다른 성좌의
         설명에 나오는 말(예: 문창의 「북두」)까지 걸려, 「북두」를 찾으면 북두가 아닌 카드가
         먼저 나왔습니다. 이름·한자·소속·서양 별자리로만 찾습니다. */
      var hay = [c.name, c.hanja, c.en, c.gname, c.ghanja, c.groupLabel, c.westKo, c.west, c.dir, c.id]
        .join(' ').toLowerCase();
      return hay.indexOf(nq) >= 0;
    });
  }

  function sep(ra1, dec1, ra2, dec2) {
    var r = Math.PI / 180;
    var a1 = ra1 * r, d1 = dec1 * r, a2 = ra2 * r, d2 = dec2 * r;
    var v = Math.sin(d1) * Math.sin(d2) + Math.cos(d1) * Math.cos(d2) * Math.cos(a1 - a2);
    return Math.acos(Math.max(-1, Math.min(1, v))) / r;
  }

  /* 임의 좌표에서 가장 가까운 동양 성좌 */
  function nearest(ra, dec, maxDeg) {
    var list = prepare(), best = null, bd = maxDeg == null ? 360 : maxDeg;
    for (var i = 0; i < list.length; i++) {
      var d = sep(ra, dec, list[i].ra, list[i].dec);
      if (d < bd) { bd = d; best = list[i]; }
    }
    return best ? { con: best, sep: bd } : null;
  }

  /* 서양 IAU 별자리(약자)에 겹치는 동양 성좌들 */
  function forWest(abbr) {
    prepare();
    return (S.byWest && S.byWest[abbr]) || [];
  }

  /* 천체 위치의 동양 유래 문장 — 상세 창 「별자리의 유래 · 동양」 */
  function originAt(ra, dec, limit) {
    var hit = nearest(ra, dec, limit == null ? 18 : limit);
    if (!hit) return '';
    var c = hit.con;
    return '천상열차분야지도에서는 이 하늘을 ' + c.name + (c.hanja ? '(' + c.hanja + ')' : '') +
      ' 일대로 나누었습니다. ' + describe(c);
  }

  /* 서양 별자리(약자·중심)의 동양 유래 — 대응 기록이 없으면 사실대로 안내합니다. */
  function originForWest(abbr, ra, dec) {
    var hit = forWest(abbr);
    if (!hit.length) {
      return '대응하는 동양 전통 별자리가 없거나 남반구 신설 별자리입니다. 천상열차분야지도는 북반구 하늘을 중심으로 그려, 이 별자리 일대는 전통 성좌로 나뉘지 않았습니다.';
    }
    var top = hit.slice(0, 3);
    var names = top.map(function (c) { return c.name + (c.hanja ? '(' + c.hanja + ')' : ''); });
    var lead = '천상열차분야지도에서는 이 하늘을 ' + names.join(' · ') +
      (hit.length > 3 ? ' 등 ' + hit.length + '개 성좌' : '') + '로 나누었습니다. ';
    var first = top[0];
    var tail = first.note || ('별 ' + first.stars + '개를 ' + first.segs + '개 선으로 잇는 성좌입니다.' +
      (first.bright ? ' 가장 밝은 별은 ' + first.bright + '.' : ''));
    var groupLine = first.gname ? (first.gk + ' ' + first.gname + '에 속합니다. ') : '';
    /* 중심 좌표가 있으면 그 자리에 가장 가까운 성좌 설명을 덧붙입니다 */
    if (ra != null && dec != null) {
      var near = nearest(ra, dec, 12);
      if (near && near.con.id !== first.id) {
        var extra = near.con.note || ('그 자리에는 ' + near.con.name + '(' + near.con.hanja + ') 성좌가 있습니다.');
        tail = extra + ' ' + tail;
      }
    }
    return lead + groupLine + tail;
  }

  return {
    KEY: KEY,
    get on() { return !!S.on; },
    set: function (v) {
      S.on = !!v;
      try { localStorage.setItem(KEY, S.on ? 'east' : 'west'); } catch (e) { }
      return S.on;
    },
    toggle: function () { return this.set(!S.on); },
    ready: function () { return !!(window.SKY_EASTERN && window.SKY_EASTERN.cons); },
    data: function () { return window.SKY_EASTERN || null; },
    meta: function () { return (window.SKY_EASTERN && window.SKY_EASTERN.meta) || {}; },
    groups: function () { return GROUPS; },
    prepare: prepare,
    list: function () { return prepare().slice(); },
    byId: function (id) { prepare(); return S.byId[id] || null; },
    search: search,
    describe: describe,
    forWest: forWest,
    nearest: nearest,
    originAt: originAt,
    originForWest: originForWest,
    seasonOf: seasonOf,
    fmtRA: fmtRA,
    fmtDec: fmtDec,
    esc: esc
  };
})();
