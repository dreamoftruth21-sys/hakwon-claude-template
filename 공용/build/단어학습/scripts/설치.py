# -*- coding: utf-8 -*-
"""단어 학습 앱을 선생님 구글 계정에 올린다 (clasp). 로그인 · 계정 확인은 온라인 채점 설치와 같이 쓴다.

   py 공용/build/단어학습/scripts/설치.py 확인          지금 상태 (계정 · 스크립트 · 주소)
   py 공용/build/단어학습/scripts/설치.py 만들기 "<앱 이름>"   처음 한 번. 작업폴더 · 스크립트 · 첫 배포 · 주소 기록
   py 공용/build/단어학습/scripts/설치.py 편집기         편집기를 연다 → 선생님이 setup 실행 · 허용
   py 공용/build/단어학습/scripts/설치.py 올리기 "<바뀐 것>"  세트 · 숙제를 고친 뒤마다. 학생 링크는 그대로다
작업폴더는 공용/단어학습 (선생님 자료 — 갱신이 건드리지 않는다).
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile
from urllib.parse import quote

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
COMMON = HERE.parents[2]                       # 공용/
W, A = COMMON / "단어학습", COMMON / "단어학습" / "apps_script"
sys.path.insert(0, str(COMMON / "온라인채점"))
import 설치 as 채점설치                          # clasp() · need_account() · open_as()
clasp = 채점설치.clasp


def cfg():
    f = W / "설정.json"
    return json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else {}


def save(c):
    (W / "설정.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


def build():
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "세트만들기.py"), str(W)])
    if r.returncode: sys.exit("세트에 결함이 있다 — 고친 뒤 다시 한다")


def links():
    u = cfg().get("url")
    if not u: return
    key = (W / "선생님키.txt")
    k = key.read_text(encoding="utf-8").strip() if key.exists() else ""
    for f in sorted((W / "세트").glob("*.json")):
        print(f"{f.stem} 학생 링크: {u}?b={quote(f.stem)}")
        if k: print(f"{f.stem} 선생님 현황(학생에게 주지 않는다): {u}?b={quote(f.stem)}&v=t&k={k}")


def cmd_check():
    c = cfg()
    print("clasp 로그인 계정:", 채점설치.login_email() or "안 됨 → py 공용/온라인채점/설치.py 로그인")
    print("선생님이 확인한 계정:", 채점설치.confirmed() or "아직 → 처음시작 스킬 4단계 2~4번")
    print("작업폴더:", W if W.exists() else "없음 → 만들기")
    print("웹 앱 주소:", c.get("url") or "없음")
    links()


def cmd_make():
    if (A / ".clasp.json").exists():
        sys.exit("이미 만들었다. 다시 올리려면: 올리기")
    who = 채점설치.need_account()
    name = (sys.argv[2] if len(sys.argv) > 2 else "단어 학습").replace('"', "")
    for d in (W / "세트", W / "숙제", A): d.mkdir(parents=True, exist_ok=True)
    save({**cfg(), "앱이름": name, "url": "", "deploymentId": ""})
    if not list((W / "세트").glob("*.json")):
        shutil.copyfile(HERE.parent / "예시/예시반.json", W / "세트/예시반.json")
    build()
    tmp = pathlib.Path(tempfile.mkdtemp())     # clasp 가 만드는 기본 파일이 앱 파일을 덮지 않게 빈 폴더에서 만든다
    code, out = clasp('create --type standalone --title "%s" --rootDir .' % name, cwd=tmp)
    print(out)
    if code or not (tmp / ".clasp.json").exists():
        sys.exit("만들지 못했다. 「Apps Script API」가 꺼져 있다는 말이면 py 공용/온라인채점/설치.py 설정 → 켠 뒤 다시")
    sid = json.loads((tmp / ".clasp.json").read_text(encoding="utf-8"))["scriptId"]
    (A / ".clasp.json").write_text(json.dumps({"scriptId": sid, "rootDir": "."}, indent=1), encoding="utf-8")
    code, out = clasp("push --force", cwd=A); print(out)
    if code: sys.exit("코드를 올리지 못했다")
    code, out = clasp('deploy -d "첫 배포"', cwd=A); print(out)
    m = re.search(r"AKfyc[\w-]+", out)
    if not m: sys.exit("배포 ID 를 찾지 못했다. 위 출력을 확인한다")
    save({**cfg(), "deploymentId": m.group(0), "url": f"https://script.google.com/macros/s/{m.group(0)}/exec"})
    print("만든 계정:", who); links()
    print("다음: 편집기 → 「setup」 실행 → 권한 허용")


def cmd_editor():
    f = A / ".clasp.json"
    if not f.exists(): sys.exit("만들기부터 한다")
    who = 채점설치.need_account()
    채점설치.open_as("https://script.google.com/home/projects/%s/edit" % json.loads(f.read_text(encoding="utf-8"))["scriptId"], who)
    print("위쪽 함수 목록에서 「setup」 → 「실행」 → 「권한 검토」 → 계정 선택 → 「고급」 → 「(앱 이름)(으)로 이동」 → 「허용」")


def cmd_push():
    dep = cfg().get("deploymentId")
    if not dep: sys.exit("만들기부터 한다")
    채점설치.need_account(); build()
    note = re.sub(r'["%&|<>^]', " ", sys.argv[2]) if len(sys.argv) > 2 else "세트 고침"
    for a in ("push --force", f'deploy -i {dep} -d "{note}"'):      # -i 가 없으면 새 주소가 생겨 학생 링크가 갈린다
        code, out = clasp(a, cwd=A); print(out)
        if code: sys.exit("올리지 못했다 — 위 출력을 확인한다")
    links()


if __name__ == "__main__":
    {"확인": cmd_check, "만들기": cmd_make, "편집기": cmd_editor, "올리기": cmd_push}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
