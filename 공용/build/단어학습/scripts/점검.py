# -*- coding: utf-8 -*-
"""단어 학습 웹앱 점검 — 반 세트로 앱 화면을 만들어 크롬(playwright)에서 끝까지 푼다. 기록은 브라우저 저장소로 흉내 낸다.
   - 처음 열면 이름 고르기가 나오고, 다시 열면 묻지 않는지
   - 뜻 쓰기 채점 규칙(node) · 맞는 답 · 틀린 답 · 「내 답도 맞다」가 점수에서 빠지는지
   - 시험 네 가지: 한 번에 나오는 수(per) · 보기 4개가 다 다르고 정답이 하나 · 일부러 틀린 문항이 끝에 다시 나오는지
   - 여러 회: 지난 회에 틀린 문항이 다음 회에 꼭 나오는지 · 안 나온 문항부터 채우는지
   - 암기 학습 · 숙제 상자 · 여러 세트 고르기 · JS 오류

   py 점검.py <작업폴더> <반> [세트 이름]
"""
import json, os, re, subprocess, sys, tempfile, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import 세트만들기 as SM

W = pathlib.Path(sys.argv[1]).expanduser()
CLS = sys.argv[2]
d = SM.norm(CLS, json.loads((W / "세트" / f"{CLS}.json").read_text(encoding="utf-8")))
st = next((s for s in d["sets"] if s["name"] == sys.argv[3]), None) if len(sys.argv) > 3 else max(d["sets"], key=lambda s: len(s["items"]) if s["kind"] != "전체" else 0)
assert st, "세트 이름이 없다"
SID, its = st["id"], st["items"]
S = tempfile.mkdtemp().replace(os.sep, "/")
HW = [{"text": "점검용 숙제", "due": "다음 수업", "sets": [SID], "from": "2026-01-01"}]
data = json.dumps({"c": CLS, "title": d["title"], "sets": d["sets"], "students": d["students"] + ["TEST"], "s": "", "per": d["per"], "bundles": d["bundles"], "hw": HW}, ensure_ascii=False)
PER = d["per"] or 10 ** 6
open(S + "/t.html", "w", encoding="utf-8").write((HERE.parent / "app/Index.html").read_text(encoding="utf-8").replace("<?!= data ?>", data))
errs, bad = [], []
# 뜻 쓰기 채점 규칙 — Index.html 의 「==채점 시작== ~ ==채점 끝==」 구간을 node 로 돌린다. [뜻, 답, 기대]
CASES = [("~을 유발하다, ~을 초래하다", "을 초래하다", "right"), ("~에 압도된", "에 압도된", "right"), ("~을 넘어 다니다", "을넘어 다니다", "right"), ("(거리)를 이동하다", "이동하다", "right"),
         ("A에게 B를 상기시키다", "a를b에게 상기시키다", "right"), ("불안감", "불안함", "right"), ("n. 상품", "상품", "right"), ("결정을 내리다", "결정 내리다", "right"), ("완전히", "완전하게", "right"),
         ("자신", "자신감", "near"), ("~하는 한", "~한 만큼", "wrong"), ("대중교통", "교통수단", "wrong"),
         ("제공하다", "제공함", "right"), ("제공하다", "제공 하는", "right"), ("제공하다", "제공", "right"), ("이용 가능한, 쓸모 있는", "이용가능", "right"), ("긍정적인, 확신하는", "긍정", "right"), ("관계", "관계적", "right"), ("개발하다", "개발되다", "right"), ("향상시키다, 향상하다", "향상", "right"), ("개선, 향상", "개선하다", "right"), ("관심", "관심 있는", "near"), ("~을 실행[수행]하다, ~을 완료하다", "실행[수행]하다", "right"), ("~을 실행[수행]하다", "수행", "right"), ("제공하다", "가져가다", "wrong"),
         ("어려운", "어렵다", "right"), ("아름다운", "아름답다", "right"), ("문화의, 문화적인", "문화적", "right"), ("~을 제공하다", "제공하다", "right"),
         ("~에 의존하다", "의존하다", "right"), ("(여전히) ~이다; 남다", "남다", "right"), ("걱정[염려]하는", "염려하는", "right"),
         ("A를 B라고 묘사하다", "묘사하다", "right"), ("만들다", "만든", "right"), ("긴", "길다", "right"), ("큰", "크다", "right"),
         ("얽힌[엉킨] 것", "엉킨 것", "right"), ("부족, 결핍", "결핍, 부족", "right"), ("부족, 결핍", "부족, 사과", "near"), ("부족, 결핍", "사과", "wrong"),
         ("향상시키다, 향상하다", "향상시킨", "right"), ("알려지다", "알려진", "right"), ("결정하다", "결정", "right"), ("결정하다", "결정하지 않다", "near"),
         ("단지 ~에 불과한", "단지 ~에 불과한", "right"), ("~ 덕분에", "덕분에", "right"), ("평점(grade point average)", "평점", "right"),
         ("자원봉사, 자원하다", "자원 봉사", "right"), ("행복한", "행복하게", "near"), ("고용하다", "", "")]
mw = re.search(r"// ==채점 시작==.*?// ==채점 끝==", (HERE.parent / "app/Index.html").read_text(encoding="utf-8"), re.S).group(0)
js = mw + "\nconst C = " + json.dumps(CASES, ensure_ascii=False) + ";\n" + """
const out = C.filter(([m, a, want]) => MW.judge({ w: 'x', m }, a, {}) !== want).map(([m, a, want]) => `${m} | ${a} → ${MW.judge({ w: 'x', m }, a, {})} (기대 ${want})`);
const oth = new Set([MW.canon('사과')]);
if (MW.judge({ w: 'x', m: '부족' }, '사과', { others: oth }) !== 'wrong') out.push('다른 단어 뜻인데 틀림이 아님');
if (MW.judge({ w: 'x', m: '부족' }, '모자람', { ok: ['모자람'] }) !== 'right') out.push('선생님 ○ 답이 맞음이 아님');
if (MW.judge({ w: 'x', m: '부족함' }, '부족해', { no: ['부족해'] }) !== 'wrong') out.push('선생님 × 답이 틀림이 아님');
if (MW.judge({ w: 'x', m: '제공하다', ok: ['공급하다'] }, '공급한', {}) !== 'right') out.push('인정 답(item.ok)이 맞음이 아님');
if (MW.judge({ w: 'improve', m: '향상시키다, 향상하다', ok: ['개선하다'] }, '개선하다, 개선', {}) !== 'right') out.push('개선하다, 개선 이 맞음이 아님');
console.log(JSON.stringify(out));"""
open(S + "/mw.js", "w", encoding="utf-8").write(js)
r = subprocess.run(["node", S + "/mw.js"], capture_output=True, text=True, encoding="utf-8")
mwbad = json.loads(r.stdout) if r.returncode == 0 else ["node 실행 실패 " + r.stderr[:300]]
bad += ["뜻 쓰기 채점 " + x for x in mwbad]
print(f"뜻 쓰기 채점 규칙 예시 {len(CASES) + 4}개 · 어긋남 {len(mwbad)}")



spellable = lambda w: re.fullmatch(r"[A-Za-z][A-Za-z' -]*", w) and not re.search(r"-V\b", w)
range_click = lambda pg, sid: pg.click(f"[data-id='{sid}'] >> nth=-1")      # 숙제 상자가 아니라 세트 목록 쪽


def first_sense(m):
    x = re.split(r"[,;]", m)[0]
    return re.sub(r"\([^)]*\)|\[[^\]]*\]", "", x).strip()


def answer_round(pg, wrong_first):
    wrong, seen_round, obj = [], set(), [0]
    for _ in range(400):
        if pg.query_selector(".big"): return wrong
        if pg.query_selector("#mw"):   # 뜻 쓰기 — 처음 틀릴 문항 하나는 「내 답도 맞다」(확인으로 · 다음 회에 안 나와야), 나머지는 다음으로
            w = pg.inner_text(".q .word"); it = next(i for i in its if i["w"] == w); k = "write|" + w
            miss = k not in seen_round and len(wrong) + obj[0] < wrong_first + 1
            seen_round.add(k)
            pg.fill("#mw", "아무말대잔치" if miss else first_sense(it["m"])); pg.keyboard.press("Enter"); pg.wait_for_timeout(120)
            if miss:
                if not pg.query_selector("#mw.wrong"): bad.append(f"뜻 쓰기 틀린 답이 틀림이 아님 {w}")
                if not obj[0] and pg.query_selector("#obj"):
                    pg.click("#obj"); obj[0] = 1
                    if not pg.query_selector("#mw.near"): bad.append("「내 답도 맞다」를 눌러도 확인으로 안 바뀜")
                else: wrong.append(k)
                pg.keyboard.press("Enter"); pg.wait_for_timeout(80)
            else:
                if not pg.query_selector("#mw.right"): bad.append(f"뜻 쓰기 맞는 답이 맞음이 아님 {w} 「{first_sense(it['m'])}」 → {pg.inner_text('#fb')}")
                pg.wait_for_timeout(1250)
            continue
        if pg.query_selector("#in"):
            m = pg.inner_text(".word"); w = next(i["w"] for i in its if i["m"] == m); k = "spell|" + w
            miss = k not in seen_round and len(wrong) < wrong_first
            seen_round.add(k)
            pg.fill("#in", "zzzz" if miss else w); pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
            if miss: wrong.append(k)
            if pg.query_selector("#in.wrong"): pg.keyboard.press("Enter")
            else: pg.wait_for_timeout(800)
            continue
        w = pg.inner_text(".word"); it = next(i for i in its if i["w"] == w); tag = pg.inner_text(".tag") if pg.query_selector(".tag") else pg.inner_text(".ask")
        kind = "mean" if "뜻" in tag else "syn" if "유의어" in tag else "ant"; k = kind + "|" + w
        opts = [o.inner_text().split("\n")[1] for o in pg.query_selector_all(".opt")]
        if len(opts) != 4 or len(set(opts)) != 4: bad.append(f"보기 {w} {opts}")
        good = [it["m"]] if kind == "mean" else it[kind]
        hit = [j for j, o in enumerate(opts) if o in good]
        if len(hit) != 1: bad.append(f"정답 {w} {kind} {opts}"); hit = hit or [0]
        miss = k not in seen_round and len(wrong) < wrong_first
        seen_round.add(k)
        pg.keyboard.press(str((hit[0] + 1) % 4 + 1 if miss else hit[0] + 1)); pg.wait_for_timeout(100)
        if miss: wrong.append(k)
        if pg.query_selector("#go"): pg.keyboard.press("Enter")
        else: pg.wait_for_timeout(700)
    bad.append("회가 끝나지 않음"); return wrong


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--mute-audio"]); pg = b.new_page(viewport={"width": 390, "height": 800})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file:///" + S + "/t.html")
    if not pg.query_selector(".nm"): bad.append("처음에 이름 고르기가 안 나옴")
    pg.click(".nm[data-s='TEST']"); pg.reload()
    if pg.query_selector(".nm") or "TEST" not in pg.inner_text(".me"): bad.append("다시 열었을 때 이름을 기억하지 못함")
    if "점검용 숙제" not in pg.inner_text("body"): bad.append("숙제 상자가 안 보임")
    for sid in (s["id"] for s in d["sets"]):
        if not pg.query_selector(f"[data-id='{sid}']"): bad.append(f"세트 목록에 안 보이는 세트 {sid}")
    print(f"세트 「{st['name']}」 {len(its)}단어 · 한 번에 {d['per'] or '전체'}")
    totals = {"mean": len(its), "write": sum(1 for i in its if re.search("[가-힣]", i["m"]) and not re.search(r"[.?!]\s*$", i["m"]) and not re.search(r"[.?!]\s*$", i["w"])), "spell": sum(1 for i in its if spellable(i["w"])), "rel": sum(bool(i["syn"]) + bool(i["ant"]) for i in its)}
    for mode, label in [("mean", "뜻 고르기"), ("write", "뜻 쓰기"), ("spell", "스펠링 쓰기"), ("rel", "유의어 · 반의어")]:
        total = totals[mode]
        if not total: print(f"  {label}: 문항 없음 (건너뜀)"); continue
        seen, prev_wrong = set(), []
        for r in (1, 2):
            range_click(pg, SID); pg.click(f".mode[data-m='{mode}']"); pg.wait_for_selector(".card .q", timeout=5000)
            picked = pg.evaluate("window.__picked")
            if len(picked) != min(PER, total): bad.append(f"{label} {r}회 문항 수 {len(picked)}")
            if len(set(picked)) != len(picked): bad.append(f"{label} {r}회 같은 문항 두 번")
            miss = [k for k in prev_wrong if k not in picked]
            if miss: bad.append(f"{label} {r}회 지난 회 틀린 문항이 안 나옴 {miss}")
            fresh = [k for k in picked if k not in seen]
            need = min(total - len(seen), len(picked) - len([k for k in prev_wrong if k in picked]))
            if len(fresh) < need: bad.append(f"{label} {r}회 안 나온 문항 {len(fresh)}개만 (나와야 할 수 {need})")
            prev_wrong = answer_round(pg, 1)
            seen |= set(picked)
            sc = pg.inner_text(".big")
            if mode == "write":   # 「내 답도 맞다」 한 문항은 선생님 확인으로 가고 점수에서 빠진다
                want = f"{len(picked) - len(prev_wrong) - 1} / {len(picked) - 1}"
                if sc.strip() != want: bad.append(f"뜻 쓰기 {r}회 점수 {sc} (기대 {want})")
            pg.wait_for_function("!document.querySelector('#sv').textContent.includes('저장 중')", timeout=5000)
            print(f"  {label} {r}회: {len(picked)}문항 · 점수 {sc} · {pg.inner_text('#sv')}")
            pg.click("#other"); pg.click(".back")
    prev = []
    for r in (1, 2):
        range_click(pg, SID); pg.click("[data-p='word']"); pg.click("#study"); pg.wait_for_selector("#cv", timeout=5000)
        picked = pg.evaluate("window.__picked")
        if len(picked) != min(PER, len(its)): bad.append(f"암기 {r}구간 카드 수 {len(picked)}")
        miss = [k for k in prev if k not in picked]
        if miss: bad.append(f"암기 {r}구간 지난 구간 '나중에' 카드가 안 나옴 {miss}")
        later, seen = [], set()
        for _ in range(300):
            if pg.query_selector(".big"): break
            w = pg.inner_text(".q .word"); k = "study|" + w
            pg.keyboard.press("Space"); pg.wait_for_timeout(60)
            if pg.query_selector("#cv"): bad.append("Space 로 가림막이 안 열림"); break
            if k not in seen and len(later) < 2: later.append(k); seen.add(k); pg.keyboard.press("Space")
            else: seen.add(k); pg.keyboard.press("Shift+Space")
            pg.wait_for_timeout(60)
        pg.wait_for_function("!document.querySelector('#sv').textContent.includes('저장 중')", timeout=5000)
        print(f"  암기 {r}구간: {len(picked)}카드 · {pg.inner_text('.big')} · {pg.inner_text('#sv')}")
        prev = later
        pg.click("#other"); pg.click(".back")
    two = [s for s in d["sets"] if s["kind"] != "전체"][:2]
    if len(two) == 2:
        pg.click("#multi")
        for s in two: range_click(pg, s["id"])
        want = len({i["w"].lower() for i in two[0]["items"] + two[1]["items"]})
        txt = pg.inner_text("#go")
        if f"{want}단어" not in txt: bad.append(f"여러 세트 단어 수 {txt} (기대 {want})")
        pg.click("#go"); pg.click("[data-m='mean']"); pg.wait_for_selector(".opt", timeout=5000)
        print("  여러 세트:", txt)
    b.close()
print("JS 오류", errs or "없음")
print("결함 0" if not bad else "결함\n  " + "\n  ".join(bad))
