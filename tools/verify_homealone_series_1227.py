#!/usr/bin/env python3
"""2026-12-27 검증 — 영어영상 Home Alone 시리즈(v0278) 개별 영상 1~6편(v0662~v0667) 목록·시청 현황·기록.

  1) 영어영상 탭 기본 목록(.video-grid): JD6·전체에서 Home Alone 시리즈 대표 카드 1장만 보이고
     개별 편 6장은 목록에 중복 노출되지 않는다. 나머지 영상 목록 수(JD6 88편)는 그대로다.
  2) 대표 카드 → 상세 시트: '시리즈 개별 영상 6편' 목록, 포스터 6장 로드, 은우/지우 시청 현황(0/6편),
     기존 v0278 에 직접 남긴 시청 기록(지우 25분)이 보존되어 보인다.
  3) 개별 편(Home Alone 1) → 개별 상세 시트(포스터·정보·시리즈 전체 보기 버튼·시청 기록) →
     '흘려듣기에서 기록' → 흘려듣기 입력 카드 → 저장 → 시리즈 현황 1/6편 · 은우 점 표시.
  4) 통합검색 'Home Alone' → 영어영상 7편(시리즈 대표가 맨 위 + 개별 편 6편).
  5) 회귀: JD1 다른 영상 카드·상세 시트, 한글책 목록·검색·도서 정보 시트, 흘려듣기 기록 목록, 통계 화면.
  6) 콘솔 오류 0건.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8891 \
        python3 tools/verify_homealone_series_1227.py http://127.0.0.1:8891/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_homealone_series_1227.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8891/index.html'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'local'
SHOT = '/workspace/reading-tracker-screenshots'
os.makedirs(SHOT, exist_ok=True)
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

results, errors = [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:600]})
    print(('  PASS ' if ok else '  FAIL ') + name + (('  — ' + str(detail)[:400]) if detail != '' else ''))


def login(page):
    page.goto(URL, wait_until='load')
    if page.query_selector('#authGate') and page.is_visible('#authGate'):
        page.fill('#authPass', PW)
        page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_timeout(1500)


def click_chip(page, label):
    page.evaluate("""(label) => {
      const b = [...document.querySelectorAll('#catChips .chip')].find(x => x.textContent.trim() === label);
      if (b) b.click();
    }""", label)
    page.wait_for_timeout(900)


def grid_info(page):
    return page.evaluate("""() => ({
      cls: document.querySelector('#bookGrid').className,
      count: document.querySelector('#libCount').textContent,
      cards: document.querySelectorAll('#bookGrid > .book').length,
      titles: [...document.querySelectorAll('#bookGrid > .book .tt')].map(x => x.textContent.trim())
    })""")


def sheet_info(page):
    return page.evaluate("""() => ({
      open: !document.querySelector('#modal').hidden,
      title: (document.querySelector('#sheet .result-head .t') || {}).textContent || '',
      sub: (document.querySelector('#sheet .result-head .a') || {}).textContent || '',
      rows: [...document.querySelectorAll('#sheet .bi-row')].map(r => r.textContent.trim()),
      states: [...document.querySelectorAll('#sheet .bi-child .bi-state')].map(x => x.textContent.trim()),
      lasts: [...document.querySelectorAll('#sheet .bi-child .bi-last')].map(x => x.textContent.trim()),
      seriesText: (document.querySelector('#sheet .bi-series') || {}).textContent || '',
      smHead: ((document.querySelector('#sheet .sm-head') || {}).textContent || '').trim(),
      smRows: [...document.querySelectorAll('#sheet .sm-row')].map(r => ({
        vid: r.dataset.vid, t: r.querySelector('.sm-tt').textContent.trim(),
        lv: r.querySelector('.sm-lv').textContent.trim(),
        img: !!r.querySelector('img') && r.querySelector('img').naturalWidth > 0,
        eon: !!r.querySelector('.sm-dot.eon'), jiu: !!r.querySelector('.sm-dot.jiu')
      })),
      seriesLink: (document.querySelector('#sheet #biVideoSeriesLink') || {}).textContent || '',
      logs: [...document.querySelectorAll('#sheet .log-item')].map(x => x.textContent.replace(/\\s+/g, ' ').trim()),
      hint: (document.querySelector('#sheet .hint') || {}).textContent || '',
      buttons: [...document.querySelectorAll('#sheet .btn')].map(b => b.textContent.trim()),
      posterOk: (() => { const im = document.querySelector('#sheet .result-head img'); return !!im && im.naturalWidth > 0; })()
    })""")


HEAD_TITLE = 'Home Alone 시리즈(나홀로 집에)'
HEAD_LOG = {'rid': 't_head_1', 'date': '2026-12-26', 'id': 'v0278', 'title': HEAD_TITLE, 'stage': 'JD6',
            'cover': 'covers_video/v0278.webp', 'min': 25, 'rate': 0, 'ts': 0}
HEAD_VID = {'id': 'v0278', 'title': HEAD_TITLE, 'stage': 'JD6', 'cover': 'covers_video/v0278.webp',
            'min': 25, 'lastMin': 25, 'rate': 0}
HEAD_NOTE = {'id': 'n_jiu_2026-12-26', 'who': 'jiu', 'date': '2026-12-26', 'ts': 1,
             'items': {'stream': {'min': 25, 'memo': '[JD6] ' + HEAD_TITLE, 'videos': [HEAD_VID], 'logs': [HEAD_LOG]}},
             'pfItems': {}, 'draftItems': None}
STATE = {'v': 1, 'seeded': True, 'reads': [], 'custom': [], 'bookPages': {}, 'owned': [], 'listening': [],
         'customVideos': [], 'challenges': {}, 'reading': [], 'notes': [HEAD_NOTE]}


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
        ctx.add_init_script("try{if(!localStorage.getItem('chaeknamu.state.v1'))localStorage.setItem('chaeknamu.state.v1', %s);}catch(e){}" % json.dumps(json.dumps(STATE)))
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        login(page)

        # 데이터 확인
        vinfo = page.evaluate("""() => ({
          n: VIDEOS.length,
          head: VIDEOS.find(v => v.id === 'v0278'),
          eps: VIDEOS.filter(v => v.series === 'v0278').map(v => [v.id, v.title, v.year, v.stage, v.cover])
        })""")
        check('데이터: VIDEOS 666편 · v0278 isSeries · 개별 편 6편(v0662~v0667) series 연결',
              vinfo['n'] == 666 and vinfo['head'].get('isSeries') is True and len(vinfo['eps']) == 6
              and [e[0] for e in vinfo['eps']] == ['v0662', 'v0663', 'v0664', 'v0665', 'v0666', 'v0667'],
              (vinfo['n'], vinfo['head'].get('isSeries'), vinfo['eps']))

        # 1) 영어영상 탭
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(1000)
        page.click('#libLangSwitch button[data-lib-lang="video"]'); page.wait_for_timeout(1000)
        g_jd1 = grid_info(page)
        check('영어영상 기본 JD1 목록 정상(25편)', g_jd1['cards'] == 25 and 'video-grid' in g_jd1['cls'], (g_jd1['cards'], g_jd1['count']))

        click_chip(page, 'JD6')
        g = grid_info(page)
        ha_cards = [t for t in g['titles'] if t.startswith('Home Alone') or t.startswith('Home Sweet Home Alone')]
        check('JD6 목록: Home Alone 시리즈 대표 1장만 노출 · 개별 편 6장은 숨김',
              ha_cards == ['Home Alone 시리즈(나홀로 집에)'], ha_cards)
        check('JD6 목록: 개별 영상 수 88편 그대로(기존과 동일)', g['cards'] == 88 and '88편' in g['count'], (g['cards'], g['count']))

        click_chip(page, '전체')
        g_all = grid_info(page)
        g_all_js = page.evaluate("""() => ({
          filtered: filteredVideos().length,
          hasHead: filteredVideos().some(v => v.id === 'v0278'),
          membersInList: filteredVideos().filter(v => v.series === 'v0278').length
        })""")
        check('전체 목록: 총 660편(666-6) · 시리즈 대표만 있고 개별 편 6편은 숨김',
              g_all['cards'] == 120 and '660편' in g_all['count'] and g_all_js['filtered'] == 660
              and g_all_js['hasHead'] and g_all_js['membersInList'] == 0, (g_all['cards'], g_all['count'], g_all_js))
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-list-all.png')

        click_chip(page, 'JD6')
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => x.querySelector('.tt').textContent.trim() === 'Home Alone 시리즈(나홀로 집에)');
          if (c) c.scrollIntoView({block: 'center'});
        }""")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-list-jd6.png')
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => x.querySelector('.tt').textContent.trim() === 'Home Alone 시리즈(나홀로 집에)');
          if (c) c.click();
        }""")
        page.wait_for_timeout(900)
        s = sheet_info(page)
        check('시리즈 상세 시트 열림 · 제목/한글 제목', s['open'] and s['title'] == 'Home Alone 시리즈(나홀로 집에)' and s['sub'] == '나홀로 집에', (s['title'], s['sub']))
        check('시리즈 상세: "시리즈 개별 영상 6편" 목록', s['smHead'] == '시리즈 개별 영상 6편' and len(s['smRows']) == 6, (s['smHead'], [r['t'] for r in s['smRows']]))
        exp_titles = ['Home Alone 1(나홀로 집에 1)', 'Home Alone 2: Lost in New York(나홀로 집에 2)', 'Home Alone 3(나홀로 집에 3)',
                      'Home Alone 4: Taking Back House(나홀로 집에 4)', 'Home Alone 5: The Holiday Heist(나홀로 집에 5)', 'Home Sweet Home Alone(나홀로 즐거운 집에)']
        check('개별 영상 6편 제목·ID·연도/단계', [r['t'] for r in s['smRows']] == exp_titles
              and [r['vid'] for r in s['smRows']] == ['v0662', 'v0663', 'v0664', 'v0665', 'v0666', 'v0667']
              and all('JD6' in r['lv'] for r in s['smRows']), [(r['vid'], r['lv']) for r in s['smRows']])
        check('개별 영상 포스터 6장 로드', all(r['img'] for r in s['smRows']), [r['img'] for r in s['smRows']])
        check('은우·지우 각 1/6편 — 기존 v0278 직접 시청 기록(잠수네 흘려듣기 시드)을 1편으로 보존', s['states'] == ['시청 1/6편', '시청 1/6편'], s['states'])
        check('시리즈 안내 문구 "모두 6편 — 은우 1편 · 지우 1편 시청"', '이 시리즈는 모두 6편' in s['seriesText'] and '은우 1편' in s['seriesText'] and '지우 1편' in s['seriesText'], s['seriesText'].strip())
        check('기존 v0278 직접 시청 기록(시드 은우·지우 60분 + 추가 지우 25분)이 그대로 보임',
              any(('지우' in lg and '25분' in lg and '2026' in lg) for lg in s['logs'])
              and any(('은우' in lg and '60분' in lg) for lg in s['logs'])
              and any(('지우' in lg and '60분' in lg) for lg in s['logs']), s['logs'][:6])
        check('시리즈 시트 포스터/버튼', s['posterOk'] and s['buttons'] == ['흘려듣기에서 기록', '닫기'], (s['posterOk'], s['buttons']))
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-series-sheet.png')

        # 3) 개별 편 상세 시트
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0662\"]').click()")
        page.wait_for_timeout(800)
        s2 = sheet_info(page)
        check('개별 편 상세 시트: Home Alone 1(나홀로 집에 1) · 포스터 · 정보(1990년)',
              s2['open'] and s2['title'] == 'Home Alone 1(나홀로 집에 1)' and s2['posterOk']
              and any('1990년' in r for r in s2['rows']) and any('JD6' in r for r in s2['rows']), (s2['title'], s2['rows']))
        check('개별 편 시트: 시청 현황 "아직 안 봄" · 기록 없음 안내',
              s2['states'] == ['아직 안 봄', '아직 안 봄'] and '아직 시청 기록이 없어요' in s2['hint'], (s2['states'], s2['hint']))
        check('개별 편 시트: 시리즈 "전체 보기" 링크 · 흘려듣기에서 기록 버튼',
              'Home Alone 시리즈(나홀로 집에)' in s2['seriesLink'] and '흘려듣기에서 기록' in s2['buttons'], (s2['seriesLink'], s2['buttons']))
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-episode-sheet.png')

        # 시청 기록 남기기: 흘려듣기에서 기록 → 입력 → 저장
        page.click('#dStreamGo'); page.wait_for_timeout(1200)
        rec = page.evaluate("""() => ({
          title: (document.querySelector('#bugStreamDetail .sd-vtitle') || {}).textContent || '',
          visible: !document.querySelector('#bugStreamDetail').hidden,
          modalHidden: document.querySelector('#modal').hidden,
          min: (document.querySelector('#bugStreamDetailMin') || {}).value || ''
        })""")
        check('흘려듣기 입력 카드로 이동: Home Alone 1 · 30분 · 상세 시트 닫힘',
              rec['visible'] and rec['modalHidden'] and 'Home Alone 1(나홀로 집에 1)' in rec['title'], rec)
        page.fill('#bugStreamDetailMin', '30')
        page.click('#btnStreamDetailSave'); page.wait_for_timeout(1000)
        saved = page.evaluate("""() => {
          const n = Store.state.notes.find(x => x.who === 'eunwoo' && (x.items.stream && (x.items.stream.logs || []).some(l => l.id === 'v0662')));
          const lg = n && n.items.stream.logs.find(l => l.id === 'v0662');
          const jn = Store.state.notes.find(x => x.who === 'jiu' && x.date === '2026-12-26');
          return {found: !!lg, min: lg && lg.min, title: lg && lg.title, rid: lg && lg.rid,
                  jiuHead: !!(jn && jn.items.stream.logs.some(l => l.id === 'v0278' && l.rid === 't_head_1'))};
        }""")
        check('학습노트(흘려듣기)에 개별 편 v0662 30분 기록 저장 · 기존 지우 v0278 기록 유지',
              saved['found'] and saved['min'] == 30 and saved['title'] == 'Home Alone 1(나홀로 집에 1)' and saved['jiuHead'], saved)

        # 목록으로 돌아가 시리즈 현황 반영 확인
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(900)
        g2 = grid_info(page)
        check('영어영상 탭 복귀 시 JD6 목록 유지(88편 · 개별 편 미노출)',
              g2['cards'] == 88 and 'Home Alone 시리즈(나홀로 집에)' in g2['titles']
              and not any(t.startswith('Home Alone 1') for t in g2['titles']), (g2['cards'], g2['titles'][:3]))
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => x.querySelector('.tt').textContent.trim() === 'Home Alone 시리즈(나홀로 집에)');
          if (c) c.click();
        }""")
        page.wait_for_timeout(900)
        s3 = sheet_info(page)
        check('기록 후 시리즈 현황: 은우 2/6편(기존 1 + Home Alone 1) · 지우 1/6편 · 첫 편에 은우 점',
              s3['states'] == ['시청 2/6편', '시청 1/6편'] and s3['smRows'][0]['eon'] and not s3['smRows'][0]['jiu'],
              (s3['states'], s3['smRows'][0]))
        check('시리즈 시트 기록 목록에는 기존 지우 v0278 직접 기록(25분) 유지', any('지우' in lg and '25분' in lg for lg in s3['logs']), s3['logs'][:3])
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-series-after-record.png')

        # 기록한 개별 편(Home Alone 1) 상세 시트에 은우 30분 시청 기록이 보인다
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0662\"]').click()"); page.wait_for_timeout(700)
        s3b = sheet_info(page)
        check('개별 편(Home Alone 1) 상세 시트: 은우 시청 1회 · 30분 기록 표시 · 지우는 아직 안 봄',
              s3b['states'] == ['시청 1회', '아직 안 봄'] and any('은우' in lg and '30분' in lg for lg in s3b['logs']), (s3b['states'], s3b['logs']))
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-episode-after-record.png')
        page.click('#sheet #biVideoSeriesLink'); page.wait_for_timeout(700)
        s3c = sheet_info(page)
        check('개별 편 상세 → 전체 보기 → 시리즈 대표 시트', s3c['title'] == 'Home Alone 시리즈(나홀로 집에)' and len(s3c['smRows']) == 6, s3c['title'])

        # 전체 보기 링크: 다른 편 → 시리즈 대표
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0663\"]').click()"); page.wait_for_timeout(700)
        s4 = sheet_info(page)
        check('Home Alone 2 상세 시트', s4['title'] == 'Home Alone 2: Lost in New York(나홀로 집에 2)' and s4['states'] == ['아직 안 봄', '아직 안 봄']
              and any('1992년' in r for r in s4['rows']), (s4['title'], s4['states']))
        page.click('#sheet #biVideoSeriesLink'); page.wait_for_timeout(700)
        s5 = sheet_info(page)
        check('개별 편 → "전체 보기" 로 시리즈 대표 시트 이동', s5['title'] == 'Home Alone 시리즈(나홀로 집에)' and len(s5['smRows']) == 6, s5['title'])

        # 시리즈 대표에도 직접 기록 경로 유지 (입력 카드 확인 후 취소)
        page.click('#dStreamGo'); page.wait_for_timeout(1000)
        rec2 = page.evaluate("() => ({title: (document.querySelector('#bugStreamDetail .sd-vtitle') || {}).textContent || '', visible: !document.querySelector('#bugStreamDetail').hidden})")
        check('시리즈 대표 v0278 직접 기록 경로 유지(흘려듣기 입력 카드에 시리즈 제목)', rec2['visible'] and 'Home Alone 시리즈(나홀로 집에)' in rec2['title'], rec2)
        page.click('#btnStreamDetailCancel'); page.wait_for_timeout(800)

        # 4) 통합검색
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(800)
        page.fill('#q', 'Home Alone'); page.wait_for_timeout(1100)
        sr = page.evaluate("""() => ({
          count: document.querySelector('#libCount').textContent,
          groups: [...document.querySelectorAll('#bookGrid .search-group')].map(g => g.textContent.replace(/\\s+/g, ' ').trim()),
          vids: [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim())
        })""")
        check('통합검색 "Home Alone": 영어영상 7편 = 시리즈 대표 맨 위 + 개별 편 6편',
              sr['vids'] == ['Home Alone 시리즈(나홀로 집에)'] + exp_titles and any(g.replace(' ', '') == '영어영상7편' for g in sr['groups']), (sr['groups'], sr['vids']))
        page.screenshot(path=f'{SHOT}/homealone-{TAG}-search.png', full_page=True)
        page.fill('#q', '나홀로'); page.wait_for_timeout(1100)
        sr2 = page.evaluate("() => [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim())")
        check('통합검색 "나홀로": 시리즈 대표 + 개별 편 6편', sr2 == ['Home Alone 시리즈(나홀로 집에)'] + exp_titles, sr2)
        page.fill('#q', 'Home Alone 2'); page.wait_for_timeout(1100)
        sr3 = page.evaluate("() => [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim())")
        check('통합검색 "Home Alone 2": 개별 편 Lost in New York 1편만', sr3 == ['Home Alone 2: Lost in New York(나홀로 집에 2)'], sr3)
        page.fill('#q', ''); page.wait_for_timeout(900)

        # 5) 회귀 테스트
        # JD1 다른 영상
        click_chip(page, 'JD1')
        g3 = grid_info(page)
        check('회귀: JD1 영상 25편 정상', g3['cards'] == 25, g3['cards'])
        page.evaluate("() => document.querySelector('#bookGrid > .book').click()"); page.wait_for_timeout(800)
        s6 = sheet_info(page)
        check('회귀: 일반 영상 상세 시트(일반 제목 · 시청 현황 · 기록 버튼)',
              s6['open'] and s6['title'] and s6['states'] == ['아직 안 봄', '아직 안 봄'] and not s6['smRows'] and '흘려듣기에서 기록' in s6['buttons'], (s6['title'], s6['states']))
        page.click('#dClose'); page.wait_for_timeout(500)

        # 한글책 목록·도서 정보 시트
        page.click('#libLangSwitch button[data-lib-lang="ko"]'); page.wait_for_timeout(1000)
        ko = grid_info(page)
        check('회귀: 한글책 탭 정상 목록', ko['cards'] > 0, (ko['cards'], ko['count']))
        page.fill('#q', '마법'); page.wait_for_timeout(1300)
        sr4 = page.evaluate("""() => ({
          groups: [...document.querySelectorAll('#bookGrid .search-group')].map(g => g.textContent.replace(/\\s+/g, ' ').trim()),
          books: document.querySelectorAll('#bookGrid > .book:not(.vid)').length,
          vids: document.querySelectorAll('#bookGrid > .book.vid').length
        })""")
        check('회귀: 통합검색 "마법" — 책·영상 결과 정상', sr4['books'] > 0, sr4)
        page.evaluate("() => { const c = document.querySelector('#bookGrid > .book:not(.vid)'); if (c) c.click(); }")
        page.wait_for_timeout(900)
        bsheet = page.evaluate("""() => ({
          open: !document.querySelector('#modal').hidden,
          title: (document.querySelector('#sheet .result-head .t, #sheet .result-head .bi-tap-title') || {}).textContent || '',
          hasRead: !!document.querySelector('#sheet .bi-read')
        })""")
        check('회귀: 도서 정보 시트 열림', bsheet['open'] and bsheet['title'] and bsheet['hasRead'], bsheet)
        page.click('#dClose'); page.wait_for_timeout(400)
        page.fill('#q', ''); page.wait_for_timeout(700)

        # 흘려듣기 목록에 새 기록 반영
        hist = page.evaluate("() => streamHistoryEntriesFor('eunwoo').filter(r => r.id === 'v0662' || String(r.title).includes('Home Alone')).slice(0, 5).map(r => [r.date, r.title, r.min, r.id])")
        check('회귀: 흘려듣기 기록 목록에 Home Alone 1 30분 표시', any('Home Alone 1' in str(r[1]) and r[2] == 30 for r in hist), hist)

        # 통계 흘려듣기 화면 렌더
        page.click('.tabbar button[data-view="stats"]'); page.wait_for_timeout(1000)
        page.evaluate("() => { const b = [...document.querySelectorAll('#statCatSwitch button')].find(x => x.dataset.cat === 'stream'); if (b) b.click(); }")
        page.wait_for_timeout(900)
        st = page.evaluate("() => ({txt: (document.querySelector('#statBooksUnit, .stat-wrap, #statsContent') || document.body).innerText.slice(0, 120)})")
        check('회귀: 통계 > 흘려듣기 화면 렌더', bool(st['txt'].strip()), st['txt'][:80])

        check('콘솔 오류 0건', len(errors) == 0, errors[:6])
        b.close()

    bad = [r for r in results if not r['ok']]
    print('\n결과: %d/%d PASS' % (len(results) - len(bad), len(results)))
    with open(f'{SHOT}/homealone-{TAG}-verify.json', 'w', encoding='utf-8') as f:
        json.dump({'url': URL, 'tag': TAG, 'results': results, 'errors': errors}, f, ensure_ascii=False, indent=1)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
