package main

import "fmt"

// planGeometryChecks pins the exact integer geometry / fill-rule primitives
// that the planner and the SVG re-audit rely on.
func planGeometryChecks() error {
	// 1) Center exactly on a diagonal edge counts as ink; neighbours classify
	//    by the nonzero fill of the triangle [(0,0),(2,0),(2,2)].
	tri := [][]Point{{{0, 0}, {2, 0}, {2, 2}}}
	g := fillGrid(tri, 3, 3)
	if !g[0][0] { // center (0.5,0.5) lies on the diagonal edge
		return fmt.Errorf("edge-center rule: center (0,0) not ink")
	}
	if !g[0][1] { // center (1.5,0.5) strictly inside
		return fmt.Errorf("triangle interior (1,0) not ink")
	}
	if g[1][0] { // center (0.5,1.5) outside
		return fmt.Errorf("triangle exterior (0,1) wrongly ink")
	}
	if !fillAt(tri, 0, 0) {
		return fmt.Errorf("fillAt boundary center must be ink")
	}

	// 2) Segment relation classes.
	if segRelation(Point{0, 1}, Point{2, 1}, Point{1, 0}, Point{1, 2}) != segCross {
		return fmt.Errorf("expected proper cross")
	}
	if segRelation(Point{0, 0}, Point{1, 1}, Point{1, 1}, Point{2, 0}) != segTouch {
		return fmt.Errorf("expected endpoint touch")
	}
	if segRelation(Point{0, 0}, Point{2, 0}, Point{1, 0}, Point{3, 0}) != segTouch {
		return fmt.Errorf("expected collinear overlap touch")
	}
	if segRelation(Point{0, 0}, Point{1, 0}, Point{0, 2}, Point{1, 2}) != segNone {
		return fmt.Errorf("expected disjoint segments")
	}

	// 3) Ring contact: corner touch and crossing detected; gap is clean.
	sq1 := []Point{{0, 0}, {1, 0}, {1, 1}, {0, 1}}
	sq2Touch := []Point{{1, 1}, {2, 1}, {2, 2}, {1, 2}} // shares (1,1)
	if !ringsContact(doubled(sq1), doubled(sq2Touch)) {
		return fmt.Errorf("corner-touching rings must contact")
	}
	sq2Gap := []Point{{2, 0}, {3, 0}, {3, 1}, {2, 1}}
	if ringsContact(doubled(sq1), doubled(sq2Gap)) {
		return fmt.Errorf("rings separated by a unit gap must not contact")
	}
	crossRing := []Point{{0, 1}, {2, 1}, {2, 2}, {0, 2}} // edge crosses sq1 right edge
	if !ringsContact(doubled(sq1), doubled(crossRing)) {
		return fmt.Errorf("crossing rings must contact")
	}

	// 4) Containment predicate.
	big := []Point{{0, 0}, {4, 0}, {4, 4}, {0, 4}}
	small := []Point{{1, 1}, {2, 1}, {2, 2}, {1, 2}}
	if !ringInsideRing(doubled(small), doubled(big)) {
		return fmt.Errorf("small ring should be inside big ring")
	}
	bad := []Point{{3, 3}, {5, 3}, {5, 5}, {3, 5}}
	if ringInsideRing(doubled(bad), doubled(big)) {
		return fmt.Errorf("escaping ring must fail containment")
	}

	// 5) Nonzero composition: outer CCW-ish positive loop plus opposite
	//    oriented hole reproduces a 3x3 block with its center cell removed.
	outer := []Point{{0, 0}, {3, 0}, {3, 3}, {0, 3}}
	hole := []Point{{1, 1}, {1, 2}, {2, 2}, {2, 1}} // negative shoelace order
	comp := fillGrid([][]Point{outer, hole}, 3, 3)
	want := [][]bool{{true, true, true}, {true, false, true}, {true, true, true}}
	for y := 0; y < 3; y++ {
		for x := 0; x < 3; x++ {
			if comp[y][x] != want[y][x] {
				return fmt.Errorf("nonzero hole composition mismatch at %d,%d: got %v want %v", x, y, comp[y][x], want[y][x])
			}
		}
	}
	return nil
}
