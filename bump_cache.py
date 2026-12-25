#!/usr/bin/env python3
"""배포 전에 실행 — index.html 의 ?v= 값과 빌드 번호, js/auth.js 의 번들·앱 주소,
js/app.js 의 표지 캐시 버스팅 번호(COVER_VER), data/version.json 을 한 번에 새 값으로 바꿉니다.

사용:
    python3 bump_cache.py            # 지금 시각(YYYYMMDDHHMM)으로
    python3 bump_cache.py 202612032305
    python3 tools/build_bundle.py --bump   # 암호화 번들 다시 만들고 이어서 실행
"""
import os, re, sys, json, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
build = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.now().strftime('%Y%m%d%H%M')

idx = os.path.join(ROOT, 'index.html')
html = open(idx, encoding='utf-8').read()

# 1) ?v= 쿼리스트링
html, n_q = re.subn(r'\?v=\d+', '?v=' + build, html)

# 2) 인라인 빌드 번호
html, n_b = re.subn(r"var BUILD = '\d+';", "var BUILD = '%s';" % build, html)

if n_b != 1:
    sys.exit('index.html 에서 BUILD 상수를 하나 찾지 못했습니다 (발견 %d개)' % n_b)
if n_q < 1:
    sys.exit('index.html 에서 ?v= 쿼리스트링을 찾지 못했습니다')

open(idx, 'w', encoding='utf-8').write(html)

# 3) js/auth.js — 암호화 번들(data/bundle.enc.json)과 app.js 주소의 캐시 번호
auth = os.path.join(ROOT, 'js', 'auth.js')
js = open(auth, encoding='utf-8').read()
js, n_a = re.subn(r'\?v=\d+', '?v=' + build, js)
if n_a < 2:
    sys.exit('js/auth.js 에서 ?v= 주소를 둘 찾지 못했습니다 (발견 %d개)' % n_a)
open(auth, 'w', encoding='utf-8').write(js)

# 4) js/app.js — 표지 이미지(covers/…) URL 에 붙는 ?v= 값
app = os.path.join(ROOT, 'js', 'app.js')
js2 = open(app, encoding='utf-8').read()
js2, n_c = re.subn(r"const COVER_VER = '\d+';", "const COVER_VER = '%s';" % build, js2)
if n_c != 1:
    sys.exit('js/app.js 에서 COVER_VER 상수를 하나 찾지 못했습니다 (발견 %d개)' % n_c)
open(app, 'w', encoding='utf-8').write(js2)

ver = os.path.join(ROOT, 'data', 'version.json')
json.dump({'build': build}, open(ver, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
open(ver, 'a', encoding='utf-8').write('\n')

print('빌드 번호 →', build, '(index.html ?v= %d곳 · auth.js ?v= %d곳 · app.js COVER_VER %d곳 · version.json 갱신)' % (n_q, n_a, n_c))
print('이제 커밋·푸시하면 됩니다:  cd %s && git add -A && git commit -m "..." && git push' % ROOT)
