/* =========================================================================
   kr-map.js — 🗺️ 전국 지역별 관측 지수 지도 (v3.143 → v3.144)

   남현님 요청 「그 지역별로 관측 지수 어떤지 지도 만들어줘」.

   · 지도는 **직접 그립니다** — 바깥 지도 타일(카카오·구글)을 부르지 않습니다.
     시·도 윤곽은 kr-map-data.js 의 (경도, 위도) 좌표를 화면에서 메르카토르로 투영한
     SVG 입니다. 그래서 레드라이트 모드·오프라인 PWA·단일 파일판에서도 똑같이 보입니다.
   · 두 층 — ① 시·도 17(대표 도시 좌표) ② 관측 명소 34곳(D.sites 좌표). 「함께 보기」도 있습니다.
   · 색은 앱의 다른 화면(밤하늘 달력·D-Day·명소 카드)과 **같은 네 단계**입니다
       80+ 최상(청록) · 60~79 양호(하늘) · 40~59 보통(호박) · ~39 어려움(회청)
     점수는 app.js 의 nightScoreAt() 하나에서 나옵니다(달·Bortle·어두운 시간·구름·강수).
   · 날씨는 Open-Meteo 를 **한 번에 묶어서**(위·경도 쉼표 목록) 받습니다 — 17곳 1회,
     34곳 1회. 이미 받아 둔 지점은 SkyWeather 캐시가 그대로 쓰므로 요청이 늘지 않습니다.
     예보를 못 받으면 **맑은 하늘로 셈한 값**이라고 카드에 그대로 적습니다(가짜 예보 없음).
   · 점을 누르면 지도 아래 카드에 지역·점수·구름·강수·달·Bortle 이 뜨고,
     「이 지역으로 관측지 변경」을 누르면 앱 전체(오늘 밤·지도·라이브·달력)가 그 지역으로 바뀝니다.
   · v3.144 — 「오늘 밤 / 내일 밤」을 지도 안에서 바로 바꿔 봅니다(앱의 날짜는 건드리지 않습니다).
     밤마다 예보·점수를 따로 담아 두어(byDate) 오갈 때 다시 받지 않고, 지도 위에는
     「가장 맑은 곳」 세 곳을 칩으로 먼저 보여 줍니다 — 지도를 읽지 않아도 한눈에.
   ========================================================================= */
window.KrMap = (function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------------------------------------------------------------- 17 시·도
     좌표는 대표 도시(도청·시청)입니다. Bortle 은 regions-kr.js 의 그 시·군 값과 같습니다.
     lx·ly·anc — 지도 이름표를 점에서 얼마나 띄울지(작은 화면에서 겹치지 않게 손으로 맞춤).
     v3.144 — 세종은 충남·충북·대전 점에 둘러싸여 이름표가 충남 점을 2px 덮었습니다(390 실측).
       그래서 이름표만 점 아래로 내렸습니다(ly 3 → 13) — 점 하나도 옮기지 않고 겹침만 없앴습니다. */
  var REGIONS = [
    { id: 'seoul',   code: '11', name: '서울', city: '서울',      lat: 37.5665, lon: 126.9780, bortle: 8, lx: 0,   ly: -13, anc: 'middle' },
    { id: 'incheon', code: '23', name: '인천', city: '인천',      lat: 37.4563, lon: 126.7052, bortle: 7, lx: -11, ly: 3,   anc: 'end' },
    { id: 'gyeonggi', code: '31', name: '경기', city: '수원',     lat: 37.2858, lon: 127.0100, bortle: 7, lx: 11,  ly: 6,   anc: 'start' },
    { id: 'gangwon', code: '32', name: '강원', city: '춘천',      lat: 37.8747, lon: 127.7342, bortle: 6, lx: 11,  ly: -2,  anc: 'start' },
    { id: 'chungbuk', code: '33', name: '충북', city: '청주',     lat: 36.6372, lon: 127.4897, bortle: 7, lx: 11,  ly: 2,   anc: 'start' },
    { id: 'chungnam', code: '34', name: '충남', city: '홍성',     lat: 36.5994, lon: 126.6628, bortle: 5, lx: -11, ly: 2,   anc: 'end' },
    { id: 'sejong',  code: '29', name: '세종', city: '세종',      lat: 36.4800, lon: 127.2890, bortle: 6, lx: -13, ly: 13,  anc: 'end' },
    { id: 'daejeon', code: '25', name: '대전', city: '대전',      lat: 36.3504, lon: 127.3845, bortle: 7, lx: 11,  ly: 8,   anc: 'start' },
    { id: 'jeonbuk', code: '35', name: '전북', city: '전주',      lat: 35.8239, lon: 127.1475, bortle: 6, lx: -11, ly: 2,   anc: 'end' },
    { id: 'gwangju', code: '24', name: '광주', city: '광주',      lat: 35.1500, lon: 126.9200, bortle: 6, lx: -11, ly: 2,   anc: 'end' },
    { id: 'jeonnam', code: '36', name: '전남', city: '무안',      lat: 34.9564, lon: 126.4404, bortle: 4, lx: -11, ly: 6,   anc: 'end' },
    { id: 'gyeongbuk', code: '37', name: '경북', city: '안동',    lat: 36.5656, lon: 128.7250, bortle: 5, lx: 11,  ly: 2,   anc: 'start' },
    { id: 'daegu',   code: '22', name: '대구', city: '대구',      lat: 35.8714, lon: 128.6014, bortle: 7, lx: -11, ly: -2,  anc: 'end' },
    { id: 'gyeongnam', code: '38', name: '경남', city: '창원',    lat: 35.2281, lon: 128.6811, bortle: 7, lx: -9,  ly: 18,  anc: 'end' },
    { id: 'busan',   code: '21', name: '부산', city: '부산',      lat: 35.1796, lon: 129.0756, bortle: 7, lx: 12,  ly: 1,   anc: 'start' },
    { id: 'ulsan',   code: '26', name: '울산', city: '울산',      lat: 35.5384, lon: 129.3114, bortle: 6, lx: 11,  ly: -4,  anc: 'start' },
    { id: 'jeju',    code: '39', name: '제주', city: '제주',      lat: 33.5097, lon: 126.5219, bortle: 6, lx: 0,   ly: 15,  anc: 'middle' }
  ];

  /* 지도 틀 — 위도는 메르카토르, 경도는 선형. W/H 는 SVG viewBox 단위(화면 폭에 맞춰 늘어남). */
  var LON0 = 124.35, LON1 = 131.15, LAT0 = 33.00, LAT1 = 38.85;
  var W = 360;
  function merc(lat) { return Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)); }
  var H = W * (merc(LAT1) - merc(LAT0)) / ((LON1 - LON0) * Math.PI / 180);
  var MY0 = merc(LAT0), MY1 = merc(LAT1);
  function proj(lon, lat) {
    return {
      x: (lon - LON0) / (LON1 - LON0) * W,
      y: (MY1 - merc(lat)) / (MY1 - MY0) * H
    };
  }
  /* 독도 — 자료(2013 시·도 경계)에 너무 작아 빠져 있어 지도 오른쪽 위에 점으로 따로 표시합니다. */
  var DOKDO = { lon: 131.8667, lat: 37.2425, x: W - 15, y: 26 };

  var TIERS = [
    { key: 't4', min: 80, name: '최상' },
    { key: 't3', min: 60, name: '양호' },
    { key: 't2', min: 40, name: '보통' },
    { key: 't1', min: 0, name: '어려움' }
  ];
  function tierOf(score) {
    for (var i = 0; i < TIERS.length; i++) if (score >= TIERS[i].min) return TIERS[i];
    return TIERS[TIERS.length - 1];
  }

  var S = {
    built: false, layer: 'region', sel: null,
    night: 0,          // 0 = 앱이 고른 밤 · 1 = 그 다음 밤 (v3.144 「오늘 밤/내일 밤」)
    byDate: {},        // 날짜별 { regSnaps, siteSnaps, regScores, siteScores, loading, failed }
    boxes: {}          // data-kr → 이름표 상자(검증용)
  };

  function D() { return window.SKY_DATA || { sites: [] }; }
  function OB() { return window.OneulBam; }
  function isRed() { return document.body.classList.contains('red'); }
  function esc(x) {
    return String(x == null ? '' : x).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nf(v, n) {
    if (v == null || !isFinite(v)) return '—';
    return (Math.round(v * Math.pow(10, n)) / Math.pow(10, n)).toFixed(n);
  }
  function todayKST() {
    var d = new Date(Date.now() + 9 * 3600000);
    return d.toISOString().slice(0, 10);
  }
  function dateStr() {
    var st = OB() && OB().state;
    return (st && st.dateStr) || todayKST();
  }
  function addDays(ds, n) {
    var p = String(ds).split('-').map(Number);
    var d = new Date(Date.UTC(p[0], p[1] - 1, p[2]));
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }
  function nightLabel(ds) {
    if (!ds) return '오늘 밤';
    var t = todayKST();
    if (ds === t) return '오늘 밤';
    if (ds === addDays(t, 1)) return '내일 밤';
    var p = ds.split('-').map(Number);
    return p[1] + '월 ' + p[2] + '일 밤';
  }
  /* 앱의 「오늘 밤」이 고른 날(baseDate)에서 S.night 만큼 뒤의 밤이 지도에 그려집니다.
     앱의 날짜(dateStr)는 건드리지 않습니다 — 지도는 「내일 밤 어디가 맑은지」만 미리 보는 창입니다. */
  function baseDate() { return dateStr(); }
  function nightDate() { return addDays(baseDate(), S.night); }
  function slot(ds) {
    var sl = S.byDate[ds];
    if (!sl) sl = S.byDate[ds] = { regSnaps: null, siteSnaps: null, regScores: null, siteScores: null, loading: false, failed: false };
    return sl;
  }
  function cur() { return slot(nightDate()); }
  function visible() {
    var box = $('#krMapPanel');
    if (!box) return false;
    if (box.offsetParent === null) return false;
    if (window.__VIEWS_MODE__) {
      var sec = box.closest('section[data-view]');
      if (sec && !sec.classList.contains('is-active')) return false;
    }
    return true;
  }

  /* ------------------------------------------------------------ 지도 뼈대 (한 번만) */
  function build() {
    var svg = $('#krMap');
    if (!svg || S.built) return;
    var Geo = window.KR_MAP || { provinces: [] };
    var out = [];
    /* 배경 — 바다 */
    out.push('<rect class="krmap-sea" x="0" y="0" width="' + W + '" height="' + nf(H, 1) + '"/>');
    /* 시·도 윤곽 */
    Geo.provinces.forEach(function (p) {
      var d = p.polys.map(function (ring) {
        return ring.map(function (pt, i) {
          var q = proj(pt[0], pt[1]);
          return (i ? 'L' : 'M') + nf(q.x, 1) + ' ' + nf(q.y, 1);
        }).join(' ') + 'Z';
      }).join(' ');
      out.push('<path class="kr-prov" data-krprov="' + p.code + '" d="' + d + '"/>');
    });
    /* 독도 — 점 + 이름표(자료에 없는 섬이라 따로) */
    out.push('<g class="kr-dokdo"><circle cx="' + DOKDO.x + '" cy="' + DOKDO.y + '" r="1.8"/>' +
      '<text x="' + (DOKDO.x - 5) + '" y="' + (DOKDO.y + 6) + '" text-anchor="end">독도</text></g>');
    /* 점(지역·명소) — render 가 채웁니다 */
    out.push('<g class="kr-sites" id="krMapSites"></g>');
    out.push('<g class="kr-regions" id="krMapRegions"></g>');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + nf(H, 1));
    svg.innerHTML = out.join('');

    /* 지역 마커 (한 번 만들고 색·숫자만 바꿉니다) */
    var rg = $('#krMapRegions');
    rg.innerHTML = REGIONS.map(function (r) {
      var q = proj(r.lon, r.lat);
      return '<g class="kr-pt kr-reg" data-kr="r:' + r.code + '" tabindex="0" role="button" ' +
        'aria-label="' + esc(r.name + ' ' + r.city) + '">' +
        '<circle class="kr-halo" cx="' + nf(q.x, 1) + '" cy="' + nf(q.y, 1) + '" r="12"/>' +
        '<circle class="kr-dot" cx="' + nf(q.x, 1) + '" cy="' + nf(q.y, 1) + '" r="8"/>' +
        '<text class="kr-num" x="' + nf(q.x, 1) + '" y="' + nf(q.y + 3.2, 1) + '" text-anchor="middle">–</text>' +
        '<text class="kr-name" x="' + nf(q.x + r.lx, 1) + '" y="' + nf(q.y + r.ly, 1) + '" ' +
        'text-anchor="' + r.anc + '">' + esc(r.name) + '</text>' +
        '</g>';
    }).join('');

    /* 명소 마커 */
    var sg = $('#krMapSites');
    sg.innerHTML = D().sites.map(function (s, i) {
      var q = proj(s.lon, s.lat);
      return '<g class="kr-pt kr-site" data-kr="s:' + i + '" tabindex="0" role="button" ' +
        'aria-label="' + esc(s.name) + '">' +
        '<circle class="kr-halo" cx="' + nf(q.x, 1) + '" cy="' + nf(q.y, 1) + '" r="7"/>' +
        '<circle class="kr-dot" cx="' + nf(q.x, 1) + '" cy="' + nf(q.y, 1) + '" r="3.1"/>' +
        '</g>';
    }).join('');

    svg.addEventListener('click', onPick);
    svg.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        var g = e.target.closest && e.target.closest('[data-kr]');
        if (g) { e.preventDefault(); pick(g.getAttribute('data-kr')); }
      }
    });
    S.built = true;
  }

  function onPick(e) {
    var g = e.target.closest && e.target.closest('[data-kr]');
    if (g) { pick(g.getAttribute('data-kr')); return; }
    var pv = e.target.closest && e.target.closest('[data-krprov]');
    if (pv) pick('r:' + pv.getAttribute('data-krprov'));
  }

  function pick(key) {
    S.sel = key;
    paintSelection();
    paintCard();
    paintTop();      /* v3.144 — 「가장 맑은 곳」 칩에도 지금 고른 곳 표시(is-sel) */
  }

  /* ------------------------------------------------------------ 점수·날씨 */
  function ensure() {
    if (!window.SkyWeather || !SkyWeather.fetchMany) return;
    /* 첫 화면(오늘 밤)에서는 51곳 예보를 미리 받지 않습니다 — 지도가 보일 때만 받습니다.
       (화면을 열 때 app.js 의 parallax:view 가 다시 부르고, 날짜를 바꾸면 renderAll 이 부릅니다) */
    if (!visible()) return;
    var ds = nightDate(), sl = slot(ds);
    paintNights();
    if (sl.regSnaps && sl.siteSnaps) { compute(); paint(); return; }   // 이미 받은 밤 — 다시 묻지 않습니다
    if (sl.loading) { compute(); paint(); return; }
    sl.loading = true;
    sl.failed = false;
    /* 예보를 기다리지 않고 달·Bortle 기준으로 먼저 칠합니다(값이 0 으로 비어 보이지 않게). */
    compute();
    paint();
    var regions = REGIONS.map(function (r) { return { lat: r.lat, lon: r.lon }; });
    var sites = D().sites.map(function (s) { return { lat: s.lat, lon: s.lon }; });
    /* 17곳 1회 + 34곳 1회 — 묶어 보내고, 이미 받아 둔 지점은 캐시에서 바로 씁니다.
       v3.144 — 밤(날짜)마다 따로 담습니다. 「내일 밤」을 눌렀을 때만 그 날짜를 더 받습니다. */
    SkyWeather.fetchMany(regions, ds, function (out) {
      sl.regSnaps = out || [];
      afterFetch(ds);
    });
    SkyWeather.fetchMany(sites, ds, function (out) {
      sl.siteSnaps = out || [];
      afterFetch(ds);
    });
  }
  function afterFetch(ds) {
    var sl = slot(ds);
    var got = ((sl.regSnaps || []).filter(function (x) { return x && x.status === 'ok'; }).length) +
              ((sl.siteSnaps || []).filter(function (x) { return x && x.status === 'ok'; }).length);
    sl.failed = !got;
    sl.loading = !(sl.regSnaps && sl.siteSnaps);
    if (ds !== nightDate()) return;      /* 그 사이 다른 밤으로 넘어갔으면 그 밤이 그려질 때 씁니다 */
    compute();
    paint();
  }

  function compute() {
    var ob = OB();
    if (!ob || !ob.nightScoreAt) return;
    var ds = nightDate(), sl = slot(ds);
    sl.regScores = REGIONS.map(function (r) {
      try { return ob.nightScoreAt(r.lat, r.lon, r.bortle, ds); } catch (e) { return null; }
    });
    sl.siteScores = D().sites.map(function (s) {
      try { return ob.nightScoreAt(s.lat, s.lon, Number(s.bortle) || 6, ds); } catch (e) { return null; }
    });
  }

  function regionScore(code) {
    var sc = cur().regScores;
    for (var i = 0; i < REGIONS.length; i++) if (REGIONS[i].code === code) return sc ? sc[i] : null;
    return null;
  }
  function siteScore(i) { var sc = cur().siteScores; return sc ? sc[i] : null; }

  /* ------------------------------------------------------------ 오늘 밤 / 내일 밤 */
  function paintNights() {
    var box = $('#krMapNights');
    if (!box) return;
    var base = baseDate(), t = todayKST();
    var lbl = (base === t) ? ['오늘 밤', '내일 밤'] : [nightLabel(base), nightLabel(addDays(base, 1))];
    $$('#krMapNights [data-kr-night]').forEach(function (b) {
      var i = Number(b.getAttribute('data-kr-night')) || 0;
      var on = i === S.night;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
      b.textContent = lbl[i];
    });
    box.setAttribute('aria-label', '지도에서 볼 밤 — ' + lbl[0] + ' / ' + lbl[1]);
  }
  function setNight(n) {
    n = n ? 1 : 0;
    if (n === S.night) return;
    S.night = n;
    paintNights();
    compute();       /* 아직 안 받은 밤이면 달·Bortle 로 먼저 칠합니다 */
    paint();
    ensure();        /* 그 밤 예보는 그때 받습니다 */
  }

  /* ------------------------------------------------------------ 그리기 */
  function paint() {
    build();
    paintNights();
    paintProvince();
    paintMarkers();
    paintSelection();
    paintCard();
    paintList();
    paintTop();
    paintHead();
  }

  function paintHead() {
    var note = $('#krMapNote');
    if (!note) return;
    var sl = cur();
    var scored = (sl.regScores || []).filter(Boolean);
    var good = scored.filter(function (s) { return s.score >= 60; }).length;
    var when = nightLabel(nightDate());
    if (sl.loading && !sl.regSnaps) { note.textContent = when + ' · 구름 예보를 받는 중…'; return; }
    if (!scored.length) { note.textContent = when + ' · 계산 중…'; return; }
    var best = scored.slice().sort(function (a, b) { return b.score - a.score; })[0];
    note.innerHTML = when + ' · <b>' + good + '/' + scored.length + '</b>곳 관측 좋음' +
      (sl.failed ? '' : ' · 최고 <b>' + esc(nameOfBest(sl, best)) + ' ' + best.score + '점</b>');
    note.title = sl.failed
      ? '구름 예보를 받지 못했습니다 — 달과 Bortle(광공해)만으로 셈한 값입니다.'
      : '관측 지수는 달·Bortle·어두운 시간·구름·강수를 함께 세는 0~100 점입니다(60점 이상 「관측 좋음」).';
  }
  function nameOfBest(sl, sc) {
    var i = (sl.regScores || []).indexOf(sc);
    var r = REGIONS[i];
    /* 「부산 부산」처럼 이름과 대표 도시가 같으면 한 번만 적습니다. */
    return r ? (r.name === r.city ? r.name : r.name + ' ' + r.city) : '';
  }

  /* ------------------------------------------------------------ 가장 맑은 곳 TOP 3 (v3.144)
     지도를 읽지 않아도 「오늘 밤 어디가 맑은지」가 한눈에 보이게, 점수 높은 시·도 세 곳을
     칩으로 먼저 보여 줍니다. 칩을 누르면 그 지역이 골라지고 카드가 열립니다. */
  function paintTop() {
    var box = $('#krMapTop');
    if (!box) return;
    var sl = cur();
    var arr = (sl.regScores || []).map(function (sc, i) { return { sc: sc, i: i }; })
      .filter(function (x) { return x.sc; })
      .sort(function (a, b) { return b.sc.score - a.sc.score; })
      .slice(0, 3);
    if (!arr.length || (sl.loading && !sl.regSnaps)) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    box.innerHTML = '<span class="krmap-top-lb">가장 맑은 곳</span>' + arr.map(function (x) {
      var r = REGIONS[x.i], t = tierOf(x.sc.score);
      return '<button type="button" class="kr-top' + (S.sel === 'r:' + r.code ? ' is-sel' : '') + '"' +
        ' data-krtop="r:' + r.code + '" aria-label="' + esc(r.name + (r.city && r.city !== r.name ? ' ' + r.city : '') +
          ' — 관측 지수 ' + x.sc.score + '점, 지도에서 보기') + '">' +
        '<span class="kr-top-name">' + esc(r.name) + '</span>' +
        '<span class="krl-score kr-' + t.key + '">' + x.sc.score + '</span></button>';
    }).join('');
    $$('#krMapTop [data-krtop]').forEach(function (b) {
      b.addEventListener('click', function () { pick(b.getAttribute('data-krtop')); scrollCard(); });
    });
  }

  function paintProvince() {
    $$('#krMap .kr-prov').forEach(function (p) {
      var sc = regionScore(p.getAttribute('data-krprov'));
      var t = sc ? tierOf(sc.score).key : 't0';
      p.setAttribute('class', 'kr-prov ' + (sc ? 'kr-' + t : 'kr-t0'));
      p.setAttribute('data-tier', t);
      if (sc) {
        var r = REGIONS.filter(function (x) { return x.code === p.getAttribute('data-krprov'); })[0];
        p.setAttribute('aria-label', (r ? r.name + ' ' + r.city + ' — ' : '') + '관측 지수 ' + sc.score + '점(' + sc.tierName + ')');
      }
    });
  }

  function paintMarkers() {
    var showRegion = S.layer !== 'site';
    var showSite = S.layer !== 'region';
    var rg = $('#krMapRegions'), sg = $('#krMapSites');
    if (rg) rg.style.display = showRegion ? '' : 'none';
    if (sg) sg.style.display = showSite ? '' : 'none';
    REGIONS.forEach(function (r, i) {
      var g = $('#krMap [data-kr="r:' + r.code + '"]');
      if (!g) return;
      var sc = cur().regScores ? cur().regScores[i] : null;
      g.setAttribute('class', 'kr-pt kr-reg ' + (sc ? 'kr-' + tierOf(sc.score).key : 'kr-t0'));
      var num = g.querySelector('.kr-num');
      if (num) num.textContent = sc ? String(sc.score) : '–';
      g.setAttribute('aria-label', r.name + ' ' + r.city + (sc ? ' — 관측 지수 ' + sc.score + '점(' + sc.tierName + ')' : ''));
    });
    D().sites.forEach(function (s, i) {
      var g = $('#krMap [data-kr="s:' + i + '"]');
      if (!g) return;
      var sc = cur().siteScores ? cur().siteScores[i] : null;
      g.setAttribute('class', 'kr-pt kr-site ' + (sc ? 'kr-' + tierOf(sc.score).key : 'kr-t0'));
      g.setAttribute('aria-label', s.name + (sc ? ' — 관측 지수 ' + sc.score + '점(' + sc.tierName + ')' : ''));
    });
  }

  function paintSelection() {
    $$('#krMap .kr-pt').forEach(function (g) { g.classList.toggle('is-sel', g.getAttribute('data-kr') === S.sel); });
    $$('#krMap .kr-prov').forEach(function (p) {
      var on = S.sel && S.sel.indexOf('r:') === 0 && S.sel.slice(2) === p.getAttribute('data-krprov');
      p.classList.toggle('is-sel', !!on);
    });
  }

  function currentEntry() {
    if (!S.sel) return null;
    var kind = S.sel.slice(0, 1), key = S.sel.slice(2);
    if (kind === 'r') {
      var i = REGIONS.map(function (r) { return r.code; }).indexOf(key);
      if (i < 0) return null;
      var r = REGIONS[i];
      return { kind: 'region', name: r.name, sub: r.city, lat: r.lat, lon: r.lon, bortle: r.bortle,
        score: cur().regScores ? cur().regScores[i] : null, region: r };
    }
    var si = Number(key);
    var s = D().sites[si];
    if (!s) return null;
    return { kind: 'site', name: s.name, sub: s.region, lat: s.lat, lon: s.lon, bortle: Number(s.bortle) || 6,
      score: cur().siteScores ? cur().siteScores[si] : null, site: s };
  }

  function paintCard() {
    var box = $('#krMapCard');
    if (!box) return;
    var e = currentEntry();
    if (!e) {
      /* 아직 고르지 않았으면 「가장 좋은 곳」을 안내만 합니다(카드는 비우지 않고 안내문). */
      box.className = 'krmap-card is-hint';
      box.innerHTML = '<p class="krc-hint">지역이나 명소를 누르면 <b>' + esc(nightLabel(nightDate())) +
        ' 관측 지수·구름·달</b>이 여기 나오고, 그 지역으로 관측지를 바꿀 수 있어요.</p>';
      return;
    }
    var sc = e.score;
    var t = sc ? tierOf(sc.score) : null;
    box.className = 'krmap-card is-on' + (isRed() ? ' is-red' : '');
    var rows = [];
    function row(k, v, title) {
      rows.push('<div class="krc-row"' + (title ? ' title="' + esc(title) + '"' : '') + '><span>' + k + '</span><b>' + v + '</b></div>');
    }
    if (sc) {
      row('관측 지수', '<span class="score-tier ' + t.key + '">' + sc.score + '점 · ' + sc.tierName + '</span>',
        PARSEBasisLong(sc, (e.kind === 'region' ? e.name + ' ' + e.sub : e.name) + ' · ' + nightLabel(nightDate())));
      /* v3.143 — 예보를 아예 받지 못한 판이면(오프라인 등) 「확인 중」이 아니라 「예보 없음」으로
         정직하게 적습니다(가짜 예보 금지). */
      const wxa = (sc.wxa !== 'ok' && cur().failed) ? 'none' : sc.wxa;
      row('구름', wxa === 'ok' ? Math.round(sc.cloud) + '%' : (wxa === 'none' ? '예보 없음' : '확인 중'),
        '그 밤(어두운 시간) 평균 구름 — Open-Meteo 예보');
      if (sc.rain) {
        var mm = Number(sc.rain.mm) || 0, prob = sc.rain.prob;
        row('강수', (prob == null ? '' : Math.round(prob) + '% · ') + (mm > 0 ? nf(mm, 1) + 'mm' : '없음'),
          '그 밤 강수확률 평균 · 강수량 합계');
      } else row('강수', '—', '예보를 받지 못했습니다');
      if (sc.illum != null) {
        row('달', Math.round(sc.illum * 100) + '%' + (sc.moonlessH != null
          ? ' · ' + (sc.moonlessH >= sc.darkH - 0.34 ? '밤새 떠 있음'
            : sc.moonlessH <= 0.34 ? '달 없는 시간 거의 없음'
              : '달 없는 ' + Math.round(sc.moonlessH * 10) / 10 + '시간')
          : ''), '22:00 기준 달 조명률 · 그 밤 달이 지평선 아래에 있던 시간');
      }
      row('Bortle', String(sc.bortle), '광공해 등급(1=가장 어두움, 9=도심) — 추정값');
      if (wxa !== 'ok') {
        rows.push('<p class="krc-warn">☁️ 이 지역 구름 예보를 받지 못해 <b>맑은 하늘로 셈한 값</b>입니다(달·Bortle 기준).</p>');
      }
    } else {
      row('관측 지수', '계산 중…', '');
    }
    box.innerHTML =
      '<div class="krc-head">' +
        '<div class="krc-title"><b>' + esc(e.name) + '</b>' + (e.sub ? '<span>' + esc(e.sub) + '</span>' : '') +
          '<span class="krc-kind">' + (e.kind === 'region' ? '시·도' : '관측 명소') + '</span></div>' +
        '<button type="button" class="krc-x" id="krMapCardX" aria-label="카드 닫기">✕</button>' +
      '</div>' +
      '<div class="krc-grid">' + rows.join('') + '</div>' +
      '<div class="krc-actions">' +
        '<button type="button" class="btn btn-sm btn-primary" id="krMapGo">📍 이 ' + (e.kind === 'region' ? '지역' : '명소') + '으로 관측지 변경</button>' +
        (e.kind === 'site' && e.site.siteUrl
          ? '<a class="mini-btn" href="' + esc(e.site.siteUrl) + '" target="_blank" rel="noopener noreferrer">공식 안내 ↗</a>' : '') +
      '</div>';
    var go = $('#krMapGo');
    if (go) go.addEventListener('click', function () { applyHere(e); });
    var x = $('#krMapCardX');
    if (x) x.addEventListener('click', function () { S.sel = null; paintSelection(); paintCard(); });
  }
  function PARSEBasisLong(sc, label) {
    try { return OB().scoreBasisLong(sc, label); } catch (e) { return ''; }
  }

  function applyHere(e) {
    var ob = OB();
    if (!ob || !ob.setSite) return;
    var site;
    if (e.kind === 'region') {
      site = { name: e.name + ' ' + e.sub, lat: e.lat, lon: e.lon, bortle: e.bortle };
    } else {
      var s = e.site;
      site = { name: s.name, lat: s.lat, lon: s.lon, bortle: Number(s.bortle) || 6 };
    }
    ob.setSite(site, (e.kind === 'region' ? e.name + ' ' + e.sub : e.name) + ' 기준으로 계산합니다.');
    /* 앱의 다른 화면이 새 관측지로 다시 그려진 뒤, 지도 카드도 같은 값으로 */
    setTimeout(function () { ensure(); }, 60);
  }

  function paintList() {
    var box = $('#krMapList');
    if (!box) return;
    if (S.layer === 'site') {
      var rows = D().sites.map(function (s, i) { return { s: s, i: i, sc: cur().siteScores ? cur().siteScores[i] : null }; })
        .sort(function (a, b) { return ((b.sc && b.sc.score) || -1) - ((a.sc && a.sc.score) || -1); });
      box.innerHTML = '<p class="krl-head">관측 명소 34곳 — ' + esc(nightLabel(nightDate())) + ' 높은 순</p>' +
        '<div class="krl-grid">' + rows.map(function (r) {
          var t = r.sc ? tierOf(r.sc.score) : null;
          return '<button type="button" class="krl-item' + (S.sel === 's:' + r.i ? ' is-sel' : '') + '" data-krl="s:' + r.i + '">' +
            '<span class="krl-name">' + esc(r.s.name) + '</span>' +
            '<span class="krl-score ' + (t ? 'kr-' + t.key : 'kr-t0') + '">' + (r.sc ? r.sc.score : '–') + '</span>' +
            '</button>';
        }).join('') + '</div>';
    } else {
      var rws = REGIONS.map(function (r, i) { return { r: r, sc: cur().regScores ? cur().regScores[i] : null }; })
        .sort(function (a, b) { return ((b.sc && b.sc.score) || -1) - ((a.sc && a.sc.score) || -1); });
      box.innerHTML = '<p class="krl-head">시·도 17 — ' + esc(nightLabel(nightDate())) + ' 높은 순 <small>눌러도 지도에서 골라집니다</small></p>' +
        '<div class="krl-grid is-region">' + rws.map(function (x) {
          var t = x.sc ? tierOf(x.sc.score) : null;
          return '<button type="button" class="krl-item' + (S.sel === 'r:' + x.r.code ? ' is-sel' : '') + '" data-krl="r:' + x.r.code + '">' +
            '<span class="krl-name">' + esc(x.r.name) + ' <em>' + esc(x.r.city) + '</em></span>' +
            '<span class="krl-score ' + (t ? 'kr-' + t.key : 'kr-t0') + '">' + (x.sc ? x.sc.score : '–') + '</span>' +
            '</button>';
        }).join('') + '</div>';
    }
    $$('#krMapList [data-krl]').forEach(function (b) {
      b.addEventListener('click', function () { pick(b.getAttribute('data-krl')); scrollCard(); });
    });
  }
  function scrollCard() {
    var c = $('#krMapCard');
    if (c && c.scrollIntoView) { try { c.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) { } }
  }

  function legend() {
    var box = $('#krMapLegend');
    if (!box) return;
    box.innerHTML = TIERS.slice().reverse().map(function (t) {
      var label = t.key === 't4' ? '80+ 최상' : t.key === 't3' ? '60~79 양호' : t.key === 't2' ? '40~59 보통' : '~39 어려움';
      return '<span class="krl-key kr-' + t.key + '"><i></i>' + label + '</span>';
    }).join('') + '<span class="krl-key is-none kr-t0"><i></i>정보 없음</span>';
  }

  /* ------------------------------------------------------------ 밖에서 부르는 것 */
  function setLayer(name) {
    S.layer = (name === 'site' || name === 'both') ? name : 'region';
    $$('#krMapLayers [data-kr-layer]').forEach(function (b) {
      var on = b.getAttribute('data-kr-layer') === S.layer;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
    });
    paintMarkers();
    paintList();
    if (S.sel && S.sel.indexOf('s:') === 0 && S.layer === 'region') { S.sel = null; paintSelection(); paintCard(); }
    if (S.sel && S.sel.indexOf('r:') === 0 && S.layer === 'site') { S.sel = null; paintSelection(); paintCard(); }
  }

  function init() {
    build();
    legend();
    $$('#krMapLayers [data-kr-layer]').forEach(function (b) {
      b.addEventListener('click', function () { setLayer(b.getAttribute('data-kr-layer')); });
    });
    $$('#krMapNights [data-kr-night]').forEach(function (b) {
      b.addEventListener('click', function () { setNight(Number(b.getAttribute('data-kr-night')) || 0); });
    });
    setLayer(S.layer);
    paintNights();
    /* views.js 가 화면을 정리한 뒤(같은 틱 다음)에 지금 보이는지 보고 받습니다. */
    setTimeout(function () { try { ensure(); paint(); } catch (e) { } }, 60);
    paint();
    /* 레드라이트가 바뀌면 카드 색 클래스도 */
    var red = $('#btnRed');
    if (red && !red.dataset.krmap) {
      red.dataset.krmap = '1';
      red.addEventListener('click', function () { setTimeout(function () { paintCard(); }, 0); });
    }
  }

  function state() {
    var ds = nightDate(), sl = cur();
    /* date 는 「지도가 실제로 예보를 받아 그린 밤」입니다 — 지도가 안 보이면(오늘 밤 화면)
       비어 있고, 그래서 아직 예보를 받지 않았다는 것을 검사가 알 수 있습니다. */
    var drawn = sl.regSnaps && sl.siteSnaps;
    return {
      date: drawn ? ds : '', night: S.night, nightDate: ds, baseDate: baseDate(),
      nightLabel: nightLabel(ds), layer: S.layer, sel: S.sel, loading: sl.loading, failed: sl.failed,
      regions: REGIONS.length, sites: D().sites.length,
      scored: (sl.regScores || []).filter(Boolean).length,
      siteScored: (sl.siteScores || []).filter(Boolean).length,
      top: (function () {
        var arr = (sl.regScores || []).map(function (sc, i) { return { sc: sc, i: i }; })
          .filter(function (x) { return x.sc; })
          .sort(function (a, b) { return b.sc.score - a.sc.score; }).slice(0, 3);
        return arr.map(function (x) { return { name: REGIONS[x.i].name, code: REGIONS[x.i].code, score: x.sc.score }; });
      })(),
      regionScores: REGIONS.map(function (r, i) {
        var sc = sl.regScores && sl.regScores[i];
        return { code: r.code, name: r.name, city: r.city, score: sc ? sc.score : null,
          tier: sc ? tierOf(sc.score).key : null, tierName: sc ? sc.tierName : null,
          cloud: sc ? sc.cloud : null, rain: sc ? sc.rain : null, wxa: sc ? sc.wxa : null,
          moonlessH: sc ? sc.moonlessH : null, bortle: r.bortle };
      }),
      siteScores: D().sites.map(function (s, i) {
        var sc = sl.siteScores && sl.siteScores[i];
        return { name: s.name, score: sc ? sc.score : null, tier: sc ? tierOf(sc.score).key : null, cloud: sc ? sc.cloud : null };
      }),
      box: (function () {
        var svg = $('#krMap'); if (!svg) return null;
        var r = svg.getBoundingClientRect();
        return { w: Math.round(r.width), h: Math.round(r.height) };
      })(),
      provinces: $$('#krMap .kr-prov').length,
      markers: $$('#krMap .kr-reg').length,
      siteMarkers: $$('#krMap .kr-site').length
    };
  }

  return {
    init: init, ensure: ensure, paint: paint, compute: compute,
    state: state, select: pick, setLayer: setLayer, setNight: setNight, regions: REGIONS, tiers: TIERS,
    dateStr: dateStr
  };
})();
