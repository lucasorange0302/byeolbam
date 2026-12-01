#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌐 별너울 관측 명소 34곳 공식 사이트 URL 전수 점검 (2026-12-01 정기 점검)

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
  python3 tools/check_sites_urls_1201.py

  · data.js D.sites 의 siteUrl 34개를 HTTP GET 으로 열어 상태·최종 주소·응답 크기 확인
  · 200 이어도 meta refresh·오류 페이지·빈 문서(200바이트 미만)면 실패로 봅니다
  · 이 실행 환경(데이터센터)에서 TCP 가 막히는 곳은 실제 Chromium 으로 열어 제목까지 확인
"""
import json
import pathlib
import re
import ssl
import sys
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA_HTTP = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

# 지난 회차(2026-11-29·11-30)에 데이터센터 회선에서 TCP 가 막혀 브라우저로 확인했던 곳
KNOWN_BROWSER_ONLY = {
    'https://www.yyg.go.kr/np/observatory',
    'https://www.yc.go.kr/toursub/starsm/main.do',
    'https://astro.ghct.or.kr/home/main',
    'https://www.busan.go.kr/youth/index',
}


def load_sites():
    src = (ROOT / 'data.js').read_text(encoding='utf-8')
    i = src.index('const sites = [')
    j = src.index('/* ------------------------------------------------------------------ 천체 도감 */')
    blk = src[i:j]
    items = []
    for m in re.finditer(r"name:\s*[\"']([^\"']+)[\"']", blk):
        seg_end = blk.find('tags:', m.end())
        seg = blk[m.end():seg_end if seg_end > 0 else m.end() + 1200]
        u = re.search(r"siteUrl:\s*'([^']+)'", seg)
        k = re.search(r"siteKind:\s*'([^']+)'", seg)
        v = re.search(r"verified:\s*'([^']+)'", seg)
        items.append({'name': m.group(1), 'url': u.group(1) if u else None,
                      'kind': k.group(1) if k else None, 'verified': v.group(1) if v else None})
    return items


def http_probe(url, timeout=25):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA_HTTP, 'Accept-Language': 'ko-KR,ko;q=0.9',
        'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8'})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
            body = r.read(4000)
            return {'status': r.status, 'final': r.geturl(), 'sec': round(time.time() - t0, 2),
                    'bytes': len(body), 'body': body.decode('utf-8', 'replace'), 'err': ''}
    except urllib.error.HTTPError as e:
        return {'status': e.code, 'final': url, 'sec': round(time.time() - t0, 2),
                'bytes': 0, 'body': '', 'err': 'HTTPError'}
    except Exception as e:                                        # noqa: BLE001
        return {'status': 0, 'final': url, 'sec': round(time.time() - t0, 2),
                'bytes': 0, 'body': '', 'err': type(e).__name__}


def soft_fail(body):
    low = body.lower()
    meta = re.search(r'<meta[^>]+http-equiv=["\']?refresh', low)
    tiny = len(re.sub(r'\s+', '', body)) < 200
    err = 'error.html' in low or '/error/' in low
    if meta or tiny or err:
        return {'meta_refresh': bool(meta), 'error_page': err, 'tiny': tiny,
                'head': re.sub(r'\s+', ' ', body)[:120]}
    return None


def main():
    sites = load_sites()
    print('D.sites:', len(sites), '· siteUrl 없음:', [s['name'] for s in sites if not s['url']])
    rows = []
    browser_only = []
    for s in sites:
        p = http_probe(s['url'])
        soft = soft_fail(p['body']) if p['status'] == 200 else None
        rows.append({'name': s['name'], 'url': s['url'], 'status': p['status'], 'final': p['final'],
                     'sec': p['sec'], 'err': p['err'], 'soft': soft})
        if p['status'] != 200:
            browser_only.append(s['url'])
        flag = 'OK ' if p['status'] == 200 and not soft else '!!!'
        print('%s %-14s %3d %5.1fs %-28s %s%s' % (
            flag, s['name'][:14], p['status'], p['sec'], p['err'] or p['final'][:28],
            'SOFT:' + json.dumps(soft, ensure_ascii=False) if soft else '', ' [browser-only?]' if p['status'] != 200 else ''))

    if browser_only:
        print('\n--- 브라우저로 직접 확인: %d곳 ---' % len(browser_only))
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            ctx = br.new_context(locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_HTTP)
            pg = ctx.new_page()
            for u in browser_only:
                st = {}
                try:
                    resp = pg.goto(u, wait_until='domcontentloaded', timeout=45000)
                    pg.wait_for_timeout(1200)
                    st = {'status': resp.status if resp else None, 'url': pg.url,
                          'title': pg.title()[:70],
                          'len': pg.evaluate("() => document.body ? document.body.innerText.length : 0"),
                          'final': pg.evaluate("() => location.href")}
                except Exception as e:                            # noqa: BLE001
                    st = {'status': None, 'err': type(e).__name__ + ': ' + str(e)[:80], 'url': u}
                print('  %s -> %s' % (u, json.dumps(st, ensure_ascii=False)))
                for r in rows:
                    if r['url'] == u:
                        r['browser'] = st
            br.close()

    out = ROOT / 'tools' / 'out' / 'sites_urls_2026-12-01.json'
    out.parent.mkdir(exist_ok=True)
    json.dump(rows, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\nsaved', out)
    dead = [r for r in rows if r['status'] != 200 or r['soft']]
    print('문제 후보 %d곳: %s' % (len(dead), [r['name'] for r in dead]))


if __name__ == '__main__':
    sys.exit(main())
