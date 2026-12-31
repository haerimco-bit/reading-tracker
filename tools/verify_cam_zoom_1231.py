#!/usr/bin/env python3
"""바코드 카메라 기본 확대·배율 버튼 검증 (2026-12-31).

사용:
    NUJYUNE_LIBRARY_PASSWORD="$NUJYUNE_LIBRARY_PASSWORD" \
      python3 tools/serve_and_run.py 8851 tools/verify_cam_zoom_1231.py http://127.0.0.1:8851/ /workspace/reading-tracker-screenshots/camzoom-local local
    ... python3 tools/verify_cam_zoom_1231.py https://haerimco-bit.github.io/reading-tracker/ /workspace/reading-tracker-screenshots/camzoom-live live

검사 항목 (390×844 모바일, 가짜 getUserMedia 스트림):
  A. BarcodeDetector 경로 + 하드웨어 zoom 지원: 기본 1.8× 트랙 줌 적용, 영상 CSS scale 없음,
     버튼 1×·1.8×·3× 표시·활성 1.8×, 탭 전환(3×→zoom 3, 1×→zoom 1), 닫기 후 재오픈 시 다시 1.8×
  B. BarcodeDetector 경로 + 하드웨어 zoom 미지원: CSS scale(1.8) → scale(3) → 1×에서 해제
  C. html5-qrcode 폴백 + 하드웨어 zoom 지원: 폴백 영상에도 기본 1.8×·버튼 탭 전환 유지
  D. html5-qrcode 폴백 + zoom 미지원: 폴백 영상에 CSS scale(1.8)
  E. 버튼이 영상·가이드 위에 떠서 실제로 탭 가능(elementFromPoint), getUM 원래 제약(width 1280/height 960) 유지
  F. 콘솔 오류 · 페이지 예외 0
"""
import json, os, sys

from playwright.sync_api import sync_playwright

CHROME = '/workspace/work_site/bin/chrome-headless-shell-linux64/chrome-headless-shell'
ENV = dict(os.environ, LD_LIBRARY_PATH='/workspace/work_site/sysroot/usr/lib/x86_64-linux-gnu:/workspace/work_site/sysroot/lib/x86_64-linux-gnu')

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8851/'
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else '/workspace/reading-tracker-screenshots/camzoom-local'
TAG = sys.argv[3] if len(sys.argv) > 3 else 'local'
PW = os.environ.get('NUJYUNE_LIBRARY_PASSWORD', '')
if not PW:
    sys.exit('NUJYUNE_LIBRARY_PASSWORD 가 비어 있습니다')
os.makedirs(OUTDIR, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('  ✓ ' if ok else '  ✗ ') + name + (('  — ' + str(detail)[:300]) if detail else ''))


def shot(page, name):
    p = os.path.join(OUTDIR, '%s-%s.png' % (TAG, name))
    page.screenshot(path=p)
    print('  스크린샷 ' + p)
    return p


# 가짜 getUserMedia 래퍼 — 실제 가짜 카메라 스트림을 받은 뒤 트랙의 zoom 능력·applyConstraints 만 바꿔 끼운다
FAKE_GUM = r"""
(mode) => {
  window.__zoomTestMode = mode;          // 'hw' | 'css'
  window.__gumCalls = [];
  window.__applied = [];
  if (!window.__origGum) {
    window.__origGum = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (c) => {
      window.__gumCalls.push(JSON.parse(JSON.stringify(c)));
      const s = await window.__origGum(c);
      const t = s.getVideoTracks()[0];
      window.__lastTrack = t;
      if (window.__zoomTestMode === 'hw') {
        const caps = { zoom: { min: 1, max: 4, step: 0.1 }, focusMode: ['continuous'] };
        Object.defineProperty(t, 'getCapabilities', { value: () => caps, configurable: true });
        Object.defineProperty(t, 'applyConstraints', { value: (cc) => {
          window.__applied.push(JSON.parse(JSON.stringify(cc)));
          return Promise.resolve();
        }, configurable: true });
      } else {
        Object.defineProperty(t, 'getCapabilities', { value: () => ({}), configurable: true });
      }
      return s;
    };
  }
}
"""

STUB_DETECTOR = r"""
() => {
  window.BarcodeDetector = class {
    static async getSupportedFormats() { return ['ean_13', 'ean_8', 'upc_a', 'code_128', 'qr_code']; }
    async detect() { return []; }
  };
  window.__detectorOn = true;
}
"""

STUB_OFF = r"""
() => { try { delete window.BarcodeDetector; } catch (e) { window.BarcodeDetector = undefined; } return 'BarcodeDetector' in window; }
"""

STATE_JS = r"""
(ctx) => {
  const root = document.querySelector(ctx);
  const bar = root && root.querySelector('.cam-zoom-bar');
  const btns = bar ? Array.from(bar.querySelectorAll('.cam-zoom-btn')) : [];
  const vids = root ? Array.from(root.querySelectorAll('.cam-viewport video')) : [];
  const live = vids.filter(v => v.srcObject);
  const v = live[0] || vids[0] || null;
  return {
    wrapHidden: root ? root.hidden : null,
    bar: !!bar,
    btns: btns.map(b => ({ t: b.textContent.trim(), z: b.dataset.zoom, active: b.classList.contains('active'), pressed: b.getAttribute('aria-pressed'), visible: b.getBoundingClientRect().width > 0 })),
    mode: root ? (root.dataset.camZoomMode || null) : null,
    liveVideos: live.length,
    videos: vids.length,
    transform: v ? (v.style.transform || '') : null,
    inlineTransformOrigin: v ? (v.style.transformOrigin || '') : null,
    applied: window.__applied || [],
    gumCalls: window.__gumCalls || [],
    vpOverflow: root ? getComputedStyle(root.querySelector('.cam-viewport')).overflow : null,
  };
}
"""

HIT_JS = r"""
() => {
  const root = document.querySelector('#bugCamWrap');
  const bar = root && root.querySelector('.cam-zoom-bar');
  if (!bar) return null;
  const out = {};
  for (const b of bar.querySelectorAll('.cam-zoom-btn')) {
    const r = b.getBoundingClientRect();
    const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    out[b.textContent.trim()] = { box: { x: +r.x.toFixed(1), y: +r.y.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1) }, topEl: el ? (el.className || el.tagName) : null, hit: el === b || (el && b.contains(el)) };
  }
  const vp = root.querySelector('.cam-viewport').getBoundingClientRect();
  return { btns: out, vp: { x: +vp.x.toFixed(1), y: +vp.y.toFixed(1), w: +vp.width.toFixed(1), h: +vp.height.toFixed(1) } };
}
"""


def last_zoom(applied):
    """applyConstraints 호출 기록에서 마지막 advanced[0].zoom 값"""
    for c in reversed(applied):
        adv = (c or {}).get('advanced') or []
        if adv and 'zoom' in adv[0]:
            return adv[0]['zoom'], adv[0]
    return None, None


def zoom_count(applied):
    n = 0
    for c in applied:
        adv = (c or {}).get('advanced') or []
        if adv and 'zoom' in adv[0]:
            n += 1
    return n


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path=CHROME, env=ENV,
                                args=['--no-sandbox', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                              user_agent=('Mozilla/5.0 (Linux; Android 13; SM-G991N) AppleWebKit/537.36 '
                                          '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'),
                              locale='ko-KR')
    page = ctx.new_page()
    errors, pageerrors, bad = [], [], []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: pageerrors.append(str(e)))
    page.on('response', lambda r: bad.append('%s %s' % (r.status, r.url)) if r.status >= 400 else None)

    print('\n=== [%s] %s ===' % (TAG, BASE))
    page.goto(BASE, wait_until='load')
    page.wait_for_selector('#authGate', state='visible', timeout=30000)
    page.fill('#authPass', PW)
    page.click('#authSubmit')
    page.wait_for_function("() => !document.body.classList.contains('auth-locked')", timeout=60000)
    page.wait_for_selector('.tabbar', state='visible', timeout=30000)
    page.wait_for_timeout(1800)

    page.click('.tabbar button[data-view="scan"]')
    page.wait_for_timeout(800)
    page.click('#bugTabs .bug-tab[data-tab="bug"]') if page.locator('#bugTabs .bug-tab[data-tab="bug"]').count() else None
    page.wait_for_timeout(500)

    checkout = page.evaluate("() => ({bd: 'BarcodeDetector' in window, btn: !!document.querySelector('#btnBugBarcode'), btnVisible: !!(document.querySelector('#btnBugBarcode')||{}).offsetWidth})")
    print('  환경:', json.dumps(checkout, ensure_ascii=False))

    def open_cam():
        page.click('#btnBugBarcode')
        page.wait_for_selector('#bugCamWrap:not([hidden])', timeout=5000)

    def close_cam():
        if page.locator('#btnStopCam').count() and page.locator('#btnStopCam').is_visible():
            page.click('#btnStopCam')
        else:
            page.click('#btnBugBarcode')
        page.wait_for_timeout(500)

    # ---------- A. BarcodeDetector 경로 + 하드웨어 줌 ----------
    print('[A] BarcodeDetector 경로 · 하드웨어 zoom')
    page.evaluate(STUB_DETECTOR)
    page.evaluate(FAKE_GUM, 'hw')
    open_cam()
    page.wait_for_timeout(1800)
    a = page.evaluate(STATE_JS, '#bugCamWrap')
    print('  ' + json.dumps({k: a[k] for k in ('bar', 'btns', 'mode', 'transform', 'liveVideos')}, ensure_ascii=False))
    z, adv = last_zoom(a['applied'])
    check('줌 버튼 3개 표시 (1×·1.8×·3×)', a['bar'] and [b['t'] for b in a['btns']] == ['1×', '1.8×', '3×'] and all(b['visible'] for b in a['btns']), a['btns'])
    check('기본 활성 1.8×', [b['t'] for b in a['btns'] if b['active']] == ['1.8×'], [b['t'] for b in a['btns'] if b['active']])
    check('하드웨어 zoom 모드(hw)', a['mode'] == 'hw', a['mode'])
    check('트랙 줌 1.8 즉시 적용', z == 1.8, a['applied'])
    check('연속 초점 focusMode 도 함께 요청', adv is not None and adv.get('focusMode') == 'continuous', adv)
    check('하드웨어 줌 시 video CSS scale 없음', a['transform'] == '', a['transform'])
    g0 = a['gumCalls'][0]['video'] if a['gumCalls'] else {}
    check('getUM 제약 유지 (width ideal 1280 · height ideal 960 · environment)',
          g0.get('width', {}).get('ideal') == 1280 and g0.get('height', {}).get('ideal') == 960 and g0.get('facingMode', {}).get('ideal') == 'environment', g0)
    check('뷰포트 overflow hidden', a['vpOverflow'] == 'hidden', a['vpOverflow'])
    hit = page.evaluate(HIT_JS)
    print('  버튼 hit:', json.dumps(hit, ensure_ascii=False))
    check('버튼이 영상·오버레이 위에서 실제 탭 가능', hit and all(v['hit'] for v in hit['btns'].values()), hit)
    in_vp = hit and all(hit['vp']['x'] <= v['box']['x'] and v['box']['x'] + v['box']['w'] <= hit['vp']['x'] + hit['vp']['w']
                        and hit['vp']['y'] <= v['box']['y'] and v['box']['y'] + v['box']['h'] <= hit['vp']['y'] + hit['vp']['h'] for v in hit['btns'].values())
    check('버튼이 뷰포트 안 (우상단)', in_vp, hit['btns'])
    shot(page, 'A-hw-default-1.8x')

    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="3"]')
    page.wait_for_timeout(500)
    a3 = page.evaluate(STATE_JS, '#bugCamWrap')
    z3, _ = last_zoom(a3['applied'])
    check('3× 탭 → 트랙 줌 3 · 활성 3×', z3 == 3 and [b['t'] for b in a3['btns'] if b['active']] == ['3×'] and a3['transform'] == '', {'zoom': z3, 'active': [b['t'] for b in a3['btns'] if b['active']], 'tr': a3['transform']})
    shot(page, 'A-hw-3x')

    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="1"]')
    page.wait_for_timeout(500)
    a1 = page.evaluate(STATE_JS, '#bugCamWrap')
    z1, _ = last_zoom(a1['applied'])
    check('1× 탭 → 트랙 줌 1 · 활성 1×', z1 == 1 and [b['t'] for b in a1['btns'] if b['active']] == ['1×'], {'zoom': z1, 'active': [b['t'] for b in a1['btns'] if b['active']]})
    shot(page, 'A-hw-1x')

    # 닫기 → 재오픈 시 기본 1.8× 로 다시 시작
    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="3"]')
    page.wait_for_timeout(300)
    close_cam()
    closed = page.evaluate("() => ({hidden: document.querySelector('#bugCamWrap').hidden, mode: document.querySelector('#bugCamWrap').dataset.camZoomMode || null, tr: document.querySelector('#cam').style.transform || '', live: !!document.querySelector('#cam').srcObject})")
    check('닫기 → 숨김·줌 상태 초기화·스트림 해제', closed['hidden'] and closed['mode'] is None and closed['tr'] == '' and not closed['live'], closed)
    page.evaluate("() => { window.__applied = []; window.__gumCalls = []; }")
    open_cam()
    page.wait_for_timeout(1800)
    ar = page.evaluate(STATE_JS, '#bugCamWrap')
    zr, _ = last_zoom(ar['applied'])
    check('재오픈 → 다시 기본 1.8× 시작', ar['mode'] == 'hw' and zr == 1.8 and [b['t'] for b in ar['btns'] if b['active']] == ['1.8×'], {'mode': ar['mode'], 'zoom': zr, 'active': [b['t'] for b in ar['btns'] if b['active']]})
    close_cam()

    # ---------- B. 하드웨어 zoom 미지원 → CSS scale ----------
    print('[B] BarcodeDetector 경로 · 하드웨어 zoom 미지원 (CSS 확대)')
    page.evaluate(FAKE_GUM, 'css')
    page.evaluate("() => { window.__applied = []; window.__gumCalls = []; }")
    open_cam()
    page.wait_for_timeout(1800)
    b = page.evaluate(STATE_JS, '#bugCamWrap')
    print('  ' + json.dumps({k: b[k] for k in ('mode', 'transform', 'inlineTransformOrigin', 'liveVideos')}, ensure_ascii=False))
    check('CSS 확대 모드(css)', b['mode'] == 'css' and not b['applied'], {'mode': b['mode'], 'applied': b['applied']})
    check('미리보기 scale(1.8) 중앙 확대', b['transform'] == 'scale(1.8)', b['transform'])
    check('기본 활성 1.8× (CSS 모드)', [x['t'] for x in b['btns'] if x['active']] == ['1.8×'], b['btns'])
    shot(page, 'B-css-default-1.8x')
    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="3"]')
    page.wait_for_timeout(400)
    b3 = page.evaluate(STATE_JS, '#bugCamWrap')
    check('3× 탭 → scale(3)', b3['transform'] == 'scale(3)' and [x['t'] for x in b3['btns'] if x['active']] == ['3×'], b3['transform'])
    shot(page, 'B-css-3x')
    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="1"]')
    page.wait_for_timeout(400)
    b1 = page.evaluate(STATE_JS, '#bugCamWrap')
    check('1× 탭 → 확대 해제', b1['transform'] == '' and [x['t'] for x in b1['btns'] if x['active']] == ['1×'], b1['transform'])
    close_cam()

    # ---------- C. html5-qrcode 폴백 (하드웨어 zoom) ----------
    has_bd = page.evaluate(STUB_OFF)
    print('[C] html5-qrcode 폴백 · 하드웨어 zoom (BarcodeDetector 제거됨: %s)' % (not has_bd))
    page.evaluate(FAKE_GUM, 'hw')
    page.evaluate("() => { window.__applied = []; window.__gumCalls = []; }")
    open_cam()
    try:
        page.wait_for_function("() => { const r = document.querySelector('#qrReader'); const v = document.querySelector('#bugCamWrap .cam-viewport video[srcObject], #bugCamWrap #qrReader video'); return !!(document.querySelector('#qrReader') && document.querySelector('#qrReader video') && document.querySelector('#qrReader video').srcObject); }", timeout=20000)
    except Exception as e:
        print('  (폴백 대기 실패: %s)' % str(e)[:120])
    page.wait_for_timeout(2000)
    c = page.evaluate(STATE_JS, '#bugCamWrap')
    print('  ' + json.dumps({k: c[k] for k in ('bar', 'mode', 'transform', 'liveVideos', 'videos')}, ensure_ascii=False), '| qrReader:', page.evaluate("() => !!document.querySelector('#qrReader')"))
    check('폴백 전환됨(#qrReader)', page.evaluate("() => !!document.querySelector('#qrReader')"))
    check('폴백 영상에도 줌 버튼 표시·활성 1.8×', c['bar'] and [x['t'] for x in c['btns'] if x['active']] == ['1.8×'], c['btns'])
    zc, _ = last_zoom(c['applied'])
    check('폴백 스트림 트랙 줌 1.8 적용', c['mode'] == 'hw' and zc == 1.8, {'mode': c['mode'], 'zoom': zc, 'n': zoom_count(c['applied'])})
    check('폴백 하드웨어 줌 시 CSS scale 없음', c['transform'] == '', c['transform'])
    hitc = page.evaluate(HIT_JS)
    check('폴백에서도 버튼이 오버레이 위에서 탭 가능', hitc and all(v['hit'] for v in hitc['btns'].values()), hitc)
    shot(page, 'C-fallback-hw-1.8x')
    page.click('#bugCamWrap .cam-zoom-btn[data-zoom="3"]')
    page.wait_for_timeout(500)
    c3 = page.evaluate(STATE_JS, '#bugCamWrap')
    zc3, _ = last_zoom(c3['applied'])
    check('폴백 3× 탭 → 트랙 줌 3', zc3 == 3 and [x['t'] for x in c3['btns'] if x['active']] == ['3×'], {'zoom': zc3, 'active': [x['t'] for x in c3['btns'] if x['active']]})
    shot(page, 'C-fallback-hw-3x')
    close_cam()
    check('폴백 닫기 → #qrReader 제거', not page.evaluate("() => !!document.querySelector('#qrReader')"))

    # ---------- D. html5-qrcode 폴백 (CSS 확대) ----------
    print('[D] html5-qrcode 폴백 · zoom 미지원 (CSS 확대)')
    page.evaluate(FAKE_GUM, 'css')
    page.evaluate("() => { window.__applied = []; window.__gumCalls = []; }")
    open_cam()
    try:
        page.wait_for_function("() => { const v = document.querySelector('#qrReader video'); return !!(document.querySelector('#qrReader') && v && v.srcObject); }", timeout=20000)
    except Exception:
        pass
    page.wait_for_timeout(2000)
    d = page.evaluate(STATE_JS, '#bugCamWrap')
    print('  ' + json.dumps({k: d[k] for k in ('mode', 'transform', 'liveVideos', 'videos')}, ensure_ascii=False))
    check('폴백 CSS 확대 scale(1.8)', d['mode'] == 'css' and d['transform'] == 'scale(1.8)' and d['liveVideos'] == 1, {'mode': d['mode'], 'tr': d['transform'], 'live': d['liveVideos']})
    shot(page, 'D-fallback-css-1.8x')
    close_cam()

    # ---------- E. 다른 카메라(책나무)에도 버튼·기본 확대 ----------
    print('[E] 책나무(#libCamWrap) 카메라 진입점 확인')
    try:
        page.click('.tabbar button[data-view="library"]')
        page.wait_for_timeout(900)
        if page.locator('#btnLibBarcode').count() and page.locator('#btnLibBarcode').is_visible():
            page.evaluate(FAKE_GUM, 'css')
            page.evaluate("() => { window.__applied = []; window.__gumCalls = []; }")
            page.click('#btnLibBarcode')
            page.wait_for_selector('#libCamWrap:not([hidden])', timeout=5000)
            page.wait_for_timeout(1800)
            e = page.evaluate(STATE_JS, '#libCamWrap')
            check('책나무 카메라: 버튼 3개 · 기본 1.8× · CSS scale(1.8)', e['bar'] and [x['t'] for x in e['btns'] if x['active']] == ['1.8×'] and e['mode'] == 'css' and e['transform'] == 'scale(1.8)', {k: e[k] for k in ('bar', 'mode', 'transform')})
            shot(page, 'E-lib-cam-1.8x')
            page.click('#btnLibStopCam')
            page.wait_for_timeout(500)
        else:
            check('책나무 카메라 버튼 노출', False, 'btnLibBarcode 안 보임')
    except Exception as ex:
        check('책나무 카메라 검사', False, str(ex)[:200])

    # html5-qrcode CDN 스크립트 로드로 생기는 콘솔 오류(자원 로드 실패 등) 외 실제 오류만 출력
    check('콘솔 오류 0', not errors, errors[:6])
    check('페이지 예외 0', not pageerrors, pageerrors[:4])
    bad = [b for b in bad if 'favicon' not in b]
    check('HTTP 4xx/5xx 0', not bad, bad[:6])
    browser.close()

print('\n=== 결과: %d/%d 통과 ===' % (sum(1 for r in results if r['ok']), len(results)))
fails = [r for r in results if not r['ok']]
print('실패:', json.dumps(fails, ensure_ascii=False)[:1200] if fails else '없음')
with open(os.path.join(OUTDIR, '%s-camzoom-result.json' % TAG), 'w', encoding='utf-8') as f:
    json.dump({'tag': TAG, 'base': BASE, 'results': results}, f, ensure_ascii=False, indent=1)
sys.exit(0 if not fails else 1)
