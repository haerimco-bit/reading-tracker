/* 누쥬네도서관 — 작은 .xlsx 쓰기 도구 (2027-01-02)
 *
 * 외부 라이브러리(CDN)·네트워크 없이 이 브라우저 안에서 바로 진짜 엑셀 파일(.xlsx)을 만든다.
 * .xlsx 는 XML 몇 장을 ZIP 으로 묶은 것이라, 여기서는
 *   [Content_Types].xml · _rels/.rels · xl/workbook.xml · xl/_rels/workbook.xml.rels · xl/styles.xml · xl/worksheets/sheetN.xml
 * 을 직접 만들고, ZIP 도 (가능하면 deflate-raw 로 압축해서) 직접 조립한다.
 *
 *   XLSXLite.build([{ name:'은우', cols:[{ key, wch, align }], header:['제목', …], rows:[…] }])  → Promise<Blob>
 *
 * · rows 의 각 줄은 배열 또는 { cells:[…], tone:'read' }.
 *   tone:'read' 인 줄(읽는 중)은 연노랑 바탕에 '상태' 칸 글자를 굵게 표시한다.
 * · 셀 값: 문자열은 inlineStr, 숫자는 숫자 셀(합계·정렬에 쓰임), 비어 있으면 빈 칸.
 * · 첫 줄은 머리줄(진초록 바탕·흰 굵은 글씨)로 고정(freeze)하고 자동 필터를 건다.
 */
(function (root) {
  'use strict';

  var CT_NS = 'http://schemas.openxmlformats.org/package/2006/content-types';
  var REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships';
  var MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
  var ODREL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';

  function u8(str) { return new TextEncoder().encode(str); }

  /* ---------- CRC32 (ZIP 이 요구하는 체크섬) ---------- */
  var CRC_TABLE = null;
  function crc32(bytes) {
    if (!CRC_TABLE) {
      CRC_TABLE = new Uint32Array(256);
      for (var n = 0; n < 256; n++) {
        var c = n;
        for (var k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
        CRC_TABLE[n] = c >>> 0;
      }
    }
    var crc = 0xFFFFFFFF;
    for (var i = 0; i < bytes.length; i++) crc = CRC_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  /* ---------- XML 글자 다듬기 ---------- */
  function escXml(v) {
    return String(v == null ? '' : v)
      /* XML 1.0 에 못 들어가는 제어문자 제거 */
      .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g, '')
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  /* 1 → A, 26 → Z, 27 → AA */
  function colRef(n) {
    var s = '';
    while (n > 0) { var r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = Math.floor((n - 1) / 26); }
    return s;
  }

  /* 엑셀 시트 이름 규칙: 31자 이하, []:*?/\ 금지, 비어 있으면 '시트' */
  function sheetName(raw, idx) {
    var s = String(raw == null ? '' : raw).replace(/[\[\]:*?\/\\]/g, ' ').replace(/\s+/g, ' ').trim();
    if (!s) s = '시트' + (idx + 1);
    return s.slice(0, 31);
  }

  /* ---------- styles.xml ----------
     cellXfs: 0 기본(테두리 없음) · 1 머리줄(흰 굵은 글씨·진초록 바탕)
              2 본문 왼쪽 · 3 본문 가운데 · 4 숫자 오른쪽
              5~7 읽는 중 줄(연노랑 바탕) 왼쪽·가운데·오른쪽 · 8 읽는 중 '상태' 칸(앰버 굵은 글씨) */
  var STYLES_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' +
    '<styleSheet xmlns="' + MAIN_NS + '">' +
    '<fonts count="3">' +
      '<font><sz val="11"/><color rgb="FF111111"/><name val="맑은 고딕"/><family val="2"/></font>' +
      '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="맑은 고딕"/><family val="2"/></font>' +
      '<font><b/><sz val="11"/><color rgb="FF92400E"/><name val="맑은 고딕"/><family val="2"/></font>' +
    '</fonts>' +
    '<fills count="4">' +
      '<fill><patternFill patternType="none"/></fill>' +
      '<fill><patternFill patternType="gray125"/></fill>' +
      '<fill><patternFill patternType="solid"><fgColor rgb="FF2F7D4F"/><bgColor indexed="64"/></patternFill></fill>' +
      '<fill><patternFill patternType="solid"><fgColor rgb="FFFBF1C7"/><bgColor indexed="64"/></patternFill></fill>' +
    '</fills>' +
    '<borders count="2">' +
      '<border><left/><right/><top/><bottom/><diagonal/></border>' +
      '<border><left style="thin"><color rgb="FFD9D2C4"/></left><right style="thin"><color rgb="FFD9D2C4"/></right>' +
        '<top style="thin"><color rgb="FFD9D2C4"/></top><bottom style="thin"><color rgb="FFD9D2C4"/></bottom><diagonal/></border>' +
    '</borders>' +
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
    '<cellXfs count="9">' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
      '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>' +
      '<xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>' +
    '</cellXfs>' +
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>' +
    '<dxfs count="0"/><tableStyles count="0" defaultTableStyle="TableStyleMedium2" defaultPivotStyle="PivotStyleLight16"/>' +
    '</styleSheet>';

  function cellStyle(col, isNum, tone, key) {
    if (tone === 'read') {
      if (key === 'state') return 8;
      if (isNum) return 7;
      return (col && col.align === 'l') ? 5 : 6;
    }
    if (isNum) return (col && col.align === 'c') ? 3 : 4;
    return (col && col.align === 'l') ? 2 : 3;
  }

  /* ---------- 시트 하나 (xl/worksheets/sheetN.xml) ---------- */
  function sheetXml(sh, idx) {
    var cols = sh.cols || [];
    var header = sh.header || [];
    var rows = sh.rows || [];
    var keys = cols.map(function (c) { return c.key || ''; });
    var nCol = Math.max(header.length, cols.length, 1);
    var lastRow = rows.length + 1;
    var out = [];
    out.push('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>');
    out.push('<worksheet xmlns="' + MAIN_NS + '" xmlns:r="' + ODREL_NS + '">');
    out.push('<dimension ref="A1:' + colRef(nCol) + lastRow + '"/>');
    out.push('<sheetViews><sheetView' + (idx === 0 ? ' tabSelected="1"' : '') + ' workbookViewId="0">' +
      '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>' +
      '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews>');
    out.push('<sheetFormatPr defaultRowHeight="17"/>');
    if (cols.length) {
      out.push('<cols>');
      for (var c = 0; c < cols.length; c++) {
        out.push('<col min="' + (c + 1) + '" max="' + (c + 1) + '" width="' + (cols[c].wch || 10) + '" customWidth="1"/>');
      }
      out.push('</cols>');
    }
    out.push('<sheetData>');
    if (header.length) {
      out.push('<row r="1" ht="22" customHeight="1">');
      for (var h = 0; h < header.length; h++) {
        if (header[h] === null || header[h] === undefined || header[h] === '') continue;
        out.push('<c r="' + colRef(h + 1) + '1" s="1" t="inlineStr"><is><t xml:space="preserve">' + escXml(header[h]) + '</t></is></c>');
      }
      out.push('</row>');
    }
    for (var ri = 0; ri < rows.length; ri++) {
      var row = rows[ri];
      var cells = Array.isArray(row) ? row : (row && row.cells) || [];
      var tone = (!Array.isArray(row) && row && row.tone) || '';
      var r = ri + 2;
      out.push('<row r="' + r + '">');
      for (var i = 0; i < cells.length; i++) {
        var v = cells[i];
        if (v === null || v === undefined || v === '') continue;
        var isNum = (typeof v === 'number') && isFinite(v);
        var st = cellStyle(cols[i], isNum, tone, keys[i] || '');
        if (isNum) out.push('<c r="' + colRef(i + 1) + r + '" s="' + st + '"><v>' + v + '</v></c>');
        else out.push('<c r="' + colRef(i + 1) + r + '" s="' + st + '" t="inlineStr"><is><t xml:space="preserve">' + escXml(v) + '</t></is></c>');
      }
      out.push('</row>');
    }
    out.push('</sheetData>');
    if (sh.autofilter !== false && (header.length || rows.length)) {
      out.push('<autoFilter ref="A1:' + colRef(nCol) + lastRow + '"/>');
    }
    out.push('</worksheet>');
    return out.join('');
  }

  /* ---------- ZIP ---------- */
  function dosDateTime(d) {
    var year = d.getFullYear(); if (year < 1980) year = 1980;
    var time = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1);
    var date = ((year - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
    return { time: time & 0xFFFF, date: date & 0xFFFF };
  }

  /* 브라우저가 deflate-raw(CompressionStream)를 지원하면 압축한다 — 없으면 압축 없이 저장(STORE) 로 떨어진다 */
  async function deflateRaw(bytes) {
    if (typeof CompressionStream === 'undefined') return null;
    try {
      var cs = new CompressionStream('deflate-raw');
      var ab = await new Response(new Blob([bytes]).stream().pipeThrough(cs)).arrayBuffer();
      return new Uint8Array(ab);
    } catch (e) { return null; }
  }

  async function zip(files) {
    var dt = dosDateTime(new Date());
    var parts = [], central = [], offset = 0;
    for (var i = 0; i < files.length; i++) {
      var f = files[i];
      var name = u8(f.name);
      var raw = f.data;
      var crc = crc32(raw);
      var comp = await deflateRaw(raw);
      var method = 8;
      if (!comp || comp.length >= raw.length) { comp = raw; method = 0; }

      var lh = new Uint8Array(30 + name.length);
      var dv = new DataView(lh.buffer);
      dv.setUint32(0, 0x04034b50, true);
      dv.setUint16(4, 20, true);          /* version needed */
      dv.setUint16(6, 0x0800, true);      /* UTF-8 file names */
      dv.setUint16(8, method, true);
      dv.setUint16(10, dt.time, true);
      dv.setUint16(12, dt.date, true);
      dv.setUint32(14, crc, true);
      dv.setUint32(18, comp.length, true);
      dv.setUint32(22, raw.length, true);
      dv.setUint16(26, name.length, true);
      dv.setUint16(28, 0, true);
      lh.set(name, 30);
      parts.push(lh, comp);

      var cd = new Uint8Array(46 + name.length);
      var cv = new DataView(cd.buffer);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);          /* version made by */
      cv.setUint16(6, 20, true);          /* version needed */
      cv.setUint16(8, 0x0800, true);
      cv.setUint16(10, method, true);
      cv.setUint16(12, dt.time, true);
      cv.setUint16(14, dt.date, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, comp.length, true);
      cv.setUint32(24, raw.length, true);
      cv.setUint16(28, name.length, true);
      cv.setUint16(30, 0, true);          /* extra length */
      cv.setUint16(32, 0, true);          /* comment length */
      cv.setUint16(34, 0, true);          /* disk number */
      cv.setUint16(36, 0, true);          /* internal attributes */
      cv.setUint32(38, 0, true);          /* external attributes */
      cv.setUint32(42, offset, true);     /* local header offset */
      cd.set(name, 46);
      central.push(cd);

      offset += lh.length + comp.length;
    }
    var cdSize = central.reduce(function (s, x) { return s + x.length; }, 0);
    var eocd = new Uint8Array(22);
    var ev = new DataView(eocd.buffer);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, files.length, true);
    ev.setUint16(10, files.length, true);
    ev.setUint32(12, cdSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);

    var out = new Uint8Array(offset + cdSize + 22);
    var pos = 0;
    for (var p = 0; p < parts.length; p++) { out.set(parts[p], pos); pos += parts[p].length; }
    for (var c2 = 0; c2 < central.length; c2++) { out.set(central[c2], pos); pos += central[c2].length; }
    out.set(eocd, pos);
    return out;
  }

  /* ---------- 통합 문서 ---------- */
  async function build(sheets) {
    var list = (Array.isArray(sheets) ? sheets : []).filter(Boolean);
    if (!list.length) throw new Error('시트가 없습니다');
    var used = {};
    var files = [];
    var overrides = [];
    var rels = [];
    var sheetTags = [];

    var ct = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' +
      '<Types xmlns="' + CT_NS + '">' +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
      '<Default Extension="xml" ContentType="application/xml"/>' +
      '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
      '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>';
    for (var i = 0; i < list.length; i++) {
      ct += '<Override PartName="/xl/worksheets/sheet' + (i + 1) + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>';
    }
    ct += '</Types>';

    for (var s = 0; s < list.length; s++) {
      var nm = sheetName(list[s].name, s);
      var base = nm, k = 2;
      while (used[nm]) { nm = (base.slice(0, 26) + '_' + k).slice(0, 31); k++; }
      used[nm] = 1;
      sheetTags.push('<sheet name="' + escXml(nm) + '" sheetId="' + (s + 1) + '" r:id="rId' + (s + 1) + '"/>');
      rels.push('<Relationship Id="rId' + (s + 1) + '" Type="' + ODREL_NS + '/worksheet" Target="worksheets/sheet' + (s + 1) + '.xml"/>');
      files.push({ name: 'xl/worksheets/sheet' + (s + 1) + '.xml', data: u8(sheetXml(list[s], s)) });
      overrides.push(nm);
    }
    var styleRid = 'rId' + (list.length + 1);
    rels.push('<Relationship Id="' + styleRid + '" Type="' + ODREL_NS + '/styles" Target="styles.xml"/>');

    var workbook = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' +
      '<workbook xmlns="' + MAIN_NS + '" xmlns:r="' + ODREL_NS + '">' +
      '<bookViews><workbookView activeTab="0"/></bookViews>' +
      '<sheets>' + sheetTags.join('') + '</sheets>' +
      '</workbook>';
    var wbRels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' +
      '<Relationships xmlns="' + REL_NS + '">' + rels.join('') + '</Relationships>';
    var rootRels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' +
      '<Relationships xmlns="' + REL_NS + '">' +
      '<Relationship Id="rId1" Type="' + ODREL_NS + '/officeDocument" Target="xl/workbook.xml"/>' +
      '</Relationships>';

    var all = [
      { name: '[Content_Types].xml', data: u8(ct) },
      { name: '_rels/.rels', data: u8(rootRels) },
      { name: 'xl/workbook.xml', data: u8(workbook) },
      { name: 'xl/_rels/workbook.xml.rels', data: u8(wbRels) },
      { name: 'xl/styles.xml', data: u8(STYLES_XML) }
    ].concat(files);

    var bytes = await zip(all);
    return new Blob([bytes], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
  }

  var api = { build: build, _crc32: crc32, _sheetXml: sheetXml };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.XLSXLite = api;
})(typeof window !== 'undefined' ? window : globalThis);
