# -*- coding: utf-8 -*-
"""단어 학습 웹앱 · 학생용 사용 안내 — 실제 앱 화면을 휴대폰 크기로 찍어 A4 한 장에 넣고, 반 링크 QR 을 붙인다.
   캡처 속 이름은 '학생' · '김○○' (실제 학생 이름은 쓰지 않는다). 숙제 상자는 예시 문구로 보여 준다.

   py 안내.py <작업폴더> <반> [저장 폴더=<작업폴더>/안내]
   → <반>_단어학습_사용안내.pdf (인쇄) · .png (카톡 · 문자)
"""
import base64, io, json, os, sys, tempfile, pathlib
import segno
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import 세트만들기 as SM

W = pathlib.Path(sys.argv[1]).expanduser()
CLS = sys.argv[2]
OUT = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else W / "안내"
cfg = json.loads((W / "설정.json").read_text(encoding="utf-8"))
assert cfg.get("url"), "설정.json 에 url 이 없다 — 먼저 배포한다"
from urllib.parse import quote
URL = cfg["url"] + "?b=" + quote(CLS)
d = SM.norm(CLS, json.loads((W / "세트" / f"{CLS}.json").read_text(encoding="utf-8")))
TITLE = "단어 학습 웹앱 사용 안내"   # 11/27 강사 — 반 이름 없이 (여러 학교에 같이 쓴다)
T = tempfile.mkdtemp().replace(os.sep, "/")

parts = [s for s in d["sets"] if s["kind"] != "전체"] or d["sets"]
one = max(parts, key=lambda s: len(s["items"]))
hw = [{"text": "선생님이 낸 단어 숙제가 여기에 나온다", "due": "다음 수업", "sets": [parts[0]["id"]], "from": "2026-01-01"}]
pick = lambda pg, sid: pg.click(f"[data-id='{sid}'] >> nth=-1")


def page(name_known):
    data = {"c": CLS, "title": d["title"], "sets": d["sets"], "students": ["학생", "김○○", "이○○", "박○○"],
            "s": "학생" if name_known else "", "per": d["per"], "bundles": d["bundles"], "hw": hw}
    f = f"{T}/app_{int(name_known)}.html"
    open(f, "w", encoding="utf-8").write((HERE.parent / "app/Index.html").read_text(encoding="utf-8").replace("<?!= data ?>", json.dumps(data, ensure_ascii=False)))
    return "file:///" + f


shots = {}
with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 700}, device_scale_factor=2)
    pg = ctx.new_page()
    snap = lambda k, h=700: shots.__setitem__(k, pg.screenshot(clip={"x": 0, "y": 0, "width": 390, "height": h}))
    pg.goto(page(False)); snap("name", 330)
    pg.goto(page(True)); snap("home", 700)
    pick(pg, one["id"]); snap("modes", 640)
    pg.click("[data-p='word']"); pg.click("#study"); pg.wait_for_selector("#cv")
    pg.keyboard.press("Space"); pg.keyboard.press("Shift+Space"); pg.keyboard.press("Space"); snap("study", 560)
    # 남은 카드 끝내고 결과 화면
    for _ in range(60):
        if pg.query_selector(".big"): break
        if pg.query_selector("#cv"): pg.keyboard.press("Space")
        pg.keyboard.press("Shift+Space"); pg.wait_for_timeout(30)
    pg.wait_for_function("!document.querySelector('#sv').textContent.includes('저장 중')"); snap("done", 400)
    pg.click("#other"); pg.click("[data-m='mean']"); pg.wait_for_selector(".opt")
    w = pg.inner_text(".q .word"); it = next(i for i in one["items"] if i["w"] == w)
    opts = [o.inner_text().split("\n")[1] for o in pg.query_selector_all(".opt")]
    pg.keyboard.press(str((opts.index(it["m"]) + 1) % 4 + 1)); pg.wait_for_timeout(100); snap("test", 560)
    pg.click(".back"); pg.click(".back")
    if len(parts) >= 2:
        pg.click("#multi")
        for s in parts[:3]: pick(pg, s["id"])
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(100)
        shots["multi"] = pg.screenshot(clip={"x": 0, "y": 160, "width": 390, "height": 540})   # 화면 아래쪽 — 고른 세트 · 시작 버튼
    b.close()

img = lambda k: "data:image/png;base64," + base64.b64encode(shots[k]).decode()
buf = io.BytesIO(); segno.make(URL, error="m").save(buf, kind="png", scale=6, border=2)
qr = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

STEPS = [
    ("name", "① 이름 고르기", "처음 한 번만 고른다. 다음부터는 휴대폰이 기억한다."),
    ("home", "② 세트 고르기", "숙제가 있으면 맨 위 노란 상자에 나온다. 아래 목록에서 공부할 세트를 누른다."),
    ("modes", "③ 학습 방법 고르기", "암기 학습으로 먼저 외우고, 시험(뜻 · 스펠링 · 유의어 · 반의어)으로 확인한다."),
    ("study", "④ 암기 학습", "카드를 눌러 뜻을 본다 → 이제 알아요 / 나중에 한 번 더. '나중에' 카드는 끝에 다시 나온다."),
    ("test", "⑤ 시험", "고르면 바로 정답을 알려 준다. 틀린 단어는 끝에 다시, 다음 회에도 먼저 나온다."),
    ("done", "⑥ 결과", "처음 고른 답으로 점수를 낸다. 기록은 선생님께 저장된다."),
    ("multi", "⑦ 여러 세트 한 번에", "아래 버튼을 켜고 세트를 여러 개 골라 시작한다."),
]
STEPS = [x for x in STEPS if x[0] in shots]
per = d.get("per") or 0
html = f"""<!doctype html><meta charset="utf-8"><style>
@page{{size:A4;margin:10mm 10mm 12mm}}
*{{box-sizing:border-box}} body{{margin:0;font-family:"Malgun Gothic","맑은 고딕",sans-serif;color:#1c2533}}
h1{{font-size:15.5pt;margin:0 0 3mm;color:#1f3a5f}}
.top{{display:flex;gap:5mm;align-items:center;background:#eef2f7;border-radius:3mm;padding:3mm 4mm;margin-bottom:4mm}}
.top img{{width:27mm;height:27mm}}
.top b{{font-size:12pt;color:#1f3a5f}} .top div{{font-size:9.6pt;line-height:1.65}}
.url{{font-size:7pt;color:#667085;word-break:break-all}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:3.2mm 3mm}}
.s{{display:flex;flex-direction:column}}
.s .im{{border:.4mm solid #d3dae5;border-radius:2.4mm;overflow:hidden;background:#eef2f7;height:73mm;display:flex;align-items:flex-start;justify-content:center}}
.s img{{width:100%;display:block}}
.s b{{font-size:10pt;color:#1f3a5f;margin:1.8mm 0 .6mm}} .s span{{font-size:8.3pt;line-height:1.45;color:#333}}
.tips{{grid-column:span 1;background:#fff7e6;border:.4mm solid #f0c36d;border-radius:2.4mm;padding:3mm;font-size:8.3pt;line-height:1.6}}
.tips b{{font-size:10pt;color:#b26a00;display:block;margin-bottom:1mm}}
</style><body>
<h1>{TITLE}</h1>
<div class="top"><img src="{qr}"><div><b>휴대폰 카메라로 QR 을 찍으면 바로 열린다</b><br>
로그인 없이 링크만 있으면 된다 · 앱 설치 없음<br>
{'한 번에 ' + str(per) + '개씩 짧게 — 여러 번 반복할수록 안 나온 단어가 골고루 나온다' if per else '세트 전체를 한 번에 — 여러 번 반복할수록 틀린 단어가 먼저 나온다'}<br>
<span class="url">{cfg["url"]}?b={CLS}</span></div></div>
<div class="grid">
{''.join(f'<div class="s"><div class="im"><img src="{img(k)}"></div><b>{t}</b><span>{x}</span></div>' for k, t, x in STEPS)}
<div class="tips"><b>알아 두면 좋은 것</b>
· 단어를 소리 내어 읽어 준다. 조용한 곳에서는 「자동 발음」 버튼으로 끈다.<br>
· 🔊 를 누르면 다시 듣는다.<br>
· 컴퓨터 키보드: 뜻 보기 Space · 이제 알아요 Shift+Space · 나중에 Space · 보기 고르기 1~4 · 발음 V<br>
· 이름을 잘못 골랐으면 첫 화면 「이름 바꾸기」.</div>
</div>
</body>"""
OUT.mkdir(parents=True, exist_ok=True)
src = pathlib.Path(T) / "guide.html"; src.write_text(html, encoding="utf-8")
name = f"{CLS}_단어학습_사용안내"
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page()
    pg.goto(src.as_uri()); pg.pdf(path=str(OUT / f"{name}.pdf"), format="A4", print_background=True, prefer_css_page_size=True, display_header_footer=True,
           header_template="<div></div>", footer_template="<div style='width:100%;text-align:center;font-size:8pt;color:#667085;font-family:Malgun Gothic'><span class='pageNumber'></span> / <span class='totalPages'></span></div>")
    pg2 = b.new_page(viewport={"width": 794, "height": 1123}, device_scale_factor=1.6)
    pg2.goto(src.as_uri()); pg2.add_style_tag(content="body{padding:10mm}"); pg2.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
    b.close()
import pymupdf
doc = pymupdf.open(OUT / f"{name}.pdf"); txt = doc[0].get_text()
bad = [w for w in ("하세요", "판서", "채점하면", "학생이") if w in txt]
print(f"{name}.pdf {doc.page_count}쪽 · .png", "· 결함 0" if doc.page_count == 1 and not bad else f"· 결함 {bad} 쪽 {doc.page_count}")
