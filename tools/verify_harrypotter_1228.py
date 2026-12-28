#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-28 검증 — 해리포터 한글책 35권(b19984 대표 + b19985~b20019) · 영어책 8권(b12463~b12470) 보완 ·
영어영상 v0349 시리즈 목록 8편(v0668~v0675).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/serve_and_run.py 8891 \
        python3 tools/verify_harrypotter_1228.py http://127.0.0.1:8891/index.html local
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/verify_harrypotter_1228.py \
        https://haerimco-bit.github.io/reading-tracker/index.html live
"""
import json
import os
import sys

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

KO_TITLES = [
    '해리포터: 마법사의 돌 (20주년 개정판)', '해리포터: 마법사의 돌 1 (20주년 개정판)', '해리포터: 마법사의 돌 2 (20주년 개정판)',
    '해리포터: 비밀의 방 (20주년 개정판)', '해리포터: 비밀의 방 1 (20주년 개정판)', '해리포터: 비밀의 방 2 (20주년 개정판)',
    '해리포터: 아즈카반의 죄수 (20주년 개정판)', '해리포터: 아즈카반의 죄수 1 (20주년 개정판)', '해리포터: 아즈카반의 죄수 2 (20주년 개정판)',
    '해리포터: 불의 잔 1 (20주년 개정판)', '해리포터: 불의 잔 2 (20주년 개정판)', '해리포터: 불의 잔 3 (20주년 개정판)',
    '해리포터: 불의 잔 4 (20주년 개정판)', '해리포터와 불의 잔 (양장본)',
    '해리포터: 불사조 기사단 1 (20주년 개정판)', '해리포터: 불사조 기사단 1 (20주년 개정판)',
    '해리포터: 불사조 기사단 2 (20주년 개정판)', '해리포터: 불사조 기사단 2 (20주년 개정판)',
    '해리포터: 불사조 기사단 3 (20주년 개정판)', '해리포터: 불사조 기사단 4 (20주년 개정판)', '해리포터: 불사조 기사단 5 (20주년 개정판)',
    '해리포터: 혼혈왕자 1 (20주년 개정판)', '해리포터: 혼혈왕자 1 (20주년 개정판)',
    '해리포터: 혼혈왕자 2 (20주년 개정판)', '해리포터: 혼혈왕자 2 (20주년 개정판)',
    '해리포터: 혼혈왕자 3 (20주년 개정판)', '해리포터: 혼혈왕자 4 (20주년 개정판)',
    '해리포터: 죽음의 성물 1 (20주년 개정판)', '해리포터: 죽음의 성물 1 (20주년 개정판)',
    '해리포터: 죽음의 성물 2 (20주년 개정판)', '해리포터: 죽음의 성물 2 (20주년 개정판)',
    '해리포터: 죽음의 성물 3 (20주년 개정판)', '해리포터: 죽음의 성물 4 (20주년 개정판)',
    '해리포터와 저주받은 아이 8-1', '해리포터와 저주받은 아이 8-2',
]
KO_PAGES = [456, 248, 224, 488, 264, 240, 616, 328, 296, 280, 280, 264, 256, 1029, 720, 296, 712, 288, 288, 320, 288,
            512, 256, 456, 272, 248, 224, 640, 340, 620, 288, 312, 324, 248, 232]
KO_ISBN = ['9791193790656', '9791193790403', '9791193790410', '9791193790663', '9791193790427', '9791193790434',
           '9791193790670', '9791193790441', '9791193790458', '9791193790465', '9791193790472', '9791193790489',
           '9791193790496', '9788989708704', '9791193790700', '9791193790519', '9791193790717', '9791193790526',
           '9791193790533', '9791193790540', '9791193790557', '9791193790724', '9791193790564', '9791193790731',
           '9791193790571', '9791193790588', '9791193790595', '9788983928078', '9788983928030', '9788983928085',
           '9791193790618', '9788983928054', '9788983928061', '9788983926289', '9788983926296']
KO_TITLEEN = (["Harry Potter and the Sorcerer's Stone"] * 3 + ['Harry Potter and the Chamber of Secrets'] * 3
              + ['Harry Potter and the Prisoner of Azkaban'] * 3 + ['Harry Potter and the Goblet of Fire'] * 5
              + ['Harry Potter and the Order of the Phoenix'] * 7 + ['Harry Potter and the Half-Blood Prince'] * 6
              + ['Harry Potter and the Deathly Hallows'] * 6 + ['Harry Potter and the Cursed Child: Parts One & Two'] * 2)
KO_LEVELEN = ['J7'] * 9 + ['J8'] * 24 + ['J6'] * 2
EN_IDS = ['b12463', 'b12464', 'b12465', 'b12466', 'b12467', 'b12468', 'b12469', 'b12470']
EN_TITLES = ["Harry Potter and the Sorcerer's Stone", 'Harry Potter and the Chamber of Secrets',
             'Harry Potter and the Prisoner of Azkaban', 'Harry Potter and the Goblet of Fire',
             'Harry Potter and the Order of the Phoenix', 'Harry Potter and the Half-Blood Prince',
             'Harry Potter and the Deathly Hallows', 'Harry Potter and the Cursed Child: Parts One & Two']
EN_PAGES = [341, 341, 436, 734, 870, 652, 759, 352]
EN_KO = ['해리포터: 마법사의 돌 (20주년 개정판)', '해리포터: 비밀의 방 (20주년 개정판)', '해리포터: 아즈카반의 죄수 (20주년 개정판)',
         '해리포터: 불의 잔 1 (20주년 개정판)', '해리포터: 불사조 기사단 1 (20주년 개정판)', '해리포터: 혼혈왕자 1 (20주년 개정판)',
         '해리포터: 죽음의 성물 1 (20주년 개정판)', '해리포터와 저주받은 아이 8-1']
VIDS = [
    ('v0668', "Harry Potter 1: The Sorcerer's Stone(해리포터와 마법사의 돌)", 'JD7', '2001'),
    ('v0669', 'Harry Potter 2: Chamber of Secrets(해리포터와 비밀의 방)', 'JD7', '2002'),
    ('v0670', 'Harry Potter 3: The Prisoner of Azkaban(해리포터와 아즈카반의 죄수)', 'JD7', '2004'),
    ('v0671', 'Harry Potter 4: The Goblet of Fire(해리포터와 불의 잔)', 'JD8', '2005'),
    ('v0672', 'Harry Potter 5: The Order of The Phoenix(해리포터와 불사조 기사단)', 'JD8', '2007'),
    ('v0673', 'Harry Potter 6: The Half-Blood Prince(해리포터와 혼혈왕자)', 'JD8', '2009'),
    ('v0674', 'Harry Potter 7: The Deathly Hallows (Part 1)(해리포터와 죽음의 성물 - 1부)', 'JD8', '2010'),
    ('v0675', 'Harry Potter 7: The Deathly Hallows(Part 2)(해리포터와 죽음의 성물 - 2부)', 'JD8', '2011'),
]
VID_TITLES = [v[1] for v in VIDS]
VID_IDS = [v[0] for v in VIDS]

results, errors = [], []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:700]})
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


def book_sheet(page):
    return page.evaluate("""() => ({
      open: !document.querySelector('#modal').hidden,
      title: (document.querySelector('#sheet .result-head .t, #sheet .result-head .bi-tap-title') || {}).textContent || '',
      rows: [...document.querySelectorAll('#sheet .bi-row')].map(r => r.textContent.replace(/\\s+/g, ' ').trim()),
      enRow: (document.querySelector('#sheet .bi-row-en') || {}).textContent || '',
      koRow: (document.querySelector('#sheet .bi-row-ko') || {}).textContent || '',
      smHead: ((document.querySelector('#sheet .sm-head') || {}).textContent || '').trim(),
      smRows: [...document.querySelectorAll('#sheet .sm-row')].map(r => ({
        mid: r.dataset.mid || '', t: r.querySelector('.sm-tt').textContent.trim(),
        lv: r.querySelector('.sm-lv').textContent.trim(),
        img: !!r.querySelector('img') && r.querySelector('img').naturalWidth > 0,
        src: (r.querySelector('img') || {}).getAttribute ? r.querySelector('img').getAttribute('src') : ''
      })),
      seriesLink: (document.querySelector('#sheet #biSeriesLink') || {}).textContent || '',
      seriesText: (document.querySelector('#sheet .bi-series') || {}).textContent || '',
      posterOk: (() => { const im = document.querySelector('#sheet .result-head img'); return !!im && im.naturalWidth > 0; })(),
      posterSrc: (document.querySelector('#sheet .result-head img') || {}).getAttribute ? document.querySelector('#sheet .result-head img').getAttribute('src') : '',
      buttons: [...document.querySelectorAll('#sheet .btn')].map(b => b.textContent.trim())
    })""")


def video_sheet(page):
    return page.evaluate("""() => ({
      open: !document.querySelector('#modal').hidden,
      title: (document.querySelector('#sheet .result-head .t, #sheet .result-head .bi-tap-title') || {}).textContent || '',
      sub: (document.querySelector('#sheet .result-head .a') || {}).textContent || '',
      rows: [...document.querySelectorAll('#sheet .bi-row')].map(r => r.textContent.replace(/\\s+/g, ' ').trim()),
      states: [...document.querySelectorAll('#sheet .bi-child .bi-state')].map(x => x.textContent.trim()),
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
      posterOk: (() => { const im = document.querySelector('#sheet .result-head img'); return !!im && im.naturalWidth > 0; })(),
      posterSrc: (document.querySelector('#sheet .result-head img') || {}).getAttribute ? document.querySelector('#sheet .result-head img').getAttribute('src') : ''
    })""")


def search(page, q):
    page.fill('#q', q)
    page.wait_for_timeout(1200)
    return page.evaluate("""() => ({
      groups: [...document.querySelectorAll('#bookGrid .search-group')].map(g => g.textContent.replace(/\\s+/g, ' ').trim()),
      books: [...document.querySelectorAll('#bookGrid > .book:not(.vid)')].map(x => x.querySelector('.tt').textContent.trim()),
      vids: [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim()),
      count: document.querySelector('#libCount').textContent
    })""")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR')
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if (m.type == 'error' and 'Failed to load resource' not in m.text) else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        login(page)
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(900)
        page.click('#libLangSwitch button[data-lib-lang="ko"]'); page.wait_for_timeout(900)
        # ---------------- 데이터 ----------------
        d = page.evaluate("""() => {
          const by = {}; for (const b of BOOKS) by[b.id] = b;
          const vb = {}; for (const v of VIDEOS) vb[v.id] = v;
          const rep = by['b19984'];
          return {
            nb: BOOKS.length, nv: VIDEOS.length,
            rep, members: BOOKS.filter(b => b.series === 'b19984').map(b => ({id:b.id,...b})),
            en: ['b12463','b12464','b12465','b12466','b12467','b12468','b12469','b12470'].map(id => by[id]),
            enRep: by['b12462'],
            v349: vb['v0349'], veps: VIDEOS.filter(v => v.series === 'v0349').map(v => ({...v})),
            seriesMembersOfRep: seriesMembers(rep).length
          };
        }""")
        check('데이터: BOOKS 18,913 · VIDEOS 674', d['nb'] == 18913 and d['nv'] == 674, (d['nb'], d['nv']))
        r = d['rep'] or {}
        check('한글 대표 b19984 "해리포터 시리즈" — JK7·초5·베스트 5학년·문학/외국창작·조앤. K. 롤링·소설·문학수첩',
              r.get('title') == '해리포터 시리즈' and r.get('level') == 'JK7' and r.get('stage') == '초5'
              and r.get('category') == '베스트 5학년' and r.get('field') == '문학/외국창작' and r.get('author') == '조앤. K. 롤링'
              and r.get('kind') == '소설' and r.get('publisher') == '문학수첩' and r.get('cover') == 'covers/n19984.webp'
              and r.get('isbn13') is None and r.get('pages') is None and r.get('series') is None, r)
        mem = d['members']
        check('한글 개별 35권 = b19985~b20019 · series=b19984 · seriesMembers(rep) 35 (해리포터 사이언스 제외)',
              [m['id'] for m in mem] == ['b%05d' % (19985 + i) for i in range(35)] and d['seriesMembersOfRep'] == 35
              and all(m.get('series') == 'b19984' for m in mem)
              and r.get('seriesExact') is True
              and page.evaluate("() => seriesMembers(bookOf('b19984')).indexOf('b08810') === -1"), (d['seriesMembersOfRep'], r.get('seriesExact')))
        check('35권 제목·쪽수(PDF 그대로)·단계 JK7·작가·분류·종류',
              [m['title'] for m in mem] == KO_TITLES and [m.get('pages') for m in mem] == KO_PAGES
              and all(m.get('level') == 'JK7' and m.get('stage') == '초5' and m.get('category') == '베스트 5학년'
                      and m.get('field') == '문학/외국창작' and m.get('kind') == '소설' and m.get('author') == '조앤. K. 롤링'
                      and m.get('publisher') in ('문학수첩', '문학수첩 리틀북') for m in mem),
              [(m['title'], m.get('pages')) for m in mem if m['title'] != KO_TITLES[mem.index(m)] or m.get('pages') != KO_PAGES[mem.index(m)]][:3])
        check('35권 ISBN-13 35개 모두 서로 다름·실제 ISBN(체크섬)',
              [m.get('isbn13') for m in mem] == KO_ISBN and len(set(KO_ISBN)) == 35
              and all(len(x) == 13 and x.isdigit() and (10 - sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(x[:12])) % 10) % 10 == int(x[12]) for x in KO_ISBN),
              [m.get('isbn13') for m in mem][:4])
        check('35권 한글→영어 연결 titleEn·levelEn',
              [m.get('titleEn') for m in mem] == KO_TITLEEN and [m.get('levelEn') for m in mem] == KO_LEVELEN,
              [(m['id'], m.get('titleEn'), m.get('levelEn')) for m in mem if m.get('titleEn') != KO_TITLEEN[mem.index(m)]][:3])
        check('35권 표지 covers/n19985~n20019.webp 경로',
              [m.get('cover') for m in mem] == ['covers/n%d.webp' % (19985 + i) for i in range(35)],
              [m.get('cover') for m in mem][:3])
        check('35권 initialRead 없음(새 책)·기존 읽음 기록 영향 없음',
              all(m.get('initialRead') == {'eunwoo': False, 'jiu': False} for m in mem)
              and all(len(m.get('appearances', [])) == 1 for m in mem), 'ok')
        en = d['en']
        check('영어책 b12463~b12470 — 쪽수 PDF 기준(341·341·436·734·870·652·759·352)',
              [e.get('pages') for e in en] == EN_PAGES and [e['title'] for e in en] == EN_TITLES, [e.get('pages') for e in en])
        check('영어책 b12463~b12470 — 번역서 koTitle (PDF 1 번역서 열) + appearances',
              [e.get('koTitle') for e in en] == EN_KO and all(e['appearances'][0].get('koTitle') == e.get('koTitle') for e in en),
              [e.get('koTitle') for e in en])
        check('영어책 기존 정보 보존 — id·isbn13·cover·initialRead·series b12462·kind·field·category',
              [e['id'] for e in en] == EN_IDS and all(e.get('isbn13') and e.get('cover') == 'covers/%s.webp' % e['id'][1:]
              and e.get('series') == 'b12462' and e.get('initialRead') == {'eunwoo': False, 'jiu': False}
              and e.get('kind') == '소설' and e.get('field') == '문학/외국창작' for e in en)
              and d['enRep'].get('title') == 'Harry Potter 시리즈',
              [(e['id'], e.get('isbn13'), e.get('cover')) for e in en][:3])
        v349 = d['v349'] or {}
        check('영상 v0349 isSeries:true (기존 필드·표지·연도 보존)',
              v349.get('isSeries') is True and v349.get('title') == 'Harry Potter 시리즈(해리포터)' and v349.get('stage') == 'JD7'
              and v349.get('year') == '2001' and v349.get('n') == '64' and v349.get('rating') == 'All / PG'
              and v349.get('cover') == 'covers_video/v0349.webp' and v349.get('titleKo') == '해리포터'
              and v349.get('appearances') == [{'category': '영화', 'stage': 'JD7'}] and v349.get('categories') == ['영화'], v349)
        ve = d['veps']
        check('영상 개별 8편 v0668~v0675 · series=v0349 · 제목·단계·연도·등급·영화·30분·표지 경로',
              [v['id'] for v in ve] == VID_IDS and [v['title'] for v in ve] == VID_TITLES
              and [v['stage'] for v in ve] == [x[2] for x in VIDS] and [v['year'] for v in ve] == [x[3] for x in VIDS]
              and all(v.get('series') == 'v0349' and v.get('minutes') == 30 and v.get('categories') == ['영화']
                      and v.get('appearances') == [{'category': '영화', 'stage': v['stage']}]
                      and v.get('cover') == 'covers_video/%s.webp' % v['id'] and v.get('n') == '0'
                      and v.get('rating') and v.get('titleEn') and v.get('titleKo') for v in ve),
              [(v['id'], v['title'], v['stage'], v['year']) for v in ve][:2])

        # 표지 실제 로드(리소스)
        cover_res = page.evaluate("""async () => {
          const chk = (u) => new Promise(res => { const im = new Image(); im.onload = () => res([u, im.naturalWidth, im.naturalHeight]); im.onerror = () => res([u, 0, 0]); im.src = u; });
          const us = [];
          for (let i = 19984; i <= 20019; i++) us.push('covers/n' + i + '.webp');
          for (let i = 668; i <= 675; i++) us.push('covers_video/v0' + i + '.webp');
          const out = [];
          for (const u of us) out.push(await chk(u));
          return out;
        }""")
        badc = [x for x in cover_res if x[1] == 0]
        badsz = [x for x in cover_res if x[1] == 300 and x[2] == 410]
        check('표지 파일 36장(대표1+한글35)+영상 포스터 8장 모두 로드 · 300×410', not badc and len(badsz) == len(cover_res), (len(cover_res), badc[:3], len(badsz)))

        # ---------------- 통합검색 "해리포터" ----------------
        s = search(page, '해리포터')
        ko_first = s['books'][0] if s['books'] else ''
        ko_cnt = sum(1 for t in s['books'] if t in KO_TITLES or t == '해리포터 시리즈')
        check('통합검색 "해리포터": 한글책 맨 위 = 시리즈 대표 "해리포터 시리즈" · 한글 36장(대표+35권) 포함',
              ko_first == '해리포터 시리즈' and ko_cnt >= 36, (ko_first, ko_cnt, s['groups'][:3]))
        en_in = [t for t in s['books'] if t in EN_TITLES or t == 'Harry Potter 시리즈']
        check('통합검색 "해리포터": 영어책 8권 — 번역서 koTitle 로 검색됨(영어책 묶음 8권)',
              sorted(en_in) == sorted(EN_TITLES) and any(g.replace(' ', '') == '영어책8권' for g in s['groups']),
              (len(en_in), en_in[:4], s['groups']))
        check('통합검색 "해리포터": 영어영상 9편 = 시리즈 대표 맨 위 + 개별 편 8편',
              s['vids'] == ['Harry Potter 시리즈(해리포터)'] + VID_TITLES and any(g.replace(' ', '') == '영어영상9편' for g in s['groups']),
              (s['groups'], s['vids'][:3], len(s['vids'])))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-search-ko.png', full_page=True)

        # 한글 시리즈 대표 카드 클릭 → 상세 시트
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book:not(.vid)')].find(x => x.querySelector('.tt').textContent.trim() === '해리포터 시리즈');
          if (c) c.click();
        }""")
        page.wait_for_timeout(900)
        bs = book_sheet(page)
        check('한글 시리즈 대표 상세 시트: 제목 · "시리즈 개별 책 35권" · 포스터/표지 로드',
              bs['open'] and bs['title'] == '해리포터 시리즈' and bs['smHead'] == '시리즈 개별 책 35권' and len(bs['smRows']) == 35 and bs['posterOk'],
              (bs['title'], bs['smHead'], len(bs['smRows']), bs['posterOk']))
        check('한글 개별 35권 목록: 제목 순서 PDF 그대로 · JK7 (초5) · 소설 · 표지 35장 로드',
              [x['t'] for x in bs['smRows']] == KO_TITLES and [x['mid'] for x in bs['smRows']] == ['b%05d' % (19985 + i) for i in range(35)]
              and all('JK7' in x['lv'] and '소설' in x['lv'] for x in bs['smRows']) and all(x['img'] for x in bs['smRows']),
              (bs['smRows'][0], bs['smRows'][-1]))
        check('한글 대표 시트 안내 문구 "이 시리즈는 모두 35권 — 은우 0권 · 지우 0권 읽음"',
              '이 시리즈는 모두 35권' in bs['seriesText'] and '은우 0권' in bs['seriesText'] and '지우 0권' in bs['seriesText'], bs['seriesText'].strip())
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-ko-series-sheet.png')

        # 개별 한글책 상세 (b19985 마법사의 돌)
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-mid=\"b19985\"]').click()")
        page.wait_for_timeout(800)
        bs1 = book_sheet(page)
        check('한글 개별 상세(b19985): 제목 · 영어책 행 "[J7] Harry Potter and the Sorcerer\'s Stone" · 쪽수 456쪽 · ISBN · 출판사 문학수첩',
              bs1['title'] == '해리포터: 마법사의 돌 (20주년 개정판)' and '[J7] Harry Potter and the Sorcerer\'s Stone' in bs1['enRow']
              and any('456쪽' in r for r in bs1['rows']) and any('9791193790656' in r for r in bs1['rows'])
              and any('문학수첩' in r for r in bs1['rows']) and any('JK7 (초5)' in r for r in bs1['rows']), (bs1['title'], bs1['enRow'], bs1['rows']))
        check('한글 개별 상세: 시리즈 전체 보기 링크 · 개별 책 목록 없음(낱권) · 읽은 기록 영역',
              '해리포터 시리즈' in bs1['seriesLink'] and not bs1['smRows'], (bs1['seriesLink'], len(bs1['smRows'])))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-ko-book-sheet.png')

        # 33/34 저주받은 아이 → levelEn J6 확인
        page.evaluate("() => document.querySelector('#sheet #biSeriesLink').click()")
        page.wait_for_timeout(700)
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-mid=\"b20019\"]').click()")
        page.wait_for_timeout(700)
        bs34 = book_sheet(page)
        check('한글 개별 상세(b20019 저주받은 아이 8-2): "[J6] Harry Potter and the Cursed Child: Parts One & Two" · 232쪽 · ISBN',
              '[J6] Harry Potter and the Cursed Child: Parts One & Two' in bs34['enRow'] and any('232쪽' in r for r in bs34['rows'])
              and any('9788983926296' in r for r in bs34['rows']), (bs34['title'], bs34['enRow']))
        page.click('#dClose'); page.wait_for_timeout(400)

        # ---------------- 영어책 ----------------
        page.fill('#q', 'Harry Potter'); page.wait_for_timeout(1200)
        s2 = page.evaluate("""() => ({
          groups: currentUnified.groups.map(g => g.label + g.items.length + g.unit),
          en: (currentUnified.groups.find(g => g.label === '영어책') || {items: []}).items.map(i => i.b.title),
          ko: (currentUnified.groups.find(g => g.label === '한글책') || {items: []}).items.map(i => i.b.title),
          vids: (currentUnified.groups.find(g => g.label === '영어영상') || {items: []}).items.map(i => i.v.title)
        })""")
        check('통합검색 "Harry Potter": 한글책 35권(titleEn) · 영어책 21권(영문 시리즈 대표 둘 먼저, 그 안에 b12462 + 8권) · 영어영상 9편(대표+8편)',
              s2['groups'] == ['한글책35권', '영어책21권', '영어영상9편']
              and s2['en'][:2] == ['Harry Potter 시리즈: Unofficial Reference Library', 'Harry Potter 시리즈']
              and s2['en'].index('Harry Potter 시리즈') < s2['en'].index(EN_TITLES[0])
              and all(t in s2['en'] for t in EN_TITLES) and sorted(s2['ko']) == sorted(KO_TITLES)
              and s2['vids'] == ['Harry Potter 시리즈(해리포터)'] + VID_TITLES, (s2['groups'], s2['en'][:4]))
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book:not(.vid)')].find(x => x.querySelector('.tt').textContent.trim() === 'Harry Potter 시리즈');
          if (c) c.click();
        }""")
        page.wait_for_timeout(900)
        bs2 = book_sheet(page)
        check('영어 시리즈 대표 상세: "시리즈 개별 책 8권" · 8권 제목/ID · 표지 로드',
              bs2['title'] == 'Harry Potter 시리즈' and bs2['smHead'] == '시리즈 개별 책 8권' and [x['t'] for x in bs2['smRows']] == EN_TITLES
              and [x['mid'] for x in bs2['smRows']] == EN_IDS and all(x['img'] for x in bs2['smRows']),
              (bs2['title'], bs2['smHead'], [x['t'] for x in bs2['smRows']][:2]))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-en-series-sheet.png')
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-mid=\"b12463\"]').click()")
        page.wait_for_timeout(800)
        bs3 = book_sheet(page)
        check('영어책 상세(b12463): 한글책 행 "해리포터: 마법사의 돌 (20주년 개정판)" · 341쪽 · 기존 ISBN 9780545582889',
              bs3['title'] == "Harry Potter and the Sorcerer's Stone" and '해리포터: 마법사의 돌 (20주년 개정판)' in bs3['koRow']
              and any('341쪽' in r for r in bs3['rows']) and any('9780545582889' in r for r in bs3['rows']), (bs3['title'], bs3['koRow'], bs3['rows']))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-en-book-sheet.png')
        page.click('#dClose'); page.wait_for_timeout(400)

        # ---------------- 영어영상 탭 ----------------
        page.fill('#q', ''); page.wait_for_timeout(800)
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(900)
        page.click('#libLangSwitch button[data-lib-lang="video"]'); page.wait_for_timeout(1000)
        g1 = grid_info(page)
        check('영어영상 기본 JD1 목록 정상(25편)', g1['cards'] == 25 and 'video-grid' in g1['cls'], (g1['cards'], g1['count']))

        click_chip(page, 'JD7')
        g7 = grid_info(page)
        hp7 = [t for t in g7['titles'] if t.startswith('Harry Potter')]
        exp7 = page.evaluate("""() => ({
          filtered: filteredVideos().length,
          data: VIDEOS.filter(v => (v.stage || '') === 'JD7' && !isVideoSeriesMember(v)).length,
          members: VIDEOS.filter(v => v.series === 'v0349' && v.stage === 'JD7').length
        })""")
        check('JD7 목록: "Harry Potter 시리즈(해리포터)" 대표 1장만 · 개별 3편(v0668~v0670)은 숨김 · 편수 = 데이터와 일치',
              hp7 == ['Harry Potter 시리즈(해리포터)'] and g7['cards'] == exp7['data'] and exp7['members'] == 3,
              (hp7, g7['cards'], exp7))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-video-jd7.png')

        click_chip(page, 'JD8')
        g8 = grid_info(page)
        hp8 = [t for t in g8['titles'] if t.startswith('Harry Potter')]
        check('JD8 목록: 개별 5편(v0671~v0675) 숨김 · "Harry Potter" 카드 없음(대표는 JD7)',
              not hp8, hp8)
        click_chip(page, '전체')
        gall = grid_info(page)
        gall_js = page.evaluate("""() => ({
          filtered: filteredVideos().length,
          membersInList: filteredVideos().filter(v => v.series === 'v0349').length,
          hasHead: filteredVideos().some(v => v.id === 'v0349'),
          haInList: filteredVideos().filter(v => v.series === 'v0278').length
        })""")
        check('전체 목록: 660편(674 − Home Alone 6편 − Harry Potter 8편) · 두 시리즈 대표만 있고 개별 편 14편 숨김',
              '660편' in gall['count'] and gall_js['filtered'] == 660 and gall_js['membersInList'] == 0 and gall_js['hasHead']
              and gall_js['haInList'] == 0, (gall['count'], gall_js))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-video-all.png')

        # JD7 → 대표 카드 클릭 → 시리즈 시트
        click_chip(page, 'JD7')
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => x.querySelector('.tt').textContent.trim() === 'Harry Potter 시리즈(해리포터)');
          if (c) { c.scrollIntoView({block:'center'}); c.click(); }
        }""")
        page.wait_for_timeout(900)
        v1 = video_sheet(page)
        check('영상 시리즈 상세 시트: 제목·"시리즈 개별 영상 8편"·포스터 로드',
              v1['open'] and v1['title'] == 'Harry Potter 시리즈(해리포터)' and v1['sub'] == '해리포터'
              and v1['smHead'] == '시리즈 개별 영상 8편' and len(v1['smRows']) == 8 and v1['posterOk'], (v1['title'], v1['smHead'], len(v1['smRows'])))
        check('개별 영상 8편: 제목·ID v0668~v0675·단계/연도(JD7·JD8) · 포스터 8장 로드',
              [x['t'] for x in v1['smRows']] == VID_TITLES and [x['vid'] for x in v1['smRows']] == VID_IDS
              and all(x['img'] for x in v1['smRows'])
              and all(('JD7' if i < 3 else 'JD8') in v1['smRows'][i]['lv'] and VIDS[i][3] + '년' in v1['smRows'][i]['lv'] for i in range(8)),
              [(x['vid'], x['lv']) for x in v1['smRows']])
        check('시청 현황: 은우 시청 1/8편(기존 v0349 직접 기록 보존) · 지우 아직 안 봄 · "은우 1편 · 지우 0편"',
              v1['states'] == ['시청 1/8편', '시청 0/8편'] and '이 시리즈는 모두 8편' in v1['seriesText'] and '은우 1편' in v1['seriesText'] and '지우 0편' in v1['seriesText'],
              (v1['states'], v1['seriesText'].strip()))
        check('기존 v0349 직접 흘려듣기 기록(2024-12-25 150분 · 2024-12-28 160분) 그대로 보임',
              any('은우' in lg and '150분' in lg for lg in v1['logs']) and any('은우' in lg and '160분' in lg for lg in v1['logs']), v1['logs'][:4])
        check('시리즈 시트 버튼: 흘려듣기에서 기록 · 닫기', v1['buttons'] == ['흘려듣기에서 기록', '닫기'], v1['buttons'])
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-video-series-sheet.png')

        # 개별 편 상세 v0668
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0668\"]').click()")
        page.wait_for_timeout(800)
        v2 = video_sheet(page)
        check('개별 편 v0668 상세: 제목 · 포스터 · JD7 · 2001년 · 등급 All / PG · 영화',
              v2['title'] == VID_TITLES[0] and v2['posterOk'] and any('JD7' in r for r in v2['rows']) and any('2001년' in r for r in v2['rows'])
              and any('All / PG' in r for r in v2['rows']) and any('영화' in r for r in v2['rows']), (v2['title'], v2['rows']))
        check('개별 편 시트: 시청 현황 아직 안 봄 · 시리즈 전체 보기 링크 · 시청 기록 없음 안내',
              v2['states'] == ['아직 안 봄', '아직 안 봄'] and 'Harry Potter 시리즈(해리포터)' in v2['seriesLink']
              and '아직 시청 기록이 없어요' in v2['hint'] and '흘려듣기에서 기록' in v2['buttons'], (v2['states'], v2['seriesLink']))
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-video-episode-sheet.png')

        # 흘려듣기 기록: v0668 30분 저장
        page.click('#dStreamGo'); page.wait_for_timeout(1200)
        rec = page.evaluate("""() => ({
          title: (document.querySelector('#bugStreamDetail .sd-vtitle') || {}).textContent || '',
          visible: !document.querySelector('#bugStreamDetail').hidden,
          modalHidden: document.querySelector('#modal').hidden
        })""")
        check('흘려듣기 입력 카드: v0668 제목 · 상세 시트 닫힘', rec['visible'] and rec['modalHidden'] and VID_TITLES[0] in rec['title'], rec)
        page.fill('#bugStreamDetailMin', '30')
        page.click('#btnStreamDetailSave'); page.wait_for_timeout(1000)
        saved = page.evaluate("""() => {
          const n = Store.state.notes.find(x => x.who === 'eunwoo' && x.items.stream && (x.items.stream.logs || []).some(l => l.id === 'v0668'));
          const lg = n && n.items.stream.logs.find(l => l.id === 'v0668');
          return {found: !!lg, min: lg && lg.min, title: lg && lg.title};
        }""")
        check('흘려듣기 기록 저장: 은우 v0668 30분', saved['found'] and saved['min'] == 30 and saved['title'] == VID_TITLES[0], saved)

        # 목록 복귀 → 시리즈 시트 현황 1/8
        page.click('.tabbar button[data-view="library"]'); page.wait_for_timeout(900)
        g7b = grid_info(page)
        check('영어영상 탭 복귀: JD7 목록 유지 · 개별 편 미노출',
              g7b['cards'] == exp7['data'] and 'Harry Potter 시리즈(해리포터)' in g7b['titles']
              and not any(t.startswith('Harry Potter 1') for t in g7b['titles']), (g7b['cards'], g7b['titles'][-3:]))
        page.evaluate("""() => {
          const c = [...document.querySelectorAll('#bookGrid > .book')].find(x => x.querySelector('.tt').textContent.trim() === 'Harry Potter 시리즈(해리포터)');
          if (c) c.click();
        }""")
        page.wait_for_timeout(900)
        v3 = video_sheet(page)
        check('기록 후 시청 현황: 은우 시청 2/8편(기존 1 + v0668) · 지우 아직 안 봄 · 첫 편에 은우 점',
              v3['states'] == ['시청 2/8편', '시청 0/8편'] and v3['smRows'][0]['eon'] and not v3['smRows'][0]['jiu'],
              (v3['states'], v3['smRows'][0]))
        check('시리즈 안내 "은우 2편 · 지우 0편"', '은우 2편' in v3['seriesText'] and '지우 0편' in v3['seriesText'], v3['seriesText'].strip())
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-video-series-after.png')

        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0668\"]').click()")
        page.wait_for_timeout(700)
        v3b = video_sheet(page)
        check('기록한 개별 편 v0668 상세: 은우 시청 1회 · 30분 기록 · 지우는 아직 안 봄',
              v3b['states'] == ['시청 1회', '아직 안 봄'] and any('은우' in lg and '30분' in lg for lg in v3b['logs']), (v3b['states'], v3b['logs']))
        page.click('#sheet #biVideoSeriesLink'); page.wait_for_timeout(700)
        v3c = video_sheet(page)
        check('개별 편 상세 → 전체 보기 → 시리즈 대표 시트', v3c['title'] == 'Harry Potter 시리즈(해리포터)' and len(v3c['smRows']) == 8, v3c['title'])

        # v0672 개별(JD8 불사조) → 상세 → 전체 보기 링크
        page.evaluate("() => document.querySelector('#sheet .sm-row[data-vid=\"v0672\"]').click()")
        page.wait_for_timeout(700)
        v4 = video_sheet(page)
        check('개별 편 v0672 상세: JD8 · 2007년 · 시리즈 링크', v4['title'] == VID_TITLES[4] and any('JD8' in r for r in v4['rows'])
              and any('2007년' in r for r in v4['rows']) and 'Harry Potter 시리즈(해리포터)' in v4['seriesLink'], (v4['title'], v4['rows'][:2]))
        page.click('#sheet #biVideoSeriesLink'); page.wait_for_timeout(700)
        v5 = video_sheet(page)
        check('개별 편 → 전체 보기 → 시리즈 대표 시트', v5['title'] == 'Harry Potter 시리즈(해리포터)' and len(v5['smRows']) == 8, v5['title'])
        page.click('#dClose'); page.wait_for_timeout(400)

        # ---------------- 통합검색(영상 탭에서) ----------------
        page.fill('#q', 'Harry Potter'); page.wait_for_timeout(1200)
        sr = page.evaluate("""() => ({
          vids: [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim()),
          groups: [...document.querySelectorAll('#bookGrid .search-group')].map(g => g.textContent.replace(/\\s+/g, ' ').trim())
        })""")
        check('영어영상 탭 검색 "Harry Potter": 시리즈 대표 맨 위 + 개별 편 8편 = 9편',
              sr['vids'] == ['Harry Potter 시리즈(해리포터)'] + VID_TITLES and any(g.replace(' ', '') == '영어영상9편' for g in sr['groups']),
              (sr['groups'], sr['vids'][:2], len(sr['vids'])))
        page.fill('#q', '죽음의 성물'); page.wait_for_timeout(1200)
        sr2 = page.evaluate("""() => ({
          vids: [...document.querySelectorAll('#bookGrid > .book.vid .tt')].map(x => x.textContent.trim()),
          books: [...document.querySelectorAll('#bookGrid > .book:not(.vid) .tt')].map(x => x.textContent.trim())
        })""")
        check('검색 "죽음의 성물": 영상 개별 2편(1부·2부) · 한글책 6권 · 영어책 Deathly Hallows(koTitle 로 검색)',
              sr2['vids'] == [VID_TITLES[6], VID_TITLES[7]]
              and sum(1 for t in sr2['books'] if '죽음의 성물' in t) == 6
              and 'Harry Potter and the Deathly Hallows' in sr2['books'], (sr2['vids'], sr2['books']))
        page.fill('#q', ''); page.wait_for_timeout(700)

        # ---------------- 회귀 ----------------
        click_chip(page, 'JD6')
        g6 = grid_info(page)
        ha = [t for t in g6['titles'] if t.startswith('Home Alone') or t.startswith('Home Sweet Home Alone')]
        check('회귀: JD6 Home Alone 시리즈 대표 1장만 · 88편 유지', ha == ['Home Alone 시리즈(나홀로 집에)'] and g6['cards'] == 88, (ha, g6['cards']))
        click_chip(page, 'JD1')
        g1b = grid_info(page)
        check('회귀: JD1 25편', g1b['cards'] == 25, g1b['cards'])
        page.evaluate("() => document.querySelector('#bookGrid > .book').click()"); page.wait_for_timeout(800)
        v6 = video_sheet(page)
        check('회귀: 일반 영상 상세 시트(시리즈 목록 없음)', v6['open'] and not v6['smRows'] and '흘려듣기에서 기록' in v6['buttons'], v6['title'])
        page.click('#dClose'); page.wait_for_timeout(400)

        page.click('#libLangSwitch button[data-lib-lang="ko"]'); page.wait_for_timeout(900)
        click_chip(page, '초5'); page.wait_for_timeout(500)
        page.evaluate("() => { const b = [...document.querySelectorAll('#koSubTabs .ko-subtab')].find(x => x.dataset.sub === 'best'); if (b) b.click(); }")
        page.wait_for_timeout(900)
        k5 = page.evaluate("""() => ({
          cat: ui.cat, count: document.querySelector('#libCount').textContent,
          hasRep: filteredBooks().some(b => b.id === 'b19984'),
          members: filteredBooks().filter(b => b.series === 'b19984').length,
          total: filteredBooks().length
        })""")
        check('회귀: 한글책 초5 베스트 목록 — 해리포터 시리즈 대표·35권 포함 (베스트 5학년)',
              k5['cat'] == '베스트 5학년' and k5['hasRep'] and k5['members'] == 35 and k5['total'] > 500, k5)
        page.screenshot(path=f'{SHOT}/harrypotter-{TAG}-ko-best5.png', full_page=True)

        page.click('.tabbar button[data-view="stats"]'); page.wait_for_timeout(1000)
        st = page.evaluate("() => ({txt: (document.querySelector('#statsContent, .stat-wrap, #statBooksUnit') || document.body).innerText.slice(0, 100)})")
        check('회귀: 통계 화면 렌더', bool(st['txt'].strip()), st['txt'][:60])

        check('콘솔 오류 0건', len(errors) == 0, errors[:6])
        b.close()

    bad = [r for r in results if not r['ok']]
    print('\n결과: %d/%d PASS' % (len(results) - len(bad), len(results)))
    with open(f'{SHOT}/harrypotter-{TAG}-verify.json', 'w', encoding='utf-8') as f:
        json.dump({'url': URL, 'tag': TAG, 'results': results, 'errors': errors}, f, ensure_ascii=False, indent=1)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
