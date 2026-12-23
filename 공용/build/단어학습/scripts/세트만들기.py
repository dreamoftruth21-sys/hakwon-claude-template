# -*- coding: utf-8 -*-
"""단어 학습 웹앱 — 반 세트 파일을 검사하고 앱 파일(apps_script/)을 만든다.

   py 세트만들기.py <작업폴더>
     <작업폴더>/설정.json         {"앱이름": "...", "url": "...", "deploymentId": "..."}
     <작업폴더>/세트/<반>.json     반 하나 = 파일 하나 (형식은 단어학습 스킬 「세트 파일」)
     <작업폴더>/숙제/<반>.json     있으면 학생 화면 맨 위에 숙제로 뜬다
   → <작업폴더>/apps_script/ 에 Code.gs · Index.html · appsscript.json(이 폴더 옆 app/ 에서) + sets.js
   그다음  py 공용/build/단어학습/scripts/설치.py 올리기   (작업폴더는 비우면 공용/단어학습)
"""
import json, pathlib, re, secrets, shutil, sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
W = pathlib.Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else SKILL.parents[1] / "단어학습"
SPLIT = lambda v: [x.strip() for x in (re.split(r"[,·;/]", v) if isinstance(v, str) else (v or [])) if x.strip()]
KINDS = ("세트", "지문", "묶음", "전체")


def norm(c, d):
    """빠진 칸을 채우고 merge 세트를 합친다."""
    d.setdefault("title", c)
    d["per"] = int(d.get("per", 0) or 0)
    d["bundles"] = bool(d.get("bundles", False))
    d["students"] = [s.strip() for s in d.get("students", []) if s.strip()]
    by = {}
    for s in d["sets"]:
        s.setdefault("sub", ""); s.setdefault("card", s["name"]); s.setdefault("short", s["name"]); s.setdefault("kind", "세트")
        if "items" in s:
            s["items"] = [dict(i, w=i["w"].strip(), m=i["m"].strip(), syn=SPLIT(i.get("syn")), ant=SPLIT(i.get("ant"))) for i in s["items"]]
        by[s["id"]] = s
    for s in d["sets"]:                      # "merge": ["d1", "d2"] → 그 세트들을 합친다 (겹치는 표제어는 한 번, 유의어 · 반의어는 합침)
        if "merge" not in s: continue
        out, at = [], {}
        for i in s.pop("merge"):
            assert i in by and "items" in by[i], f"{c} · {s['name']}: 합칠 세트 {i} 가 없다"
            for it in by[i]["items"]:
                k = it["w"].lower()
                if k in at:
                    for f in ("syn", "ant"): at[k][f] += [x for x in it[f] if x not in at[k][f]]
                    continue
                at[k] = dict(it, syn=list(it["syn"]), ant=list(it["ant"])); out.append(at[k])
        s["items"] = out
    return d


def check(c, d):
    bad = []
    if not d["students"]: bad.append(f"{c}: 학생 이름(students)이 없다")
    if "TEST" in d["students"]: bad.append(f"{c}: TEST 는 앱이 알아서 붙인다 — 명단에서 뺀다")
    ids = [s["id"] for s in d["sets"]]
    if len(set(ids)) != len(ids): bad.append(f"{c}: 세트 id 중복")
    for s in d["sets"]:
        if not re.fullmatch(r"[A-Za-z0-9_]+", s["id"]): bad.append(f"{c}: 세트 id 는 영문 · 숫자 · _ 만 ({s['id']})")
        if s["kind"] not in KINDS: bad.append(f"{c} · {s['name']}: kind 는 {KINDS} 가운데 하나")
        ws = [i["w"].lower() for i in s["items"]]
        dup = sorted({w for w in ws if ws.count(w) > 1})
        if dup: bad.append(f"{c} · {s['name']}: 표제어 중복 {dup}")
        if len({i["m"] for i in s["items"]}) < 4: bad.append(f"{c} · {s['name']}: 뜻이 4개 미만 (뜻 고르기 보기를 못 만든다)")
        for i in s["items"]:
            if not i["w"] or not i["m"]: bad.append(f"{c} · {s['name']}: 빈 칸 {i}")
            if i["w"].lower() in [x.lower() for x in i["syn"] + i["ant"]]: bad.append(f"{c} · {s['name']}: {i['w']} 유의어 · 반의어에 자기 자신")
        rel = sum(bool(i["syn"]) + bool(i["ant"]) for i in s["items"])
        print(f"  {s['name']:<20} {len(s['items']):>3}단어 · 유의어 · 반의어 문항 {rel}")
    return bad


def main():
    cfg = json.loads((W / "설정.json").read_text(encoding="utf-8"))
    files = sorted((W / "세트").glob("*.json"))
    assert files, f"{W / '세트'} 에 반 파일이 없다"
    out, bad = {}, []
    for f in files:
        c = f.stem
        d = norm(c, json.loads(f.read_text(encoding="utf-8")))
        print(c, "· 학생", " · ".join(d["students"]))
        hw = W / "숙제" / f"{c}.json"
        d["hw"] = json.loads(hw.read_text(encoding="utf-8")) if hw.exists() else []
        ids = {s["id"] for s in d["sets"]}
        for h in d["hw"]:
            if not (h.get("text") and h.get("sets") and h.get("from")): bad.append(f"{c} 숙제 형식 {h}")
            miss = [i for i in h.get("sets", []) if i not in ids]
            if miss: bad.append(f"{c} 숙제 세트 없음 {miss}")
        bad += check(c, d)
        out[c] = d
    assert not bad, "결함\n  " + "\n  ".join(bad)
    A = W / "apps_script"; A.mkdir(parents=True, exist_ok=True)
    for n in ("Code.gs", "Index.html", "appsscript.json"):
        shutil.copyfile(SKILL / "app" / n, A / n)
    js = "// 세트만들기.py 가 만든다 — 손으로 고치지 않는다\nfunction ALL_SETS_() {\n  return " + json.dumps(out, ensure_ascii=False) + ";\n}\n"
    js += "function APP_NAME_() { return " + json.dumps(cfg.get("앱이름") or "단어 학습", ensure_ascii=False) + "; }\n"
    kf = W / "선생님키.txt"                  # 선생님 현황 화면(?b=<반>&v=t&k=<열쇠>) 열쇠. 학생에게 주지 않는다
    if not kf.exists(): kf.write_text(secrets.token_urlsafe(6), encoding="utf-8")
    js += "function TEACHER_KEY_() { return " + json.dumps(kf.read_text(encoding="utf-8").strip()) + "; }\n"
    (A / "sets.js").write_text(js, encoding="utf-8")
    print(f"결함 0 · {A / 'sets.js'} · 반 {len(out)}")


if __name__ == "__main__":
    main()
