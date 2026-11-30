#!/usr/bin/env python3
"""별너울 퀴즈 — 단일 파일판(file://) 오프라인 동작 검증.

  · 퀴즈는 그대로 시작·진행·채점됩니다
  · 내 기기 최고 기록(localStorage)은 저장·표시됩니다
  · 온라인 랭킹 영역은 조용히 안내 문구로 바뀌고, 네트워크 요청은 0건입니다
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


def main():
    url = (BASE / '별너울지도.html').resolve().as_uri()
    ok = True
    results = []

    def check(name, cond, detail=''):
        nonlocal ok
        results.append(('OK  ' if cond else 'FAIL') + '  ' + name + (('  · ' + str(detail)) if detail else ''))
        if not cond:
            ok = False

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                            user_agent=UA, locale='ko-KR')
        pg = ctx.new_page()
        errs, reqs = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        pg.on('request', lambda r: reqs.append(r.url) if 'supabase' in r.url else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1500)
        check('file:// 로 열림', pg.url.startswith('file:'), pg.url[:40])
        pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
        pg.wait_for_timeout(400)
        pg.click('#tabQuiz')
        pg.wait_for_selector('#quizShell .quiz-intro', timeout=15000)
        pg.wait_for_timeout(1200)
        rank = pg.inner_text('#quizRank')
        check('랭킹 영역 — 오프라인 안내', '오프라인' in rank, rank.replace('\n', ' | ')[:110])
        check('랭킹 영역 — 네트워크 요청 0건', len(reqs) == 0, reqs[:2])

        pg.click('.quiz-diffs [data-level="1"]')
        pg.wait_for_timeout(200)
        pg.click('.quiz-counts [data-count="5"]')
        pg.wait_for_timeout(200)
        pg.click('#quizStart')
        pg.wait_for_selector('.quiz-play', timeout=15000)
        n = pg.evaluate('window.ByeolQuiz.state.qs.length')
        for i in range(n):
            pg.wait_for_selector('.quiz-opt', timeout=10000)
            pg.click('.quiz-opt >> nth=0')
            pg.wait_for_selector('#qfNext', timeout=10000)
            pg.wait_for_timeout(200)
            pg.click('#qfNext')
            pg.wait_for_timeout(120)
        pg.wait_for_selector('.quiz-done', timeout=15000)
        check('오프라인에서도 퀴즈 완료', '걸린 시간' in pg.inner_text('.quiz-dur'), pg.inner_text('.quiz-dur'))
        rec = pg.evaluate('JSON.stringify(window.ByeolQuiz.bestRec(1,1,5))')
        check('내 최고 기록 저장', rec != 'null', rec)
        if pg.locator('#quizNick').count():
            pg.fill('#quizNick', '오프라인별')
            pg.click('#quizNickSend')
            pg.wait_for_timeout(600)
            check('오프라인에서 랭킹 등록 불가 안내', '오프라인' in pg.inner_text('#quizNickMsg'),
                  pg.inner_text('#quizNickMsg'))
        # 단일 파일판은 다른 기능(사진 목록 manifest 등)이 file:// fetch 를 시도해 콘솔에 남깁니다 — 퀴즈·랭킹과 무관한 기존 동작.
        quiz_errs = [e for e in errs if 'supabase' in e or 'ByeolQuiz' in e or 'quiz.js' in e]
        check('퀴즈·랭킹 관련 콘솔 오류 0건', len(quiz_errs) == 0, quiz_errs[:3])
        b.close()
    print('\n'.join(results))
    print('\n%d/%d 통과' % (sum(1 for r in results if r.startswith('OK')), len(results)))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
