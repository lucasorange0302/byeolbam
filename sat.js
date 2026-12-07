/* =========================================================================
   sat.js — 🛰️ 실시간 인공위성 궤적 추적 (v3.8)
   -------------------------------------------------------------------------
   · SGP4 전파는 satellite.js 5.0.0(MIT, satellite.min.js)을 그대로 씁니다.
   · TLE 는 ① /api/sat 프록시(가장 새 값) → ② 내장 스냅샷(data-sat.js) 순서로
     고릅니다. 둘 다 없거나 인터넷이 없어도 내장 스냅샷으로 즉시 동작합니다.
   · 라이브 하늘 캔버스에 현재 위치 + 앞뒤 6분 궤적을 그리고, 누르면 고도·속도·
     현재 방위/고도·앞으로 3일 통과 예보를 보여 줍니다.
   · 통과 예보는 "관측 가능(맨눈)" 판정을 진짜 조건으로 계산합니다 —
     위성이 태양빛을 받고(지구 그림자 밖) 관측지 하늘은 어두울 때(태양 고도 −6°
     이하)만 맨눈 후보로 표시합니다. 낮이나 그림자 속 통과는 따로 표시합니다.
   ========================================================================= */
window.SatSky = (function () {
  'use strict';
  var DEG = Math.PI / 180;
  var POLL_MS = 2000;              // 화면 다시 그리기 간격
  var PASS_DAYS = 3;               // 통과 예보 기간
  var PASS_TTL = 15 * 60 * 1000;   // 예보 캐시 15분
  var R_EARTH = 6371;              // 그림자 판정용 지구 반지름(km)

  var S = {
    on: false, recs: {}, meta: {}, order: [],
    updated: '', src: '', err: '',
    passes: {}, passAt: 0, passSite: '',
    timer: null, busy: false, panelOpen: false, drawn: 0, lastSrc: ''
  };

  function $(s, r) { return (r || document).querySelector(s); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nf(v, d) {
    if (v == null || !isFinite(v)) return '—';
    return Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d == null ? 0 : d, minimumFractionDigits: 0 });
  }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function dirOf(az) {
    var d = ['북', '북북동', '북동', '동북동', '동', '동남동', '남동', '남남동',
      '남', '남남서', '남서', '서남서', '서', '서북서', '북서', '북북서'];
    return d[Math.round((((az % 360) + 360) % 360) / 22.5) % 16];
  }
  function kst(ms) {
    var d = new Date(ms + 9 * 3600000);
    return { y: d.getUTCFullYear(), mo: d.getUTCMonth() + 1, d: d.getUTCDate(),
      h: d.getUTCHours(), mi: d.getUTCMinutes(), dow: ['일', '월', '화', '수', '목', '금', '토'][d.getUTCDay()] };
  }
  function hm(ms) { var k = kst(ms); return pad2(k.h) + ':' + pad2(k.mi); }
  function md(ms) { var k = kst(ms); return (k.mo) + '월 ' + k.d + '일(' + k.dow + ')'; }

  /* ------------------------------------------------------------ TLE 준비 */
  function ingest(list) {
    if (!window.satellite || !list || !list.length) return 0;
    var n = 0;
    for (var i = 0; i < list.length; i++) {
      var it = list[i] || {};
      var l1 = String(it.l1 || ''), l2 = String(it.l2 || '');
      if (l1.indexOf('1 ') !== 0 || l2.indexOf('2 ') !== 0) continue;
      var norad = String(it.norad || l1.slice(2, 7)).trim();
      try {
        var rec = window.satellite.twoline2satrec(l1, l2);
        if (!rec || rec.error) continue;
        S.recs[norad] = rec;
        S.meta[norad] = S.meta[norad] || {};
        S.meta[norad].l1 = l1; S.meta[norad].l2 = l2;
        if (it.name) S.meta[norad].tleName = it.name;
        n++;
      } catch (e) { /* 형식이 깨진 TLE 한 줄은 건너뜁니다 */ }
    }
    return n;
  }

  function catalogue() {
    var snap = window.SAT_TLE_SNAPSHOT || { sats: [] };
    return snap.sats.map(function (s) { return s; });
  }

  function init() {
    var snap = window.SAT_TLE_SNAPSHOT || {};
    if (window.satellite) {
      ingest(snap.sats || []);
      S.updated = snap.updated || '';
      S.src = '내장 TLE';
    } else {
      S.err = 'SGP4 라이브러리를 불러오지 못했습니다.';
    }
    S.order = catalogue().map(function (s) { return s.norad; })
      .filter(function (k) { return !!S.recs[k]; });
    S.metaBase = {};
    catalogue().forEach(function (s) { S.metaBase[s.norad] = s; });
    /* TLE 갱신은 위성 기능을 처음 켤 때 합니다 — 방문할 때마다 네트워크를 건드리지 않습니다. */
  }

  /* /api/sat 프록시 — 같은 사이트(Vercel)면 상대 주소, GitHub Pages·단일 파일판이면
     대표 주소를 부릅니다. 둘 다 실패하면 내장 TLE 를 그대로 씁니다. */
  function refreshTLE() {
    if (!window.fetch || !S.order.length) return Promise.resolve(false);
    /* 로컬 개발 서버·localhost 에서는 상대 주소만 시도합니다 — 아직 배포되지 않은
       대표 주소를 부르면 CORS 오류가 콘솔에 남기 때문입니다. GitHub Pages·단일 파일판
       (file://)에서는 대표 주소(Vercel)가 CORS 를 열어 주므로 그대로 씁니다. */
    var host = String(location.hostname || '');
    var urls;
    if (host === 'localhost' || host === '127.0.0.1') urls = ['api/sat'];
    else if (!host || /(^|\.)github\.io$/.test(host)) urls = ['https://parallax-kr.vercel.app/api/sat'];  // file:// · GitHub Pages
    else urls = ['api/sat', 'https://parallax-kr.vercel.app/api/sat'];
    var i = 0;
    function tryNext() {
      if (i >= urls.length) return Promise.resolve(false);
      var u = urls[i++];
      var ac = window.AbortController ? new AbortController() : null;
      var to = ac ? setTimeout(function () { ac.abort(); }, 7000) : null;
      return fetch(u, ac ? { signal: ac.signal } : undefined).then(function (r) {
        if (to) clearTimeout(to);
        if (!r.ok) throw new Error('http ' + r.status);
        return r.json();
      }).then(function (j) {
        if (!j || !j.sats || !j.sats.length) throw new Error('empty');
        var n = ingest(j.sats);
        if (!n) throw new Error('bad');
        S.updated = String(j.updated || '').slice(0, 10) || S.updated;
        S.src = 'CelesTrak · 방금 갱신';
        S.passAt = 0;
        S.err = '';
        paintPanel();
        return true;
      }).catch(function () { return tryNext(); });
    }
    return tryNext().then(function (ok) {
      if (!ok && S.src) S.src = '내장 TLE (오프라인)';
      return ok;
    });
  }

  /* ------------------------------------------------------------ 전파 계산 */
  function stateOf(rec, ms) {
    var date = new Date(ms);
    var pv;
    try { pv = window.satellite.propagate(rec, date); } catch (e) { return null; }
    if (!pv || !pv.position || typeof pv.position.x !== 'number' ||
        !isFinite(pv.position.x) || pv.position.x === 0) return null;
    var g = window.satellite.gstime(date);
    return { eci: pv.position, vel: pv.velocity, gmst: g };
  }

  function observerEci(lat, lon, hKm, gmst) {
    var a = 6378.137, f = 1 / 298.257223563, e2 = f * (2 - f);
    var phi = lat * DEG, lam = lon * DEG;
    var N = a / Math.sqrt(1 - e2 * Math.sin(phi) * Math.sin(phi));
    var x = (N + hKm) * Math.cos(phi) * Math.cos(lam);
    var y = (N + hKm) * Math.cos(phi) * Math.sin(lam);
    var z = (N * (1 - e2) + hKm) * Math.sin(phi);
    var c = Math.cos(gmst), s = Math.sin(gmst);
    return { x: x * c - y * s, y: x * s + y * c, z: z };
  }

  /* 지상 관측자 시점의 고도·방위 — 위성 벡터를 ECI → ECEF 로 돌린 뒤 ENU 로 폅니다.
     (ENU 기준틀은 '지구에 붙은' 좌표계라, ECI 델타를 그대로 쓰면 경도에 태양시각만큼
      차이가 생겨 방위·고도가 완전히 틀어집니다. 2026-11-30 이 계산으로 바로잡음.) */
  function look(eci, obs, gmst, lat, lon) {
    var dx0 = eci.x - obs.x, dy0 = eci.y - obs.y, dz = eci.z - obs.z;
    var cg = Math.cos(gmst), sg = Math.sin(gmst);
    var dx = dx0 * cg + dy0 * sg, dy = -dx0 * sg + dy0 * cg;
    var phi = lat * DEG, lam = lon * DEG;
    var e = -Math.sin(lam) * dx + Math.cos(lam) * dy;
    var n = -Math.sin(phi) * Math.cos(lam) * dx - Math.sin(phi) * Math.sin(lam) * dy + Math.cos(phi) * dz;
    var u = Math.cos(phi) * Math.cos(lam) * dx + Math.cos(phi) * Math.sin(lam) * dy + Math.sin(phi) * dz;
    var r = Math.sqrt(dx * dx + dy * dy + dz * dz) || 1;
    var alt = Math.asin(Math.max(-1, Math.min(1, u / r))) / DEG;
    var az = Math.atan2(e, n) / DEG;
    return { alt: alt, az: ((az % 360) + 360) % 360, range: r };
  }

  function geodetic(eci, gmst) {
    var c = Math.cos(gmst), s = Math.sin(gmst);
    var x = eci.x * c + eci.y * s, y = -eci.x * s + eci.y * c, z = eci.z;
    var a = 6378.137, f = 1 / 298.257223563, e2 = f * (2 - f);
    var lon = Math.atan2(y, x), p = Math.hypot(x, y);
    var lat = Math.atan2(z, p * (1 - e2));
    for (var i = 0; i < 4; i++) {
      var N = a / Math.sqrt(1 - e2 * Math.sin(lat) * Math.sin(lat));
      var h = p / Math.cos(lat) - N;
      lat = Math.atan2(z, p * (1 - e2 * N / (N + h)));
    }
    var N2 = a / Math.sqrt(1 - e2 * Math.sin(lat) * Math.sin(lat));
    var h2 = p / Math.cos(lat) - N2;
    var lonD = ((lon / DEG % 360) + 540) % 360 - 180;
    return { lat: lat / DEG, lon: lonD, altKm: h2 };
  }

  /* 태양 방향(적도좌표 단위벡터) — 지구 그림자 판정에 씁니다. */
  function sunVec(jd) {
    var sp = window.Astro.sunPos(jd);
    var ra = sp.raH * 15 * DEG, dec = sp.decD * DEG;
    return [Math.cos(dec) * Math.cos(ra), Math.cos(dec) * Math.sin(ra), Math.sin(dec)];
  }
  function sunlit(eci, sv) {
    var dot = eci.x * sv[0] + eci.y * sv[1] + eci.z * sv[2];
    if (dot > 0) return true;
    var px = eci.x - dot * sv[0], py = eci.y - dot * sv[1], pz = eci.z - dot * sv[2];
    return Math.sqrt(px * px + py * py + pz * pz) > R_EARTH;
  }
  function sunAltAt(ms, lat, lon) {
    var jd = ms / 86400000 + 2440587.5;
    var sp = window.Astro.sunPos(jd);
    var h = window.Astro.equatorialToHorizontal(sp.raH, sp.decD, lat, lon, jd);
    return h.alt;
  }

  /* 화면에 그리는 '지금' — 하늘 시각을 과거·미래로 옮겨 보는 중이면 그 시각을 씁니다.
     (라이브 뷰의 다른 천체와 위성이 같은 시각에 있어야 궤적이 말이 됩니다.) */
  function skyMs() {
    var st = window.OneulBam && window.OneulBam.state;
    if (st && st.last && st.last.jd) {
      var ms = (st.last.jd - 2440587.5) * 86400000;
      if (isFinite(ms)) return ms;
    }
    return Date.now();
  }

  /* 위성 하나의 '지금' 상태 — 화면·정보 카드·검증이 모두 이 함수를 씁니다. */
  function now(norad, lat, lon, ms) {
    var rec = S.recs[norad];
    if (!rec) return null;
    var t = ms == null ? Date.now() : ms;
    var st = stateOf(rec, t);
    if (!st) return null;
    var obs = observerEci(lat, lon, 0.05, st.gmst);
    var lk = look(st.eci, obs, st.gmst, lat, lon);
    var vel = st.vel || { x: 0, y: 0, z: 0 };
    var q = geodetic(st.eci, st.gmst);
    return {
      norad: norad, ms: t, alt: lk.alt, az: lk.az, range: lk.range,
      heightKm: q.altKm, subLat: q.lat, subLon: q.lon,
      speed: Math.sqrt(vel.x * vel.x + vel.y * vel.y + vel.z * vel.z),
      sunlit: sunlit(st.eci, sunVec(t / 86400000 + 2440587.5))
    };
  }

  function satInfo(norad) {
    var m = (S.metaBase && S.metaBase[norad]) || null;
    var tle = S.meta[norad] || {};
    return {
      norad: norad,
      name: m ? m.name : (tle.tleName || '위성 ' + norad),
      short: m ? m.short : (tle.tleName || norad),
      mag: m ? m.mag : '—',
      note: m ? m.note : ''
    };
  }

  /* ------------------------------------------------------- 통과(pass) 예보 */
  function predictPasses(norad, lat, lon, fromMs, days) {
    var rec = S.recs[norad];
    if (!rec) return [];
    var step = 60000, t0 = Math.floor(fromMs / step) * step;
    var end = t0 + (days || PASS_DAYS) * 86400000;
    var out = [], cur = null, prevAlt = -90;
    for (var t = t0; t <= end; t += step) {
      var st = stateOf(rec, t);
      if (!st) { prevAlt = -90; continue; }
      var obs = observerEci(lat, lon, 0.05, st.gmst);
      var lk = look(st.eci, obs, st.gmst, lat, lon);
      if (lk.alt > 0) {
        if (!cur) cur = { riseMs: t, azRise: lk.az, maxEl: lk.alt, maxMs: t, azMax: lk.az };
        else if (lk.alt > cur.maxEl) { cur.maxEl = lk.alt; cur.maxMs = t; cur.azMax = lk.az; }
      } else if (cur) {
        cur.setMs = t; cur.azSet = lk.az;
        out.push(cur); cur = null;
      }
      prevAlt = lk.alt;
    }
    if (cur) { cur.setMs = end; cur.azSet = null; out.push(cur); }
    /* 60초 표본이라 실제 출몰이 최대 1분 어긋납니다 — 5초 간격으로 다시 좁힙니다. */
    out.forEach(function (p) {
      p.riseMs = refine(rec, lat, lon, p.riseMs - 60000, 5000, true);
      p.setMs = refine(rec, lat, lon, p.setMs, 5000, false);
      var best = -90, bestT = p.maxMs;
      for (var t = p.riseMs; t <= p.setMs; t += 5000) {
        var st2 = stateOf(rec, t); if (!st2) continue;
        var obs2 = observerEci(lat, lon, 0.05, st2.gmst);
        var lk2 = look(st2.eci, obs2, st2.gmst, lat, lon);
        if (lk2.alt > best) { best = lk2.alt; bestT = t; p.azMax = lk2.az; }
      }
      p.maxEl = best; p.maxMs = bestT;
      var stm = stateOf(rec, p.maxMs);
      p.sunlit = stm ? sunlit(stm.eci, sunVec(p.maxMs / 86400000 + 2440587.5)) : false;
      p.sunAlt = sunAltAt(p.maxMs, lat, lon);
      p.visible = p.sunlit && p.sunAlt < -6 && p.maxEl >= 10;
      p.mag = satInfo(norad).mag;
      p.durMin = Math.max(1, Math.round((p.setMs - p.riseMs) / 60000));
    });
    return out;
  }
  function refine(rec, lat, lon, aroundMs, step, rising) {
    var t = aroundMs - step * 12;
    for (var k = 0; k <= 24; k++, t += step) {
      var st = stateOf(rec, t); if (!st) continue;
      var obs = observerEci(lat, lon, 0.05, st.gmst);
      var lk = look(st.eci, obs, st.gmst, lat, lon);
      if (rising ? lk.alt > 0 : lk.alt < 0) return t;
    }
    return aroundMs;
  }

  function siteKey() {
    var st = window.OneulBam && window.OneulBam.state;
    if (!st || !st.site) return '';
    return st.site.lat.toFixed(3) + ',' + st.site.lon.toFixed(3);
  }
  function allPasses(force) {
    var st = window.OneulBam && window.OneulBam.state;
    if (!st || !st.site) return {};
    var key = siteKey();
    if (!force && S.passAt && S.passSite === key && Date.now() - S.passAt < PASS_TTL) return S.passes;
    var out = {};
    S.order.forEach(function (n) {
      out[n] = predictPasses(n, st.site.lat, st.site.lon, Date.now(), PASS_DAYS);
    });
    S.passes = out; S.passAt = Date.now(); S.passSite = key;
    return out;
  }

  /* --------------------------------------------------------------- 화면 */
  function drawLive(ctx, o) {
    if (!S.on || !S.order.length) return;
    S.drawn++;
    var project = o.project, W = o.W, H = o.H, live = o.live;
    var pal = o.pal || {};
    var red = !!o.red;
    var line = red ? 'rgba(255,140,110,.65)' : 'rgba(150,240,210,.62)';
    var dot = red ? '#ff8a6a' : '#7ef0d0';
    var t0 = (o.jd != null && isFinite(o.jd)) ? (o.jd - 2440587.5) * 86400000 : skyMs();
    if (!live.satHit) live.satHit = [];      // 프레임마다 재사용하는 터치 대상 풀

    var sv = sunVec(t0 / 86400000 + 2440587.5);      // 프레임마다 한 번만
    for (var i = 0; i < S.order.length; i++) {
      var norad = S.order[i];
      var rec = S.recs[norad];
      if (!rec) continue;
      /* 한 프레임에 위성마다 7번(앞뒤 6분·2분 간격)만 전파하고, 같은 표본을 궤적과
         현재 위치에 함께 씁니다 — 센서 추적 중(초당 60프레임)에도 부담이 없습니다. */
      var pts = [], curSt = null, curLk = null;
      for (var m = -6; m <= 6; m += 2) {
        var ms = t0 + m * 60000;
        var stt = stateOf(rec, ms);
        if (!stt) { pts.push(null); continue; }
        var obsT = observerEci(o.lat, o.lon, 0.05, stt.gmst);
        var lkT = look(stt.eci, obsT, stt.gmst, o.lat, o.lon);
        if (m === 0) { curSt = stt; curLk = lkT; }
        pts.push(lkT.alt > -1 ? project(lkT.alt, lkT.az) : null);
      }
      if (!curLk) continue;
      var cur = { alt: curLk.alt, az: curLk.az, range: curLk.range, ms: t0 };
      if (curSt) {
        var q = geodetic(curSt.eci, curSt.gmst);
        var vel = curSt.vel || { x: 0, y: 0, z: 0 };
        cur.heightKm = q.altKm; cur.subLat = q.lat; cur.subLon = q.lon;
        cur.speed = Math.sqrt(vel.x * vel.x + vel.y * vel.y + vel.z * vel.z);
        cur.sunlit = sunlit(curSt.eci, sv);
      }
      var info = satInfo(norad);
      ctx.save();
      ctx.strokeStyle = line;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      var started = false;
      for (var k = 0; k < pts.length; k++) {
        var pp = pts[k];
        if (!pp) { started = false; continue; }
        if (!started) { ctx.moveTo(pp.x, pp.y); started = true; } else ctx.lineTo(pp.x, pp.y);
      }
      ctx.stroke();
      ctx.restore();

      if (cur.alt < -1) continue;          // 지평선 아래 위성은 아이콘을 그리지 않습니다
      var pc = project(cur.alt, cur.az);
      if (!pc) continue;
      if (pc.x < -60 || pc.x > W + 60 || pc.y < -60 || pc.y > H + 60) continue;

      /* 아이콘 — 작은 본체 + 태양전지판 두 장 */
      ctx.save();
      ctx.globalAlpha = cur.alt < 0 ? 0.4 : 0.95;
      ctx.strokeStyle = dot;
      ctx.fillStyle = red ? 'rgba(255,140,110,.95)' : 'rgba(190,255,240,.95)';
      ctx.lineWidth = 1.4;
      ctx.fillRect(pc.x - 2.2, pc.y - 3.2, 4.4, 6.4);
      ctx.beginPath();
      ctx.moveTo(pc.x - 2.2, pc.y); ctx.lineTo(pc.x - 9, pc.y);
      ctx.moveTo(pc.x + 2.2, pc.y); ctx.lineTo(pc.x + 9, pc.y);
      ctx.stroke();
      ctx.strokeRect(pc.x - 9, pc.y - 2.4, 6.2, 4.8);
      ctx.strokeRect(pc.x + 2.8, pc.y - 2.4, 6.2, 4.8);
      ctx.globalAlpha = 1;
      if (live.labels !== false) {
        if (o.label) o.label(info.short + ' · ' + nf(cur.alt, 0) + '°', pc.x + 12, pc.y - 6, dot, '700 11px system-ui, sans-serif');
      }
      ctx.restore();

      var hit = live.satHit[i] || (live.satHit[i] = { kind: 'sat', x: 0, y: 0, key: '', name: '', mag: 0 });
      hit.x = pc.x; hit.y = pc.y; hit.key = norad; hit.name = info.short; hit.mag = 1;
      live.hits.push(hit);
    }
  }

  /* 눌렀을 때 뜨는 카드 — #liveInfo 안에 같은 .li-card 모양으로 넣습니다. */
  function openInfo(hit) {
    var box = $('#liveInfo');
    if (!box) return;
    var norad = String(hit.key || '');
    var st = window.OneulBam && window.OneulBam.state;
    if (!st || !st.site) return;
    var lat = st.site.lat, lon = st.site.lon;
    var cur = now(norad, lat, lon, skyMs());
    var info = satInfo(norad);
    if (!cur) return;
    var passes = allPasses()[norad] || [];
    var vis = passes.filter(function (p) { return p.visible; }).slice(0, 3);

    var facts = [
      ['지금 방위·고도', dirOf(cur.az) + ' ' + nf(cur.alt, 0) + '° (방위 ' + nf(cur.az, 0) + '°)'],
      ['지상 고도', nf(cur.heightKm, 0) + ' km'],
      ['속도', nf(cur.speed, 2) + ' km/s (시속 ' + nf(cur.speed * 3600, 0) + ' km)'],
      ['지구까지 거리', nf(cur.range, 0) + ' km'],
      ['지금 햇빛', cur.sunlit ? '☀️ 받는 중 — 밝게 보입니다' : '🌑 지구 그림자 속'],
      ['겉보기 밝기(보통)', info.mag],
      ['궤도 아래 지점', nf(cur.subLat, 1) + '°, ' + nf(cur.subLon, 1) + '°'],
      ['TLE 기준일', S.updated + ' · ' + (S.src || '내장 TLE')]
    ];
    var passHtml = vis.length
      ? vis.map(function (p) {
        return '<li><b>' + md(p.maxMs) + ' ' + hm(p.riseMs) + '~' + hm(p.setMs) + '</b>' +
          ' <span>' + dirOf(p.azRise) + '→' + dirOf(p.azSet || p.azMax) + ' · 최대 ' + nf(p.maxEl, 0) + '°</span></li>';
      }).join('')
      : '<li class="sat-none">앞으로 ' + PASS_DAYS + '일 안에 맨눈으로 볼 만한 통과가 없습니다. 아래 「통과 예보 전체」에서 그림자 속 통과까지 볼 수 있습니다.</li>';

    box.innerHTML =
      '<div class="li-backdrop" data-li-close></div>' +
      '<div class="li-card" role="dialog" aria-label="' + esc(info.name) + ' 정보">' +
      '  <button class="li-close" type="button" data-li-close aria-label="닫기">×</button>' +
      '  <div class="li-head"><h3>🛰️ ' + esc(info.name) + '</h3><p>NORAD ' + esc(norad) + ' · SGP4 실시간 계산</p></div>' +
      '  <div class="li-facts">' + facts.map(function (f) {
        return '<div class="fact"><span>' + esc(f[0]) + '</span><b>' + esc(f[1]) + '</b></div>';
      }).join('') + '</div>' +
      (info.note ? '<p class="li-note">' + esc(info.note) + '</p>' : '') +
      '  <h4 class="sat-sub">👁️ 맨눈으로 볼 수 있는 다음 통과</h4>' +
      '  <ul class="sat-pass-list">' + passHtml + '</ul>' +
      '  <p class="sat-caveat">통과 예보는 지금 관측지(' + esc(st.site.name || '내 위치') + ') 기준 SGP4 계산입니다. 위성이 태양빛을 받고 하늘이 어두울 때만 맨눈 후보로 표시하며, 실제 밝기는 위성 자세·반사각에 따라 크게 달라집니다. 정확한 시각은 ±1분 차이가 날 수 있습니다.</p>' +
      '  <div class="li-actions"><button class="btn btn-primary btn-sm" type="button" data-sat-all="' + esc(norad) + '">통과 예보 전체 보기</button></div>' +
      '</div>';
    box.hidden = false;
    document.body.classList.add('li-open');
  }

  /* ------------------------------------------------------ 라이브 패널 */
  function paintPanel() {
    var card = $('#satCard');
    if (!card) return;
    if (!S.order.length) {
      card.innerHTML = '<div class="ltc-head"><b>🛰️ 인공위성</b><button class="ltc-x" type="button" data-sat-close aria-label="닫기">✕</button></div>' +
        '<p class="sat-empty">위성 궤도 데이터를 불러오지 못했습니다. 인터넷이 없으면 내장 TLE 로도 동작하니, 잠시 뒤 다시 눌러 주세요.</p>';
      return;
    }
    var passes = allPasses();
    var html = '<div class="ltc-head"><b>🛰️ 앞으로 ' + PASS_DAYS + '일 위성 통과</b>' +
      '<span class="sat-src">' + esc(S.updated ? 'TLE ' + S.updated : '') + '</span>' +
      '<button class="ltc-x" type="button" data-sat-close aria-label="닫기">✕</button></div>' +
      '<p class="sat-lead">지금 관측지 기준 · <b>맨눈</b>은 위성이 햇빛을 받고 하늘이 어두운 통과만 골랐습니다.</p>';
    S.order.forEach(function (norad) {
      var info = satInfo(norad);
      var list = (passes[norad] || []).slice();
      var vis = list.filter(function (p) { return p.visible; });
      var show = (vis.length ? vis : list).slice(0, 2);
      html += '<div class="sat-group"><p class="sat-g-name">' + esc(info.name) +
        '<span class="sat-g-mag">' + esc(info.mag) + '</span></p>';
      if (!show.length) {
        html += '<p class="sat-none">이 기간 통과 없음</p>';
      } else {
        html += show.map(function (p) {
          var kind = p.visible ? '<i class="sat-badge is-vis">맨눈</i>'
            : (!p.sunlit ? '<i class="sat-badge">그림자</i>' : '<i class="sat-badge">낮</i>');
          /* 이미 떠서 지나가는 중인 통과는 시작 시각을 '지금'으로 적습니다 —
             안 그러면 방금 시작한 통과가 3분짜리처럼 보입니다. */
          var inProg = p.riseMs <= Date.now() + 60000 && p.setMs > Date.now();
          return '<button class="sat-pass" type="button" data-sat-go="' + esc(norad) + '" data-sat-ms="' + p.maxMs + '">' +
            '<span class="sp-main">' +
            '<span class="sp-when"><b>' + md(p.maxMs) + '</b> ' + (inProg ? '지금' : hm(p.riseMs)) + '~' + hm(p.setMs) + '</span>' +
            '<span class="sp-where">' + dirOf(p.azRise) + ' → ' + dirOf(p.azMax) + ' · 최대 ' + nf(p.maxEl, 0) + '° · ' + p.durMin + '분</span>' +
            '</span>' + kind + '</button>';
        }).join('');
      }
      html += '</div>';
    });
    html += '<div class="sat-foot"><button class="mini-btn" type="button" data-sat-off>🛰 위성 표시 끄기</button></div>' +
      '<p class="sat-caveat">위성은 초속 7~8 km 로 지나가 4~6분이면 사라집니다. 가장 밝은 순간은 최대 고도 무렵입니다. TLE 오차로 ±1분 어긋날 수 있으니 1~2분 일찍 나가 하늘을 훑어보세요.</p>';
    card.innerHTML = html;
  }

  function openPanel(open) {
    var card = $('#satCard');
    if (!card) return;
    S.panelOpen = open != null ? !!open : !S.panelOpen;
    /* 라이브 스테이지의 카드(시각·화각·위성)는 같은 자리를 쓰므로 하나만 엽니다. */
    if (S.panelOpen) {
      var f = $('#fovCard'); if (f) f.hidden = true;
      var t = $('#liveTimeCard'); if (t) t.hidden = true;
      var tbtn = $('#liveTimeBtn'); if (tbtn) { tbtn.setAttribute('aria-expanded', 'false'); tbtn.classList.remove('is-on'); }
      var fb = $('#liveFovBtn'); if (fb) { fb.classList.remove('is-on'); fb.setAttribute('aria-expanded', 'false'); }
      if (window.FovGuide && window.FovGuide.closeCard) window.FovGuide.closeCard();
      /* v3.88 — ⭐ 즐겨찾기 카드도 같은 자리이므로 함께 닫습니다. */
      if (window.SkyLiveFav && window.SkyLiveFav.closeCard) window.SkyLiveFav.closeCard();
    }
    card.hidden = !S.panelOpen;
    var b = $('#liveSatBtn');
    if (b) { b.classList.toggle('is-on', S.panelOpen); b.setAttribute('aria-expanded', String(S.panelOpen)); }
    /* v3.88 — 브라우저 뒤로 가기 한 번에 위성 카드가 닫힙니다. */
    if (window.SkyHist) {
      if (S.panelOpen) SkyHist.open('satCard', function () { openPanel(false); });
      else SkyHist.dismiss('satCard');
    }
    if (S.panelOpen) { paintPanel(); if (!S.passAt) setTimeout(function () { allPasses(); paintPanel(); }, 30); }
  }

  function setOn(on) {
    S.on = !!on;
    var b = $('#liveSatBtn');
    if (b) { b.classList.toggle('is-on', S.on); b.setAttribute('aria-pressed', String(S.on)); }
    if (S.on) {
      if (!S.fetched) { S.fetched = true; refreshTLE(); }
      if (S.timer) clearInterval(S.timer);
      S.timer = setInterval(function () {
        if (!S.on) return;
        var sec = $('#live');
        if (sec && sec.hidden) return;
        if (window.LiveSky && window.LiveSky.redraw) window.LiveSky.redraw();
      }, POLL_MS);
      var st = window.OneulBam && window.OneulBam.state;
      if (st && st.site) allPasses();
    } else if (S.timer) { clearInterval(S.timer); S.timer = null; }
    if (window.LiveSky && window.LiveSky.redraw) window.LiveSky.redraw();
  }

  /* ------------------------------------------------------------ 배선 */
  function wire() {
    var btn = $('#liveSatBtn');
    if (btn && !btn.dataset.wired) {
      btn.dataset.wired = '1';
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        if (!S.on) { setOn(true); openPanel(true); }
        else openPanel();
      });
    }
    var card = $('#satCard');
    if (card && !card.dataset.wired) {
      card.dataset.wired = '1';
      card.addEventListener('click', function (e) {
        if (e.target.closest('[data-sat-close]')) { openPanel(false); return; }
        if (e.target.closest('[data-sat-off]')) { setOn(false); openPanel(false); return; }
        var go = e.target.closest('[data-sat-go]');
        if (go) {
          var ms = Number(go.getAttribute('data-sat-ms'));
          jumpToPass(go.getAttribute('data-sat-go'), ms);
          return;
        }
      });
    }
    var info = $('#liveInfo');
    if (info && !info.dataset.satWired) {
      info.dataset.satWired = '1';
      info.addEventListener('click', function (e) {
        var all = e.target.closest('[data-sat-all]');
        if (all) {
          var bx = $('#liveInfo'); if (bx) { bx.hidden = true; bx.innerHTML = ''; document.body.classList.remove('li-open'); }
          setOn(true); openPanel(true);
        }
      });
    }
  }

  /* 통과 시각으로 라이브 뷰를 그 순간에 맞추고, 그 방향으로 시선을 돌립니다. */
  function jumpToPass(norad, ms) {
    var st = window.OneulBam && window.OneulBam.state;
    if (!st || !st.site) return;
    var cur = now(norad, st.site.lat, st.site.lon, ms);
    if (!cur) return;
    var k = kst(ms);
    var dateStr = k.y + '-' + pad2(k.mo) + '-' + pad2(k.d);
    var timeStr = pad2(k.h) + ':' + pad2(k.mi);
    if (window.OneulBam && window.OneulBam.setViewDate) window.OneulBam.setViewDate(dateStr, timeStr);
    /* 하늘 시각은 분 단위로 맞춰지므로, 그 분의 위성 위치로 시선을 다시 잡습니다.
       (ISS 는 최대 고도 무렵 1초에 1° 가까이 움직여, 30초만 달라도 화면 밖으로 나갑니다.) */
    var st2 = window.OneulBam && window.OneulBam.state;
    var jd2 = st2 && st2.last && st2.last.jd;
    var c2 = (jd2 ? now(norad, st.site.lat, st.site.lon, (jd2 - 2440587.5) * 86400000) : null) || cur;
    if (window.LiveSky && window.LiveSky.setView) window.LiveSky.setView(c2.az, Math.max(5, Math.min(85, c2.alt)), 70);
    if (window.__views) window.__views.go('live');
    var info = satInfo(norad);
    if (window.OneulBam && window.OneulBam.toast) {
      window.OneulBam.toast(info.short + ' 통과 시각(' + md(ms) + ' ' + hm(ms) + ')으로 하늘을 맞췄습니다.');
    }
    openPanel(false);
  }

  function boot() {
    try { init(); } catch (e) { S.err = String(e && e.message || e); }
    wire();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else setTimeout(boot, 0);

  return {
    drawLive: drawLive,
    openInfo: openInfo,
    setOn: setOn,
    openPanel: openPanel,
    closePanel: function () { openPanel(false); },
    passes: function (force) { return allPasses(force); },
    now: now,
    predict: predictPasses,
    jumpToPass: jumpToPass,
    status: function () {
      return { on: S.on, n: S.order.length, updated: S.updated, src: S.src, err: S.err,
        drawn: S.drawn, recs: Object.keys(S.recs), panel: S.panelOpen };
    }
  };
})();
