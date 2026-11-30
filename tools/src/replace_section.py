#!/usr/bin/env python3
"""learn.js 의 한 실험 섹션을 src/ 파일로 교체합니다.

  python3 tools/src/replace_section.py "실험 1 —" src/sim_moon.js
"""
import pathlib, sys

BASE = pathlib.Path(__file__).resolve().parent.parent.parent
LEARN = BASE / 'learn.js'
HDR = '  /* ======================================================================\n'

marker, fn = sys.argv[1], sys.argv[2]
text = LEARN.read_text(encoding='utf-8')
i = text.index(HDR + '     ' + marker)
j = text.index(HDR, i + len(HDR))
body = (BASE / 'tools' / 'src' / fn).read_text(encoding='utf-8')
if not body.endswith('\n\n'):
    body = body.rstrip('\n') + '\n\n'
LEARN.write_text(text[:i] + body + text[j:], encoding='utf-8')
print('replaced', marker, 'with', fn)
