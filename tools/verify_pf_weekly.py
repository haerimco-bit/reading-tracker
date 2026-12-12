#!/usr/bin/env python3
"""검증 — 포트폴리오 › Weekly 결과분석 표 (월~일 주간 합계·일평균·sticky 열·주 이동)

사용:
    python3 tools/serve_and_run.py 8823 python3 tools/verify_pf_weekly.py
    python3 tools/verify_pf_weekly.py https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8823/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'pf-weekly'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()   # d(0)=오늘(토) … d(5)=월, d(6)=지난주 일


def note(date, pf=None, items=None):
    it = {k: {'min': 0, 'memo': ''} for k in ('stream', 'listen', 'engRead', 'koreanRead', 'math', 'exercise', 'piano')}
    for k, v in (items or {}).items():
        it[k] = {'min': v, 'memo': ''}
    return {'id': 'n_eunwoo_' + date, 'who': 'eunwoo', 'date': date, 'items': it,
            'pfItems': {k: {'min': v, 'memo': ''} for k, v in (pf or {}).items()},
            'draftItems': None, 'ts': 1}


# 이번 주(월~일) 가짜 기록 — 책벌레 기록(집중듣기 15분)도 섞어 자동 합산을 확인한다
NOTES = [
    note(d(5), {'video': 90, 'engRead': 40, 'math': 20}),
    note(d(4), {'video': 90, 'engRead': 40, 'math': 15}, {'listen': 15}),
    note(d(3), {'video': 90, 'engRead': 30, 'math': 20}),
    note(d(2), {'video': 90, 'engRead': 40, 'math': 20, 'koreanRead': 10}),
    note(d(1), {'video': 30, 'engListen': 35, 'engRead': 30, 'math': 20, 'exercise': 60}),
    note(d(6), {'video': 120, 'engRead': 20, 'piano': 45}),          # 지난주 일요일
]
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'notes': NOTES, 'bookPages': {},
         'owned': [], 'listening': [], 'customVideos': [], 'challenges': {}, 'reading': []}

errors, result = [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def hm(m):
    if m <= 0:
        return '-'
    h, mm = divmod(int(m), 60)
    if h == 0:
        return '%dm' % mm
    return '%dh%sm' % (h, mm if mm else '00')


def rows(page):
    return page.eval_on_selector_all('#pfWeeklyBody tr', """trs => trs.map(tr => {
        const name = tr.querySelector('.pf-wk-name').textContent.trim();
        return [name, ...Array.from(tr.querySelectorAll('td')).map(td => td.textContent.trim())];
    })""")


def cell(page, name, col):
    for r in rows(page):
        if r[0] == name:
            return r[col]
    return None


def main(width, height=844, mobile=True):
    ctx_args = dict(viewport={'width': width, 'height': height}, device_scale_factor=2, is_mobile=mobile, has_touch=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
        ctx = b.new_context(**ctx_args)
        ctx.add_init_script("try{if(!localStorage.getItem('chaeknamu.state.v1'))localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        page.goto(URL, wait_until='networkidle')
        page.wait_for_timeout(1500)
        page.click('.tabbar button[data-view="portfolio"]')
        page.wait_for_timeout(1200)

        tag = '%s-%d' % (TAG, width)
        check('[%d] #pfWeeklyWrap 존재' % width, page.locator('#pfWeeklyWrap').count() == 1)
        check('[%d] 학습노트(.pf-editor) 바로 아래' % width,
              page.evaluate("""() => {
                  const ed = document.querySelector('#view-portfolio .pf-editor');
                  const wk = document.querySelector('#pfWeeklyWrap');
                  if (!ed || !wk) return false;
                  return ed.nextElementSibling === wk && ed.parentElement === wk.parentElement;
              }"""))
        check('[%d] 주간 범위 12.7 ~ 12.13' % width,
              page.inner_text('#pfWeeklyRange').replace(' ', '') == '12.7~12.13', page.inner_text('#pfWeeklyRange'))

        # 헤더 요일·날짜
        heads = page.eval_on_selector_all('#pfWeeklyTable thead th', 'ths => ths.map(t => t.textContent.replace(/\\s+/g, " ").trim())')
        check('[%d] 헤더 10칸' % width, len(heads) == 10, heads)
        check('[%d] 월~일 날짜 헤더' % width,
              heads[1:8] == ['12.7월', '12.8화', '12.9수', '12.10목', '12.11금', '12.12토', '12.13일'], heads)
        check('[%d] 주간합계·일평균 열' % width, heads[8:] == ['주간합계', '일평균'], heads[8:])
        check('[%d] 계획·달성률 열 없음' % width, '계획' not in ' '.join(heads) and '달성률' not in ' '.join(heads))

        # 행 구성: 영어 과목 → 영어합계 → 영어외 과목 → 영어외합계 → 합계
        names = [r[0] for r in rows(page)]
        check('[%d] 행 순서' % width,
              names == ['흘려듣기', '집중듣기', '영어책읽기', '영어워크북', '영어합계', '한글책읽기', '수학', '운동', '피아노', '영어외합계', '합계'], names)

        # 값 계산
        expect = {
            ('흘려듣기', 1): hm(90), ('흘려듣기', 8): hm(390), ('흘려듣기', 9): hm(390 // 6),
            ('집중듣기', 2): hm(15), ('집중듣기', 5): hm(35), ('집중듣기', 8): hm(50), ('집중듣기', 9): hm(50 // 6),
            ('영어책읽기', 8): hm(180), ('영어워크북', 8): '-',
            ('영어합계', 1): hm(130), ('영어합계', 3): hm(120), ('영어합계', 5): hm(95), ('영어합계', 8): hm(620), ('영어합계', 9): hm(620 // 6),
            ('한글책읽기', 4): hm(10), ('한글책읽기', 8): hm(10),
            ('수학', 8): hm(95), ('수학', 9): hm(95 // 6),
            ('운동', 5): hm(60), ('운동', 8): hm(60),
            ('피아노', 8): '-',
            ('영어외합계', 8): hm(165), ('영어외합계', 9): hm(165 // 6),
            ('합계', 8): hm(785), ('합계', 9): hm(785 // 6),
            ('합계', 7): '-',   # 일요일(12.13) 기록 없음
        }
        for (name, col), want in expect.items():
            got = cell(page, name, col)
            check('[%d] %s %s = %s' % (width, name, heads[col], want), got == want, got)

        # 0분은 -
        zero_cells = page.eval_on_selector_all('#pfWeeklyBody td.pf-wk-cell.z', 'tds => tds.map(t => t.textContent.trim())')
        check('[%d] 0분은 –' % width, zero_cells and set(zero_cells) == {'-'}, set(zero_cells))

        # sticky 첫 열 + 가로 스크롤
        sticky = page.evaluate("""() => {
            const th = document.querySelector('#pfWeeklyBody th.pf-wk-name');
            const cs = getComputedStyle(th);
            return {pos: cs.position, left: cs.left, bg: cs.backgroundColor};
        }""")
        check('[%d] 과목 열 sticky left:0' % width, sticky['pos'] == 'sticky' and sticky['left'] == '0px', sticky)
        sc = page.evaluate("""() => {
            const el = document.querySelector('#pfWeeklyScroll');
            el.scrollLeft = 250;
            const th = document.querySelector('#pfWeeklyBody th.pf-wk-name').getBoundingClientRect();
            const box = el.getBoundingClientRect();
            return {overflow: getComputedStyle(el).overflowX, scroll: el.scrollWidth, client: el.clientWidth,
                    delta: Math.round(th.left - box.left), scrolled: el.scrollLeft};
        }""")
        check('[%d] 가로 스크롤 동작' % width, sc['overflow'] == 'auto' and sc['scroll'] > sc['client'] and sc['scrolled'] > 0, sc)
        check('[%d] 스크롤해도 과목 열 고정(Δ<2px)' % width, abs(sc['delta']) < 2, sc)
        check('[%d] 표가 화면 밖으로 넘치지 않음' % width,
              page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"))
        page.evaluate("() => { document.querySelector('#pfWeeklyScroll').scrollLeft = 0; }")

        # 주 이동 ◀ / ▶
        page.click('#btnPfWeekPrev')
        page.wait_for_timeout(500)
        check('[%d] ◀ 지난주 범위' % width, page.inner_text('#pfWeeklyRange').replace(' ', '') == '11.30~12.6', page.inner_text('#pfWeeklyRange'))
        r = rows(page)
        check('[%d] 지난주 흘려듣기 합계 2h00m' % width, r[0][8] == hm(120), r[0])
        check('[%d] 지난주 일평균(7일) 17m' % width, r[0][9] == hm(120 // 7), r[0])
        check('[%d] 지난주 피아노 45m' % width, cell(page, '피아노', 8) == '45m', cell(page, '피아노', 8))
        page.screenshot(path=os.path.join(SHOT, '%s-prevweek.png' % tag), full_page=True)

        page.click('#btnPfWeekNext')
        page.wait_for_timeout(400)
        page.click('#btnPfWeekNext')
        page.wait_for_timeout(500)
        check('[%d] ▶ 다음주 범위' % width, page.inner_text('#pfWeeklyRange').replace(' ', '') == '12.14~12.20', page.inner_text('#pfWeeklyRange'))
        r = rows(page)
        check('[%d] 미래 주는 전부 –' % width, all(c == '-' for row in r for c in row[1:]), r[0])
        page.click('#btnPfWeekPrev')
        page.wait_for_timeout(500)
        check('[%d] 이번 주로 복귀' % width, page.inner_text('#pfWeeklyRange').replace(' ', '') == '12.7~12.13', page.inner_text('#pfWeeklyRange'))

        # 날짜를 고르면 그 주로 따라간다
        page.click('#pfCalGrid .pf-cal-cell[data-date="%s"]' % d(7))   # 지난주 금요일
        page.wait_for_timeout(700)
        wk = page.inner_text('#pfWeeklyRange').replace(' ', '')
        check('[%d] 날짜 선택 시 그 주로 이동' % width, wk == '11.30~12.6', wk)
        page.click('#pfCalGrid .pf-cal-cell[data-date="%s"]' % d(1))
        page.wait_for_timeout(700)
        check('[%d] 이번 주 날짜 선택 시 복귀' % width, page.inner_text('#pfWeeklyRange').replace(' ', '') == '12.7~12.13', page.inner_text('#pfWeeklyRange'))

        # 보기 모드에서도 아래에 그대로
        page.click('#btnPfView')
        page.wait_for_timeout(700)
        check('[%d] 학습노트 보기에서도 표시' % width, page.is_visible('#pfWeeklyWrap') and cell(page, '합계', 8) == hm(785), cell(page, '합계', 8))
        page.click('#btnPfWrite')
        page.wait_for_timeout(600)
        check('[%d] 학습노트 쓰기에서도 표시' % width, page.is_visible('#pfWeeklyWrap') and cell(page, '합계', 8) == hm(785))

        # 오늘 열 강조
        check('[%d] 오늘 열 표시' % width,
              page.evaluate("() => !!document.querySelector('#pfWeeklyTable thead th.today') && !!document.querySelector('#pfWeeklyBody td.today')"))

        # 입력을 누르면 표가 바로 따라오는지 (오늘 수학 30분 추가)
        page.click('#pfCalGrid .pf-cal-cell[data-date="%s"]' % d(0))
        page.wait_for_timeout(700)
        page.locator('#pfWriteBody .pf-wblock', has_text='수학').first.locator('button[data-quick="30"]').click()
        page.wait_for_timeout(400)
        page.click('#btnPfCommit')
        page.wait_for_timeout(900)
        check('[%d] 입력 후 오늘 칸 즉시 반영(수학 30m)' % width, cell(page, '수학', 6) == '30m', cell(page, '수학', 6))
        check('[%d] 입력 후 합계 증가(13h35m)' % width, cell(page, '합계', 8) == hm(815), cell(page, '합계', 8))

        page.locator('#pfWeeklyWrap').scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(SHOT, '%s.png' % tag), full_page=True)
        page.locator('#pfWeeklyWrap').screenshot(path=os.path.join(SHOT, '%s-card.png' % tag))

        # 콘솔 오류는 마지막에 한 번만
        b.close()


main(390)
main(360)
print('콘솔 오류:', errors[:5])
check('콘솔 오류 0', len(errors) == 0, errors[:5])

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS (%d checks)' % len(result['checks']) if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, '%s-result.json' % TAG), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
