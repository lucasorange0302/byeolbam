/* =========================================================================
   hist.js — 창(모달·서랍·카드)과 브라우저 「이전(뒤로 가기)」 (v3.88)
   -------------------------------------------------------------------------
   제보: "우주 쿠키를 들어갔다 이전 기능을 써도 안 먹혀".
   원인: 창은 열릴 때 기록을 쌓지 않고, popstate 에서도 닫지 않았습니다.
         그래서 뒤로 가기를 누르면 창은 그대로인 채 뒤쪽 화면만 바뀌거나
         사이트 밖으로 나가 버렸습니다.

   이 파일은 사이트의 모든 창이 같은 규칙으로 움직이게 하는 한 곳입니다.

     SkyHist.open(key, close)   창을 열 때 — 기록에 한 칸 쌓습니다.
                                close(true) 는 '화면만 닫기'(기록은 그대로).
                                같은 key 로 다시 부르면 콜백만 새로 잡습니다.
     SkyHist.dismiss(key)       ✕·배경·Escape 로 직접 닫을 때 — 쌓은 칸을
                                다음 틱에 조용히 되돌립니다(back 중복 없음).
     SkyHist.isOpen(key)        지금 열려 있는지
     SkyHist.onPop()            popstate 처리 — views.js 가 화면 전환보다 먼저
                                부릅니다. 창을 하나 닫았으면 true.

   · 직접 닫기(dismiss)는 곧바로 history.back() 을 부르지 않고 **한 틱 미룹**니다.
     「창을 닫고 바로 다음 창을 여는」 흐름(☰ 더보기 → 쿠키, 위성 카드 → 화각 카드)에서
     방금 만든 기록 칸을 다음 창이 그대로 이어받게(replaceState) 하기 위해서입니다.
     그 사이에 아무것도 열리지 않으면 예약된 back() 이 기록 칸을 정리합니다.
   · 우리가 부른 back() 이 만든 popstate 는 selfBack 으로 세어 삼킵니다 —
     화면(탭)이 함께 넘어가지 않습니다.
   ========================================================================= */
window.SkyHist = (function () {
  'use strict';

  var layers = [];       // [{ key, close }] — 뒤로 갈수록 나중에 연 창
  var pushed = 0;        // 기록에 쌓아 둔 창 칸 수(아직 pop 되지 않은 것)
  var selfBack = 0;      // 우리가 부른 history.back() 이 만들 popstate 수
  var pending = false;   // 방금 닫은 창의 기록 칸 — 다음 창이 이어받을 수 있음
  var pendingTimer = 0;

  function has(key) {
    for (var i = 0; i < layers.length; i++) if (layers[i].key === key) return i;
    return -1;
  }
  function isOpen(key) { return has(key) >= 0; }
  function count() { return layers.length; }
  function top() { return layers.length ? layers[layers.length - 1].key : null; }

  function layerNo() {
    var s = history.state;
    var n = (s && typeof s.__bwLayer === 'number') ? s.__bwLayer : 0;
    return n | 0;
  }

  function flushPending() {
    pendingTimer = 0;
    if (!pending) return;
    pending = false;
    if (pushed > 0) {
      pushed--;
      selfBack++;
      try { history.back(); } catch (e) { selfBack--; pushed++; }
    }
  }

  /* 창 열기. close(true) 는 화면만 닫습니다(history 는 SkyHist 가 맡습니다). */
  function open(key, close) {
    if (!key || typeof close !== 'function') return false;
    var i = has(key);
    if (i >= 0) { layers[i].close = close; return true; }

    if (pending) {
      /* 방금 닫은 창의 기록 칸을 그대로 이어받습니다 — back() 을 부르지 않습니다. */
      pending = false;
      if (pendingTimer) { clearTimeout(pendingTimer); pendingTimer = 0; }
      layers.push({ key: key, close: close });
      try {
        history.replaceState({ __bwLayer: layerNo() || 1, __bwKey: key }, '', location.href);
      } catch (e) { /* 기록을 못 쓰는 환경 */ }
      return true;
    }

    layers.push({ key: key, close: close });
    try {
      history.pushState({ __bwLayer: layerNo() + 1, __bwKey: key }, '', location.href);
      pushed++;
    } catch (e) { /* 사생활 보호 모드 등 — 화면은 그대로 열고 기록만 못 쌓습니다 */ }
    return true;
  }

  /* ✕·배경 클릭·Escape 로 직접 닫을 때 — 기록 칸 정리는 다음 틱에. */
  function dismiss(key) {
    var i = has(key);
    if (i < 0) return false;
    var L = layers.splice(i, 1)[0];
    try { L.close(true); } catch (e) { /* 닫기 실패해도 기록은 정리합니다 */ }
    pending = true;
    if (!pendingTimer) pendingTimer = setTimeout(flushPending, 0);
    return true;
  }

  /* 맨 위 창이 keys 안에 있을 때만 하나 닫습니다(여러 창을 함께 쓰는 모듈용). */
  function dismissTop(keys) {
    if (!layers.length) return false;
    var k = layers[layers.length - 1].key;
    if (keys && keys.indexOf(k) < 0) return false;
    return dismiss(k);
  }

  /* 화면(탭)을 옮길 때 — 창은 조용히 닫고, 그 기록 칸은 새 화면이 차지합니다.
     true 를 돌려주면 부르는 쪽(views.js)이 pushState 대신 replaceState 를 씁니다. */
  function takeForNav() {
    var had = layers.length > 0 || pending;
    while (layers.length) {
      var L = layers.pop();
      try { L.close(true); } catch (e) { }
    }
    if (pendingTimer) { clearTimeout(pendingTimer); pendingTimer = 0; }
    if (pending) { pending = false; }
    if (layers.length === 0 && pushed > 0) pushed = 0;
    return had;
  }

  /* 뒤로 가기 — views.js 의 popstate 가 화면 전환보다 먼저 부릅니다.
     창을 하나 닫았으면 true(화면은 그대로), 아니면 false(뷰 전환 허용). */
  function onPop() {
    if (selfBack > 0) { selfBack--; return true; }        // 우리가 부른 back()
    if (!layers.length) {
      if (pending) { pending = false; if (pendingTimer) { clearTimeout(pendingTimer); pendingTimer = 0; } return true; }
      if (pushed > 0) { pushed--; return true; }          // 남은 창 칸 — 화면은 지킵니다
      return false;
    }
    var L = layers.pop();
    if (pushed > 0) pushed--;
    try { L.close(true); } catch (e) { }
    return true;
  }

  return {
    open: open,
    dismiss: dismiss,
    dismissTop: dismissTop,
    dismissAll: function () { while (layers.length) dismiss(layers[layers.length - 1].key); },
    isOpen: isOpen,
    count: count,
    top: top,
    onPop: onPop,
    takeForNav: takeForNav,
    status: function () {
      return { layers: layers.map(function (x) { return x.key; }), pushed: pushed, pending: pending,
        selfBack: selfBack, state: history.state || null };
    }
  };
})();
