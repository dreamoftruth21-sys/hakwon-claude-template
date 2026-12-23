# 수업 화면용 지문 해석 HTML — 한 화면에 한 문장 (모든 절의 주어 · 동사 · 뜻 · 구문 · 해석 · 짚을 점 · 판서)
# py 공용/build/화면해석/build.py <data.json> [--out <html>]
# 표기법은 README.md
import json, os, re, sys, html

def esc(s):
    return html.escape(s, quote=False)

def attr(s):
    return html.escape(s, quote=True)

SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
CIRC = "⓪①②③④⑤⑥⑦⑧⑨"
ROLE = re.compile(r"^(가S|진S|가O|진O|S|V|OC|IO|DO|O|C)(\d*)(\(.*\))?$")
RCLS = {"가S": "ls", "진S": "ls", "S": "ls", "V": "lv", "가O": "lo", "진O": "lo", "O": "lo", "IO": "lo", "DO": "lo", "OC": "lc", "C": "lc"}
TAG = re.compile(r"([^|()\[\]{}<>@]{1,30})\|")
FORM = {"1형식": (), "2형식": ("C",), "3형식": ("O",), "4형식": ("IO", "DO"), "5형식": ("O", "OC")}
ROLES = []  # 한 문장 안의 문장 성분 (형식 점검용)
HIDE = ("능동", "수동", "자동사")  # 태 · 자동사는 화면에 쓰지 않는다 (강사 11/20)

def verb_check(note, lab, s):
    # 동사에는 형식(1~5형식)을 꼭 단다. 수동태는 [V(수동):…] — 화면에는 안 나오고 형식 점검만 빠진다
    parts = [x.strip() for x in note.split("·")]
    if not any(x in FORM for x in parts) and "수동" not in parts:
        raise SystemExit(f"동사 형식 없음 — [{lab}] 에 1~5형식 (수동태면 수동): {s[:60]}")

def form_check(s):
    # 형식에 맞는 성분이 같은 절(번호)에 있는지 — 4형식 IO · DO, 5형식 O · OC
    have = {(b, i) for b, i, _, _ in ROLES}
    have |= {("O", i) for b, i in have if b == "가O"}  # 가목적어 it 도 O 다 (2026-12-15)
    for b, i, note, lab in ROLES:
        if b != "V": continue
        for f, need in FORM.items():
            if f in note and "수동" not in note and "생략" not in note:  # 관계사 생략 등 성분이 빠진 절은 [V1(3형식·O 생략):…]
                miss = [n + i for n in need if (n, i) not in have]
                if miss:
                    raise SystemExit(f"[{lab}] {f} 인데 {', '.join(miss)} 표시가 없다 — {s[:60]}")
USAGE = ("시간", "이유", "조건", "양보", "동시동작", "연속동작")

def need_usage(tag, s):
    # 분사구문에는 용법을 꼭 단다 (강사 11/20)
    if "분사구문" in tag and not any(u in tag for u in USAGE):
        raise SystemExit(f"분사구문 용법 없음 ({' · '.join(USAGE)} 중 하나): <{tag}> — {s[:60]}")

PHRASE_S = ("<<명사절", "<<간접의문문", "((동명사", "((to부정사", "((명사적")

def subj_check(s, k, lab):
    # 주어는 주어 낱말에만 밑줄 — 꾸미는 전치사구 · 관계사절 · 분사구는 밖으로 뺀다 (2026-12-10 강사)
    d, j = 1, k + 1
    while d:
        d += {"[": 1, "]": -1}.get(s[j], 0); j += 1
    body = s[k + 1:j - 1].strip()
    if body.startswith(PHRASE_S):
        return
    if "((" in body or "<<" in body or " / " in body:
        raise SystemExit(f"[{lab}] 주어는 주어 낱말에만 — 꾸미는 구 · 절 · 끊어 읽기를 [{lab}:…] 밖으로 뺀다: {body[:60]}")

def circ(s):
    return re.sub(r"@(\d)", lambda m: f'<span class="mk">{CIRC[int(m.group(1))]}</span>', s)

def parse(s):
    out, stack, i, depth, cdepth = [], [], 0, 0, 0
    while i < len(s):
        if s.startswith("[[", i):
            j = s.index("]]", i)
            out.append(f'<span class="k">{parse(s[i + 2:j])}</span>'); i = j + 2
        elif s.startswith("{{", i):
            j = s.index("}}", i)
            w, _, m = s[i + 2:j].partition("=")
            out.append(f'<span class="gl" data-g="{attr(m)}">{esc(w)}</span>' if m else f'<b>{esc(w)}</b>'); i = j + 2
        elif s.startswith("<<", i) or s.startswith("((", i):
            cl = s.startswith("<<", i)
            m = TAG.match(s, i + 2)
            tag = m.group(1).strip() if m else ""
            need_usage(tag, s)
            ta = f' data-t="&lt;{attr(tag)}&gt;"' if tag else ""
            if cl:
                out.append(f'<span class="cl"><span class="ob cb c{cdepth % 3}"{ta}>⟨</span>'); stack.append(("cl", cdepth)); cdepth += 1
            else:
                out.append(f'<span class="br"><span class="ob p d{depth % 3}"{ta}>(</span>'); stack.append(("br", depth)); depth += 1
            i = m.end() if m else i + 2
            if i < len(s) and s[i] == " ":  # 여는 괄호가 줄 끝에 혼자 남지 않게 뒤 낱말과 붙인다 (2026-11-25)
                out.append("&nbsp;"); i += 1
        elif s.startswith(">>", i):
            kind, d = stack.pop(); assert kind == "cl", ("<< >> 짝", s)
            cdepth -= 1; out.append(f'<span class="cb c{d % 3}">⟩</span></span>'); i += 2
        elif s.startswith("))", i):
            kind, d = stack.pop(); assert kind == "br", ("(( )) 짝", s)
            depth -= 1; out.append(f'<span class="p d{d % 3}">)</span></span>'); i += 2
        elif s[i] == "[":
            k = s.index(":", i)
            lab = s[i + 1:k]
            r = ROLE.match(lab)
            if r:
                base, idx, note = r.group(1), r.group(2), (r.group(3) or "")[1:-1]
                ROLES.append((base, idx, note, lab))
                if base == "S":
                    subj_check(s, k, lab)
                if base == "V":
                    verb_check(note, lab, s)
                    show, sub = "V" + idx.translate(SUP), " · ".join(x.strip() for x in note.split("·") if x.strip() and x.strip() not in HIDE)
                else:
                    show, sub = base + idx.translate(SUP), note.replace("·", " · ")
                pre = show[0] if show[0] in "가진" else ""  # 가S · 진S 의 '가 · 진' 은 작게
                out.append(f'<span class="g {RCLS[base]}" data-p="{pre}" data-l="{attr(show[len(pre):])}" data-n="{attr(sub)}">')
            elif lab == "접":
                out.append('<span class="j">')
            elif lab.startswith("="):
                out.append(f'<span class="eq" data-e="{attr(lab)}">')
            elif lab.startswith("!"):
                out.append(f'<span class="tg tr" data-t="{attr(lab[1:])}">')
            else:
                need_usage(lab, s)
                out.append(f'<span class="tg" data-t="&lt;{attr(lab)}&gt;">')
            stack.append(("sp", 0)); i = k + 1
        elif s[i] == "]":
            kind, _ = stack.pop(); assert kind == "sp", ("[ ] 짝", s)
            out.append("</span>"); i += 1
        elif s[i] == "@" and i + 1 < len(s) and s[i + 1].isdigit():
            out.append(f'<span class="mk">{CIRC[int(s[i + 1])]}</span>'); i += 2
            if i < len(s) and s[i] == " ":  # ① 이 줄 끝에 혼자 남지 않게 뒤 낱말과 붙인다 (2026-11-26)
                out.append("&nbsp;"); i += 1
        elif s.startswith(" / ", i):
            out.append('&nbsp;<span class="sl">/</span> '); i += 3
        elif s[i] == " " and re.match(r" +(\)\)|>>|\])", s[i:]):
            out.append("&nbsp;"); i += 1  # 닫는 괄호가 혼자 다음 줄로 떨어지지 않게 (2026-11-25)
        else:
            out.append(esc(s[i])); i += 1
    assert not stack, ("닫히지 않은 표시", s)
    return "".join(out)

def plain(s):
    s = re.sub(r"(<<|\(\()([^|()\[\]{}<>@]{1,30}\|)?", "", s)
    s = s.replace(">>", "").replace("))", "").replace("[[", "").replace("]]", "")
    s = re.sub(r"\[[^\[\]:]*:", "", s).replace("]", "")
    s = re.sub(r"\{\{(.+?)(=.+?)?\}\}", r"\1", s)
    s = re.sub(r"@\d", "", s).replace(" / ", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,.;:!?)])", r"\1", s)
    out, q = [], 0  # 닫는 따옴표 앞 빈칸 지우기
    for part in re.split(r'(")', s):
        if part == '"':
            if q % 2 and out: out[-1] = out[-1].rstrip()
            out.append(part); q += 1
        else:
            out.append(part.lstrip() if q % 2 and out and out[-1] == '"' else part)
    return "".join(out)

CHUNK_MAX = 14  # 끊어 읽기 한 덩이 낱말 수 상한 (2026-11-25 — : 한 문장 통째로 안 끊은 화면이 많았다 · 2026-12-15 10 → 14: 상한에 맞추느라 「It is / one of …」 「persuade his shoppers / to use …」처럼 짝 낱말 사이를 끊게 됐다. 강사: 너무 잘게 끊지 않는다)
FUNC_END = {"a", "an", "the", "of", "to", "in", "on", "at", "for", "with", "by", "from", "as", "and", "or", "but",
            "that", "which", "who", "whom", "whose", "what", "how", "why", "where", "when", "if", "because", "than", "into", "about"}

def sv_split(s):
    # 주어와 그 동사 사이는 끊지 않는다 — 주어가 길어도 (2026-12-16 강사: 「Conformity in the teenage years / has been studied」 「… of these studies / is」 를 지웠다)
    for m in re.finditer(r" / (?=\[V(\d*)[(:])", s):
        n, before = m.group(1), s[:m.start()]
        ss = [x.end() for x in re.finditer(r"\[(?:가)?S" + n + r"[(:]", before)]
        if ss and not re.search(r"\[V" + n + r"[(:]", before[ss[-1]:]):
            raise SystemExit(f"끊어 읽기 — 주어와 동사 사이를 끊었다 (V{n} 앞 / 를 지운다): 「…{plain(before)[-40:]} / {plain(s[m.end():])[:20]}…」")

def chunk_check(s):
    # 의미 단위 끊기 — 덩이가 너무 길거나, 기능어에서 끊거나, of 앞에서 끊거나, 주어와 동사 사이를 끊으면 멈춘다
    sv_split(s)
    segs = [x.strip() for x in plain(s.replace(" / ", " ⁄⁄ ")).split("⁄⁄")]
    for k, g in enumerate(segs):
        w = g.split()
        if len(w) > CHUNK_MAX:
            raise SystemExit(f"끊어 읽기 — 한 덩이가 {len(w)}낱말 (상한 {CHUNK_MAX}): 「{g}」 — {s[:50]}")
        if k < len(segs) - 1 and w and w[-1].lower().strip(",;:\"'") in FUNC_END and not re.search(r"[,;:]['\"]?$", w[-1]):  # refers to, / 처럼 절 끝(쉼표)에 남은 전치사는 끊어도 된다 (2026-11-25)
            raise SystemExit(f"끊어 읽기 — 「{w[-1]}」 뒤에서 끊었다 (앞으로 옮긴다): 「{g} /」 — {s[:50]}")
        if k > 0 and w and w[0].lower() == "of" and len(w) <= 4:
            raise SystemExit(f"끊어 읽기 — 「of + 명사」만 떼었다 (앞 명사와 한 덩이): 「/ {g}」 — {s[:50]}")

def build(d):
    foot = f'{d["반"]} · {d["제목"]}'
    S = [("cover", None)]
    if d.get("흐름"):
        S.append(("flow", None))
    S.append(("whole", None))
    first = len(S)
    for i, s in enumerate(d["문장"]):
        # 한 문장은 아무리 길어도 한 화면 — 문장 중간에서 나누지 않는다 (2026-11-26 강사)
        if not re.search(r"""[.?!]['"’”)]*$""", plain(s["en"])):
            raise SystemExit(f"{i + 1}번 문장이 마침표 · 물음표 · 느낌표로 끝나지 않는다 — 한 문장을 두 화면으로 나누지 않는다 (en 을 합친다): …{plain(s['en'])[-50:]}")
        S.append(("sent", (i, s)))
    N = len(S)
    body = []
    for n, (kind, x) in enumerate(S, 1):
        tagb = ""
        if kind == "cover":
            head = ""
            inner = f'''<div class="cover"><div class="cv1">{esc(d["반"])} · {esc(d.get("부제", ""))}</div>
<div class="cv2">{esc(d["제목"])}<br>문장별 해석</div><div class="cv4">{esc(d.get("출처", ""))}</div>
<div class="cv3">→ · Space 다음 · ← 이전 · 우클릭 도구 메뉴 · 1 · 2 · 3 펜 · T 글자 · H 해석 가리기 · F 전체 화면 · Esc 레이저 포인터</div></div>'''
        elif kind == "flow":
            head = "글의 흐름"
            bx = [f'<div class="fl"><div class="fl-h">{esc(f["이름"])}<span class="fl-n">{esc(f.get("문장", ""))}</span></div><div class="fl-t">{f["글"]}</div></div>' for f in d["흐름"]]
            inner = '<div class="flow">' + '<div class="ar">↓</div>'.join(bx) + "</div>"
            if d.get("주제"):
                inner += f'<div class="topic"><b>주제</b> {d["주제"]}</div>'
        elif kind == "whole":
            head = "지문 전체"
            parts, prev = [], None  # 구역(앞 문단 · 학평 · 뒤 문단)이 바뀌면 이름을 단다
            for k, s in enumerate(d["문장"]):
                z = s.get("구역")
                if z and z != prev:
                    parts.append(f'<div class="wz">{esc(z)}</div>'); prev = z
                parts.append(f'<span class="wn" onclick="show({first + k})">{k + 1:02d}</span> {esc(plain(s["en"]))} ')
            parts = "".join(parts)
            inner = f'<div class="whole">{parts}</div>'
        else:
            i, s = x
            ctx = f'<div class="ctx"><span class="ctx-l">앞 문장</span>{esc(s["앞"])}</div>' if s.get("앞") else ""
            pl = "".join(f"<li>{circ(p)}</li>" for p in s.get("pts", []))
            ROLES.clear(); en = parse(s["en"]); form_check(s["en"]); chunk_check(s["en"])
            inner = f'''{ctx}<div class="en">{en}</div><div class="ko">{esc(s["ko"])}</div>
<ul class="pts">{pl}</ul>'''
            z = f' · {esc(s["구역"])}' if s.get("구역") else ""
            head = f'{esc(d["제목"])}{z} · 문장 {i + 1:02d} / {len(d["문장"]):02d}'
            if s.get("tag"):
                tagb = f'<span class="badge">{esc(s["tag"])}</span>'
        body.append(f'<section class="slide{" s-sent" if kind == "sent" else ""}"><div class="hd">{head}{tagb}</div><div class="bd">{inner}</div>'
                    f'<canvas class="cv" width="1600" height="900"></canvas>'
                    f'<div class="ft"><span>{esc(foot)}</span><span>{n} / {N}</span></div></section>')
    title = f'{d["반"]} · {d["제목"]} · 문장별 해석 (화면용)'
    return TPL.replace("%TITLE%", esc(title)).replace("%BODY%", "\n".join(body))

TPL = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8").read()

if __name__ == "__main__":
    a = sys.argv[1:]
    src = a[0]
    out = a[a.index("--out") + 1] if "--out" in a else os.path.splitext(src)[0] + "_화면해석.html"
    d = json.load(open(src, encoding="utf-8"))
    h = build(d)  # 먼저 다 만든 뒤에 쓴다 — 점검에서 멈추면 있던 HTML 을 빈 파일로 덮지 않게 (2026-11-25)
    open(out, "w", encoding="utf-8").write(h)
    print("ok", out, len(d["문장"]), "문장")
