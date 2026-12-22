/* 누쥬네도서관 — 비밀번호 잠금
 *
 * 로그인 전에는 body 에 auth-locked 가 붙어 있어 .topbar · main · .tabbar 가
 * 화면에 그려지지 않고 #authGate 만 보인다. 도서 데이터는 평문 스크립트로
 * 오지 않고 암호화 번들(data/bundle.enc.json) 하나만 받는다.
 *
 *   data/bundle.enc.json = { books, videos, math } 를 gzip → PBKDF2 → AES-256-GCM
 *
 * 비밀번호로 만든 AES 키로 번들을 풀어 window.__BOOKS · __VIDEOS · __MATH 를
 * 세팅한 뒤 js/app.js 를 불러 앱을 시작한다.
 * '이 기기에서 로그인 유지' 를 체크하면 AES 키(JWK)를 chaeknamu.auth.v1 에
 * 저장해 두고, 다음 방문에는 비밀번호 없이 바로 연다.
 */
(function () {
  'use strict';

  var AUTH_KEY = 'chaeknamu.auth.v1';
  var BUNDLE_URL = 'data/bundle.enc.json?v=202612221518';
  var APP_URL = 'js/app.js?v=202612221518';
  var WRONG_PW = '비밀번호가 맞지 않습니다';

  var gate, form, input, btn, errBox, chk, eye;
  var busy = false;
  var bundle = null;

  function $(s) { return document.querySelector(s); }

  function b64ToBytes(b64) {
    var bin = atob(b64);
    var out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  function setError(msg) {
    if (!errBox) return;
    errBox.textContent = msg || '';
    errBox.hidden = !msg;
  }

  function setBusy(on, label) {
    busy = !!on;
    if (input) input.disabled = !!on;
    if (chk) chk.disabled = !!on;
    if (eye) eye.disabled = !!on;
    if (btn) {
      btn.disabled = !!on;
      btn.textContent = on ? (label || '여는 중…') : '로그인';
    }
    if (gate) gate.classList.toggle('is-busy', !!on);
  }

  /* ---------- 번들 받기 ---------- */
  function fetchBundle() {
    if (bundle) return Promise.resolve(bundle);
    var init = {};
    if (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) init.signal = AbortSignal.timeout(25000);
    return fetch(BUNDLE_URL, init)
      .then(function (r) {
        if (!r.ok) throw new Error('도서 데이터를 불러오지 못했어요 (HTTP ' + r.status + '). 잠시 뒤 다시 열어 주세요.');
        return r.json();
      })
      .then(function (j) { bundle = j; return j; });
  }

  /* ---------- 열기 ---------- */
  function deriveKey(password, b) {
    var enc = new TextEncoder();
    var iters = (b.kdf && b.kdf.iterations) || 100000;
    return crypto.subtle
      .importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveKey'])
      .then(function (base) {
        return crypto.subtle.deriveKey(
          { name: 'PBKDF2', salt: b64ToBytes(b.kdf.salt), iterations: iters, hash: 'SHA-256' },
          base, { name: 'AES-GCM', length: 256 }, true, ['decrypt']);
      });
  }

  function gunzip(bytes) {
    if (typeof DecompressionStream === 'undefined') {
      throw new Error('이 브라우저에서는 잠금을 열 수 없어요. 최신 Chrome·Safari 로 열어 주세요.');
    }
    var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(stream).arrayBuffer().then(function (buf) { return new Uint8Array(buf); });
  }

  /* 잘못된 비밀번호는 tag 불일치로 OperationError 가 난다 — 그 밖의 오류와 구분한다 */
  function decrypt(b, key) {
    return crypto.subtle
      .decrypt({ name: 'AES-GCM', iv: b64ToBytes(b.iv) }, key, b64ToBytes(b.data))
      .catch(function () { return { wrongPassword: true }; })
      .then(function (plain) {
        if (plain && plain.wrongPassword) {
          var e = new Error(WRONG_PW);
          e.wrongPassword = true;
          throw e;
        }
        return gunzip(new Uint8Array(plain));
      })
      .then(function (bytes) {
        var payload = JSON.parse(new TextDecoder().decode(bytes));
        if (!payload || !payload.books || !payload.videos || !payload.math) {
          throw new Error('도서 데이터 형식이 올바르지 않습니다.');
        }
        return payload;
      });
  }

  function applyData(p) {
    window.__BOOKS = p.books;
    window.__VIDEOS = p.videos;
    window.__MATH = p.math;
  }

  function bootApp() {
    return new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = APP_URL;
      s.async = false;
      s.onload = function () { resolve(); };
      s.onerror = function () { reject(new Error('앱 화면을 불러오지 못했어요.')); };
      document.body.appendChild(s);
    });
  }

  function finish() {
    if (gate) gate.classList.add('gate-off');
    document.body.classList.remove('auth-locked');
    document.title = '누쥬네도서관 · 우리집 독서기록장';
    setBusy(false);
  }

  function openWithKey(key, remember) {
    return fetchBundle()
      .then(function (b) { return decrypt(b, key); })
      .then(function (payload) {
        applyData(payload);
        if (remember === true) {
          return crypto.subtle.exportKey('jwk', key).then(function (jwk) {
            try {
              localStorage.setItem(AUTH_KEY, JSON.stringify({ v: 1, kty: 'oct', k: jwk.k }));
            } catch (e) {}
          });
        }
        if (remember === false) {
          try { localStorage.removeItem(AUTH_KEY); } catch (e) {}
        }
      })
      .then(bootApp)
      .then(function () { if (input) input.value = ''; finish(); });
  }

  function importSaved(saved) {
    return crypto.subtle.importKey('jwk', { kty: 'oct', k: saved.k, alg: 'A256GCM', ext: true },
      { name: 'AES-GCM' }, false, ['decrypt']);
  }

  function savedKey() {
    try {
      var raw = localStorage.getItem(AUTH_KEY);
      if (!raw) return null;
      var j = JSON.parse(raw);
      return (j && j.kty === 'oct' && j.k) ? j : null;
    } catch (e) { return null; }
  }

  /* ---------- 자동 로그인 (로그인 유지) ---------- */
  function autoOpen() {
    var saved = savedKey();
    if (!saved) { setBusy(false); if (input) input.focus(); return; }
    setBusy(true, '여는 중…');
    importSaved(saved)
      .then(function (key) { return openWithKey(key, null); })
      .catch(function () {
        /* salt 가 바뀌었거나 저장된 열쇠가 깨졌다 — 지우고 비밀번호를 받는다 */
        try { localStorage.removeItem(AUTH_KEY); } catch (e) {}
        setError('');
        setBusy(false);
        if (input) input.focus();
      });
  }

  /* ---------- 비밀번호 로그인 ---------- */
  function onSubmit(e) {
    if (e) e.preventDefault();
    if (busy) return;
    var pw = input.value;
    if (!pw) { setError('비밀번호를 입력해 주세요'); input.focus(); return; }
    setError('');
    setBusy(true, '확인 중…');
    var b;
    fetchBundle()
      .then(function (x) { b = x; return deriveKey(pw, b); })
      .then(function (key) { return openWithKey(key, chk.checked); })
      .catch(function (err) {
        if (err && err.wrongPassword) {
          input.value = '';
          setError(WRONG_PW);
        } else {
          setError((err && err.message) || '잠금을 열지 못했어요. 잠시 뒤 다시 시도해 주세요.');
        }
        setBusy(false);
        input.focus();
      });
  }

  function toggleEye() {
    var show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    eye.setAttribute('aria-pressed', show ? 'true' : 'false');
    eye.setAttribute('aria-label', show ? '비밀번호 가리기' : '비밀번호 보기');
    var on = eye.querySelector('.eye-on');
    var off = eye.querySelector('.eye-off');
    if (on) on.hidden = show;
    if (off) off.hidden = !show;
    input.focus();
  }

  function lockNow() {
    try { localStorage.removeItem(AUTH_KEY); } catch (e) {}
    window.__BOOKS = null;
    window.__VIDEOS = null;
    window.__MATH = null;
    location.reload();
  }

  function start() {
    gate = $('#authGate');
    form = $('#authForm');
    input = $('#authPass');
    btn = $('#authSubmit');
    errBox = $('#authErr');
    chk = $('#authKeep');
    eye = $('#authEye');

    if (form) form.addEventListener('submit', onSubmit);
    if (eye) eye.addEventListener('click', toggleEye);
    var lockBtn = $('#btnLock');
    if (lockBtn) lockBtn.addEventListener('click', lockNow);

    if (!window.crypto || !crypto.subtle) {
      setError('이 브라우저에서는 잠금을 열 수 없어요. https 주소나 최신 Chrome·Safari 로 열어 주세요.');
      return;
    }
    autoOpen();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
