# 下载 SVG 独立回查报告

- 受检文件：`downloaded/ink-islands-plan.svg`
- 原始网格：26×16，原墨像素 139；成品路径渲染墨像素 141
- **漏墨（黑→白）：0** []
- **外溢（白→黑）：2** [[9, 2], [10, 3]]
- 与原图同色格子：414/416

## 约束回查

- ✅ global: no missing ink (漏墨=0) — missing=[]
- ✅ global: overflow exactly the two stair-notch pixels — overflow=[[9, 2], [10, 3]]
- ✅ island 1: SVG flips match planner claim — flips=2 lost=[] gain=[[9, 2], [10, 3]]
- ✅ island 1: every parsed ring simple (no self intersect/touch) — badLoops=[]
- ✅ island 1: same-island rings disjoint (no new contact) — contacts=[]
- ✅ island 1: every hole ring stays inside the ORIGINAL outer ring — escapedHoles=[]
- ✅ island 1: all 22 circled outer corners retained — missing=[]
- ✅ island 1: finished vertices 30 <= cap 30 — total=30
- ✅ island 1 circled white pixel (6,9) stays in hole 1 — ringRelation=1(1=inside,2=boundary,0=outside) pathInk=False
- ✅ island 1 circled white pixel (7,9) stays in hole 1 — ringRelation=1(1=inside,2=boundary,0=outside) pathInk=False
- ✅ island 1 does not cover island 2 black cells — covered=[]
- ✅ island 2: SVG flips match planner claim — flips=0 lost=[] gain=[]
- ✅ island 2: every parsed ring simple (no self intersect/touch) — badLoops=[]
- ✅ island 2: same-island rings disjoint (no new contact) — contacts=[]
- ✅ island 2: every hole ring stays inside the ORIGINAL outer ring — escapedHoles=[]
- ✅ island 2: all 17 circled outer corners retained — missing=[]
- ✅ island 2: finished vertices 26 <= cap 26 — total=26
- ✅ island 2 circled white pixel (18,9) stays in hole 1 — ringRelation=1(1=inside,2=boundary,0=outside) pathInk=False
- ✅ island 2 circled white pixel (19,9) stays in hole 1 — ringRelation=1(1=inside,2=boundary,0=outside) pathInk=False
- ✅ island 2 does not cover island 1 black cells — covered=[]
- ✅ cross-island rings 1<->2 no new contact
