# -*- coding: utf-8 -*-
"""학생용 시험지 마지막 쪽 빈 곳에 온라인 제출 안내 + QR 코드를 넣는다.
온라인 배포하는 자료는 전 반 모두 넣는다 (2026-10-30 선생님 결정 — 카톡에 링크를 올리지 않아도 되게).

    py 공용/온라인채점/qr_넣기.py <학생용 pdf> <시험ID>

- 빈 곳에 맞춰 크기를 정한다 (2026-10-30 선생님 — 크게 넣지 않아도 된다)
  ① 내용 아래 띠 → ② 두 단 시험지면 덜 찬 단 아래 → ③ 둘 다 모자라면 마지막 쪽 내용을 조금 줄여(최대 25%) 아래 띠를 만든다
- 빌더로 다시 뽑으면 지워진다. 빌드 뒤에 다시 돌린다
- 답지에는 넣지 않는다
- 링크 주소는 README "링크" 절의 웹 앱 URL 을 읽는다
"""
import io
import os
import re
import sys
from urllib.parse import quote

import pymupdf
import segno

HERE = os.path.dirname(os.path.abspath(__file__))
FR, FB = r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\malgunbd.ttf"
TITLE = "온라인 답안 제출"
HEAD = "다 풀었으면 다음의 단계를 실행한다."
STEPS = ["1. 답 전체 검토", "2. 핸드폰으로 QR 코드를 스캔한다.", "3. 열린 링크에서 자신의 이름 선택 후 정답을 제출한다."]
NOTES = ["* 마킹은 정확히 하도록 한다. 제출하기 전에 꼭 확인한다.",
         "* 답이 헷갈릴 때는 가장 정답 같은 것을 선택/입력하고 옆에 물음표를 함께 선택한다."]   # 2026-11-02 강사 추가
MARK = "QR 코드를 스캔한다"
# 서술형 자료는 첫 쪽에 넣는다 — 펜으로 쓰고 다시 치면 오래 걸리니 처음부터 휴대폰에 입력한다 (2026-11-02 선생님)
FIRST = dict(title="온라인 답안 입력", head="서술형은 종이에 쓰지 않고 처음부터 휴대폰에 입력한다.",
             steps=["1. 핸드폰으로 QR 코드를 스캔한다.", "2. 열린 링크에서 자신의 이름을 선택한다.", "3. 문제를 풀면서 답을 바로 입력하고, 다 풀면 제출한다."],
             notes=["* 입력한 답은 휴대폰에 저장된다. 제출하기 전에 꼭 확인한다."])
# 객관식을 첫 쪽에 넣을 때도 문구는 선생님이 정한 LAST 그대로 (2026-11-05 선생님 — "처음부터 휴대폰에 입력하며 푼다" ·
# "풀면서 답을 입력하고 제출한다" 같은 문구를 임의로 만들어 넣지 않는다. 11/4 에 만든 변형 문구는 지웠다)
FIRST_OBJ = dict(title=TITLE, head=HEAD, steps=STEPS, notes=NOTES)
# 2단 시험지의 한 단 빈 곳에 들어가게 — 낱말은 LAST 그대로, 줄만 나눈다
NARROW_OBJ = dict(title=TITLE, head=HEAD,
                  steps=["1. 답 전체 검토", "2. 핸드폰으로 QR 코드를 스캔한다.", "3. 열린 링크에서 자신의 이름 선택 후", "   정답을 제출한다."],
                  notes=["* 마킹은 정확히 하도록 한다.", "  제출하기 전에 꼭 확인한다.",
                         "* 답이 헷갈릴 때는 가장 정답 같은 것을", "  선택/입력하고 옆에 물음표를 함께 선택한다."])
LAST = dict(title=TITLE, head=HEAD, steps=STEPS, notes=NOTES)
TXT = LAST

PAD, GAP = 12, 16          # 상자 안 여백 · 내용과 상자 사이
ROOM = 14                  # 가장 긴 줄 끝과 상자 오른쪽 선 사이에 더 남길 틈 (2026-10-30 강사 — 글이 선에 붙었다)
QR_MIN, QR_MAX = 80, 120   # QR 한 변 (pt). 80pt ≈ 2.8cm — 휴대폰으로 읽힌다
MIN_SCALE = 0.75           # 내용을 이보다 더 줄이지 않는다
F_R, F_B = pymupdf.Font(fontfile=FR), pymupdf.Font(fontfile=FB)


def web_app_url():
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as f:
        m = re.search(r"웹 앱 URL:\s*(https://script\.google\.com/\S+/exec)", f.read())
    if not m:
        raise SystemExit("README 에서 웹 앱 URL 을 못 찾았다")
    return m.group(1)


def text_w(fs):
    """본문 글자 크기 fs 일 때 가장 긴 줄 너비 (제목은 1.2배)"""
    return max([F_B.text_length(TXT["title"], fs * 1.2), F_B.text_length(TXT["head"], fs)]
               + [F_B.text_length(s, fs) for s in TXT["notes"]] + [F_R.text_length(s, fs) for s in TXT["steps"]])


def layout(w, h):
    """너비 w · 높이 h 칸에 넣을 배치. 못 넣으면 None.
    가로형: 글 왼쪽 · QR 오른쪽 / 세로형: 글 위 · QR 가운데 아래 (좁은 단)"""
    for fs in (10.5, 10, 9.5, 9, 8.5, 8, 7.5):
        lh = fs * 1.55
        text_h = lh * 1.3 + lh * (1 + len(TXT["steps"]) + len(TXT["notes"]))   # 제목 + 머리 · 단계 3 · 주의
        q = min(QR_MAX, h - 2 * PAD, w - 2 * PAD - text_w(fs) - 14 - ROOM)
        if q >= QR_MIN and text_h + 2 * PAD <= h:
            q = min(q, max(QR_MIN, text_h))   # 글 높이보다 지나치게 크지 않게
            return dict(kind="wide", fs=fs, q=q, w=w, h=max(q, text_h) + 2 * PAD)
    for fs in (10, 9.5, 9, 8.5, 8, 7.5):
        lh = fs * 1.55
        if text_w(fs) + 2 * PAD + ROOM > w:
            continue
        t = lh * (2.3 + len(TXT["steps"]) + len(TXT["notes"]))
        q = min(QR_MAX, w - 2 * PAD, h - 2 * PAD - t - 12)
        if q >= QR_MIN:
            return dict(kind="tall", fs=fs, q=q, w=w, h=t + 12 + q + 2 * PAD)
    return None


class Ink:
    """쪽을 그림으로 그려 잉크가 묻은 곳을 본다 — 눈에 안 보이는 그림 요소에 속지 않는다"""
    DPI = 50
    INK = 240   # 이보다 어두우면 내용 — 옅은 회색 답 줄도 내용으로 본다 (2026-10-30 · 200이면 답 줄 위에 상자를 얹었다)

    def __init__(self, pg):
        pix = pg.get_pixmap(dpi=self.DPI, colorspace=pymupdf.csGRAY, alpha=False)
        self.z = 72 / self.DPI
        self.W, self.H = pg.rect.width, pg.rect.height
        s, st, w = pix.samples, pix.stride, pix.width
        self.rows = [s[y * st: y * st + w] for y in range(pix.height)]
        dark = [y for y, r in enumerate(self.rows) if min(r) < Ink.INK]
        # 쪽번호 줄: 아래 60pt 안의 맨 아래 잉크 덩어리 하나만, 그 위 본문과 12pt 넘게 떨어져 있을 때만.
        # 본문이 아래 60pt 안까지 내려와도 쪽번호로 보지 않는다 (2026-11-02 — 쪽번호 없는 단어시험 마지막 줄을 쪽번호로 봤다)
        foot, self.limit = [y for y in dark if y * self.z > self.H - 60], self.H - 60
        if foot:
            ds, y0 = set(dark), foot[-1]
            while y0 - 1 in ds or y0 - 2 in ds:
                y0 -= 1 if y0 - 1 in ds else 2
            above = [y for y in dark if y < y0]
            if (foot[-1] - y0) * self.z > 40:
                self.limit = self.H - 30   # 위로 길게 이어진 잉크(2단 시험지 가운데 세로줄)는 쪽번호가 아니다 (2026-11-04)
            elif not above or (y0 - above[-1]) * self.z > 12:
                self.limit = y0 * self.z - 10
            else:
                self.limit = self.H - 30   # 쪽번호가 없다 — 아래 여백만 남긴다
        body = [y for y in dark if (y + 1) * self.z < self.limit]
        self.empty = not body
        if self.empty:
            return
        self.top, self.bot = body[0] * self.z, (body[-1] + 1) * self.z
        xs = [x for y in body for x in (self._first(self.rows[y]), self._last(self.rows[y]))]
        self.x0, self.x1 = min(xs) * self.z, (max(xs) + 1) * self.z

    @staticmethod
    def _first(r):
        return next(i for i, v in enumerate(r) if v < Ink.INK)

    @staticmethod
    def _last(r):
        return len(r) - 1 - next(i for i, v in enumerate(reversed(r)) if v < Ink.INK)

    def gaps(self, a, b):
        """x 범위 [a, b] 안에서 위아래로 빈 구간들 (y0, y1) — 내용과 GAP 만큼 띄운다"""
        ca, cb = max(0, int(a / self.z)), int(b / self.z) + 1
        y0, y1 = int(self.top / self.z), int(self.limit / self.z)
        out, run = [], None
        for y in range(y0, y1):
            if min(self.rows[y][ca:cb]) < Ink.INK:
                if run is not None and y * self.z - GAP - (run + GAP) > 0:
                    out.append((run + GAP, y * self.z - GAP))
                run = None
            elif run is None:
                run = y * self.z
        if run is not None:
            out.append((run + GAP, self.limit))
        return out


def band_x(ink):
    """아래 띠의 좌우 끝. 오른쪽 단이 비어 있어도 왼쪽 여백만큼은 쓴다.
    단 쪽 오른쪽 끝에서 최소 45pt는 띄운다 (2026-10-30 강사 — 상자가 쪽 끝에 붙었다)"""
    return ink.x0, min(max(ink.x1, ink.W - ink.x0), ink.W - 45)


def regions(pg, bx=None):
    """빈 칸 후보: (이름, Rect). 아래 띠 · 왼쪽 단 · 오른쪽 단의 빈 구간.
    bx: 띠의 좌우 끝을 정해 줄 때 — 줄인 쪽에서도 상자는 원래 내용 너비를 쓴다"""
    ink = Ink(pg)
    if ink.empty:
        return [("띠", pymupdf.Rect(60, 60, ink.W - 60, ink.limit))]
    mid = ink.W / 2
    x0, x1 = bx or band_x(ink)
    out = [("띠", pymupdf.Rect(x0, ink.bot + GAP, x1, ink.limit))]   # 좌우 여백을 맞춘다
    for name, a, b in (("왼쪽 단", ink.x0, mid - 8), ("오른쪽 단", mid + 8, band_x(ink)[1])):
        out += [(name, pymupdf.Rect(a, g0, b, g1)) for g0, g1 in ink.gaps(a, b)]
    return out


def best(pg, bx=None):
    """가로형 우선, 그다음 아래 띠 우선, 그다음 QR 큰 것"""
    found = []
    for name, r in regions(pg, bx):
        if r.width > 0 and r.height > 0:
            lo = layout(r.width, r.height)
            if lo:
                found.append(((lo["kind"] == "wide", name == "띠", lo["q"], r.y0), name, r, lo))
    if not found:
        return None
    _, name, r, lo = max(found, key=lambda t: t[0])
    return name, r, lo


def shrink(doc, src, pno=None):
    """마지막 쪽 내용(쪽번호 줄 위)을 위쪽 가운데를 기준으로 줄여 아래 띠를 만든다. 쓴 배율과 띠 좌우 끝을 돌려준다.
    띠는 줄이기 전 내용 너비를 그대로 쓴다 — 줄인 만큼 상자까지 좁아지면 넣을 수 없는 쪽이 생긴다 (2026-11-02)"""
    pno = len(doc) - 1 if pno is None else pno
    pg = doc[pno]
    W, H = pg.rect.width, pg.rect.height
    ink = Ink(pg)
    if ink.empty:
        return None, None
    top, bot, limit = ink.top, ink.bot, ink.limit
    bx = band_x(ink)
    clip = pymupdf.Rect(0, top - 2, W, limit + 8)
    foot = pymupdf.Rect(0, limit + 8, W, H)
    head = pymupdf.Rect(0, 0, W, top - 2)
    for k in range(99, int(MIN_SCALE * 100) - 1, -1):
        f = k / 100
        if not layout(bx[1] - bx[0], limit - (top + (bot - top) * f + GAP)):
            continue
        new = doc.new_page(width=W, height=H)
        sw = W * f
        new.show_pdf_page(pymupdf.Rect((W - sw) / 2, top - 2, (W + sw) / 2, top - 2 + clip.height * f), src, pno, clip=clip)
        new.show_pdf_page(foot, src, pno, clip=foot)
        if head.height > 1:
            new.show_pdf_page(head, src, pno, clip=head)
        if best(new, bx):   # 어림셈만 믿지 않고 줄인 쪽에서 다시 찾아본다 (2026-11-02 — 어림셈은 통과했는데 자리가 없었다)
            doc.delete_page(pno)
            if pno != len(doc) - 1:
                doc.move_page(len(doc) - 1, pno)
            return f, bx
        doc.delete_page(len(doc) - 1)
    return None, None


def draw(pg, r, lo, url):
    w, h, fs, q = lo["w"], lo["h"], lo["fs"], lo["q"]
    lh = fs * 1.55
    box = pymupdf.Rect(r.x0, r.y0, r.x0 + w, r.y0 + h)
    # 글꼴 이름은 빌더가 쓴 kr · kb(일부 글자만 담아 둔 글꼴)와 겹치면 한글이 깨진다 — qr- 를 붙인다 (2026-10-30)
    pg.insert_font(fontname="qrkr", fontfile=FR)
    pg.insert_font(fontname="qrkb", fontfile=FB)
    pg.draw_rect(box, color=(.2, .2, .2), width=1, fill=(1, 1, 1))   # 테두리 상자는 둔다 (2026-10-30 강사 — 뺐다가 "있는 게 낫다")
    x, y = box.x0 + PAD, box.y0 + PAD + lh * .95
    pg.insert_text((x, y), TXT["title"], fontname="qrkb", fontsize=fs * 1.2)
    y += lh * 1.3
    pg.insert_text((x, y), TXT["head"], fontname="qrkb", fontsize=fs)
    for s in TXT["steps"]:
        y += lh
        pg.insert_text((x, y), s, fontname="qrkr", fontsize=fs)
    if lo["kind"] == "wide":
        qr_rect = pymupdf.Rect(box.x1 - PAD - q, box.y0 + (h - q) / 2, box.x1 - PAD, box.y0 + (h + q) / 2)
        y += lh
    else:
        cx = (box.x0 + box.x1) / 2
        qr_rect = pymupdf.Rect(cx - q / 2, y + 10, cx + q / 2, y + 10 + q)
        y = qr_rect.y1 + lh * .9
    for i, s in enumerate(TXT["notes"]):
        pg.insert_text((x, y + i * lh), s, fontname="qrkb", fontsize=fs, color=(.75, 0, 0))
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="png", scale=8, border=2)
    pg.insert_image(qr_rect, stream=buf.getvalue())


def put(doc, test_id, first=False, txt=None):
    """열린 doc 의 마지막 쪽(first 면 첫 쪽)에 넣는다 → (자리, QR cm, 줄인 배율 메시지). 묶음 빌더가 구획마다 부른다
    txt: 안내 문구 (기본은 첫 쪽이면 FIRST(서술형), 끝 쪽이면 LAST) — 객관식을 첫 쪽에 넣을 때는 FIRST_OBJ"""
    global TXT
    TXT = txt or (FIRST if first else LAST)
    try:
        if not os.path.exists(os.path.join(HERE, "채점키", f"{test_id}_채점키.json")):
            raise SystemExit(f"채점키/{test_id}_채점키.json 이 없다 — 채점키부터 만든다")
        url = web_app_url() + "?t=" + quote(test_id)
        pno = 0 if first else len(doc) - 1
        msg, got = "", best(doc[pno])
        if not got:
            src = pymupdf.open("pdf", doc.tobytes())
            f, bx = shrink(doc, src, pno)
            if f is None:
                raise SystemExit(f"{test_id}: 내용을 {MIN_SCALE:.0%} 까지 줄여도 자리가 안 난다")
            got = best(doc[pno], bx)
            msg = f"내용을 {f:.0%} 로 줄였다"
        name, r, lo = got
        draw(doc[pno], r, lo, url)
        return name, lo["q"] / 72 * 2.54, msg, url
    finally:
        TXT = LAST


def main():
    args = sys.argv[1:]
    if len(args) != 2:
        raise SystemExit(__doc__)
    pdf, test_id = os.path.abspath(args[0]), args[1]
    if pdf.endswith("_답지.pdf"):
        raise SystemExit("답지에는 넣지 않는다")
    if not os.path.exists(os.path.join(HERE, "채점키", f"{test_id}_채점키.json")):
        raise SystemExit(f"채점키/{test_id}_채점키.json 이 없다 — 채점키부터 만든다")
    url = web_app_url() + "?t=" + quote(test_id)

    doc = pymupdf.open(pdf)
    if any(MARK in p.get_text() for p in doc):
        raise SystemExit("이미 들어가 있다 — 빌더로 다시 뽑은 뒤에 돌린다")
    msg, src = "", None
    got = best(doc[-1])
    if not got:
        src = pymupdf.open(pdf)
        f, bx = shrink(doc, src)
        if f is None:
            raise SystemExit(f"마지막 쪽 내용을 {MIN_SCALE:.0%} 까지 줄여도 자리가 안 난다 — 선생님께 묻는다")
        got = best(doc[-1], bx)
        msg = f"마지막 쪽 내용을 {f:.0%} 로 줄여 자리를 만들었다"
    name, r, lo = got
    draw(doc[-1], r, lo, url)
    doc.save(pdf + ".tmp", garbage=3, deflate=True)
    doc.close()
    if src:
        src.close()   # 열어 둔 채로는 윈도우에서 덮어쓰지 못한다
    os.replace(pdf + ".tmp", pdf)
    print(pdf, "\n", url)
    print(f" 자리: {name} · QR {lo['q'] / 72 * 2.54:.1f}cm" + (f" · {msg}" if msg else ""))


if __name__ == "__main__":
    main()
