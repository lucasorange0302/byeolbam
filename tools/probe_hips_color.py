#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.148 — CDS HiPS 컬러 탐사 후보를 실제로 받아 보고 고르기.

  alasky.cds.unistra.fr hips2fits 에 CDS/P/... 컬러 HiPS 를 요청해
  HTTP 200 · JPEG · 내용이 비어 있지 않은(분산 > 0) 소스만 남깁니다.
"""
import io
import json
import sys
import urllib.parse
import urllib.request

from PIL import Image

TARGETS = {
    'M42 (성운)': (83.8221, -5.3911, 0.60),
    '리겔 (별)': (81.2828, -8.2016, 0.40),
    'M31 (은하)': (10.6847, 41.2690, 2.20),
    '남쪽 (센타우루스)': (201.3, -43.0, 2.0),
}

HIPS = [
    'CDS/P/DSS2/color',
    'CDS/P/PanSTARRS/DR1/color-z-zg-g',
    'CDS/P/2MASS/color',
    'CDS/P/allWISE/color',
    'CDS/P/unWISE/color',
    'CDS/P/SDSS9/color',
    'CDS/P/SDSS9/color-i',
    'CDS/P/Mellinger/color',
    'CDS/P/DECaLS/DR3/color',
    'CDS/P/DES-DR2/color',
    'CDS/P/Viking/color',
    'CDS/P/GALEXGR6/AIS/color',
    'CDS/P/SPITZER/IRAC/color',
    'CDS/P/Herschel/PACS/color',
    'CDS/P/DM/WISE',
]


def fetch(hips, ra, dec, fov):
    q = urllib.parse.urlencode({'hips': hips, 'width': 320, 'height': 320, 'fov': '%.2f' % fov,
                                'projection': 'TAN', 'coordsys': 'icrs', 'ra': '%.4f' % ra,
                                'dec': '%.4f' % dec, 'format': 'jpg'})
    url = 'https://alasky.cds.unistra.fr/hips-image-services/hips2fits?' + q
    try:
        with urllib.request.urlopen(url, timeout=45) as r:
            code = r.status
            ctype = r.headers.get('content-type', '')
            body = r.read()
    except Exception as e:
        return {'code': 'ERR', 'err': str(e)[:80]}
    info = {'code': code, 'ctype': ctype, 'bytes': len(body)}
    if code == 200 and body[:2] == b'\xff\xd8':
        try:
            im = Image.open(io.BytesIO(body)).convert('RGB')
            px = list(im.getdata())
            n = len(px)
            mean = [sum(p[i] for p in px) / n for i in range(3)]
            var = sum((p[0] - mean[0]) ** 2 for p in px) / n
            info.update({'mean': [round(m, 1) for m in mean], 'sd': round(var ** 0.5, 1),
                         'nonblack': round(sum(1 for p in px if sum(p) > 24) / n, 3)})
        except Exception as e:
            info['err'] = 'decode ' + str(e)[:60]
    return info


def main():
    ids = sys.argv[1:] or HIPS
    rows = {}
    for hips in ids:
        row = {}
        for name, (ra, dec, fov) in TARGETS.items():
            row[name] = fetch(hips, ra, dec, fov)
        rows[hips] = row
        line = ' | '.join('%s: %s' % (n.split()[0], r.get('code') if r.get('code') != 200 else
                                      'sd=%s nb=%s' % (r.get('sd'), r.get('nonblack')))
                          for n, r in row.items())
        print('%-42s %s' % (hips, line))
    print(json.dumps(rows, ensure_ascii=False)[:200])


if __name__ == '__main__':
    main()
