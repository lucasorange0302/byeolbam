#!/usr/bin/env python3
"""별너울 앱 아이콘(PNG) 생성 — assets/icons/icon.svg 를 Chromium으로 정확한 크기에 렌더링합니다.

    python3 tools/make_icons.py

- icon-192.png      192×192  (manifest, purpose any maskable)
- icon-512.png      512×512  (manifest, purpose any maskable)
- apple-touch-icon.png 180×180 (iOS 홈 화면, 불투명 바탕)
- icon-maskable-512.png 512×512 (maskable 전용 — 심볼을 안전 영역 안에 그대로 둔 판)

SVG는 512 기준으로 그렸고 모든 요소가 중심 반지름 190px 안에 있어(안전 영역 204.8px)
maskable 잘라내기에서도 잘리지 않습니다. 그래서 같은 파일을 both 용도로 씁니다.
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS = ROOT / 'assets' / 'icons'
SVG = ICONS / 'icon.svg'

SIZES = [
    ('icon-192.png', 192),
    ('icon-512.png', 512),
    ('icon-maskable-512.png', 512),
    ('apple-touch-icon.png', 180),
]

HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
  html, body {{ margin: 0; padding: 0; background: #070b14; }}
  svg {{ display: block; width: {size}px; height: {size}px; }}
</style></head>
<body>{svg}</body></html>"""


def main():
    svg_text = SVG.read_text(encoding='utf-8')
    # 외부 파일을 참조하지 않는 자체 완결 SVG인지 확인
    assert 'href=' not in svg_text or 'xlink' not in svg_text, 'SVG에 외부 참조가 있습니다'
    ICONS.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, size in SIZES:
            page = browser.new_page(viewport={'width': size, 'height': size}, device_scale_factor=1)
            page.set_content(HTML.format(size=size, svg=svg_text))
            page.wait_for_timeout(180)
            out = ICONS / name
            page.screenshot(path=str(out), clip={'x': 0, 'y': 0, 'width': size, 'height': size},
                            omit_background=False)
            page.close()
            px = out.stat().st_size
            print(f'{name:24s} {size}×{size}  {px/1024:.1f} KB')
        browser.close()

    # 실제 픽셀 크기 검증
    from PIL import Image
    for name, size in SIZES:
        with Image.open(ICONS / name) as im:
            assert im.size == (size, size), (name, im.size)
            assert im.mode in ('RGB', 'RGBA'), (name, im.mode)
            if name == 'apple-touch-icon.png':
                assert im.mode == 'RGB' or im.convert('RGBA').getextrema()[3][0] == 255, '애플 아이콘은 불투명해야 합니다'
            print('확인', name, im.size, im.mode)


if __name__ == '__main__':
    sys.exit(main())
