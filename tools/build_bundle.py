#!/usr/bin/env python3
"""평문 도서 데이터 → 암호화 번들(data/bundle.enc.json) 만들기.

data/books.json · data/videos.json · data/math.json 를 하나의 JSON 으로 묶어
gzip 압축한 뒤, 금고에 저장된 비밀번호(환경변수 NUJYUNE_LIBRARY_PASSWORD)로
PBKDF2-HMAC-SHA256(100,000회) → AES-256-GCM 으로 암호화합니다.
브라우저(app)는 로그인 화면에서 이 파일만 받아 Web Crypto 로 직접 풉니다.

비밀번호는 절대 출력·기록하지 않습니다.

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" python3 tools/build_bundle.py
    python3 tools/build_bundle.py --bump        # 빌드 후 캐시 번호까지 올리기

salt 는 /workspace/reading-tracker-private-data/.bundle-salt 에 보관합니다.
salt 가 바뀌면 이미 '로그인 유지'로 들어와 있던 기기도 비밀번호를 다시 넣어야 하므로,
한 번 만든 salt 는 그대로 씁니다(공개 파일 안에 들어가는 값이라 새로 만드는 것과 안전성은 같습니다).
"""
import base64
import gzip
import io
import json
import os
import secrets
import shutil
import subprocess
import sys

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
PRIVATE = '/workspace/reading-tracker-private-data'
SALT_FILE = os.path.join(PRIVATE, '.bundle-salt')
OUT = os.path.join(DATA, 'bundle.enc.json')

ITERATIONS = 100000
PLAINTEXT = ['books.json', 'books.js', 'videos.json', 'videos.js',
             'math.json', 'math.js', 'meta.json', 'pages_cache.json']
SOURCES = [('books', 'books.json'), ('videos', 'videos.json'), ('math', 'math.json')]


def fail(msg):
    sys.exit('✗ ' + msg)


def find(name):
    """저장소 data/ 를 먼저, 없으면 저장소 밖 백업 폴더에서 찾는다."""
    for base in (DATA, PRIVATE):
        p = os.path.join(base, name)
        if os.path.exists(p):
            return p
    fail('%s 를 찾지 못했습니다 (data/ 또는 %s)' % (name, PRIVATE))


def b64(b):
    return base64.b64encode(b).decode('ascii')


def get_salt():
    os.makedirs(PRIVATE, exist_ok=True)
    if os.path.exists(SALT_FILE):
        raw = open(SALT_FILE, encoding='ascii').read().strip()
        salt = base64.b64decode(raw)
        if len(salt) == 16:
            return salt, False
        fail('%s 의 salt 길이가 16바이트가 아닙니다' % SALT_FILE)
    salt = secrets.token_bytes(16)
    with open(SALT_FILE, 'w', encoding='ascii') as f:
        f.write(b64(salt) + '\n')
    os.chmod(SALT_FILE, 0o600)
    return salt, True


def snapshot_private():
    """저장소 밖 백업 폴더를 항상 최신 평문으로 맞춰 둔다."""
    os.makedirs(PRIVATE, exist_ok=True)
    copied = []
    for name in PLAINTEXT:
        src = os.path.join(DATA, name)
        if not os.path.exists(src):
            continue
        dst = os.path.join(PRIVATE, name)
        if not os.path.exists(dst) or os.path.getmtime(src) > os.path.getmtime(dst) \
                or os.path.getsize(src) != os.path.getsize(dst):
            shutil.copy2(src, dst)
            copied.append(name)
    return copied


def main():
    password = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
    if not password:
        fail('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다 (금고의 누쥬네도서관 비밀번호)')

    payload = {}
    for key, name in SOURCES:
        path = find(name)
        with open(path, encoding='utf-8') as f:
            payload[key] = json.load(f)
        print('  읽음 %-28s %s' % (name, os.path.relpath(path, ROOT)))

    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', compresslevel=9, mtime=0) as g:
        g.write(raw)
    packed = buf.getvalue()

    salt, fresh = get_salt()
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=ITERATIONS).derive(password.encode('utf-8'))
    iv = secrets.token_bytes(12)
    cipher = AESGCM(key).encrypt(iv, packed, None)

    out = {
        'v': 1,
        'alg': 'AES-256-GCM',
        'enc': 'gzip+json',
        'kdf': {'name': 'PBKDF2', 'hash': 'SHA-256',
                'iterations': ITERATIONS, 'salt': b64(salt)},
        'iv': b64(iv),
        'data': b64(cipher),
    }
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')
    os.replace(tmp, OUT)

    # 방금 만든 파일을 그대로 다시 풀어 확인 (파일만 남기고 내용은 버린다)
    back = json.loads(open(OUT, encoding='utf-8').read())
    k2 = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                    salt=base64.b64decode(back['kdf']['salt']),
                    iterations=back['kdf']['iterations']).derive(password.encode('utf-8'))
    plain = AESGCM(k2).decrypt(base64.b64decode(back['iv']),
                               base64.b64decode(back['data']), None)
    check = json.loads(gzip.decompress(plain).decode('utf-8'))
    ok = (check['books']['count'] == payload['books']['count']
          and check['videos']['count'] == payload['videos']['count']
          and check['math']['count'] == payload['math']['count']
          and len(check['books']['books']) == len(payload['books']['books']))
    del back, plain, check, k2
    if not ok:
        fail('만든 번들을 다시 풀었더니 내용이 다릅니다')

    copied = snapshot_private()

    print('✓ data/bundle.enc.json  %.2f MB (gzip %.2f MB, 원본 %.2f MB)'
          % (os.path.getsize(OUT) / 1e6, len(packed) / 1e6, len(raw) / 1e6))
    print('  도서 %s권 · 흘려듣기 영상 %s편 · 수학 문제집 %s권'
          % (payload['books']['count'], payload['videos']['count'], payload['math']['count']))
    print('  salt %s, PBKDF2 %d회' % ('새로 만듦' if fresh else '기존 것 그대로', ITERATIONS))
    if copied:
        print('  저장소 밖 백업 갱신: ' + ', '.join(copied))
    print('  (비밀번호는 출력하지 않습니다)')

    if '--bump' in sys.argv:
        subprocess.run([sys.executable, os.path.join(ROOT, 'bump_cache.py')], check=True)


if __name__ == '__main__':
    main()
