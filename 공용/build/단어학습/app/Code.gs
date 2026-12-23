// 단어 학습 웹앱 — 링크로 여는 단어 학습 (암기 학습 · 뜻 고르기 · 스펠링 쓰기 · 유의어 · 반의어).
// 뜻 쓰기 (12/15): 규칙 채점은 Index.html 의 MW. 확인할 답은 「뜻 확인」 탭에 단어 · 답마다 한 줄 → 선생님이 판정 칸에 ○ · × → meanRules 가 다음 채점부터 쓴다
// 링크: <웹 앱 URL>?b=<반>   (c 는 Apps Script 예약어라 못 쓴다) · 학생별 링크는 &s=<이름>
// 세트 · 반 설정 · 숙제는 sets.js (세트만들기.py 가 만든다). 기록은 구글 시트 「<앱 이름> 기록」 (ID 는 스크립트 속성 SHEET_ID)
// 앱 이름은 sets.js 의 APP_NAME_() (설정에서 정한다)
//   기록 탭: 시도마다 한 줄   상태 탭: 학생 × 세트 × 방법마다 한 줄 (나온 문항 · 지난 회 틀린 문항 · 시도 횟수 · 점수)
// 세트 ID 가 'm:a+b+c' 면 학생이 여러 세트를 골라 합친 것이다.

var HEAD_LOG = ['시각', '반', '학생', '세트', '방법', '점수', '문항 수', '처음에 맞힘', '틀린 단어', '나온 단어', '세트 ID', '방법 키', '확인 대기'];
var HEAD_ST = ['반', '학생', '세트', '방법', '나온 문항', '전체 문항', '시도 횟수', '최근 점수', '최고 점수', '최근 시각', '지난 회 틀린 단어', 'seen', 'wrong'];
function appName_() { return typeof APP_NAME_ === 'function' ? APP_NAME_() : '단어 학습'; }
var MODE_KO = { study: '암기 학습', mean: '뜻 고르기', write: '뜻 쓰기', spell: '스펠링 쓰기', rel: '유의어 · 반의어' };
var HEAD_CK = ['처음 시각', '반', '단어', '단어장 뜻', '학생 답', '까닭', '학생', '횟수', '판정 (○/×)'];
var OK_MARK = /^(○|o|O|0|맞음|정답|인정)$/, NO_MARK = /^(×|x|X|틀림|오답)$/;
// 선생님 현황 화면 열쇠 — sets.js 의 TEACHER_KEY_() (세트만들기.py 가 선생님키.txt 에서 넣는다). 없으면 현황 화면이 꺼진다
function teacherKey_() { return typeof TEACHER_KEY_ === 'function' ? String(TEACHER_KEY_() || '') : ''; }

function doGet(e) {
  var all = ALL_SETS_();
  var p = (e && e.parameter) || {};
  var c = p.b || '', k = all[c];
  var tk = teacherKey_(), teacher = k && p.v === 't' && tk && p.k === tk ? tk : '';
  var data = k ? { c: c, title: k.title, sets: k.sets, students: k.students.concat(['TEST']), s: p.s || '', per: k.per || 0, whole: !!k.whole, bundles: !!k.bundles, hw: k.hw || [], gloss: k.gloss || {}, teacher: teacher }
               : { classes: Object.keys(all), app: appName_() };
  var t = HtmlService.createTemplateFromFile('Index');
  t.data = JSON.stringify(data).replace(/</g, '\\u003c');
  return t.evaluate()
    .setTitle(k ? c + (teacher ? ' 단어 학습 현황' : ' 단어 학습') : appName_())
    .addMetaTag('viewport', 'width=device-width, initial-scale=1, maximum-scale=1');
}

// 권한 승인용 — 편집기에서 한 번 실행한다
function setup() { Logger.log('기록 시트: ' + book_().getUrl()); }

function book_() {
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('SHEET_ID'), ss = null;
  if (id) { try { ss = SpreadsheetApp.openById(id); } catch (err) { ss = null; } }
  if (!ss) {
    ss = SpreadsheetApp.create(appName_() + ' 기록');
    props.setProperty('SHEET_ID', ss.getId());
    var log = ss.getSheets()[0]; log.setName('기록');
    log.appendRow(HEAD_LOG); log.setFrozenRows(1);
    var st = ss.insertSheet('상태');
    st.appendRow(HEAD_ST); st.setFrozenRows(1); st.hideColumns(12, 2);
  }
  var lg = ss.getSheetByName('기록');                         // 11/27 열 추가 (세트 ID · 방법 키) — 옛 시트 머리줄 맞추기
  if (lg.getLastColumn() < HEAD_LOG.length) lg.getRange(1, 1, 1, HEAD_LOG.length).setValues([HEAD_LOG]);
  return ss;
}

// 뜻 확인 탭 — 없으면 만든다. 판정 칸은 ○ · × 고르기
function ckSheet_(ss) {
  var sh = ss.getSheetByName('뜻 확인');
  if (sh) return sh;
  sh = ss.insertSheet('뜻 확인');
  sh.appendRow(HEAD_CK); sh.setFrozenRows(1);
  sh.getRange(1, 1, 1, HEAD_CK.length).setFontWeight('bold');
  sh.getRange('I2:I').setDataValidation(SpreadsheetApp.newDataValidation().requireValueInList(['○', '×'], true).setAllowInvalid(true).build());
  return sh;
}

// 선생님이 판정한 답 — { ok: { 단어: [답] }, no: { 단어: [답] } } (단어는 소문자). 뜻 쓰기를 시작할 때 읽는다
function meanRules() {
  var out = { ok: {}, no: {} };
  var sh = book_().getSheetByName('뜻 확인'); if (!sh) return out;
  rows_(sh, HEAD_CK.length).forEach(function (v) {
    var mk = String(v[8]).trim(), k = OK_MARK.test(mk) ? 'ok' : NO_MARK.test(mk) ? 'no' : '';
    if (!k) return;
    var w = String(v[2]).toLowerCase().trim(); (out[k][w] = out[k][w] || []).push(String(v[4]));
  });
  return out;
}

function set_(c, setId) {
  var all = ALL_SETS_();
  if (!all[c]) throw new Error('반 없음');
  var by = {}; all[c].sets.forEach(function (x) { by[x.id] = x; });
  if (setId.indexOf('m:') === 0) {
    var ids = setId.slice(2).split('+');
    if (!ids.length || ids.some(function (i) { return !by[i]; })) throw new Error('세트 없음');
    return { id: setId, name: ids.map(function (i) { return by[i].name.replace('2026 10월 학평 ', '학평 '); }).join(' + ') };
  }
  if (!by[setId]) throw new Error('세트 없음');
  return by[setId];
}

function valid_(c, s, setId, mode) {
  var all = ALL_SETS_();
  if (!all[c]) throw new Error('반 없음');
  if (all[c].students.concat(['TEST']).indexOf(s) < 0) throw new Error('이름 없음');
  if (!MODE_KO[mode]) throw new Error('방법 없음');
  return set_(c, setId);
}

function rows_(sh, width) {
  var n = sh.getLastRow();
  return n < 2 ? [] : sh.getRange(2, 1, n - 1, width).getValues();
}

function findRow_(st, c, s, name, mode) {
  var v = rows_(st, HEAD_ST.length);
  for (var j = 0; j < v.length; j++)
    if (v[j][0] === c && v[j][1] === s && v[j][2] === name && v[j][3] === MODE_KO[mode]) return { row: j + 2, v: v[j] };
  return { row: 0 };
}

// 이 학생 · 세트 · 방법에서 이미 나온 문항과 지난 회에 틀린 문항. 암기 학습은 같은 세트 시험에서 틀린 단어도 함께 준다
function getState(c, s, setId, mode) {
  var set = valid_(c, s, setId, mode);
  var st = book_().getSheetByName('상태');
  var f = findRow_(st, c, s, set.name, mode);
  var out = f.row ? { seen: JSON.parse(f.v[11] || '[]'), wrong: JSON.parse(f.v[12] || '[]'), tries: f.v[6] || 0 } : { seen: [], wrong: [], tries: 0 };
  if (mode === 'study') {
    var tw = [];
    ['mean', 'write', 'spell', 'rel'].forEach(function (m) {
      var g = findRow_(st, c, s, set.name, m);
      if (g.row) JSON.parse(g.v[12] || '[]').forEach(function (k) { tw.push(k.split('|').slice(1).join('|')); });
    });
    out.testWrong = tw;
  }
  return out;
}

// r = { asked, wrong, words, wrongWords, ok, total, label, pend? } — pend = 뜻 쓰기에서 선생님 확인으로 보낸 [{ w, m, a, why }] (점수에서 뺀다)
function submit(c, s, setId, mode, r) {
  var set = valid_(c, s, setId, mode);
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var ss = book_(), st = ss.getSheetByName('상태'), now = new Date();
    var pend = (r.pend || []).filter(function (p) { return p && p.w && p.a; }).slice(0, 100);
    var n = r.asked.length, sn = n - pend.length, score = sn > 0 ? Math.round(r.ok / sn * 100) : 0;
    ss.getSheetByName('기록').appendRow([now, c, s, set.name, r.label || MODE_KO[mode], score, n, r.ok, r.wrongWords.join(', '), r.words.join(', '), setId, mode,
      pend.map(function (p) { return p.w + ': ' + p.a; }).join(', ')]);
    if (pend.length) addChecks_(ss, c, s, pend, now);
    var f = findRow_(st, c, s, set.name, mode);
    var seen = f.row ? JSON.parse(f.v[11] || '[]') : [];
    r.asked.forEach(function (k) { if (seen.indexOf(k) < 0) seen.push(k); });
    var tries = (f.row ? Number(f.v[6]) || 0 : 0) + 1;
    var best = Math.max(f.row ? Number(f.v[8]) || 0 : 0, score);
    var row = [c, s, set.name, MODE_KO[mode], seen.length, r.total, tries, score, best, now, r.wrongWords.join(', '), JSON.stringify(seen), JSON.stringify(r.wrong)];
    if (f.row) st.getRange(f.row, 1, 1, row.length).setValues([row]); else st.appendRow(row);
    return { seen: seen.length, total: r.total, tries: tries, best: best };
  } finally { lock.releaseLock(); }
}

// 확인할 답 — 같은 반 · 단어 · 답이 아직 판정 전이면 그 줄의 학생 · 횟수만 늘린다
function addChecks_(ss, c, s, pend, now) {
  var sh = ckSheet_(ss), v = rows_(sh, HEAD_CK.length);
  pend.forEach(function (p) {
    var w = String(p.w).slice(0, 80), a = String(p.a).trim().slice(0, 80);
    for (var j = 0; j < v.length; j++) {
      if (v[j][1] === c && String(v[j][2]).toLowerCase() === w.toLowerCase() && String(v[j][4]).trim() === a && !String(v[j][8]).trim()) {
        var who = String(v[j][6]).split(', ').filter(String); if (who.indexOf(s) < 0) who.push(s);
        v[j][6] = who.join(', '); v[j][7] = (Number(v[j][7]) || 0) + 1;
        sh.getRange(j + 2, 7, 1, 2).setValues([[v[j][6], v[j][7]]]); return;
      }
    }
    var row = [now, c, w, String(p.m).slice(0, 200), a, String(p.why || '').slice(0, 20), s, 1, ''];
    sh.appendRow(row); v.push(row);
  });
}

// 숙제 진행 — 숙제가 걸린 날(from) 이후 이 학생이 숙제 세트를 방법별로 몇 번 했는지
function hwProgress(c, s) {
  var k = ALL_SETS_()[c];
  if (!k || k.students.concat(['TEST']).indexOf(s) < 0) throw new Error('이름 없음');
  var out = [];
  var rows = rows_(book_().getSheetByName('기록'), HEAD_LOG.length);
  (k.hw || []).forEach(function (h, i) {
    var from = new Date(h.from + 'T00:00:00+09:00'), cnt = {};
    rows.forEach(function (r) {
      if (r[1] !== c || r[2] !== s || !(r[0] >= from)) return;
      var ids = String(r[10]).indexOf('m:') === 0 ? String(r[10]).slice(2).split('+') : [String(r[10])];
      h.sets.forEach(function (id) {
        if (ids.indexOf(id) < 0) return;
        cnt[id] = cnt[id] || {}; cnt[id][r[11]] = (cnt[id][r[11]] || 0) + 1;
      });
    });
    out.push(cnt);
  });
  return out;
}

// 상태 탭 한 줄 → 화면용 (12/1 — 세트 버튼 · 방법 버튼 기록 · 다음에 할 것). 세트는 이름으로 찾는다 (여러 세트를 합친 것은 id 가 없어 뺀다)
function stRows_(c, who) {
  var k = ALL_SETS_()[c], id = {}, mk = {};
  k.sets.forEach(function (x) { id[x.name] = x.id; });
  Object.keys(MODE_KO).forEach(function (m) { mk[MODE_KO[m]] = m; });
  return rows_(book_().getSheetByName('상태'), HEAD_ST.length).filter(function (v) {
    return v[0] === c && (!who || v[1] === who) && id[v[2]] && mk[v[3]];
  }).map(function (v) {
    return { s: v[1], id: id[v[2]], m: mk[v[3]], seen: Number(v[4]) || 0, total: Number(v[5]) || 0, tries: Number(v[6]) || 0,
             last: Number(v[7]) || 0, best: Number(v[8]) || 0, at: v[9] instanceof Date ? v[9].getTime() : 0, wrong: JSON.parse(v[12] || '[]').length };
  });
}

// 학생 첫 화면 — 세트 · 방법마다 기록 + 최근 학습 5개 (기록 탭)
function myStatus(c, s) {
  var k = ALL_SETS_()[c];
  if (!k || k.students.concat(['TEST']).indexOf(s) < 0) throw new Error('이름 없음');
  var lg = rows_(book_().getSheetByName('기록'), HEAD_LOG.length), recent = [];
  for (var j = lg.length - 1; j >= 0 && recent.length < 5; j--) {
    var r = lg[j];
    if (r[1] !== c || r[2] !== s || !r[10] || !MODE_KO[r[11]]) continue;
    recent.push({ at: r[0] instanceof Date ? r[0].getTime() : 0, id: String(r[10]), m: r[11], name: r[3], label: r[4], score: Number(r[5]) || 0 });
  }
  return { st: stRows_(c, s), recent: recent };
}

// 선생님 현황 — 반 전체 학생 × 세트 (열쇠가 맞을 때만)
function classStatus(c, key) {
  var tk = teacherKey_();
  if (!tk || key !== tk || !ALL_SETS_()[c]) throw new Error('열쇠가 맞지 않음');
  var ss = book_(), ck = ss.getSheetByName('뜻 확인');
  var pend = ck ? rows_(ck, HEAD_CK.length).filter(function (v) { return v[1] === c && !String(v[8]).trim(); }).length : 0;
  return { rows: stRows_(c, ''), pend: pend, url: ck ? ss.getUrl() + '#gid=' + ck.getSheetId() : '' };
}
