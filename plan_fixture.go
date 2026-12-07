package main

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"
)

// acceptanceRequest builds the canonical acceptance draft described by the
// task: two designated ink islands exactly one empty cell column apart, each
// with a diagonal staircase outer face and a small stepped hole, plus the
// draftsman's circled outer-corner anchors and circled hole-pixel groups and
// the S1 per-island vertex / pixel-flip budgets.
//
// The grid and annotations are the single source of truth mirrored by the
// Python reference lab (tools/inklab.py build_fixture); the Go -check suite
// pins the exact optimum discovered by exhaustive search.
func acceptanceRequest() PlanRequest {
	const W, H = 26, 16
	pixels := make([][]int, H)
	for y := 0; y < H; y++ {
		pixels[y] = make([]int, W)
		for x := 0; x < W; x++ {
			pixels[y][x] = 235
		}
	}
	put := func(cells [][2]int, v int) {
		for _, c := range cells {
			pixels[c[1]][c[0]] = v
		}
	}
	rowRange := func(y, x0, x1 int) [][2]int { // inclusive x1
		var out [][2]int
		for x := x0; x <= x1; x++ {
			out = append(out, [2]int{x, y})
		}
		return out
	}
	// Island A (left): diagonal staircase on the upper-right face toward the
	// one-cell gap column x=13.
	var a [][2]int
	for _, r := range [][3]int{{2, 4, 8}, {3, 3, 9}, {4, 3, 10}, {5, 3, 11},
		{6, 3, 12}, {7, 3, 12}, {8, 3, 12}, {9, 3, 11}, {10, 3, 10},
		{11, 4, 9}, {12, 5, 8}} {
		a = append(a, rowRange(r[0], r[1], r[2])...)
	}
	holeA := map[[2]int]bool{
		{5, 8}: true, {6, 8}: true, {7, 8}: true,
		{5, 9}: true, {6, 9}: true, {7, 9}: true, {8, 9}: true,
		{6, 10}: true, {7, 10}: true,
	}
	aKept := a[:0]
	for _, c := range a {
		if !holeA[c] {
			aKept = append(aKept, c)
		}
	}
	put(aKept, 20)

	// Island B (right): mirror staircase on the upper-LEFT face; its leftmost
	// cell column is x=14, leaving exactly column x=13 empty between islands.
	var b [][2]int
	for _, r := range [][3]int{{2, 17, 21}, {3, 16, 21}, {4, 15, 21}, {5, 14, 21},
		{6, 14, 21}, {7, 14, 21}, {8, 14, 21}, {9, 15, 21}, {10, 16, 21},
		{11, 17, 21}, {12, 18, 20}} {
		b = append(b, rowRange(r[0], r[1], r[2])...)
	}
	holeB := map[[2]int]bool{
		{18, 8}: true, {19, 8}: true, {20, 8}: true,
		{17, 9}: true, {18, 9}: true, {19, 9}: true, {20, 9}: true,
		{18, 10}: true, {19, 10}: true,
	}
	bKept := b[:0]
	for _, c := range b {
		if !holeB[c] {
			bKept = append(bKept, c)
		}
	}
	put(bKept, 20)

	return PlanRequest{
		Name:      "acceptance-two-stair-islands",
		Pixels:    pixels,
		Threshold: 100,
		MinArea:   3,
		Islands: []IslandSpec{
			{
				ID:    1,
				Label: "左墨岛：朝间隙的斜阶梯外边 + 阶梯小孔",
				// Circled outer corners: all silhouette corners and the
				// convex tips of the facing staircase.  The four concave
				// stair teeth (9,3),(10,4),(11,5),(12,6) stay uncircled.
				Anchors: []Point{
					{4, 2}, {9, 2}, {10, 3}, {11, 4}, {12, 5}, {13, 6},
					{13, 9}, {12, 9}, {12, 10}, {11, 10}, {11, 11},
					{10, 11}, {10, 12}, {9, 12}, {9, 13}, {5, 13},
					{5, 12}, {4, 12}, {4, 11}, {3, 11}, {3, 3}, {4, 3},
				},
				HoleGroups: []HoleMarkGroup{{
					Hole:   1,
					Label:  "A-小孔圈选白像素组",
					Pixels: []Point{{X: 6, Y: 9}, {X: 7, Y: 9}},
				}},
				MaxVertices: 30,
				MaxFlips:    8,
			},
			{
				ID:    2,
				Label: "右墨岛：镜像斜阶梯外边 + 小孔",
				Anchors: []Point{
					{17, 2}, {22, 2}, {22, 12}, {21, 12}, {21, 13},
					{18, 13}, {18, 12}, {17, 12}, {17, 11}, {16, 11},
					{16, 10}, {15, 10}, {15, 9}, {14, 9}, {14, 5},
					{15, 4}, {16, 3},
				},
				HoleGroups: []HoleMarkGroup{{
					Hole:   1,
					Label:  "B-小孔圈选白像素组",
					Pixels: []Point{{X: 18, Y: 9}, {X: 19, Y: 9}},
				}},
				MaxVertices: 26,
				MaxFlips:    8,
			},
		},
	}
}

// AcceptanceResult is the full deterministic acceptance evidence.
type AcceptanceResult struct {
	OK         bool               `json:"ok"`
	Request    PlanRequest        `json:"request"`
	Plan       *PlanResult        `json:"plan"`
	Scenarios  []*ScenarioVerdict `json:"scenarios"`
	Traps      []TrapAnalysis     `json:"traps"`
	Assertions []string           `json:"assertions"`
	Report     []string           `json:"report"`
}

func capsOf(req PlanRequest) []capSpec {
	cs := make([]capSpec, len(req.Islands))
	for i, s := range req.Islands {
		cs[i] = capSpec{V: s.MaxVertices, F: s.MaxFlips, RelaxV: req.RelaxVertices, RelaxF: req.RelaxFlips}
	}
	return cs
}

// runAcceptanceSuite executes S1, the two trap constructions, the infeasible
// group and both single-cap relaxations, and pins the exact optimum.
func runAcceptanceSuite() (*AcceptanceResult, error) {
	req := acceptanceRequest()
	eng, err := prepareEngine(req)
	if err != nil {
		return nil, err
	}
	ar := &AcceptanceResult{Request: req}
	var log []string
	check := func(name string, got, want any) {
		ok := fmt.Sprint(got) == fmt.Sprint(want)
		line := fmt.Sprintf("[%s] got=%v want=%v -> %s", name, got, want, map[bool]string{true: "PASS", false: "FAIL"}[ok])
		ar.Assertions = append(ar.Assertions, line)
		log = append(log, line)
		if !ok {
			ar.OK = false
		}
	}

	// ---- S1 canonical delivery plan -------------------------------------
	s1 := eng.solveGroup(capsOf(req))
	ar.Plan = assemblePlan(req, eng, s1)
	if !s1.Feasible {
		return nil, fmt.Errorf("S1 canonical plan infeasible: %s", s1.Diagnostic)
	}
	check("S1 totalFlips", s1.TotalFlips, 2)
	check("S1 totalPoints", s1.TotalPoints, 56)
	check("S1 sameColor", ar.Plan.SameColor, 26*16-2)
	if len(s1.Islands) == 2 {
		a, b := s1.Islands[0], s1.Islands[1]
		check("S1-A id", a.ID, 1)
		check("S1-A points", a.FinalPoints, 30)
		check("S1-A flips", a.Flips, 2)
		check("S1-A blackLost", a.BlackLost, 0)
		check("S1-A whiteGained", a.WhiteGained, 2)
		check("S1-A deletions", fmtPoints(deletionPoints(a.Deleted)),
			"[(9,3) (10,4) (6,10) (8,10) (9,10) (8,9)]")
		check("S1-B points", b.FinalPoints, 26)
		check("S1-B flips", b.Flips, 0)
		check("S1-B deletions", fmtPoints(deletionPoints(b.Deleted)),
			"[(18,9) (17,9) (18,10) (20,10)]")
	}
	log = append(log, fmt.Sprintf("S1 delivered SVG %d bytes; A flips=%d B flips=%d",
		len(ar.Plan.SVG), s1.Islands[0].Flips, s1.Islands[1].Flips))

	// ---- Scenario groups (cap tuples mirror tools/opt.py) ---------------
	type sc struct {
		name string
		caps []capSpec
		mode string
	}
	mk := func(aV, aF int, aRV, aRF bool, bV, bF int) []capSpec {
		return []capSpec{{V: aV, F: aF, RelaxV: aRV, RelaxF: aRF}, {V: bV, F: bF}}
	}
	g2 := eng.solveGroup(mk(35, 1, false, false, 30, 8))
	g2.Name = "G2-阶梯误差预算陷阱组(V_A=35,F_A=1)"
	g4 := eng.solveGroup(mk(35, 5, false, false, 30, 8))
	g4.Name = "G4-小孔关闭陷阱组(V_A=35,F_A=5)"
	g3 := eng.solveGroup(mk(29, 1, false, false, 30, 8))
	g3.Name = "G3-无法交稿组(V_A=29,F_A=1)"
	g3v := eng.solveGroup(mk(29, 1, true, false, 30, 8))
	g3v.Name = "G3-只去顶点上限"
	g3v.RelaxVertices = true
	g3f := eng.solveGroup(mk(29, 1, false, true, 30, 8))
	g3f.Name = "G3-只去像素误差上限"
	g3f.RelaxFlips = true
	g3b := eng.solveGroup(mk(24, 2, false, false, 30, 8))
	g3b.Name = "G3b-顶点上限低于拓扑下限(V_A=24,F_A=2)"
	g3bv := eng.solveGroup(mk(24, 2, true, false, 30, 8))
	g3bv.Name = "G3b-只去顶点上限"
	g3bv.RelaxVertices = true
	g3bf := eng.solveGroup(mk(24, 2, false, true, 30, 8))
	g3bf.Name = "G3b-只去像素误差上限"
	g3bf.RelaxFlips = true
	ar.Scenarios = []*ScenarioVerdict{g2, g4, g3, g3v, g3f, g3b, g3bv, g3bf}

	check("G2 group feasible (optimum avoids trap combo)", g2.Feasible, true)
	check("G2 totalFlips", g2.TotalFlips, 0)
	check("G2 totalPoints", g2.TotalPoints, 58)
	check("G4 group feasible (optimum avoids closure combo)", g4.Feasible, true)
	check("G4 totalFlips", g4.TotalFlips, 0)
	check("G4 totalPoints", g4.TotalPoints, 58)
	check("G3 full group infeasible", g3.Feasible, false)
	check("G3 relax-vertex feasible", g3v.Feasible, true)
	check("G3 relax-vertex flips", g3v.TotalFlips, 0)
	check("G3 relax-vertex points", g3v.TotalPoints, 58)
	check("G3 relax-flips feasible", g3f.Feasible, true)
	check("G3 relax-flips flips", g3f.TotalFlips, 3)
	check("G3 relax-flips points", g3f.TotalPoints, 55)
	if len(g3f.Islands) == 2 {
		check("G3 relax-flips A deletions", fmtPoints(deletionPoints(g3f.Islands[0].Deleted)),
			"[(9,3) (10,4) (11,5) (6,10) (8,10) (9,10) (8,9)]")
	}
	check("G3b full infeasible", g3b.Feasible, false)
	check("G3b relax-vertex feasible", g3bv.Feasible, true)
	check("G3b relax-flips still infeasible", g3bf.Feasible, false)

	// ---- Trap diagnostics: designated minimal-error points --------------
	ar.Traps = append(ar.Traps, buildBudgetTrap(eng))
	ar.Traps = append(ar.Traps, buildHoleTrap(eng))

	bt := ar.Traps[0]
	check("budget trap: 3 singles all qualified", bt.Points[0].SoloOK && bt.Points[1].SoloOK && bt.Points[2].SoloOK, true)
	check("budget trap: single flips", fmt.Sprint(trapFlips(bt)), "[1 1 1]")
	check("budget trap: combo flips", bt.ComboFlips, 3)
	check("budget trap: combo rejected by pixel cap", bt.ComboOK, false)
	ht := ar.Traps[1]
	check("hole trap: 3 singles all qualified", ht.Points[0].SoloOK && ht.Points[1].SoloOK && ht.Points[2].SoloOK, true)
	check("hole trap: single flips", fmt.Sprint(trapFlips(ht)), "[3 1 0]")
	check("hole trap: combo hard-rejected (hole closed)", ht.ComboOK, false)
	joined := strings.Join(ht.ComboReasons, "|")
	check("hole trap: reason names circled (6,9)", strings.Contains(joined, "(6,9)"), true)

	ar.OK = true
	for _, a := range ar.Assertions {
		if strings.Contains(a, "FAIL") {
			ar.OK = false
		}
	}
	ar.Report = append(log, suiteNarrative(ar))
	return ar, nil
}

func deletionPoints(ds []Deletion) []Point {
	out := make([]Point, 0, len(ds))
	for _, d := range ds {
		out = append(out, d.Point)
	}
	return out
}

func fmtPoints(ps []Point) string {
	parts := make([]string, 0, len(ps))
	for _, p := range ps {
		parts = append(parts, fmt.Sprintf("(%d,%d)", p.X, p.Y))
	}
	return "[" + strings.Join(parts, " ") + "]"
}

func trapFlips(t TrapAnalysis) []int {
	out := make([]int, 0, len(t.Points))
	for _, p := range t.Points {
		out = append(out, p.Flips)
	}
	return out
}

// buildBudgetTrap diagnoses the three concave facing-stair teeth on island A.
// Each is the smallest local-error deletion on that stair (1 white notch
// pixel gained); alone it meets V=35/F=1, but the joint triple costs 3 flips
// and breaches the pixel cap.
func buildBudgetTrap(e *engine) TrapAnalysis {
	pi := e.pres[0]
	// slot ids for points (9,3),(10,4),(11,5) are slots 0,1,2 by construction.
	t := TrapAnalysis{Name: "陷阱一：斜阶梯三个局部误差最小删点（V=35,F=1）"}
	slots := []int{0, 1, 2}
	for _, s := range slots {
		c := e.buildCandidate(pi, uint64(1)<<uint(s), true)
		t.Points = append(t.Points, TrapPointResult{
			Deletion:    Deletion{Loop: pi.slotLoop[s], Index: pi.slotVert[s], Point: pi.slotPoint[s]},
			Flips:       c.flips,
			FinalPoints: c.points,
			SoloOK:      c.valid && c.points <= 35 && c.flips <= 1,
			Reasons:     c.reasons,
		})
	}
	mask := uint64(0)
	for _, s := range slots {
		mask |= uint64(1) << uint(s)
	}
	cc := e.buildCandidate(pi, mask, true)
	t.ComboFlips = cc.flips
	t.ComboPoints = cc.points
	t.ComboReasons = cc.reasons
	t.ComboOK = cc.valid && cc.points <= 35 && cc.flips <= 1
	// The compressed group's own optimum (G2) is attached as best verdict.
	return t
}

// buildHoleTrap diagnoses the three hole-ring deletions (5,8),(5,10),(6,10).
// Singletons are individually legal under V=35/F=5; together the replacement
// chord cuts through circled pixel (6,9), closing the same small hole group.
func buildHoleTrap(e *engine) TrapAnalysis {
	pi := e.pres[0]
	// global slot ids: hole loop is loop 1 with all vertices deletable;
	// (5,8)=h0 slot4, (5,10)=h1 slot5, (6,10)=h2 slot6.
	slots := []int{4, 5, 6}
	t := TrapAnalysis{Name: "陷阱二：小孔三个低误差删点组合关闭同一白孔（V=35,F=5）"}
	for _, s := range slots {
		c := e.buildCandidate(pi, uint64(1)<<uint(s), true)
		t.Points = append(t.Points, TrapPointResult{
			Deletion:    Deletion{Loop: pi.slotLoop[s], Index: pi.slotVert[s], Point: pi.slotPoint[s]},
			Flips:       c.flips,
			FinalPoints: c.points,
			SoloOK:      c.valid && c.points <= 35 && c.flips <= 5,
			Reasons:     c.reasons,
		})
	}
	mask := uint64(0)
	for _, s := range slots {
		mask |= uint64(1) << uint(s)
	}
	cc := e.buildCandidate(pi, mask, true)
	t.ComboFlips = cc.flips
	t.ComboPoints = cc.points
	t.ComboReasons = cc.reasons
	t.ComboOK = cc.valid && cc.points <= 35 && cc.flips <= 5
	return t
}

func assemblePlan(req PlanRequest, e *engine, v *ScenarioVerdict) *PlanResult {
	res := &PlanResult{
		OK:            v.Feasible,
		Name:          req.Name,
		W:             e.w,
		H:             e.h,
		Islands:       v.Islands,
		TotalFlips:    v.TotalFlips,
		TotalPoints:   v.TotalPoints,
		OriginalColor: e.w * e.h,
		SameColor:     e.w*e.h - v.TotalFlips,
	}
	if v.Feasible {
		res.SVG = planSVG(req, v.Islands)
		res.Artifacts = []Artifact{
			artifact("ink-islands-plan.svg", "image/svg+xml", []byte(res.SVG)),
			jsonArtifact("plan-evidence.json", map[string]any{
				"name": req.Name, "w": e.w, "h": e.h,
				"totalFlips": res.TotalFlips, "totalPoints": res.TotalPoints,
				"sameColor": res.SameColor, "islands": v.Islands,
			}),
		}
		res.Report = []string{fmt.Sprintf(
			"S1 合格方案：总翻转 %d（漏墨 %d / 外溢 %d），成品顶点 %d，同色格 %d/%d",
			v.TotalFlips, sumLost(v.Islands), sumGain(v.Islands), v.TotalPoints, res.SameColor, e.w*e.h)}
	} else {
		res.Report = []string{v.Diagnostic}
	}
	return res
}

func suiteNarrative(ar *AcceptanceResult) string {
	var b strings.Builder
	b.WriteString("\n===== 验收套件结论 =====\n")
	for _, s := range ar.Scenarios {
		fmt.Fprintf(&b, "场景 %-28s feasible=%-5v flips=%-2d points=%-3d %s\n",
			s.Name, s.Feasible, s.TotalFlips, s.TotalPoints, s.Diagnostic)
	}
	for _, t := range ar.Traps {
		fmt.Fprintf(&b, "陷阱 %s: 单点合格=%v 组合合格=%v (combo flips=%d reasons=%v)\n",
			t.Name, allSolo(t), t.ComboOK, t.ComboFlips, t.ComboReasons)
	}
	if ar.OK {
		b.WriteString("全部确定性验收断言通过。\n")
	} else {
		b.WriteString("存在失败断言，见上。\n")
	}
	return b.String()
}

func allSolo(t TrapAnalysis) bool {
	for _, p := range t.Points {
		if !p.SoloOK {
			return false
		}
	}
	return true
}

// acceptanceChecks is invoked by `workbench -check`.
func acceptanceChecks() error {
	ar, err := runAcceptanceSuite()
	if err != nil {
		return fmt.Errorf("acceptance suite: %w", err)
	}
	for _, line := range ar.Assertions {
		fmt.Println(line)
	}
	fmt.Print(ar.Report[len(ar.Report)-1])
	if !ar.OK {
		return fmt.Errorf("acceptance assertions failed")
	}
	// Also exercise the HTTP handlers through the real router.
	return acceptanceHTTPChecks()
}

func dumpAcceptanceJSON(path string) error {
	ar, err := runAcceptanceSuite()
	if err != nil {
		return err
	}
	b, err := json.MarshalIndent(ar, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, b, 0o644)
}
