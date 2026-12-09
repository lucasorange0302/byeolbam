#!/usr/bin/env python3
"""별너울 퀴즈 온라인 랭킹 — 실서버(Vercel·GitHub Pages) 검증.

  python3 tools/test_quiz_live.py https://parallax-kr.vercel.app https://lucasorange0302.github.io/parallax

확인하는 것
  1) 인트로에 종목별 내 최고 기록·온라인 TOP 20 이 뜨고, 종목을 바꾸면 함께 바뀝니다
  2) '전체 도감' 옆 확장 성도·Gaia 미포함 고지
  3) 퀴즈 완료 → 닉네임 등록 → Supabase 반영(내 순위·TOP 20 갱신) → 새로고침 뒤에도 유지
  4) 콘솔 오류 0건
"""
import sys
import time

from playwright.sync_api import sync_playwright

UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


def run(base):
    base = base.rstrip('/') + '/'
    out, fail = [], []

    def check(name, cond, detail=''):
        out.append(('OK  ' if cond else 'FAIL') + '  ' + name + (('  · ' + str(detail)) if detail else ''))
        if not cond:
            fail.append(name)

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                            user_agent=UA, locale='ko-KR', timezone_id='Asia/Seoul')
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg.goto(base + 'mobile.html', wait_until='domcontentloaded')
        pg.wait_for_timeout(1600)
        if pg.is_visible('a.tab-item[data-nav="catalog"]'):
            pg.click('a.tab-item[data-nav="catalog"]')
        else:
            pg.click('a.nav-link[data-nav="catalog"]')
        pg.wait_for_timeout(400)
        pg.click('#tabQuiz')
        pg.wait_for_selector('#quizShell .quiz-intro', timeout=20000)
        pg.wait_for_timeout(3000)

        ver = pg.inner_text('#appVer') if pg.locator('#appVer').count() else ''
        check('수정판 표기 v3.2', 'v3.2' in ver, ver)
        intro = pg.inner_text('#quizRank')
        check('인트로 온라인 랭킹 카드', '온라인 전체 랭킹' in intro, intro.replace('\n', ' | ')[:100])
        check('인트로 종목 표시', '대표 도감 · 쉬움 · 10문제' in intro, intro.replace('\n', ' | ')[:80])
        note = pg.inner_text('.quiz-scopes [data-scope="3"]')
        check("'전체 도감' 확장 성도·Gaia 미포함", '확장 성도·Gaia 미포함' in note, note.replace('\n', ' '))

        pg.click('.quiz-diffs [data-level="2"]')
        pg.wait_for_timeout(300)
        pg.click('.quiz-counts [data-count="5"]')
        pg.wait_for_timeout(3200)
        r2 = pg.inner_text('#quizRank')
        check('종목 바꾸면 랭킹 카드도 바뀜', '대표 도감 · 보통 · 5문제' in r2, r2.replace('\n', ' | ')[:80])

        pg.click('#quizStart')
        pg.wait_for_selector('#quizShell .quiz-play', timeout=20000)
        n = pg.evaluate('window.ByeolQuiz.state.qs.length')
        for i in range(n):
            pg.wait_for_selector('.quiz-opt', timeout=15000)
            pg.click('.quiz-opt >> nth=0')
            pg.wait_for_selector('#qfNext', timeout=15000)
            pg.wait_for_timeout(300)
            pg.click('#qfNext')
            pg.wait_for_timeout(150)
        pg.wait_for_selector('#quizShell .quiz-done', timeout=20000)
        dur = pg.inner_text('.quiz-dur')
        check('결과: 걸린 시간', '걸린 시간' in dur, dur)

        nick = '실서버%d' % (int(time.time()) % 1000)
        pg.fill('#quizNick', nick)
        pg.click('#quizNickSend')
        pg.wait_for_timeout(3000)
        sent = pg.inner_text('#quizRank')
        sent_line = pg.inner_text('.quiz-sent') if pg.locator('.quiz-sent').count() else '(없음)'
        check('등록 성공 · 내 순위', nick in sent and '위' in sent_line, sent_line)
        check('등록 직후 TOP 20 에 내 행 강조', pg.locator('.qr-row.is-me').count() >= 1,
              pg.locator('.qr-row').count())

        pg.reload(wait_until='domcontentloaded')
        pg.wait_for_timeout(1400)
        if pg.is_visible('a.tab-item[data-nav="catalog"]'):
            pg.click('a.tab-item[data-nav="catalog"]')
        else:
            pg.click('a.nav-link[data-nav="catalog"]')
        pg.wait_for_timeout(400)
        pg.click('#tabQuiz')
        pg.wait_for_selector('#quizShell .quiz-intro', timeout=20000)
        pg.click('.quiz-diffs [data-level="2"]')
        pg.wait_for_timeout(300)
        pg.click('.quiz-counts [data-count="5"]')
        pg.wait_for_timeout(3200)
        after = pg.inner_text('#quizRank')
        check('새로고침 뒤에도 TOP 20 유지', nick in after, after.replace('\n', ' | ')[:110])
        best = pg.inner_text('#quizBest')
        check('내 기기 최고 기록 표시', '최고 기록' in best and '아직 없음' not in best, best)

        real = [e for e in errs if 'Failed to load resource' not in e]
        check('콘솔 오류 0건', len(real) == 0, real[:3])
        pg.screenshot(path='/workspace/screenshots/quiz-rank/live_%s.png' % base.split('//')[1].split('.')[0],
                      full_page=False)
        b.close()
    print('\n  '.join(['==' + base] + out))
    return fail


def main():
    fails = []
    for base in sys.argv[1:]:
        fails += run(base)
    print('\n실패:', fails if fails else '없음')
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
