# 화면해석 HTML 점검 — 문장 쪽마다 라벨 겹침 · 오른쪽 넘침 · 해석 침범 · 화면 넘침 · 글씨 줄어듦
# + 위 줄이 네모 테두리 · 아래 라벨 · 글자에 닿음 (2026-11-25 — 〈관계사절〉 · =지시어가 접속사 네모에 겹쳤다)
# + 위 줄(낱말 뜻 · 〈절 · 구 이름〉 · =지시어) 겹침 · 오른쪽 넘침 (2026-11-23 — 20지문에서 아래 라벨 점검이 못 잡은 결함)
# py 공용/build/화면해석/chk.py <html> [--shots <폴더>]
import sys, pathlib
from playwright.sync_api import sync_playwright

JS = '''(()=>{const s=document.querySelector(".slide.on");const en=s.querySelector(".en");if(!en)return null;
const R=[...s.querySelectorAll(".glab")].map(d=>d.getBoundingClientRect());let n=0;
for(let a=0;a<R.length;a++)for(let b=a+1;b<R.length;b++){const p=R[a],q=R[b];if(p.left<q.right&&q.left<p.right&&p.top<q.bottom&&q.top<p.bottom)n++}
const er=en.getBoundingClientRect();const ko=s.querySelector(".ko").getBoundingClientRect();const b=s.querySelector(".bd");
return {font:parseInt(en.style.fontSize),labels:R.length,overlap:n,out:R.filter(r=>r.right>er.right+2||r.left<er.left-2).length,
 ko:R.filter(r=>r.bottom>ko.top).length,fit:b.scrollHeight<=b.clientHeight+1}})()'''

JS_TOP = r'''(()=>{const s=document.querySelector(".slide.on");const en=s.querySelector(".en");if(!en)return null;
// 위 줄 라벨(뜻 · 〈절 이름〉 · =지시어)의 실제 자리를 ::before 계산값으로 잡는다 (2026-11-25 — em 으로 어림하면 테두리 겹침을 못 잡았다)
const er=en.getBoundingClientRect();const cv=document.createElement("canvas").getContext("2d");const B=[];
s.querySelectorAll(".tg,.ob[data-t],.gl,.eq").forEach(el=>{const cs=getComputedStyle(el,"::before");let t=cs.content;
 if(!t||t==="none"||t==="normal")return;t=t.replace(/^"|"$/g,"");const r=el.getClientRects()[0];if(!r)return;const es=getComputedStyle(el);
 const k=(typeof sc!=="undefined"?sc:1);cv.font=cs.fontWeight+" "+cs.fontSize+" "+cs.fontFamily;const w=cv.measureText(t).width*k;const fs=parseFloat(cs.fontSize)*k;
 const top=r.top+(parseFloat(es.borderTopWidth)+parseFloat(cs.top))*k;
 const l=(el.classList.contains("gl")?r.left+r.width/2-w/2:r.left+(parseFloat(es.borderLeftWidth)+parseFloat(cs.left))*k)+parseFloat(cs.marginLeft||0)*k;
 B.push({t,l,r:l+w,top:top,bot:top+fs,el})});
const out=B.filter(b=>b.r>er.right+2||b.l<er.left-2).map(b=>b.t);const ov=[];
for(let a=0;a<B.length;a++)for(let b=a+1;b<B.length;b++){const p=B[a],q=B[b];if(p.top<q.bot-2&&q.top<p.bot-2&&p.l<q.r-1&&q.l<p.r-1)ov.push(p.t+" ~ "+q.t)}
// 위 줄 라벨이 네모 테두리(접속사 · 지시어) · 아래 라벨 · 글자에 닿는지 (4px 여유)
const O=[];en.querySelectorAll(".j,.eq").forEach(e=>[...e.getClientRects()].forEach(r=>O.push({r,e,n:"네모 "+e.textContent.trim().slice(0,12)})));
en.querySelectorAll(".glab").forEach(e=>O.push({r:e.getBoundingClientRect(),e,n:"라벨 "+e.textContent}));
const tw=document.createTreeWalker(en,NodeFilter.SHOW_TEXT);let nd;while(nd=tw.nextNode()){if(!nd.textContent.trim()||nd.parentElement.closest(".glab,.sl"))continue;
 const g=document.createRange();g.selectNodeContents(nd);[...g.getClientRects()].forEach(r=>O.push({r,e:nd.parentElement,n:"글자 "+nd.textContent.trim().slice(0,12)}))}
const hit=[];B.forEach(b=>O.forEach(o=>{const r=o.r;
 if(b.l<r.right-1&&r.left<b.r-1&&b.top<r.bottom&&r.top<b.bot+4)hit.push(b.t+" ~ "+o.n)}));
return {out,ov,hit:[...new Set(hit)]}})()'''

def main():
    a = sys.argv[1:]
    html = pathlib.Path(a[0]).resolve()
    shots = pathlib.Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    bad = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for vw, vh in ((1600, 900), (1280, 720), (1920, 1080)):
            pg = b.new_page(viewport={"width": vw, "height": vh})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(html.as_uri())
            n = pg.evaluate("S.length")
            for k in range(n):
                pg.evaluate(f"show({k})")
                r = pg.evaluate(JS)
                if r is None:
                    continue
                prob = []
                if r["overlap"]: prob.append(f"라벨 겹침 {r['overlap']}")
                if r["out"]: prob.append(f"라벨 넘침 {r['out']}")
                if r["ko"]: prob.append(f"해석 침범 {r['ko']}")
                if not r["fit"]: prob.append("화면 넘침")
                t = pg.evaluate(JS_TOP)
                if t and t["out"]: prob.append("위 줄 넘침 " + " · ".join(t["out"]))
                if t and t["ov"]: prob.append("위 줄 겹침 " + " · ".join(t["ov"]))
                if t and t["hit"]: prob.append("위 줄 닿음 " + " · ".join(t["hit"]))
                if r["font"] < 26 and not prob:  # 긴 문장 — 나누지 않고 글씨 · 라벨을 같이 줄인다 (2026-11-26 강사: 한 문장은 한 화면)
                    print(f"[참고] {vw}x{vh} {k + 1}쪽: 긴 문장이라 글씨 {r['font']}px (나누지 않는다)")
                if prob:
                    bad += 1
                    print(f"[결함] {vw}x{vh} {k + 1}쪽: " + " · ".join(prob))
                elif vw == 1600:
                    print(f"{k + 1}쪽 글씨 {r['font']}px · 라벨 {r['labels']}개 통과")
                if shots and vw == 1600:
                    shots.mkdir(parents=True, exist_ok=True)
                    pg.screenshot(path=str(shots / f"{k + 1:02d}.png"))
            for e in errs:
                bad += 1; print(f"[결함] 스크립트 오류 {vw}x{vh}: {e}")
            pg.close()
        b.close()
    print("결함 없음" if not bad else f"결함 {bad}건")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
