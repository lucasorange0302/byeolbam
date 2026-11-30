#!/usr/bin/env python3
"""별너울 학습관 — 4방위(남·북·동·서) 하늘 별 이동 방향 검증

관측 위도 37°(오산), 지구 자전만 고려해
  별의 적경 α · 적위 δ  →  지평선 좌표(방위 A, 고도 h)
로 바꾸고, 1시간 뒤와 비교해 **화면상 이동 벡터**를 구합니다.

화면 좌표 규칙(관측자가 A0 방위를 바라봄, 하늘을 올려다봄):
  x = A - A0   (오른쪽 +)      y = -h  (화면은 아래가 +, 고도가 높을수록 위)
따라서 화면 속도 = ( dA/dt , -dh/dt )  [도/시간]

  python3 tools/sky_motion_check.py
"""
import math

LAT = 37.0
DECS = [5, 20, 35, 50, 65, 75, 85]
RAS = list(range(0, 360, 15))


def altaz(ra, dec, lst, lat=LAT):
    """적경(도)·적위(도)·항성시(도) → (방위, 고도) 도."""
    H = math.radians((lst - ra) % 360)
    d = math.radians(dec)
    p = math.radians(lat)
    sh = math.sin(d) * math.sin(p) + math.cos(d) * math.cos(p) * math.cos(H)
    h = math.asin(max(-1, min(1, sh)))
    az = math.atan2(-math.cos(d) * math.sin(H),
                    math.sin(d) * math.cos(p) - math.cos(d) * math.sin(p) * math.cos(H))
    return math.degrees(az) % 360, math.degrees(h)


def vec(ra, dec, lst):
    a1, h1 = altaz(ra, dec, lst)
    a2, h2 = altaz(ra, dec, lst + 15.041)      # 1시간 뒤(항성시)
    da = ((a2 - a1 + 180) % 360) - 180
    dh = h2 - h1
    return a1, h1, da, dh


def facing(A, A0):
    """관측자가 A0 를 바라볼 때 별의 화면 x 위치(도)."""
    x = ((A - A0 + 180) % 360) - 180
    return x


FACES = [('남쪽', 180), ('북쪽', 0), ('동쪽', 90), ('서쪽', 270)]


def main():
    print(f'관측 위도 {LAT}° · 지구 자전만 고려(항성시 1.0027배)')
    print('화면 규칙: x = (방위 − 바라보는 방위), 오른쪽 + / y = −고도, 위 +')
    print()
    summary = {}
    for name, A0 in FACES:
        rows = []
        lst = 0.0
        while lst < 360:
            for dec in DECS:
                for ra in RAS:
                    a1, h1, da, dh = vec(ra, dec, lst)
                    if h1 <= 2 or h1 >= 88:
                        continue
                    x = facing(a1, A0)
                    if abs(x) > 35:
                        continue
                    # 화면 속도(도/시간). 방위가 180° 경계를 넘는 경우 보정
                    dx = facing(a1 + da, A0) - x
                    dy = -dh
                    rows.append((x, h1, dx, dy, ra, dec))
            lst += 6
        if not rows:
            continue
        n = len(rows)
        mx = sum(r[2] for r in rows) / n
        my = sum(r[3] for r in rows) / n
        # 화면 회전(반시계 +): 각속도 = (x*dy - y*dx)/r^2, y 는 위가 +
        rot = []
        for x, h, dx, dy in [(r[0], r[1], r[2], r[3]) for r in rows]:
            ux, uy = x, h - 45.0
            r2 = ux * ux + uy * uy
            if r2 > 60:
                rot.append((ux * dy - uy * dx) / r2)
        mean_rot = sum(rot) / len(rot) if rot else 0
        summary[name] = (n, mx, my, mean_rot)
        print(f'== {name} (방위 {A0}°) 바라봄 · 표본 {n}')
        print(f'   평균 화면 속도 : 오른쪽 {mx:+.2f} °/h, 위 {my:+.2f} °/h')
        print(f'   화면 회전      : {mean_rot:+.5f} rad/h  ({"반시계" if mean_rot > 0 else "시계"} 방향)')
        # 대표 사례: 고도 25~55, x -20..20 중 몇 개
        picks = [r for r in rows if 20 <= r[1] <= 60 and abs(r[0]) < 22]
        picks.sort(key=lambda r: (abs(r[0]), -r[1]))
        seen = set()
        print('   대표 별(방위오프셋, 고도, 화면 dx, 화면 dy):')
        for r in picks:
            key = (round(r[2]), round(r[3]))
            if key in seen:
                continue
            seen.add(key)
            print(f'     x={r[0]:+6.1f}° h={r[1]:5.1f}°  dx={r[2]:+5.2f} dy={r[3]:+5.2f}'
                  f'   (RA {r[4]}°, Dec {r[5]}°)')
            if len(seen) >= 4:
                break
        print()

    print('== 요약 (사용자 직관과 비교)')
    for name, (n, mx, my, rot) in summary.items():
        horiz = '오른쪽' if mx > 0.3 else ('왼쪽' if mx < -0.3 else '거의 없음')
        vert = '위' if my > 0.3 else ('아래' if my < -0.3 else '거의 없음')
        print(f'  {name}: 가로 {horiz}({mx:+.2f}), 세로 {vert}({my:+.2f}), '
              f'회전 {"반시계" if rot > 0 else "시계"}')
    # 북극성 고도
    a, h = altaz(0, 90, 0)
    print(f'\n북극성 고도 = {h:.2f}° (위도 {LAT}°)')


if __name__ == '__main__':
    main()
