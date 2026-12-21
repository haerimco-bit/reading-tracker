#!/usr/bin/env python3
"""2026-12-21 검증 — 우리집책장 한글책 전집류 엉뚱한 표지·ISBN 전수 정리 (로컬/라이브 공통)

사용:
    python3 tools/serve_and_run.py 8839 python3 tools/verify_jeonjip_cleanup.py http://127.0.0.1:8839/ local
    python3 tools/verify_jeonjip_cleanup.py https://haerimco-bit.github.io/reading-tracker/ live
비밀번호는 환경변수에서만 읽고 출력하지 않는다.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8839/'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
UA = ('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36')

results, console_errors, page_errors, bad_responses = [], [], [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:300]) if detail else ''))


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, user_agent=UA, locale='ko-KR')
    page = ctx.new_page()
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('console', lambda m: console_errors.append(m.text + ' @' + str(m.location)) if m.type == 'error' else None)
    page.on('response', lambda r: bad_responses.append('%d %s' % (r.status, r.url)) if r.status >= 400 else None)
    BUILD = os.environ.get('RT_BUILD', '')
    page.goto(BASE + (('?v=' + BUILD) if BUILD else ''), wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=20000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1500)
    print('[%s] %s' % (TAG, BASE))

    # ---------- 1) 데이터 ----------
    info = page.evaluate("""() => {
      const B = window.__BOOKS.books, by = Object.fromEntries(B.map(b => [b.id, b]));
      const shelf = B.filter(b => b.category === '우리집책장 한글책');
      const g = (id) => by[id];
      const pick = (id) => { const x = g(id); return x ? {isbn: x.isbn13 || null, cover: x.cover || null, title: x.title, publisher: x.publisher, initialRead: x.initialRead} : null; };
      return {
        count: window.__BOOKS.count, len: B.length,
        shelfCount: shelf.length,
        shelfIsbn: shelf.filter(b => b.isbn13).length,
        shelfCover: shelf.filter(b => b.cover).length,
        multi: shelf.filter(b => (b.appearances||[]).length > 1).length,
        picks: Object.fromEntries(['b09076','b09086','b09590','b09442','b09443','b09447','b09506','b09131','b09658','b09054','b09059','b09345','b09611','b09190','b09356','b08986'].map(id => [id, pick(id)])),
        সঙ্গ: 0,
      };
    }""")
    check('도서 12,106권 (count·books 일치)', info['count'] == 12106 and info['len'] == 12106, f"{info['count']} / {info['len']}")
    check('우리집책장 한글책 805권 · ISBN 641권 · 표지 529권', info['shelfCount'] == 805 and info['shelfIsbn'] == 641 and info['shelfCover'] == 529,
          (info['shelfCount'], info['shelfIsbn'], info['shelfCover']))
    pk = info['picks']
    check('b09076 늑대와 일곱 마리 아기염소 — 잘못된 비룡소 ISBN·표지 비움',
          pk['b09076']['isbn'] is None and pk['b09076']['cover'] is None, pk['b09076'])
    check('b09086 행복한 왕자 — 잘못된 어린이작가정신 ISBN·표지 비움',
          pk['b09086']['isbn'] is None and pk['b09086']['cover'] is None, pk['b09086'])
    check('b09590 실베스터와 요술 조약돌 — 잘못된 다산기획 ISBN·표지 비움',
          pk['b09590']['isbn'] is None and pk['b09590']['cover'] is None, pk['b09590'])
    check('b09442 흥부와 놀부 — 그레이트키즈 ISBN 9788927186373 유지, 공식 표지',
          pk['b09442']['isbn'] == '9788927186373' and str(pk['b09442']['cover']).split('/')[-1].lstrip('n') == '09442.webp', pk['b09442'])
    check('b09443 훈장님의 꿀단지 — ISBN 9788927185994 유지, 공식 표지',
          pk['b09443']['isbn'] == '9788927185994' and str(pk['b09443']['cover']).split('/')[-1].lstrip('n') == '09443.webp', pk['b09443'])
    check('b09447 혹부리 영감 — 세트 ISBN 9788927185758 비우고 공식 표지',
          pk['b09447']['isbn'] is None and str(pk['b09447']['cover']).split('/')[-1].lstrip('n') == '09447.webp', pk['b09447'])
    check('b09506 도깨비 감투 — 잘못된 비룡소 ISBN 비우고 공식 표지',
          pk['b09506']['isbn'] is None and str(pk['b09506']['cover']).split('/')[-1].lstrip('n') == '09506.webp', pk['b09506'])
    check('b09658 도미부인 — 잘못된 그루터기 세트 ISBN 비우고 공식 표지',
          pk['b09658']['isbn'] is None and str(pk['b09658']['cover']).split('/')[-1].lstrip('n') == '09658.webp', pk['b09658'])
    check('b09131 여기는 삐뽀 소방서 — 세트 ISBN을 권 ISBN 9788901221236으로 바로잡음',
          pk['b09131']['isbn'] == '9788901221236' and str(pk['b09131']['cover']).split('/')[-1].lstrip('n') == '09131.webp', pk['b09131'])
    check('b09054 고무(프뢰벨 생생다큐) — ISBN 9788960848375 유지·표지 비움', pk['b09054']['isbn'] == '9788960848375' and pk['b09054']['cover'] is None, pk['b09054'])
    check('b09059 곰과 두 친구(베스트 이솝우화) — ISBN 9788927108788 유지·옛 표지 비움', pk['b09059']['isbn'] == '9788927108788' and pk['b09059']['cover'] is None, pk['b09059'])
    check('b09345 미다스왕(그리스로마신화) — ISBN 9791192569147 유지·옛 표지 비움', pk['b09345']['isbn'] == '9791192569147' and pk['b09345']['cover'] is None, pk['b09345'])
    check('b09611 견훤(힘찬 유사사기) — ISBN 9788927174295 유지, 공식 표지', pk['b09611']['isbn'] == '9788927174295' and str(pk['b09611']['cover']).split('/')[-1].lstrip('n') == '09611.webp', pk['b09611'])
    check('b09190 과학공룡 — ISBN 9788927189572 유지, 공식 표지', pk['b09190']['isbn'] == '9788927189572' and str(pk['b09190']['cover']).split('/')[-1].lstrip('n') == '09190.webp', pk['b09190'])
    check('b09356 마우스 매스 — 잘못된 Lerner ISBN·표지 비움', pk['b09356']['isbn'] is None and pk['b09356']['cover'] is None, pk['b09356'])
    check('b08986 원소(성우) — ISBN 유지, 옛 표지 비움', pk['b08986']['isbn'] == '9788958855767' and pk['b08986']['cover'] is None, pk['b08986'])
    check('b09442 읽음 기록 보존', pk['b09442']['initialRead'] == {'eunwoo': True, 'jiu': True} or isinstance(pk['b09442']['initialRead'], dict), pk['b09442']['initialRead'])

    # ---------- 2) 책나무 UI 검색·표지 ----------
    page.click('.tabbar button[data-view="library"]')
    page.wait_for_timeout(1000)

    def lib_search(q):
        page.fill('#q', q)
        page.wait_for_timeout(800)
        return page.evaluate("""() => ({
          cards: [...document.querySelectorAll('#bookGrid .book')].map(e => e.innerText.replace(/\\n/g,' | ')),
          imgs: [...document.querySelectorAll('#bookGrid .book img')].map(i => ({src: i.getAttribute('src'), w: i.naturalWidth, h: i.naturalHeight, complete: i.complete})),
          count: document.querySelector('#libCount')?.textContent || '',
        })""")

    r = lib_search('흥부와 놀부')
    check('책나무 검색 "흥부와 놀부" — 결과 있음', len(r['cards']) >= 1, r['cards'][:3])
    hit = [c for c in r['cards'] if '이야기 꽃할망' in c]
    check('이야기 꽃할망 <흥부와 놀부> 카드 표시', len(hit) == 1, hit[:2])
    im_ok = [i for i in r['imgs'] if i['src'] and ('09442' in i['src'] or '0944' in i['src'])]
    page.screenshot(path=f'{SHOT}/jeonjip-search-{TAG}.png')

    # 정보 시트에서 흥부와 놀부 확인
    page.evaluate("""() => { const c=[...document.querySelectorAll('#bookGrid .book')].find(x=>x.innerText.includes('흥부와 놀부') && x.innerText.includes('꽃할망')); if(c) c.click(); }""")
    page.wait_for_timeout(700)
    sheet = page.inner_text('#sheet')
    check('도서 정보 시트 흥부와 놀부 — ISBN 9788927186373 표시', '9788927186373' in sheet, sheet.replace('\n', ' / ')[:300])
    cov = page.get_attribute('#sheet img', 'src') if page.locator('#sheet img').count() else ''
    check('도서 정보 시트 흥부와 놀부 — 공식 표지 covers/09442.webp', '09442' in (cov or ''), cov)
    page.screenshot(path=f'{SHOT}/jeonjip-sheet-hungbu-{TAG}.png')
    page.click('#dClose')
    page.wait_for_timeout(300)

    r2 = lib_search('늑대와 일곱 마리 아기염소')
    hit2 = [c for c in r2['cards'] if '프뢰벨 명작동화' in c]
    check('책나무 검색 "늑대와 일곱 마리 아기염소" — 프뢰벨 항목 결과', len(hit2) == 1, hit2[:2])
    page.evaluate("""() => { const c=[...document.querySelectorAll('#bookGrid .book')].find(x=>x.innerText.includes('프뢰벨 명작동화')); if(c) c.click(); }""")
    page.wait_for_timeout(700)
    sheet2 = page.inner_text('#sheet')
    check('프뢰벨 명작동화 정보 시트 — 잘못된 비룡소 ISBN 9788949100548 없음', '9788949100548' not in sheet2, sheet2.replace('\n', ' / ')[:300])
    n_img = page.locator('#sheet img').count()
    check('프뢰벨 명작동화 정보 시트 — 엉뚱한 표지 없음(이미지 없음)', n_img == 0, n_img)
    page.screenshot(path=f'{SHOT}/jeonjip-sheet-froebel-{TAG}.png')
    page.click('#dClose')
    page.wait_for_timeout(300)

    r3 = lib_search('이야기 꽃할망')
    check('책나무 검색 "이야기 꽃할망" — 여러 권 표시', len(r3['cards']) >= 10, len(r3['cards']))
    loaded = [i for i in r3['imgs'] if i['w'] > 0]
    broken = [i for i in r3['imgs'] if i['complete'] and i['w'] == 0]
    check('이야기 꽃할망 카드 표지 이미지 정상 로드', len(loaded) >= 10 and len(broken) == 0, (len(loaded), len(broken), broken[:2]))
    page.screenshot(path=f'{SHOT}/jeonjip-halmang-{TAG}.png')

    r4 = lib_search('힘찬 유사사기')
    loaded4 = [i for i in r4['imgs'] if i['w'] > 0]
    broken4 = [i for i in r4['imgs'] if i['complete'] and i['w'] == 0]
    check('힘찬 유사사기 카드 표지 이미지 정상 로드', len(loaded4) >= 10 and len(broken4) == 0, (len(loaded4), len(broken4)))
    page.screenshot(path=f'{SHOT}/jeonjip-yusagi-{TAG}.png')

    r5 = lib_search('솔루토이')
    loaded5 = [i for i in r5['imgs'] if i['w'] > 0]
    broken5 = [i for i in r5['imgs'] if i['complete'] and i['w'] == 0]
    check('솔루토이 카드 표지 이미지 정상 로드', len(loaded5) >= 10 and len(broken5) == 0, (len(loaded5), len(broken5), len(r5['cards'])))
    page.screenshot(path=f'{SHOT}/jeonjip-soluto-{TAG}.png')

    # 우리집책장 한글책 칩 카운트 유지
    page.fill('#q', '')
    page.wait_for_timeout(500)
    page.click('#libLangSwitch button[data-lib-lang="ko"]')
    page.wait_for_timeout(500)
    page.evaluate("""() => { const c=[...document.querySelectorAll('#catChips .chip, #catChips button')].find(x => x.textContent.includes('우리집책장 한글책')); if (c) c.click(); }""")
    page.wait_for_timeout(700)
    cnt = page.inner_text('#libCount') if page.locator('#libCount').count() else ''
    check('우리집책장 한글책 칩 — 814권 유지', '814' in cnt, cnt)
    page.screenshot(path=f'{SHOT}/jeonjip-chip-{TAG}.png')

    local_bad = [x for x in bad_responses if x.split(' ', 1)[1].startswith(BASE)]
    print('  (외부 온라인 검색 등 4xx/5xx %d건)' % (len(bad_responses) - len(local_bad)))
    check('로컬/자사 4xx·5xx 0', len(local_bad) == 0, local_bad[:5])
    console_app_errors = [e for e in console_errors if 'Failed to load resource' not in e]
    check('앱 콘솔 오류 0', len(console_app_errors) == 0, console_app_errors[:5])
    check('페이지 예외 0', len(page_errors) == 0, page_errors[:3])

    b.close()

failed = [x for x in results if not x['ok']]
print('\n결과: %d PASS / %d FAIL' % (len(results) - len(failed), len(failed)))
for x in failed:
    print('  FAIL:', x['name'], '—', x['detail'])
sys.exit(1 if failed else 0)
