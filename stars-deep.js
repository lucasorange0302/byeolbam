/* =========================================================================
   stars-deep.js — 🌌 HYG 11만 6천 별 검색·조회 색인 (v3.121)

   · 기존 확장 성도(assets/data/deep, 5~12등 116,006별)와 **같은 원본·같은 필터**로 만든
     검색용 색인을 불러옵니다. 별자리 타일(그리기)은 deep.js 가, 이 파일은 이름·번호
     검색과 상세 카드를 맡습니다.
   · assets/data/stars/nums.json (112,608별 — 이미 도감에 있는 3,398별은 뺌)
     assets/data/stars/names.json (이름 있는 별 495)
     assets/data/stars/alias.json (기존 도감 별의 다른 이름 — 한글·영문·HIP/HD·바이어)
   · 처음 검색할 때 한 번만 받습니다(약 5.5MB, gzip 1.3MB). 그 전에는 아무 요청도 없습니다.
   ========================================================================= */
(function () {
  'use strict';
  var BASE = 'assets/data/stars/';
  var GREEK = {
    Alp: ['알파', 'α'], Bet: ['베타', 'β'], Gam: ['감마', 'γ'], Del: ['델타', 'δ'],
    Eps: ['엡실론', 'ε'], Zet: ['제타', 'ζ'], Eta: ['에타', 'η'], The: ['세타', 'θ'],
    Iot: ['이오타', 'ι'], Kap: ['카파', 'κ'], Lam: ['람다', 'λ'], Mu: ['뮤', 'μ'],
    Nu: ['뉴', 'ν'], Xi: ['크시', 'ξ'], Omi: ['오미크론', 'ο'], Pi: ['파이', 'π'],
    Rho: ['로', 'ρ'], Sig: ['시그마', 'σ'], Tau: ['타우', 'τ'], Ups: ['웁실론', 'υ'],
    Phi: ['피', 'φ'], Chi: ['키', 'χ'], Psi: ['프시', 'ψ'], Ome: ['오메가', 'ω']
  };
  /* 이름은 바뀌지 않는 짧은 별칭 — 검색에서 「RR 리라」처럼 자주 쓰는 표기를 받아 줍니다. */
  var VAR_ALIAS = {
    'rrlyr': { hip: 93102, names: ['RR Lyr', 'RR 리라', 'RR Lyrae'] },
    'wlra': { hip: 93102, names: [] },
    'mira': { name: 'Mira', names: ['미라', '오미크론 고래자리'] },
    'algol': { name: 'Algol', names: ['알골', '페르세우스자리 베타'] },
    'delcep': { name: 'Delta Cephei', names: ['델타 케페우스', '세페이드 원형'] },
    'etacar': { name: 'Eta Carinae', names: ['에타 카리나', '용골자리 에타'] }
  };

  var S = {
    state: 0,             // 0 없음, 1 불러오는 중, 2 준비, 3 실패
    meta: null, nums: null, names: null, alias: null,
    aliasIdx: null, nameKeys: null, conIdx: null,
    waiters: [], onReady: null
  };

  function norm(s) {
    return String(s == null ? '' : s).toLowerCase()
      .replace(/[\s\u00a0·・.\-_/()]/g, '').replace(/[′'`]/g, '');
  }

  function fetchJSON(u) {
    return fetch(u).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  }

  function load() {
    if (S.state === 2) return Promise.resolve(true);
    if (S.state === 1) return new Promise(function (ok) { S.waiters.push(ok); });
    if (S.state === 3) return Promise.resolve(false);
    S.state = 1;
    return Promise.all([
      fetchJSON(BASE + 'meta.json').catch(function () { return null; }),
      fetchJSON(BASE + 'names.json').catch(function () { return null; }),
      fetchJSON(BASE + 'alias.json').catch(function () { return null; }),
      fetchJSON(BASE + 'nums.json').catch(function () { return null; })
    ]).then(function (res) {
      S.meta = res[0] || { cons: [] };
      S.names = (res[1] && res[1].rows) || [];
      S.alias = (res[2] && res[2].items) || {};
      S.nums = (res[3] && res[3].rows) || [];
      buildIndexes();
      S.state = S.nums.length ? 2 : 3;
      S.waiters.splice(0).forEach(function (ok) { ok(S.state === 2); });
      if (S.onReady) S.onReady(S.state === 2);
      return S.state === 2;
    }).catch(function () {
      S.state = 3;
      S.waiters.splice(0).forEach(function (ok) { ok(false); });
      return false;
    });
  }

  function buildIndexes() {
    S.namesByHyg = {};
    S.names.forEach(function (r) { S.namesByHyg[r[0]] = { proper: r[1] || '', bf: r[2] || '', ko: r[3] || '' }; });
    /* 이름 있는 별 — 검색 열쇠를 미리 만들어 둡니다. */
    S.nameKeys = S.names.map(function (r) {
      var hyg = r[0], proper = r[1] || '', bf = r[2] || '', ko = r[3] || '';
      var keys = [];
      [proper, bf, ko].forEach(function (v) { if (v) keys.push(norm(v)); });
      var m = String(bf).match(/^\d*\s*([A-Za-z]{3}\d*)\s*([A-Z][a-z]{2})$/);
      var conKo = '';
      if (m) {
        var ci = conIndex(m[2]);
        conKo = ci >= 0 ? conKoName(ci) : '';
        var g = GREEK[m[1].replace(/\d.*/, '')];
        if (conKo) {
          keys.push(norm(conKo + (g ? g[0] : m[1])));
          keys.push(norm(conKo + (g ? g[1] : m[1])));
          keys.push(norm(m[2] + bf.replace(/^\d+/, '')));
          keys.push(norm(bf.replace(/^\d+\s*/, '')));
        }
      }
      return { hyg: hyg, keys: keys, proper: proper, ko: ko, bf: bf };
    });
    /* 기존 도감(b:<id> / e:<id>)의 다른 이름 색인 */
    S.aliasIdx = {};
    Object.keys(S.alias).forEach(function (key) {
      var names = (S.alias[key] && S.alias[key].n) || [];
      names.forEach(function (nm) {
        var k = norm(nm);
        if (!k) return;
        (S.aliasIdx[k] = S.aliasIdx[k] || []).push(key);
      });
    });
  }

  function conIndex(abbr) {
    var cons = (S.meta && S.meta.cons) || [];
    return cons.indexOf(abbr);
  }
  function conKoName(i) {
    var cons = (S.meta && S.meta.cons) || [];
    var abbr = cons[i];
    if (!abbr) return '';
    var A = window.CON_ALIAS && window.CON_ALIAS[abbr];
    return A ? A.ko : abbr;
  }

  function rowToItem(r) {
    var cons = (S.meta && S.meta.cons) || [];
    var hygn = r[0], hip = r[1], hd = r[2], ra = r[3], dec = r[4], mag = r[5], pc = r[6], ci = r[7];
    var abbr = cons[ci] || '';
    var nmRow = S.namesByHyg && S.namesByHyg[hygn];
    var ko = (nmRow && nmRow.ko) || '';
    var en = (nmRow && nmRow.proper) || '';
    var bf = (nmRow && nmRow.bf) || '';
    var id = hip ? ('HIP ' + hip) : (hd ? ('HD ' + hd) : ('HYG ' + hygn));
    var nm = ko || en || bf || (hip ? ('HIP ' + hip) : (hd ? ('HD ' + hd) : ('HYG ' + hygn)));
    var dLy = pc > 0 ? pc * 3.26156 : null;
    var desc = [];
    if (abbr) desc.push((window.CON_ALIAS && CON_ALIAS[abbr] ? CON_ALIAS[abbr].ko : abbr) + ' 방향의 항성');
    desc.push('겉보기 등급 ' + Number(mag).toFixed(2) + '등');
    if (dLy) desc.push('지구에서 약 ' + (dLy >= 1000 ? Math.round(dLy).toLocaleString('en-US') : Math.round(dLy)) + '광년');
    return {
      i: id, k: 's', t: 'star', ko: ko, en: en, nm: nm, ra: ra, dec: dec, m: mag, c: abbr,
      d: dLy ? Math.round(dLy) : null, absm: absMag(mag, pc), hip: hip || null, hd: hd || null,
      hyg: hygn, bf: bf, x: desc.join(', ') + '입니다.'
    };
  }
  S.namesByHyg = null;

  function absMag(m, pc) {
    if (!(pc > 0) || m == null || m > 90) return null;
    return m - 5 * (Math.log10(pc) - 1);
  }

  /* ---------- 검색 ---------- */
  var NUMQ = /^(hip|hd|hyg|h)\s*-?\s*(\d{1,7})$/;
  var PLAIN = /^\d{1,7}$/;

  function search(q, limit) {
    limit = limit || 60;
    if (S.state !== 2) return [];
    var nq = norm(q);
    if (!nq) return [];
    var nums = S.nums, out = [], i;
    /* 1) 카탈로그 번호 — HIP/HD/HYG + 맨숫자 */
    var mm = nq.match(NUMQ), plain = nq.match(PLAIN), col = -1, want = 0;
    if (mm) { col = (mm[1] === 'hip' || mm[1] === 'h') ? 1 : mm[1] === 'hd' ? 2 : 0; want = Number(mm[2]); }
    else if (plain) { col = -2; want = Number(nq); }
    if (col !== -1) {
      for (i = 0; i < nums.length && out.length < limit; i++) {
        var r = nums[i];
        if (col === -2 ? (r[1] === want || r[2] === want || r[0] === want) : r[col] === want) out.push(rowToItem(r));
      }
      if (out.length) return out;
    }
    /* 2) 이름·바이어·한국어 — 미리 만든 열쇠에서 */
    var seen = {};
    var hits = [];
    (S.nameKeys || []).forEach(function (n) {
      for (var k = 0; k < n.keys.length; k++) {
        var key = n.keys[k];
        if (!key) continue;
        var rank = key === nq ? 0 : key.indexOf(nq) === 0 ? 1 : key.indexOf(nq) >= 0 ? 2 : -1;
        if (rank < 0) continue;
        if (seen[n.hyg]) { if (rank < seen[n.hyg]) seen[n.hyg] = rank; return; }
        seen[n.hyg] = rank;
        hits.push({ hyg: n.hyg, rank: rank });
        return;
      }
    });
    if (hits.length) {
      var byHyg = {};
      for (i = 0; i < nums.length; i++) byHyg[nums[i][0]] = nums[i];
      hits.sort(function (a, b) {
        var ra = byHyg[a.hyg], rb = byHyg[b.hyg];
        return a.rank - b.rank || (ra ? ra[5] : 99) - (rb ? rb[5] : 99);
      });
      hits.slice(0, limit).forEach(function (h) { if (byHyg[h.hyg]) out.push(rowToItem(byHyg[h.hyg])); });
      return out;
    }
    /* 3) 별자리 이름 — 그 별자리의 밝은 별 (앞 60개) */
    var con = window.CON_ALIAS ? conMatch(q) : null;
    if (con) {
      var ci = conIndex(con);
      var list = [];
      for (i = 0; i < nums.length && list.length < 400; i++) if (nums[i][7] === ci) list.push(nums[i]);
      list.sort(function (a, b) { return a[5] - b[5]; });
      return list.slice(0, limit).map(rowToItem);
    }
    return out;
  }

  function conMatch(q) {
    var nq = norm(q);
    if (nq.length < 2) return null;
    var hit = null;
    Object.keys(window.CON_ALIAS || {}).some(function (abbr) {
      var A = CON_ALIAS[abbr];
      var all = [A.ko, A.en, abbr].concat(A.a || []);
      for (var i = 0; i < all.length; i++) if (all[i] && norm(all[i]).indexOf(nq) >= 0) { hit = abbr; return true; }
      return false;
    });
    return hit;
  }

  /* 상세 카드용 — id('HIP 123' 등)나 hyg 번호로 한 별을 찾습니다. */
  function find(idOrHyg) {
    if (S.state !== 2) return null;
    var s = String(idOrHyg || '');
    var m = s.match(/^(HIP|HD|HYG)\s*(\d+)$/i);
    var col = m ? (m[1].toUpperCase() === 'HIP' ? 1 : m[1].toUpperCase() === 'HD' ? 2 : 0) : 0;
    var want = m ? Number(m[2]) : Number(s);
    for (var i = 0; i < S.nums.length; i++) if (S.nums[i][col] === want) return rowToItem(S.nums[i]);
    return null;
  }

  /* 기존 도감 카드에 붙일 다른 이름 — b:<id> / e:<id> */
  function aliasesOf(kind, id) {
    var a = S.alias && S.alias[kind + ':' + id];
    return (a && a.n) || [];
  }

  /* 검색어가 기존 도감 별의 다른 이름과 맞으면 [{key:'b:Sirius'}] 를 돌려줍니다. */
  function aliasHits(q) {
    if (!S.aliasIdx) return [];
    var nq = norm(q);
    if (!nq || nq.length < 2) return [];
    return S.aliasIdx[nq] || [];
  }

  function total() { return (S.meta && S.meta.total) || 116006; }
  function indexed() { return (S.meta && S.meta.indexed) || (S.nums ? S.nums.length : 112608); }

  /* v3.122 — 통합 도감용. 11만 6천 별을 **객체로 다 만들지 않고** 숫자 배열 그대로 넘겨
     메모리를 아끼고, 화면에 보이는 별만 itemAt(i) 으로 카드 재료를 만듭니다. */
  function numsRef() { return S.state === 2 ? S.nums : null; }
  function conAbbr(ci) {
    var cons = (S.meta && S.meta.cons) || [];
    return cons[ci] || '';
  }
  function rowToItemLight(r) {
    var hygn = r[0], hip = r[1], hd = r[2], ra = r[3], dec = r[4], mag = r[5], pc = r[6], ci = r[7];
    var abbr = conAbbr(ci);
    var nmRow = S.namesByHyg && S.namesByHyg[hygn];
    var ko = (nmRow && nmRow.ko) || '';
    var en = (nmRow && nmRow.proper) || '';
    var bf = (nmRow && nmRow.bf) || '';
    var id = hip ? ('HIP ' + hip) : (hd ? ('HD ' + hd) : ('HYG ' + hygn));
    return {
      i: id, k: 's', t: 'star', ko: ko, en: en, nm: ko || en || bf || id,
      ra: ra, dec: dec, m: mag, c: abbr,
      d: pc > 0 ? Math.round(pc * 3.26156) : null,
      hip: hip || null, hd: hd || null, hyg: hygn, bf: bf, light: true
    };
  }
  function itemAt(i) {
    if (S.state !== 2 || !S.nums) return null;
    var r = S.nums[i];
    return r ? rowToItemLight(r) : null;
  }
  function labelAt(i) {
    var it = itemAt(i);
    return it ? it.nm : ('HYG ' + i);
  }

  window.StarIndex = {
    load: load,
    get ready() { return S.state === 2; },
    get loading() { return S.state === 1; },
    total: total,
    indexed: indexed,
    dupCount: function () { return (S.meta && ((S.meta.duplicatesBuilt || 0) + (S.meta.duplicatesExtended || 0))) || 0; },
    search: search,
    conMatch: conMatch,
    find: find,
    numsRef: numsRef,
    itemAt: itemAt,
    labelAt: labelAt,
    conAbbr: conAbbr,
    aliasesOf: aliasesOf,
    aliasHits: aliasHits,
    norm: norm,
    absMag: absMag,
    onReady: function (fn) { S.onReady = fn; }
  };
})();
