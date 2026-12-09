#!/usr/bin/env python3
"""PARALLAX v3.122 — 확장 도감 색인에 적경(ra) 한 칸 추가

통합 도감은 13만 5천여 종을 **한 목록**에서 「지금 높은 순」으로 정렬하고
「오늘 밤 지평선 위에 뜨는 것만」으로 거를 수 있어야 합니다. 그러려면 색인의 모든
행에 적경이 있어야 하는데, 기존 index.json 은 8칸(i,t,m,c,s,M,en,dec)이라
적경이 없었습니다(적위만 있어 「한국에서 안 보임」만 알 수 있었음).

상세 청크(cNN.json)에는 ra 가 들어 있으므로, 청크에서 적경만 읽어 색인의 9번째 칸으로
덧붙입니다. 나머지 값·순서·개수는 그대로 둡니다(지연 로딩·중복 제거 로직 무변경).

출력: assets/data/catalog/index.json  row = [i, t, m, c, s, M, en, dec, ra(도)]
"""
import json
import pathlib

BASE = pathlib.Path(__file__).resolve().parent.parent
CAT = BASE / 'assets' / 'data' / 'catalog'
VERSION = '2026-12-10.2'


def main():
    idx = json.loads((CAT / 'index.json').read_text(encoding='utf-8'))
    rows = idx['items']
    print('index rows:', len(rows), 'row schema:', idx['row'])

    # 청크에서 id → 적경(도)
    ra = {}
    for f in sorted(CAT.glob('c*.json')):
        for o in json.loads(f.read_text(encoding='utf-8')).get('items', []):
            if o.get('ra') is not None:
                ra[o['i']] = float(o['ra'])
    print('chunk objects with ra:', len(ra))

    miss = 0
    new_rows = []
    for r in rows:
        if len(r) >= 9:
            new_rows.append(r)
            continue
        v = ra.get(r[0])
        if v is None:
            miss += 1
            v = ''
        else:
            v = round(v, 2)
        new_rows.append(list(r) + [v])
    print('rows without ra:', miss)

    out = {'v': VERSION, 'n': len(new_rows), 'row': ['i', 't', 'm', 'c', 's', 'M', 'en', 'dec', 'ra'],
           'items': new_rows}
    (CAT / 'index.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')),
                                    encoding='utf-8')
    man = json.loads((CAT / 'manifest.json').read_text(encoding='utf-8'))
    man['version'] = VERSION
    man['indexRow'] = out['row']
    (CAT / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding='utf-8')
    size = (CAT / 'index.json').stat().st_size
    print('index %.1f KB · version %s' % (size / 1024, VERSION))


if __name__ == '__main__':
    main()
