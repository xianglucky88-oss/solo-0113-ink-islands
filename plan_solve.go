package main

import (
	"fmt"
	"sort"
	"strings"
)

// maxExactSlots bounds the exhaustive deletion universe.  The acceptance
// fixtures use 13/14 deletable vertices; larger designated outlines are handled
// by the same enumeration only within this bound (2^20 candidates).
const maxExactSlots = 20

type capSpec struct {
	V      int
	F      int
	RelaxV bool
	RelaxF bool
}

type preparedIsland struct {
	specIndex int
	spec      IslandSpec
	id        int
	w, h      int
	loops     [][]Point // canonical order: outer first, then holes in trace order
	deletable [][]int   // per loop: deletable vertex indices
	slotLoop  []int
	slotVert  []int
	slotPoint []Point
	nSlots    int
	ref       [][]bool // own component cell mask
	other     [][]Point
}

type candidate struct {
	islandID    int
	mask        uint64
	slots       []int // selected global slot ids in ascending order
	deleted     []Deletion
	loops       [][]Point
	points      int
	flips       int
	blackLost   int
	whiteGained int
	lostPixels  []Point
	gainPixels  []Point
	valid       bool
	reasons     []string
}

func validatePlan(req PlanRequest) error {
	h := len(req.Pixels)
	if h < 3 || h > 160 {
		return fmt.Errorf("height must be 3..160")
	}
	w := len(req.Pixels[0])
	if w < 3 || w > 160 {
		return fmt.Errorf("width must be 3..160")
	}
	if req.Threshold < 0 || req.Threshold > 255 {
		return fmt.Errorf("threshold out of range")
	}
	if req.MinArea < 1 || req.MinArea > w*h {
		return fmt.Errorf("minArea out of range")
	}
	for _, row := range req.Pixels {
		if len(row) != w {
			return fmt.Errorf("ragged row")
		}
		for _, v := range row {
			if v < 0 || v > 255 {
				return fmt.Errorf("gray value outside 0..255")
			}
		}
	}
	if len(req.Islands) == 0 {
		return fmt.Errorf("no designated islands")
	}
	for i, s := range req.Islands {
		if s.MaxVertices < 3 {
			return fmt.Errorf("island %d: maxVertices too small", s.ID)
		}
		if s.MaxFlips < 0 {
			return fmt.Errorf("island %d: maxFlips negative", s.ID)
		}
		for _, g := range s.HoleGroups {
			if g.Hole < 1 {
				return fmt.Errorf("island %d: hole group must reference a hole loop index >= 1", s.ID)
			}
			if len(g.Pixels) == 0 {
				return fmt.Errorf("island %d: empty hole pixel group", s.ID)
			}
		}
		_ = i
	}
	return nil
}

// prepareEngine runs the original workflow and builds the deletion universe.
func prepareEngine(req PlanRequest) (*engine, error) {
	if err := validatePlan(req); err != nil {
		return nil, err
	}
	w, h := len(req.Pixels[0]), len(req.Pixels)
	in := Input{Pixels: req.Pixels, Threshold: req.Threshold, MinArea: req.MinArea, Invert: req.Invert, Simplify: true}
	m := mask(in)
	comps := components(m)
	byID := map[int]Component{}
	for _, c := range comps {
		byID[c.ID] = c
	}
	e := &engine{req: req, w: w, h: h}
	for si, spec := range req.Islands {
		c, ok := byID[spec.ID]
		if !ok {
			return nil, fmt.Errorf("island %d not found after threshold/components (filtered or absent)", spec.ID)
		}
		isl, err := describe(c, true) // original collinear-flatten workflow, unchanged
		if err != nil {
			return nil, err
		}
		// Canonical loop order: the unique positive-area outer loop first,
		// then negative-area hole loops in traced order.
		var outer []Point
		holes := [][]Point{}
		for _, lp := range isl.Loops {
			if lp.Area > 0 {
				if outer != nil {
					return nil, fmt.Errorf("island %d: multiple outer loops", spec.ID)
				}
				outer = lp.Points
			} else {
				holes = append(holes, lp.Points)
			}
		}
		if outer == nil {
			return nil, fmt.Errorf("island %d: no outer loop", spec.ID)
		}
		loops := append([][]Point{outer}, holes...)
		// Anchor validation: each circled corner must be a unique outer vertex.
		anchorSet := map[int]bool{}
		for _, ap := range spec.Anchors {
			hits := []int{}
			for vi, p := range outer {
				if p == ap {
					hits = append(hits, vi)
				}
			}
			if len(hits) != 1 {
				return nil, fmt.Errorf("island %d: anchor %v is not a unique flattened outer vertex (hits %v)", spec.ID, ap, hits)
			}
			anchorSet[hits[0]] = true
		}
		deletable := make([][]int, len(loops))
		for li, ring := range loops {
			for vi := range ring {
				if li == 0 && anchorSet[vi] {
					continue
				}
				deletable[li] = append(deletable[li], vi)
			}
		}
		pi := &preparedIsland{
			specIndex: si, spec: spec, id: spec.ID, w: w, h: h, loops: loops, deletable: deletable,
			ref: make([][]bool, h),
		}
		for y := range pi.ref {
			pi.ref[y] = make([]bool, w)
		}
		for _, p := range c.Cells {
			pi.ref[p.Y][p.X] = true
		}
		for _, os := range req.Islands {
			if os.ID == spec.ID {
				continue
			}
			oc, ok := byID[os.ID]
			if !ok {
				return nil, fmt.Errorf("neighbour island %d missing", os.ID)
			}
			pi.other = append(pi.other, oc.Cells)
		}
		for li, idxs := range deletable {
			for _, vi := range idxs {
				pi.slotLoop = append(pi.slotLoop, li)
				pi.slotVert = append(pi.slotVert, vi)
				pi.slotPoint = append(pi.slotPoint, loops[li][vi])
			}
		}
		pi.nSlots = len(pi.slotLoop)
		if pi.nSlots > maxExactSlots {
			return nil, fmt.Errorf("island %d deletion universe %d > exact limit %d; use fewer uncircled vertices", spec.ID, pi.nSlots, maxExactSlots)
		}
		// Validate circled hole groups against the ORIGINAL topology.
		origGrid := fillGrid(loops, w, h)
		for _, g := range spec.HoleGroups {
			if g.Hole >= len(loops) {
				return nil, fmt.Errorf("island %d: hole group index %d out of range (%d loops)", spec.ID, g.Hole, len(loops))
			}
			oring := make([]Point, len(loops[g.Hole]))
			for i, p := range loops[g.Hole] {
				oring[i] = d2(p)
			}
			for _, mk := range g.Pixels {
				if mk.X < 0 || mk.X >= w || mk.Y < 0 || mk.Y >= h {
					return nil, fmt.Errorf("island %d: circled pixel %v outside grid", spec.ID, mk)
				}
				if pointInRing(c2(mk.X, mk.Y), oring) != 1 {
					return nil, fmt.Errorf("island %d: circled pixel %v is not strictly inside original hole %d", spec.ID, mk, g.Hole)
				}
				if origGrid[mk.Y][mk.X] {
					return nil, fmt.Errorf("island %d: circled hole pixel %v is already ink in the original path", spec.ID, mk)
				}
			}
		}
		e.pres = append(e.pres, pi)
	}
	e.enumerate()
	return e, nil
}

type engine struct {
	req   PlanRequest
	w, h  int
	pres  []*preparedIsland
	lists [][]*candidate // neutral enumeration (caps relaxed), all subsets
}

func (e *engine) enumerate() {
	e.lists = make([][]*candidate, len(e.pres))
	for i, pi := range e.pres {
		n := 1 << pi.nSlots
		list := make([]*candidate, 0, n)
		for mask := uint64(0); mask < uint64(n); mask++ {
			list = append(list, e.buildCandidate(pi, mask, true))
		}
		e.lists[i] = list
	}
}

// buildCandidate evaluates one deletion mask.  When neutral is true the cap
// checks are skipped (the enumeration is cap-independent); otherwise caps come
// from the request flags/spec.
func (e *engine) buildCandidate(pi *preparedIsland, mask uint64, neutral bool) *candidate {
	spec := pi.spec
	cd := &candidate{islandID: pi.id, mask: mask}
	deletedSet := make([]map[int]bool, len(pi.loops))
	for li := range pi.loops {
		deletedSet[li] = map[int]bool{}
	}
	for s := 0; s < pi.nSlots; s++ {
		if mask&(uint64(1)<<uint(s)) != 0 {
			cd.slots = append(cd.slots, s)
			li, vi := pi.slotLoop[s], pi.slotVert[s]
			deletedSet[li][vi] = true
			cd.deleted = append(cd.deleted, Deletion{Loop: li, Index: vi, Point: pi.slotPoint[s]})
		}
	}
	loops := make([][]Point, len(pi.loops))
	cd.points = 0
	for li, ring := range pi.loops {
		nr := make([]Point, 0, len(ring)-len(deletedSet[li]))
		for vi, p := range ring {
			if !deletedSet[li][vi] {
				nr = append(nr, p)
			}
		}
		loops[li] = nr
		cd.points += len(nr)
	}
	cd.loops = loops

	// Structural validity of every finished ring.
	structuralBad := false
	for li, r := range loops {
		if len(r) < 3 {
			cd.reasons = append(cd.reasons, fmt.Sprintf("loop%d degenerate(%d vertices)", li, len(r)))
			structuralBad = true
			continue
		}
		dr := make([]Point, len(r))
		for i, p := range r {
			dr[i] = d2(p)
		}
		if ringSelfContact(dr) {
			cd.reasons = append(cd.reasons, fmt.Sprintf("loop%d self-intersect/touch", li))
			structuralBad = true
		}
		area := signedArea(r)
		if li == 0 {
			if area <= 0 {
				cd.reasons = append(cd.reasons, "outer orientation lost")
				structuralBad = true
			}
		} else if area >= 0 {
			cd.reasons = append(cd.reasons, fmt.Sprintf("hole%d orientation lost", li))
			structuralBad = true
		}
	}

	fg := fillGrid(loops, e.w, e.h)

	if !structuralBad {
		// No new contact between rings of the same island.
		for i := 0; i < len(loops); i++ {
			for j := i + 1; j < len(loops); j++ {
				if ringsContact(doubled(loops[i]), doubled(loops[j])) {
					cd.reasons = append(cd.reasons, fmt.Sprintf("same-island rings %d,%d intersect/touch", i, j))
				}
			}
		}
		// Hole rings stay inside the ORIGINAL outer ring.
		dOuter := doubled(pi.loops[0])
		for li := 1; li < len(loops); li++ {
			if !ringInsideRing(doubled(loops[li]), dOuter) {
				cd.reasons = append(cd.reasons, fmt.Sprintf("hole%d leaves original outer ring", li))
			}
		}
		// Circled white-pixel groups stay in their original hole.
		for _, g := range spec.HoleGroups {
			dHole := doubled(loops[g.Hole])
			for _, mk := range g.Pixels {
				if pointInRing(c2(mk.X, mk.Y), dHole) != 1 {
					cd.reasons = append(cd.reasons, fmt.Sprintf("circled pixel (%d,%d) leaves hole %d", mk.X, mk.Y, g.Hole))
				}
				if fg[mk.Y][mk.X] {
					cd.reasons = append(cd.reasons, fmt.Sprintf("circled pixel (%d,%d) becomes ink", mk.X, mk.Y))
				}
			}
		}
		// Neighbour islands' original black cells must not be covered.
		for _, oc := range pi.other {
			for _, cell := range oc {
				if fg[cell.Y][cell.X] {
					cd.reasons = append(cd.reasons, fmt.Sprintf("covers neighbour black cell (%d,%d)", cell.X, cell.Y))
					break
				}
			}
		}
	}

	// Exact flip accounting against this island's own component mask.
	for y := 0; y < e.h; y++ {
		for x := 0; x < e.w; x++ {
			ink := fg[y][x]
			ref := pi.ref[y][x]
			if ink == ref {
				continue
			}
			cd.flips++
			if ref && !ink {
				cd.blackLost++
				cd.lostPixels = append(cd.lostPixels, Point{X: x, Y: y})
			} else {
				cd.whiteGained++
				cd.gainPixels = append(cd.gainPixels, Point{X: x, Y: y})
			}
		}
	}

	if !neutral {
		if !e.req.RelaxVertices && cd.points > spec.MaxVertices {
			cd.reasons = append(cd.reasons, fmt.Sprintf("vertices %d > cap %d", cd.points, spec.MaxVertices))
		}
		if !e.req.RelaxFlips && cd.flips > spec.MaxFlips {
			cd.reasons = append(cd.reasons, fmt.Sprintf("flips %d > cap %d", cd.flips, spec.MaxFlips))
		}
	}
	cd.valid = len(cd.reasons) == 0
	return cd
}

func doubled(loops []Point) []Point {
	out := make([]Point, len(loops))
	for i, p := range loops {
		out[i] = d2(p)
	}
	return out
}

// candidateLess orders candidates by the stated objective: fewer flips first,
// then fewer finished points, then a deterministic lexicographic selected-slot
// tie-break (mirrors the Python reference key).
func candidateLess(a, b *candidate) bool {
	if a.flips != b.flips {
		return a.flips < b.flips
	}
	if a.points != b.points {
		return a.points < b.points
	}
	for i := 0; i < len(a.slots) && i < len(b.slots); i++ {
		if a.slots[i] != b.slots[i] {
			return a.slots[i] < b.slots[i]
		}
	}
	return len(a.slots) < len(b.slots)
}

// selectBest returns the best cap-eligible hard-valid candidate for one island.
func (e *engine) selectBest(i int, cap capSpec) *candidate {
	var eligible []*candidate
	for _, c := range e.lists[i] {
		if !c.valid { // neutral enumeration: valid == all hard constraints pass
			continue
		}
		if !cap.RelaxV && c.points > cap.V {
			continue
		}
		if !cap.RelaxF && c.flips > cap.F {
			continue
		}
		eligible = append(eligible, c)
	}
	if len(eligible) == 0 {
		return nil
	}
	sort.Slice(eligible, func(a, b int) bool { return candidateLess(eligible[a], eligible[b]) })
	return eligible[0]
}

// solveGroup solves a full multi-island constraint group.  Fast path uses the
// independent per-island optima when their rings are cross-clean; otherwise a
// branch-and-bound joint search with exact cross-ring checks runs.
func (e *engine) solveGroup(caps []capSpec) *ScenarioVerdict {
	v := &ScenarioVerdict{Name: "group", RelaxVertices: allRelaxV(caps), RelaxFlips: allRelaxF(caps)}
	picks := make([]*candidate, len(e.pres))
	missing := -1
	for i, cp := range caps {
		picks[i] = e.selectBest(i, cp)
		if picks[i] == nil && missing < 0 {
			missing = i
		}
	}
	if missing >= 0 {
		v.Feasible = false
		v.Diagnostic = fmt.Sprintf("island %d has no candidate satisfying its caps and hard constraints", e.pres[missing].id)
		for i, pi := range e.pres {
			v.Islands = append(v.Islands, islandPlanFrom(pi, picks[i], caps[i]))
		}
		return v
	}
	if e.crossClean(picks) {
		v.Feasible = true
		for i, c := range picks {
			v.TotalFlips += c.flips
			v.TotalPoints += c.points
			v.Islands = append(v.Islands, islandPlanFrom(e.pres[i], c, caps[i]))
		}
		return v
	}
	// Exact joint fallback.
	best := e.jointSearch(caps)
	if best == nil {
		v.Feasible = false
		v.Diagnostic = "cross-island ring constraints make the group infeasible"
		return v
	}
	v.Feasible = true
	v.TotalFlips = best.flips
	v.TotalPoints = best.points
	for i, c := range best.picks {
		v.Islands = append(v.Islands, islandPlanFrom(e.pres[i], c, caps[i]))
	}
	return v
}

func allRelaxV(cs []capSpec) bool {
	for _, c := range cs {
		if !c.RelaxV {
			return false
		}
	}
	return true
}
func allRelaxF(cs []capSpec) bool {
	for _, c := range cs {
		if !c.RelaxF {
			return false
		}
	}
	return true
}

func (e *engine) crossClean(picks []*candidate) bool {
	for i := 0; i < len(picks); i++ {
		for j := i + 1; j < len(picks); j++ {
			for _, r1 := range picks[i].loops {
				for _, r2 := range picks[j].loops {
					if ringsContact(doubled(r1), doubled(r2)) {
						return false
					}
				}
			}
		}
	}
	return true
}

type jointBest struct {
	flips, points int
	picks         []*candidate
}

func (e *engine) jointSearch(caps []capSpec) *jointBest {
	ordered := make([]int, len(e.pres))
	for i := range ordered {
		ordered[i] = i
	}
	sort.Slice(ordered, func(a, b int) bool { return len(e.lists[ordered[a]]) < len(e.lists[ordered[b]]) })
	filtered := make([][]*candidate, len(e.pres))
	for _, i := range ordered {
		cp := caps[i]
		for _, c := range e.lists[i] {
			if !c.valid {
				continue
			}
			if !cp.RelaxV && c.points > cp.V {
				continue
			}
			if !cp.RelaxF && c.flips > cp.F {
				continue
			}
			filtered[i] = append(filtered[i], c)
		}
		sort.Slice(filtered[i], func(a, b int) bool { return candidateLess(filtered[i][a], filtered[i][b]) })
	}
	var best *jointBest
	chosen := map[int]*candidate{}
	var dfs func(k, tf, tp int)
	dfs = func(k, tf, tp int) {
		if best != nil {
			if tf > best.flips || (tf == best.flips && tp >= best.points) {
				return
			}
		}
		if k == len(ordered) {
			picks := make([]*candidate, len(e.pres))
			for i, c := range chosen {
				picks[i] = c
			}
			best = &jointBest{flips: tf, points: tp, picks: picks}
			return
		}
		i := ordered[k]
		for _, c := range filtered[i] {
			ok := true
			for _, cj := range chosen {
				for _, r1 := range c.loops {
					for _, r2 := range cj.loops {
						if ringsContact(doubled(r1), doubled(r2)) {
							ok = false
						}
						if !ok {
							break
						}
					}
					if !ok {
						break
					}
				}
				if !ok {
					break
				}
			}
			if !ok {
				continue
			}
			chosen[i] = c
			dfs(k+1, tf+c.flips, tp+c.points)
			delete(chosen, i)
		}
	}
	dfs(0, 0, 0)
	return best
}

func islandPlanFrom(pi *preparedIsland, c *candidate, cp capSpec) IslandPlan {
	p := IslandPlan{
		ID: pi.id, Label: pi.spec.Label,
		MaxVertices: cp.V, MaxFlips: cp.F,
		RelaxVertices: cp.RelaxV, RelaxFlips: cp.RelaxF,
	}
	for _, r := range pi.loops {
		p.OriginalPoints += len(r)
	}
	if c == nil {
		p.Feasible = false
		p.Reason = "no eligible candidate"
		return p
	}
	p.Feasible = true
	p.FinalPoints = c.points
	p.Deleted = c.deleted
	p.Flips = c.flips
	p.BlackLost = c.blackLost
	p.WhiteGained = c.whiteGained
	// Local same-color agreement against this island's own component mask over
	// the whole grid (the global composite count is reported on PlanResult).
	p.SameColor = pi.w*pi.h - c.flips
	p.Loops = c.loops
	p.FlipPixels = append(append([]Point{}, c.lostPixels...), c.gainPixels...)
	p.BlackLostPixels = c.lostPixels
	p.WhiteGainPixels = c.gainPixels
	return p
}

// SolvePlan runs the planner for one request and assembles the deliverable.
func SolvePlan(req PlanRequest) (*PlanResult, error) {
	e, err := prepareEngine(req)
	if err != nil {
		return nil, err
	}
	caps := make([]capSpec, len(req.Islands))
	for i, s := range req.Islands {
		caps[i] = capSpec{V: s.MaxVertices, F: s.MaxFlips, RelaxV: req.RelaxVertices, RelaxF: req.RelaxFlips}
	}
	verdict := e.solveGroup(caps)
	res := &PlanResult{
		OK: verdict.Feasible, Name: req.Name, W: e.w, H: e.h,
		Islands: verdict.Islands, TotalFlips: verdict.TotalFlips, TotalPoints: verdict.TotalPoints,
	}
	res.OriginalColor = e.w * e.h
	res.SameColor = e.w*e.h - verdict.TotalFlips
	if !verdict.Feasible {
		res.Report = []string{verdict.Diagnostic}
		return res, nil
	}
	res.SVG = planSVG(req, verdict.Islands)
	res.Artifacts = []Artifact{
		artifact("ink-islands-plan.svg", "image/svg+xml", []byte(res.SVG)),
		jsonArtifact("plan-evidence.json", map[string]any{
			"name": req.Name, "w": e.w, "h": e.h,
			"totalFlips": res.TotalFlips, "totalPoints": res.TotalPoints,
			"sameColor": res.SameColor, "islands": verdict.Islands,
		}),
	}
	res.Report = []string{
		fmt.Sprintf("合格方案：%d 个墨岛，总翻转 %d（漏墨 %d / 外溢 %d），成品顶点 %d，同色格 %d/%d",
			len(verdict.Islands), verdict.TotalFlips, sumLost(verdict.Islands), sumGain(verdict.Islands),
			verdict.TotalPoints, res.SameColor, e.w*e.h),
	}
	return res, nil
}

func sumLost(ps []IslandPlan) int {
	t := 0
	for _, p := range ps {
		t += p.BlackLost
	}
	return t
}
func sumGain(ps []IslandPlan) int {
	t := 0
	for _, p := range ps {
		t += p.WhiteGained
	}
	return t
}

func planPathD(loops [][]Point) string {
	var b strings.Builder
	for _, ring := range loops {
		for i, p := range ring {
			if i == 0 {
				fmt.Fprintf(&b, "M%d %d ", p.X, p.Y)
			} else {
				fmt.Fprintf(&b, "L%d %d ", p.X, p.Y)
			}
		}
		b.WriteString("Z ")
	}
	return b.String()
}

func planSVG(req PlanRequest, plans []IslandPlan) string {
	var b strings.Builder
	fmt.Fprintf(&b, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">`, len(req.Pixels[0]), len(req.Pixels))
	for _, p := range plans {
		if !p.Feasible {
			continue
		}
		fmt.Fprintf(&b, `<path id="island-%d" d="%s" fill="#222" fill-rule="nonzero"/>`, p.ID, planPathD(p.Loops))
	}
	b.WriteString("</svg>")
	return b.String()
}
