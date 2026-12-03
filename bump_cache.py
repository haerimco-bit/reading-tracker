#!/usr/bin/env python3
"""배포 전에 실행 — index.html 의 ?v= 값과 빌드 번호, data/version.json 을 한 번에 새 값으로 바꿉니다.

사용:
    python3 bump_cache.py            # 지금 시각(YYYYMMDDHHMM)으로
    python3 bump_cache.py 202612032305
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

ver = os.path.join(ROOT, 'data', 'version.json')
json.dump({'build': build}, open(ver, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
open(ver, 'a', encoding='utf-8').write('\n')

print('빌드 번호 →', build, '(?v= %d곳, version.json 갱신)' % n_q)
print('이제 커밋·푸시하면 됩니다:  cd %s && git add -A && git commit -m "..." && git push' % ROOT)
