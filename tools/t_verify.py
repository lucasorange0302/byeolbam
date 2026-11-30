#!/usr/bin/env python3
"""별너울 계산 정확성 점검 (계산기·박명·월출몰) — 실측값만 기록"""
import asyncio, json, math, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE', 'http://127.0.0.1:8765')
OUT = {'checks': []}


def ok(name, cond, detail=''):
    OUT['checks'].append({'name': name, 'ok': bool(cond), 'detail': detail})
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail) if detail != '' else ''))


# ---------------- 독립 계산(파이썬) — Meeus 저정밀 태양 위치 ----------------
def jd_from_utc(y, m, d, hh=0, mm=0):
    if m <= 2:
        y -= 1; m += 12
    a = y // 100
    b = 2 - a + a // 4
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5 + (hh + mm / 60) / 24


def sun_alt(jd, lat, lon):
    n = jd - 2451545.0
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians((L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    eps = math.radians(23.439 - 0.0000004 * n)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * n) % 24
    lst = math.radians((gmst * 15 + lon) % 360)
    H = lst - ra
    phi = math.radians(lat)
    alt = math.asin(math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(H))
    return math.degrees(alt), math.degrees(dec)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(viewport={'width': 1280, 'height': 900})).new_page()
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)))
        await pg.goto(BASE + '/desktop.html', wait_until='load')
        await pg.wait_for_timeout(1200)

        # 고정 시각·관측지(오산)
        await pg.evaluate("window.OneulBam.setViewDate('2026-11-27','22:00')")
        await pg.wait_for_timeout(800)
        info = await pg.evaluate("""() => {
          const st = window.OneulBam.state;
          const c = st.last || window.OneulBam.computeNight();
          const f = (jd) => jd == null ? null : new Date((jd - 2440587.5) * 86400000).toISOString();
          const n = c.night || {};
          return { site: st.site, date: st.dateStr,
                   sunset: f(n.sunset), sunrise: f(n.sunrise),
                   civil: Object.fromEntries(Object.entries(n.civil || {}).map(([k, v]) => [k, f(v)])),
                   astro: Object.fromEntries(Object.entries(n.astro || {}).map(([k, v]) => [k, f(v)])),
                   moonRise: f(n.moonRise), moonSet: f(n.moonSet),
                   phase: c.phase, score: c.score };
        }""")
        print('site', info['site'])

        # 1) 박명: 보고된 천문박명 저녁 시각의 태양 고도 (앱 계산)
        astro_dusk = (info.get('astro') or {}).get('dusk') if isinstance(info.get('astro'), dict) else None
        lat, lon = info['site']['lat'], info['site']['lon']
        alt_app = await pg.evaluate("""(iso) => {
          const st = window.OneulBam.state;
          const jd = new Date(iso).getTime() / 86400000 + 2440587.5;
          const s = window.Astro.sunPos(jd);
          return window.Astro.equatorialToHorizontal(s.raH, s.decD, st.site.lat, st.site.lon, jd).alt;
        }""", astro_dusk)
        ok('천문박명(-18°) 시각의 태양 고도(앱)', astro_dusk is not None and abs(alt_app + 18) < 0.35,
           f'{alt_app:.2f}°')

        # 2) 독립 계산으로 같은 시각 태양 고도
        import datetime as dt
        t = dt.datetime.fromisoformat(astro_dusk.replace('Z', '+00:00'))
        jd = jd_from_utc(t.year, t.month, t.day, t.hour, t.minute + t.second / 60)
        alt_py, dec_py = sun_alt(jd, lat, lon)
        ok('같은 시각 독립 계산 태양 고도(-18° 근사)', abs(alt_py + 18) < 0.45, f'{alt_py:.2f}°')
        # 3) 태양 적위(2026-11-27) ≈ -21.1°
        _, dec_app = await pg.evaluate("""(jd) => { const s = window.Astro.sunPos(jd); return [s.raH, s.decD]; }""", jd - 0.25)
        ok('태양 적위(11월 27일) ≈ -21.1°', abs(dec_app + 21.1) < 0.5, f'앱 {dec_app:.2f}° / 독립 {dec_py:.2f}°')

        # 4) 월출 시각의 달 고도 = 0° 부근 (h0=0 유지)
        moon_alt = await pg.evaluate("""(iso) => {
          const st = window.OneulBam.state;
          const jd = new Date(iso).getTime() / 86400000 + 2440587.5;
          const m = window.Astro.moonPos(jd);
          return window.Astro.equatorialToHorizontal(m.raH, m.decD, st.site.lat, st.site.lon, jd).alt;
        }""", info['moonRise'])
        ok('월출 시각의 달 고도 ≈ 0°', info['moonRise'] and abs(moon_alt) < 0.6, f'{moon_alt:.2f}°')

        # 5) 광학 계산기 — 130mm / 650mm / 25mm / 50°
        await pg.evaluate("location.hash='#lab'")
        await pg.wait_for_timeout(500)

        vals = await pg.evaluate("""() => {
          const set = (id, v) => { const el = document.getElementById(id); if (el) { el.value = v; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); } };
          set('opAperture', 130); set('opFocal', 650); set('opEyepiece', 25); set('opAfov', 50);
          const t = (id) => (document.getElementById(id) || {}).textContent || '';
          return { mag: t('opMag'), tfov: t('opTfov'), exit: t('opExit'), fratio: t('opFratio'),
                   limit: t('opLimit'), dawes: t('opDawes'), maxmag: t('opMaxMag') };
        }""")
        print(vals)
        ok('배율 = 650/25 = 26배', '26' in vals['mag'], vals['mag'])
        ok('실시야 = 50/26 = 1.9°', '1.9' in vals['tfov'], vals['tfov'])
        ok('사출동공 = 130/26 = 5.0mm', '5.0' in vals['exit'] or '5mm' in vals['exit'] or '5 ' in vals['exit'], vals['exit'])
        ok('광속비 f/5', '5' in vals['fratio'], vals['fratio'])
        ok('다우스 분해능 = 116/130 = 0.89″', '0.89' in vals['dawes'] or '0.9' in vals['dawes'], vals['dawes'])
        ok('최대 유효 배율 ≈ 260배', '260' in vals['maxmag'], vals['maxmag'])

        # 6) 노출 계산기 — 24mm f/2.8 FF 12MP

        ex = await pg.evaluate("""() => {
          const set = (id, v) => { const el = document.getElementById(id); if (el) { el.value = v; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); } };
          set('exFocal', 24); set('exAperture', 2.8); set('exMp', 12); set('exDec', 0);
          const sel = document.getElementById('exSensor');
          if (sel) { sel.value = '36,24'; sel.dispatchEvent(new Event('change', {bubbles:true})); }
          const t = (id) => (document.getElementById(id) || {}).textContent || '';
          return { npf: t('exNpf'), r500: t('exRule500'), pitch: t('exPitch'), scale: t('exScale') };
        }""")
        print(ex)
        ok('화소 피치(FF 12MP ≈ 8.5µm)', '8.4' in ex['pitch'] or '8.5' in ex['pitch'] or '8.6' in ex['pitch'], ex['pitch'])
        ok('500 규칙 = 500/24 ≈ 21초', '20' in ex['r500'] or '21' in ex['r500'], ex['r500'])
        ok('NPF·500 규칙 값 표시', '초' in ex['npf'] and '초' in ex['r500'], f"NPF {ex['npf']} / 500 {ex['r500']}")

        # 7) Bortle 추정 라벨 존재
        bort = await pg.evaluate("""() => {
          const el = document.querySelector('.bortle-grid, #bortleGrid');
          return el ? el.innerText.slice(0, 120) : '';
        }""")
        ok('Bortle 등급 안내 존재', len(bort) > 10, bort.replace('\\n', ' / ')[:80])

        ok('JS 예외 0', not errors, errors[:2])
        await b.close()

    json.dump(OUT, open('/tmp/verify_result.json', 'w'), ensure_ascii=False, indent=1)


asyncio.run(main())
