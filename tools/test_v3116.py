#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.116 — 개발자 창 「일별 접속」 그래프의 날짜가 하루 밀리던 결함

이번 회차 (2026-12-09 18:00 야간 대규모 점검)
  A  파일 — dev.js 의 KST 날짜 계산(+9시간) · 네 판 v3.116 · sw 판 · README
  B  일별 그래프 — 마지막 칸이 오늘(KST) · 오늘 막대(접속 13)가 그려짐 · KPI 「오늘 접속」과 같은 값
  C  요일별 그래프 — 오늘 접속이 오늘 요일(수)에 잡힘 (하루 전 요일이 아님)
  D  7/14/30일 전환 — 각 기간의 마지막 칸이 모두 오늘
  E  화면 — 390·1280 넘침 0 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3116.py
  실서버: python3 tools/test_v3116.py https://parallax-kr.vercel.app
"""
import datetime
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3115 as V

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')
_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_dev = (ROOT / 'dev.js').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
VER_RD = 'v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
TODAY_ISO = TODAY.isoformat()
YDAY_ISO = (TODAY - datetime.timedelta(days=1)).isoformat()
TODAY_LABEL = '%d/%d' % (TODAY.month, TODAY.day)
YDAY_LABEL = '%d/%d' % ((TODAY - datetime.timedelta(days=1)).month, (TODAY - datetime.timedelta(days=1)).day)
WD_KR = ['월', '화', '수', '목', '금', '토', '일'][TODAY.weekday()]

# 오늘만 값이 있는 응답 — 12/9 와 12/8 을 헷갈리면 바로 드러납니다.
V.STATS = {
    'total_v': 640, 'total_u': 210, 'today_v': 13, 'today_u': 6,
    'daily': [{'day': YDAY_ISO, 'v': 27, 'u': 11},
              {'day': TODAY_ISO, 'v': 13, 'u': 6}],
    'hourly': [{'hr': h, 'v': (h * 5) % 19} for h in range(24)],
    'devices': [{'k': 'mobile', 'c': 42}, {'k': 'desktop', 'c': 21}, {'k': 'tablet', 'c': 7}],
    'features': [{'k': 'live', 'c': 96}, {'k': 'today', 'c': 80}, {'k': 'catalog', 'c': 61}]
}

CHART = r"""() => {
  const cards = [...document.querySelectorAll('.dev-card2')];
  const card = t => cards.find(c => c.textContent.includes(t));
  const read = el => {
    const svg = el.querySelector('svg');
    if (!svg) return null;
    return {
      labels: [...svg.querySelectorAll('text')].map(t => t.textContent.trim()),
      titles: [...svg.querySelectorAll('rect, circle')].map(e => e.querySelector('title') ? e.querySelector('title').textContent : null).filter(Boolean)
    };
  };
  const cap = el => (el.querySelector('.dev-cap') || {}).textContent || '';
  const kpis = {};
  document.querySelectorAll('.dev-kpi, .dev-mini-kpis > *').forEach(e => {
    const t = e.textContent.replace(/\s+/g, ' ').trim();
    if (t) kpis[t.split(' ')[0]] = t;
  });
  return {
    daily: read(card('일별 접속')), dailyCap: cap(card('일별 접속')),
    week: read(card('요일별 접속')),
    body: (document.querySelector('.dev-body') || document.body).innerText
  };
}"""


def x_labels(chart):
    """x축 날짜 라벨(M/D)만."""
    return [t for t in (chart or {}).get('labels', []) if re.fullmatch(r'\d{1,2}/\d{1,2}', t)]


def chart_of(pg, name):
    out = pg.evaluate(CHART)
    return out if name is None else out[name]


def run(base):
    # --------------------------------------------------------------- A · 파일
    ok('A1 dev.js — 일별 날짜를 KST(+9시간)로 계산', 'base - i * 86400000 + 9 * 3600000' in _dev
       and "new Date(iso + 'T00:00:00Z').getUTCDay()" in _dev)
    ok('A2 네 판 표기 — %s' % VER, all(VER in (ROOT / p).read_text(encoding='utf-8') for p in PAGES), VER)
    ok('A3 서비스 워커 판 — 날짜.번호 형식 · README 에 %s' % VER_RD,
       bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)) and VER_RD in _rd, _sw)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # ------------------------------------------------- B·C · 폰 390 통계
        ctx, pg, errs, _ = V.open_page(br, base, 390, 844, True, 'mobile', '#today', session=V.ADMIN)
        V.open_dev(pg)
        pg.click('[data-dev-tab="stats"]')
        pg.wait_for_timeout(900)
        d = pg.evaluate(CHART)
        lab = x_labels(d['daily'])
        ok('B1 일별 그래프 — 마지막 칸이 오늘(%s)' % TODAY_LABEL,
           bool(lab) and lab[-1] == TODAY_LABEL, lab[-6:])
        ok('B2 일별 그래프 — 어제(%s)가 마지막이 아님' % YDAY_LABEL,
           YDAY_LABEL not in lab[-1:], {'last': lab[-1:] if lab else []})
        today_bar = [t for t in (d['daily'] or {}).get('titles', [])
                     if t.startswith(TODAY_LABEL + ' ') and '접속 13' in t]
        ok('B3 오늘 막대 — 「%s · 접속 13」이 그려짐' % TODAY_LABEL, bool(today_bar), today_bar[:2])
        ok('B4 KPI 「오늘 접속 13」과 그래프가 같은 값',
           '13' in (d['body'] or '') and bool(today_bar), (d.get('dailyCap') or '')[:80])
        ok('B5 캡션 「가장 높은 날 접속 27」 — 두 날 값 모두 반영',
           '27' in (d.get('dailyCap') or ''), d.get('dailyCap'))

        wt = [t for t in (d['week'] or {}).get('titles', []) if '접속 13회' in t]
        ok('C1 요일별 — 오늘 접속 13이 오늘 요일(%s)에 잡힘' % WD_KR,
           any(t.startswith(WD_KR + '요일') for t in wt), {'want': WD_KR, 'got': wt[:4]})
        wrong = [t for t in wt if not t.startswith(WD_KR + '요일')]
        ok('C2 요일별 — 하루 전 요일에 잘못 잡히지 않음', not wrong, wrong[:3])
        ok('C3 통계 탭 콘솔 오류 0', not errs, errs[:3])

        # ---------------------------------------------- D · 7 / 30일 전환
        for days in (7, 30):
            pg.click('[data-dev-days="%d"]' % days)
            pg.wait_for_timeout(700)
            d2 = pg.evaluate(CHART)
            l2 = x_labels(d2['daily'])
            ok('D%d %d일 — 마지막 칸이 오늘(%s)' % (days, days, TODAY_LABEL),
               bool(l2) and l2[-1] == TODAY_LABEL, l2[-3:])
            ok('D%d-%d일 — 오늘 막대 유지' % (days, days),
               any(t.startswith(TODAY_LABEL + ' ') and '접속 13' in t for t in (d2['daily'] or {}).get('titles', [])))
        ctx.close()

        # ------------------------------------------------------- E · 화면
        for w, h, mob in ((390, 844, True), (1280, 800, False)):
            ctx, pg, errs, _ = V.open_page(br, base, w, h, mob, 'mobile' if mob else 'desktop', '#today', session=V.ADMIN)
            V.open_dev(pg, mobile=mob)
            pg.click('[data-dev-tab="stats"]')
            pg.wait_for_timeout(800)
            ovf = pg.evaluate('() => document.documentElement.scrollWidth - innerWidth')
            ok('E %s — 통계 탭 넘침 0px' % w, ovf <= 0, ovf)
            ok('E %s — 콘솔 오류 0' % w, not errs, errs[:3])
            ctx.close()

        br.close()


if __name__ == '__main__':
    base = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
    srv = None
    if not base:
        srv, base = T.local_server()
    try:
        run(base)
    finally:
        if srv:
            srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS ===' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        for r in bad:
            print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
