#!/usr/bin/env python3
"""검증 — 설정 › 포트폴리오 과목 관리 (추가 · 이름 수정 · 순서 · 삭제 → 학습노트 즉시 반영)

사용:
    python3 tools/serve_and_run.py 8819 python3 tools/verify_pf_subjects.py [URL]
    python3 tools/verify_pf_subjects.py https://haerimco-bit.github.io/reading-tracker/index.html
"""
import json, os, sys, datetime
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8819/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'pf-subjects'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

books = json.load(open('/workspace/reading-tracker/data/books.json'))['books']
ko = next(b for b in books if (b.get('level') or '').startswith('JK') and b.get('pages'))
today = datetime.date.today()
d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
STATE = {'v': 1, 'seeded': True,
         'reads': [{'id': 'r1', 'bid': ko['id'], 'who': 'eunwoo', 'date': d(3), 'startPage': '1', 'endPage': '20', 'ts': 1}],
         'custom': [], 'notes': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': []}

errors, result = [], {'url': URL, 'checks': {}}


def check(name, ok, detail=''):
    result['checks'][name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def subj_names(page, sel):
    return page.eval_on_selector_all(sel, 'els => els.map(e => e.value || e.textContent.trim())')


def pf_rows(page):
    return page.eval_on_selector_all('#pfWriteBody .pf-wtitle',
                                     'els => els.map(e => e.textContent.trim())')


def pf_view_rows(page):
    return page.eval_on_selector_all('#pfViewBody .pf-vname',
                                     'els => els.map(e => e.textContent.trim())')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{if(!localStorage.getItem('chaeknamu.state.v1'))localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(1300)

    # ---------- 설정 화면 기본 목록 ----------
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(900)
    check('설정에 과목 관리 카드', page.locator('#pfSubjectCard').count() == 1)
    names = subj_names(page, '#pfSubjList .pf-subj-name')
    check('기본 직접 입력 과목 4개', names == ['영어 > 영어워크북', '수학', '운동', '피아노'], names)
    locked = page.eval_on_selector('.pf-subj-locked', 'el => el.textContent')
    check('책벌레 전용 과목은 수정 불가로 안내', '흘려듣기' in locked and '한글책읽기' in locked, locked)

    # ---------- 새 과목 추가 ----------
    page.fill('#pfSubjNew', '태권도')
    page.click('#btnPfSubjAdd')
    page.wait_for_timeout(700)
    names = subj_names(page, '#pfSubjList .pf-subj-name')
    check('태권도 추가 후 설정 목록 5개', names == ['영어 > 영어워크북', '수학', '운동', '피아노', '태권도'], names)
    saved = page.evaluate("JSON.parse(localStorage.getItem('chaeknamu.state.v1')).pfSubjects")
    check('localStorage에 저장됨', isinstance(saved, list) and saved[-1]['name'] == '태권도', saved[-1] if isinstance(saved, list) and saved else saved)
    page.screenshot(path=os.path.join(SHOT, 'live-settings.png'))
    page.screenshot(path=os.path.join(SHOT, f'{TAG}-settings.png'), full_page=True)

    # ---------- 포트폴리오 학습노트 쓰기에 즉시 반영 ----------
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1000)
    check('학습노트 쓰기에 태권도 표시', '태권도' in pf_rows(page), pf_rows(page))
    page.click('#btnPfView')
    page.wait_for_timeout(800)
    check('학습노트 보기에 태권도 표시', '태권도' in pf_view_rows(page), pf_view_rows(page))
    page.click('#btnPfWrite')
    page.wait_for_timeout(600)

    # 태권도에 시간을 기록한 뒤 삭제해도 기록이 깨지지 않는지
    row = page.locator('#pfWriteBody .pf-wblock', has_text='태권도').first
    row.locator('button[data-quick="30"]').click()
    page.wait_for_timeout(500)
    page.click('#btnPfCommit')
    page.wait_for_timeout(900)
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(1000)
    vals = page.evaluate("""() => {
        const st = JSON.parse(localStorage.getItem('chaeknamu.state.v1'));
        const n = (st.notes || []).find(x => x.who === 'eunwoo');
        return n ? (n.pfItems || {}) : null;
    }""")
    has_note = bool(vals) and any(k.startswith('x_') and (v or {}).get('min') == 30 for k, v in vals.items())
    check('태권도 30분 기록 저장', has_note, vals)

    # ---------- 이름 수정 ----------
    page.wait_for_timeout(600)
    math_row = page.locator('#pfSubjList .pf-subj-row').filter(has=page.locator('input[value="수학"]')).first
    math_row.locator('.pf-subj-name').fill('수학(연산)')
    math_row.locator('.pf-subj-name').press('Enter')
    page.wait_for_timeout(700)
    names = subj_names(page, '#pfSubjList .pf-subj-name')
    check('수학 → 수학(연산) 이름 수정', '수학(연산)' in names, names)

    # ---------- 순서 이동 ----------
    first = names[0]
    page.locator('#pfSubjList .pf-subj-row').first.locator('.ps-move[data-move="1"]').click()
    page.wait_for_timeout(700)
    names2 = subj_names(page, '#pfSubjList .pf-subj-name')
    check('아래로 이동으로 순서 변경', names2[0] == names[1] and names2[1] == first, (names, names2))

    # ---------- 삭제 ----------
    tag_row = page.locator('#pfSubjList .pf-subj-row').filter(has=page.locator('input[value="태권도"]')).first
    tag_row.locator('.ps-del').click()
    page.wait_for_timeout(700)
    names3 = subj_names(page, '#pfSubjList .pf-subj-name')
    check('태권도 삭제 후 목록 4개', '태권도' not in names3 and len(names3) == 4, names3)
    page.click('.tabbar button[data-view="portfolio"]')
    page.wait_for_timeout(1000)
    check('학습노트에서도 태권도 사라짐', '태권도' not in pf_rows(page), pf_rows(page))
    page.click('#btnPfView')
    page.wait_for_timeout(700)
    check('보기 모드에서도 태권도 없음', '태권도' not in pf_view_rows(page), pf_view_rows(page))
    kept = page.evaluate("""() => {
        const st = JSON.parse(localStorage.getItem('chaeknamu.state.v1'));
        const n = (st.notes || []).find(x => x.who === 'eunwoo');
        return n ? Object.keys(n.pfItems || {}).filter(k => k.startsWith('x_')).length : -1;
    }""")
    check('삭제해도 지난 기록 데이터는 보존', kept >= 1, kept)

    # ---------- 새로고침 후에도 목록 유지 ----------
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(1300)
    page.click('.tabbar button[data-view="settings"]')
    page.wait_for_timeout(800)
    names4 = subj_names(page, '#pfSubjList .pf-subj-name')
    check('새로고침 후 목록 유지', '수학(연산)' in names4 and '태권도' not in names4, names4)

    check('콘솔 오류 0', len(errors) == 0, errors[:5])
    b.close()

failed = [k for k, v in result['checks'].items() if not v['ok']]
print('\n결과:', 'ALL PASS' if not failed else 'FAIL — ' + ', '.join(failed))
json.dump(result, open(os.path.join(SHOT, f'{TAG}-result.json'), 'w'), ensure_ascii=False, indent=2)
sys.exit(0 if not failed else 1)
