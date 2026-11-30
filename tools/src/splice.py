#!/usr/bin/env python3
"""learn.js 의 실험 섹션을 src/ 의 새 구현으로 교체합니다 (한 번만 실행)."""
import pathlib, sys

BASE = pathlib.Path(__file__).resolve().parent.parent.parent   # astronomy-site/
LEARN = BASE / 'learn.js'
SRC = pathlib.Path(__file__).resolve().parent

text = LEARN.read_text(encoding='utf-8')
HDR = '  /* ======================================================================\n'

def section_bounds(marker):
    i = text.index(HDR + '     ' + marker)
    j = text.index(HDR, i + len(HDR))
    return i, j

REPL = [
    ('실험 1 —', 'sim_moon.js'),
    ('실험 2 —', 'sim_seasons.js'),
    ('실험 3 —', 'sim_parallax.js'),
    ('실험 5 —', 'sim_hr.js'),
    ('실험 6 —', 'sim_redshift.js'),
    ('실험 7 —', 'sim_planck.js'),
    ('실험 8 —', 'sim_transit.js'),
    ('실험 9 —', 'sim_rv.js'),
]

for marker, fn in REPL:
    i, j = section_bounds(marker)
    body = (SRC / fn).read_text(encoding='utf-8')
    if not body.endswith('\n\n'):
        body = body.rstrip('\n') + '\n\n'
    text = text[:i] + body + text[j:]
    print('replaced', marker, 'len', len(body))

# 새 실험(11)은 실험 10 섹션 뒤, '교육과정 데이터' 섹션 앞에 넣습니다.
i, j = section_bounds('교육과정 데이터')
body = (SRC / 'sim_moonmid.js').read_text(encoding='utf-8').rstrip('\n') + '\n\n'
text = text[:i] + body + text[i:]
print('inserted 실험 11 before 교육과정 데이터 (index %d)' % i)

LEARN.write_text(text, encoding='utf-8')
print('written', LEARN, len(text), 'chars')
