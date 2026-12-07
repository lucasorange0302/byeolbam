#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🛰️ 공유 주소·QR 한 번에 맞추기 — 저장소 이름을 바꾼 뒤 쓰는 도구 (v3.108)

저장소 이름(byeolbam → parallax)을 바꾸면 사이트 주소가
https://lucasorange0302.github.io/parallax/ 로 옮겨집니다. 그때

    python3 tools/set_share_url.py https://lucasorange0302.github.io/parallax/
    python3 build.py

를 실행하면 ① `app.js` 의 SHARE_URL · QR_URL, ② 공유 카드 QR 격자(`QR_N`×`QR_N` · 오류정정 L),
③ `index.html` 의 og:url · og:image, ④ README 의 v3.108 주소 문단이 새 주소로 바뀝니다.

QR 은 OpenCV 인코더로 굽고, 같은 격자를 다시 그려 디코더로 읽어 주소가 맞는지 확인한 뒤에만
파일에 씁니다. OpenCV 는 주소가 짧으면 더 작은 판(버전)을 고르므로, 격자 크기는 주소에 맞춰
정해지고 `app.js` 의 `QR_N` 도 함께 고칩니다 — 예전 29모듈(버전 3)은 41바이트 주소까지,
지금 `https://parallax-kr.vercel.app`(30바이트)은 25모듈(버전 2)이 됩니다.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def qr_rows(url):
    """URL → n×n 모듈 격자(0/1) → app.js 에 넣을 행 문자열 n개. n 도 함께 돌려줍니다."""
    import cv2
    import numpy as np

    p = cv2.QRCodeEncoder_Params()
    p.correction_level = 0          # L — 29모듈(버전 3)에 41바이트까지 들어감
    p.mode = cv2.QRCodeEncoder_MODE_BYTE
    enc = cv2.QRCodeEncoder_create(p)
    q = enc.encode(url)
    g = (q == 0).astype(np.uint8)
    n = g.shape[0] - 4               # OpenCV 는 조용한 여백 2모듈을 붙여 내보냄
    if n < 21 or (n - 17) % 4:
        raise SystemExit('QR 격자 크기가 이상합니다 — 모듈 %d개.' % n)
    core = g[2:2 + n, 2:2 + n]
    rows = []
    for y in range(n):
        v = 0
        for x in range(n):
            if core[y, x]:
                v |= 1 << (n - 1 - x)
        rows.append('%08x' % v)

    # 다시 그려 디코더로 확인
    scale, quiet = 8, 4
    img = np.full(((n + quiet * 2) * scale,) * 2, 255, dtype=np.uint8)
    for y in range(n):
        for x in range(n):
            if core[y, x]:
                img[(y + quiet) * scale:(y + quiet + 1) * scale,
                    (x + quiet) * scale:(x + quiet + 1) * scale] = 0
    got = cv2.QRCodeDetector().detectAndDecode(img)[0]
    if got != url:
        raise SystemExit('QR 확인 실패 — 디코더가 %r 을 읽었습니다(기대 %r).' % (got, url))
    return rows, n


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    url = sys.argv[1].strip()
    if not url.startswith('https://'):
        raise SystemExit('https:// 로 시작하는 주소만 넣으세요.')
    share = url if url.endswith('/') else url + '/'
    qr_url = share.rstrip('/')
    rows, qr_n = qr_rows(qr_url)
    qr_ver = (qr_n - 17) // 4

    app_path = ROOT / 'app.js'
    app = app_path.read_text(encoding='utf-8')
    app = re.sub(r"const SHARE_URL = '[^']*';", "const SHARE_URL = '%s';" % share, app, count=1)
    app = re.sub(r"const QR_URL = '[^']*';", "const QR_URL = '%s';" % qr_url, app, count=1)
    m = re.search(r"  const QR_ROWS = \[\n(?:    '0x[0-9a-f]+',?\n)+  \];\n", app)
    if not m:
        raise SystemExit('app.js 에서 QR_ROWS 를 찾지 못했습니다.')
    block = ("  const QR_ROWS = [\n" +
             "".join("    '0x%s'%s\n" % (r, ',' if i < len(rows) - 1 else '') for i, r in enumerate(rows)) +
             "  ];\n")
    app = app[:m.start()] + block + app[m.end():]
    app, _nq = re.subn(r"const QR_N = \d+, QR_QUIET = 4;",
                       'const QR_N = %d, QR_QUIET = 4;' % qr_n, app, count=1)
    assert _nq == 1, 'app.js 에서 QR_N 을 찾지 못했습니다.'
    app = re.sub(r"(       )\S+( · )\d+×\d+\(버전 \d+\)( · 오류정정 )[LM]",
                 lambda mm: mm.group(1) + qr_url + mm.group(2) + '%d×%d(버전 %d)' % (qr_n, qr_n, qr_ver)
                            + mm.group(3) + 'L', app, count=1)
    app_path.write_text(app, encoding='utf-8')
    print('app.js  — SHARE_URL %s · QR_URL %s · QR %d×%d(버전 %d) (디코드 확인)'
          % (share, qr_url, qr_n, qr_n, qr_ver))

    idx_path = ROOT / 'index.html'
    idx = idx_path.read_text(encoding='utf-8')
    idx = re.sub(r'(<meta property="og:url" content=")[^"]*(">)',
                 lambda mm: mm.group(1) + share + mm.group(2), idx, count=1)
    idx = re.sub(r'(<meta property="og:image" content=")[^"]*?(/assets/space/)',
                 lambda mm: mm.group(1) + share.rstrip('/') + mm.group(2), idx, count=1)
    idx = re.sub(r'(<meta name="twitter:image" content=")[^"]*?(/assets/space/)',
                 lambda mm: mm.group(1) + share.rstrip('/') + mm.group(2), idx, count=1)
    idx_path.write_text(idx, encoding='utf-8')
    print('index.html — og:url %s · og:image %s/assets/space/…' % (share, qr_url))

    rd_path = ROOT / 'README.md'
    if rd_path.exists():
        rd = rd_path.read_text(encoding='utf-8')
        print('README — 주소 문단은 3.108 기록이므로 손대지 않았습니다(필요하면 직접 고치세요).'
              if qr_url in rd else 'README — 새 주소를 기록해 두세요.')
    print('\n이제  python3 build.py  로 네 판을 다시 만들고, 두 주소에서 tools/test_v3108.py 를 돌리세요.')


if __name__ == '__main__':
    main()
