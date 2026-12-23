# -*- coding: utf-8 -*-
"""설명 글에 용어집에서 쓰지 않기로 한 말이 남았는지 찾는다.

  py -X utf8 검사.py <파일 …>      json · py · md · html · txt · pdf
  from 검사 import 찾기            찾기(글) → [(걸린 말, 쓸 말, 앞뒤 글)]
있으면 끝 번호 1. 지문 해석이나 인용에서 우연히 걸린 것은 그대로 둔다.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from 표 import 금지
def 찾기(글):
    글 = re.sub(r"<[^>]+>", "", 글); 글 = re.sub(r"\s+", " ", 글)
    return [(m[0], b, 글[max(0, m.start() - 25):m.end() + 20]) for r, a, b, e, br in 금지 for m in re.finditer(r, 글)]
def 읽기(f):
    if str(f).lower().endswith(".pdf"):
        import pymupdf
        return "\n".join(p.get_text() for p in pymupdf.open(f))
    return open(f, encoding="utf-8", errors="ignore").read()
if __name__ == "__main__":
    n = 0
    for f in sys.argv[1:]:
        L = 찾기(읽기(f)); n += len(L); print(f"{Path(f).name}: {len(L)}건")
        for a, b, c in L[:60]: print(f"  [{a}] → {b}   …{c}…")
    print("결함", n); sys.exit(1 if n else 0)
