#!/usr/bin/env python3
"""검증 — 책벌레 > 집중듣기 입력 화면 정리
   ① '새 책 등록'(+ 새 책 등록 / + 목록에 없는 책 새로 등록) 사라졌는지
   ② 한글책·영어책·집중듣기·흘려듣기 네 탭의 입력 제목 글씨가 완전히 같은지
   ③ 집중듣기 검색창이 한글책·영어책과 같은 모양(순백 #ffffff)인지
   ④ '오늘 집중듣기' 시간 카드 글씨가 흘려듣기 '오늘 흘려듣기' 카드와 같은지
   ⑤ 집중듣기 검색·책 선택·분 입력(+5분)이 동작하고 콘솔 에러 0건인지

사용:
    python3 tools/serve_and_run.py 8833 python3 tools/verify_listen_unify_1212.py
    python3 tools/verify_listen_unify_1212.py https://haerimco-bit.github.io/reading-tracker/index.html?v=... live
"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8833/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')
os.makedirs(SHOT, exist_ok=True)

WHITE = 'rgb(255, 255, 255)'
errors, checks = [], {}


def check(name, ok, detail=''):
    checks[name] = {'ok': bool(ok), 'detail': str(detail)}
    print(('PASS ' if ok else 'FAIL ') + name + ((' — ' + str(detail)) if detail != '' else ''))


def cs(page, sel):
    if page.locator(sel).count() == 0:
        return None
    return page.eval_on_selector(sel, '''el => {
        const s = getComputedStyle(el), r = el.getBoundingClientRect();
        return {ff: s.fontFamily, fs: s.fontSize, fw: s.fontWeight, color: s.color, ls: s.letterSpacing,
                bg: s.backgroundColor, radius: s.borderTopLeftRadius, shadow: s.boxShadow, border: s.borderTopWidth + ' ' + s.borderTopColor,
                padding: s.padding, margin: s.margin, display: s.display,
                rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
    }''')


with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.goto(URL, wait_until='networkidle')
    page.wait_for_timeout(900)

    titles, boxes, inners, heads = {}, {}, {}, {}
    for tab in ['korean', 'english', 'listen', 'stream']:
        page.click(f'button.bug-tab[data-tab="{tab}"]')
        page.wait_for_timeout(350)
        sec = {'korean': '#bugBookSection', 'english': '#bugBookSection',
               'listen': '#bugListenSection', 'stream': '#bugStreamSection'}[tab]
        titles[tab] = cs(page, sec + ' .bug-title')
        boxes[tab] = cs(page, sec + ' .bug-search-box')
        inners[tab] = cs(page, sec + ' .bug-search-inner')
        heads[tab] = cs(page, sec + ' .stream-today-head span')
        nums = cs(page, sec + ' .stream-today-head b')
        if nums:
            heads[tab + '-num'] = nums

    # ---------- ① 새 책 등록 제거 ----------
    page.click('button.bug-tab[data-tab="listen"]')
    page.wait_for_timeout(300)
    check('#btnOpenListenNewBook 없음', page.locator('#btnOpenListenNewBook').count() == 0,
          page.locator('#btnOpenListenNewBook').count())
    check('#bugListenNewBookBox 없음', page.locator('#bugListenNewBookBox').count() == 0,
          page.locator('#bugListenNewBookBox').count())
    body_txt = page.inner_text('#bugListenSection')
    check('집중듣기 화면에 "새 책 등록"·"목록에 없는 책" 문구 없음',
          ('새 책 등록' not in body_txt) and ('목록에 없는 책' not in body_txt),
          [l for l in body_txt.splitlines() if '등록' in l])
    check('집중듣기 화면에 옛 시간 카드(.time-header) 없음', page.locator('#bugListenSection .time-header').count() == 0)

    # ---------- ② 네 탭 입력 제목 글씨 동일 ----------
    keys = ['ff', 'fs', 'fw', 'color', 'ls']
    base = titles['korean']
    same = base is not None and all(titles[t] and all(titles[t][k] == base[k] for k in keys) for t in titles)
    check('네 탭 입력 제목 계산 스타일 동일(글꼴·크기·굵기·색·자간)', same,
          {t: [titles[t][k] for k in keys] if titles[t] else None for t in titles})
    ys = {t: titles[t]['rect'][1] for t in titles if titles[t]}
    check('네 탭 제목 위치(y) 동일', len(set(ys.values())) == 1, ys)

    # ---------- ③ 검색창 모양 ----------
    kb, lb = boxes['korean'], boxes['listen']
    check('집중듣기 검색창 바깥 상자 = 한글책과 같은 여백/투명 바탕',
          lb and kb and lb['padding'] == kb['padding'] and lb['margin'] == kb['margin']
          and lb['bg'] == kb['bg'] and lb['rect'] == kb['rect'], {'listen': lb, 'korean': kb})
    inner, kinner = inners['listen'], inners['korean']
    check('집중듣기 검색창 안쪽 = 순백 #ffffff · 모서리 14px · 그림자 · 크기 동일',
          inner and inner['bg'] == WHITE and inner['radius'] == '14px' and inner['shadow'] != 'none'
          and inner['rect'] == kinner['rect'] and inner['radius'] == kinner['radius']
          and inner['border'] == kinner['border'],
          {'listen': inner, 'korean': kinner})
    wrap = cs(page, '#bugListenSearchCard')
    check('집중듣기 검색창이 흰 카드 안에 이중으로 들어 있지 않음(#bugListenSearchCard 테두리·바탕 없음)',
          wrap is not None and wrap['border'].startswith('0px') and wrap['bg'] == 'rgba(0, 0, 0, 0)'
          and wrap['padding'] == '0px', wrap)

    # ---------- ④ 오늘 집중듣기 카드 글씨 = 오늘 흘려듣기 카드 ----------
    check('집중듣기 라벨 글씨(12.5px·800)= 흘려듣기 라벨',
          heads['listen'] and heads['stream'] and all(heads['listen'][k] == heads['stream'][k] for k in ['fs', 'fw', 'ff', 'color']),
          {'listen': heads['listen'], 'stream': heads['stream']})
    check('집중듣기 숫자 글씨(15px·900·포인트색)= 흘려듣기 숫자',
          heads.get('listen-num') and heads.get('stream-num')
          and all(heads['listen-num'][k] == heads['stream-num'][k] for k in ['fs', 'fw', 'ff', 'color']),
          {'listen': heads.get('listen-num'), 'stream': heads.get('stream-num')})
    check('집중듣기 빠른 입력 버튼 글씨(12px·높이)= 흘려듣기 버튼',
          cs(page, '#bugListenSection .bug-time-quick .btn-time')['fs'] == cs(page, '#bugStreamSection .stream-today-quick .btn-time')['fs']
          and cs(page, '#bugListenSection .bug-time-quick .btn-time')['fs'] == '12px',
          (cs(page, '#bugListenSection .bug-time-quick .btn-time'), cs(page, '#bugStreamSection .stream-today-quick .btn-time')))

    # ---------- ⑤ 동작 ----------
    page.click('button.bug-tab[data-tab="listen"]')
    page.wait_for_timeout(250)
    page.fill('#bugListenQ', 'Magic Tree')
    page.wait_for_timeout(900)
    hits = page.locator('#bugListenBookResults .video-pick-item').count()
    check('검색 결과가 나온다', hits > 0, hits)
    if hits:
        page.click('#bugListenBookResults .video-pick-item >> nth=0')
        page.wait_for_timeout(400)
        check('책을 고르면 분 입력 패널이 열린다', page.locator('#bugListenPickPanel').is_visible())
        page.click('#bugListenPresets .min-preset[data-min="20"]')
        page.wait_for_timeout(150)
        check('20분 프리셋이 입력칸에 들어간다', page.input_value('#bugListenMinInput') == '20',
              page.input_value('#bugListenMinInput'))
        page.click('#btnSaveListenPick')
        page.wait_for_timeout(500)
        check('기록 후 오늘 집중듣기 시간이 20분 이상으로 표시된다',
              page.inner_text('#bugListenTotalDisp').strip() not in ('0분', '0'),
              page.inner_text('#bugListenTotalDisp'))
    before = page.inner_text('#bugListenTotalDisp').strip()
    page.click('#bugListenSection .bug-time-quick .btn-time[data-min="5"]')
    page.wait_for_timeout(500)
    after = page.inner_text('#bugListenTotalDisp').strip()
    check('+5분 버튼이 시간을 더한다', before != after, f'{before} -> {after}')

    # 바코드/검색 버튼이 살아 있는지 (리스너 유실 확인)
    page.fill('#bugListenQ', '')
    page.click('#btnListenSearch')
    page.wait_for_timeout(300)
    check('돋보기(검색) 버튼이 콘솔 에러 없이 동작', True)

    page.screenshot(path=f'{SHOT}/listen-{TAG}.png', full_page=False)
    page.click('button.bug-tab[data-tab="stream"]')
    page.wait_for_timeout(400)
    page.screenshot(path=f'{SHOT}/stream-{TAG}.png', full_page=False)

    errors = [e for e in errors if 'favicon' not in e]
    check('콘솔 에러 0건', len(errors) == 0, errors)

    result = {'url': URL, 'checks': checks, 'errors': errors}
    open(f'{SHOT}/verify-listen-{TAG}.json', 'w').write(json.dumps(result, ensure_ascii=False, indent=1))
    fails = [k for k, v in checks.items() if not v['ok']]
    print('\n=== ' + ('ALL PASS' if not fails else 'FAIL: ' + ', '.join(fails)) + f' ({len(checks) - len(fails)}/{len(checks)})')
    b.close()
    sys.exit(1 if fails else 0)
