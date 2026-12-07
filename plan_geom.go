package main

// Exact integer geometry and pixel-center fill evaluation for plan candidates.
//
// All predicates run in doubled coordinates so that pixel centers
// (x+0.5, y+0.5) become odd integer points (2x+1, 2y+1) while path vertices
// stay even (2X, 2Y).  Every test is exact integer arithmetic; a center that
// lies exactly on a path edge is classified as ink, matching the task rule.

func d2(p Point) Point  { return Point{X: p.X * 2, Y: p.Y * 2} }
func c2(x, y int) Point { return Point{X: x*2 + 1, Y: y*2 + 1} }

// cross2 returns (b-a) x (c-a).
func cross2(a, b, c Point) int {
	return (b.X-a.X)*(c.Y-a.Y) - (b.Y-a.Y)*(c.X-a.X)
}

func onSeg2(p, a, b Point) bool {
	if cross2(a, b, p) != 0 {
		return false
	}
	return minInt(a.X, b.X) <= p.X && p.X <= maxInt(a.X, b.X) &&
		minInt(a.Y, b.Y) <= p.Y && p.Y <= maxInt(a.Y, b.Y)
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}

const (
	segNone  = 0
	segTouch = 1 // endpoint contact or collinear overlap
	segCross = 2 // proper interior crossing
)

// segRelation classifies two closed segments in any consistent integer scale.
func segRelation(a, b, c, d Point) int {
	o1 := cross2(a, b, c)
	o2 := cross2(a, b, d)
	o3 := cross2(c, d, a)
	o4 := cross2(c, d, b)
	if o1 == 0 && onSeg2(c, a, b) {
		return segTouch
	}
	if o2 == 0 && onSeg2(d, a, b) {
		return segTouch
	}
	if o3 == 0 && onSeg2(a, c, d) {
		return segTouch
	}
	if o4 == 0 && onSeg2(b, c, d) {
		return segTouch
	}
	if ((o1 > 0 && o2 < 0) || (o1 < 0 && o2 > 0)) &&
		((o3 > 0 && o4 < 0) || (o3 < 0 && o4 > 0)) {
		return segCross
	}
	return segNone
}

// pointInRing returns 0 outside, 1 strictly inside, 2 on the boundary.
func pointInRing(p Point, ring []Point) int {
	n := len(ring)
	for i := 0; i < n; i++ {
		if onSeg2(p, ring[i], ring[(i+1)%n]) {
			return 2
		}
	}
	inside := false
	for i := 0; i < n; i++ {
		a := ring[i]
		b := ring[(i+1)%n]
		if (a.Y > p.Y) != (b.Y > p.Y) {
			// x intersection = a.X + (p.Y-a.Y)*(b.X-a.X)/(b.Y-a.Y)
			num := (b.X - a.X) * (p.Y - a.Y)
			den := b.Y - a.Y
			if den > 0 {
				if p.X*den < a.X*den+num {
					inside = !inside
				}
			} else {
				if p.X*den > a.X*den+num {
					inside = !inside
				}
			}
		}
	}
	if inside {
		return 1
	}
	return 0
}

// ringSelfContact reports whether a ring has a non-adjacent edge contact.
func ringSelfContact(ring []Point) bool {
	n := len(ring)
	for i := 0; i < n; i++ {
		a, b := ring[i], ring[(i+1)%n]
		for j := i + 1; j < n; j++ {
			c, d := ring[j], ring[(j+1)%n]
			if (i+1)%n == j || (j+1)%n == i {
				continue // cyclic adjacent edges share an endpoint
			}
			if segRelation(a, b, c, d) != segNone {
				return true
			}
		}
	}
	return false
}

// ringsContact reports any intersection or tangency between two rings.
func ringsContact(r1, r2 []Point) bool {
	for i := 0; i < len(r1); i++ {
		a, b := r1[i], r1[(i+1)%len(r1)]
		for j := 0; j < len(r2); j++ {
			c, d := r2[j], r2[(j+1)%len(r2)]
			if segRelation(a, b, c, d) != segNone {
				return true
			}
		}
	}
	return false
}

// ringInsideRing requires every inner vertex strictly inside outer and no
// edge of inner touching/crossing an edge of outer.
func ringInsideRing(inner, outer []Point) bool {
	for _, p := range inner {
		if pointInRing(p, outer) != 1 {
			return false
		}
	}
	for i := 0; i < len(inner); i++ {
		a, b := inner[i], inner[(i+1)%len(inner)]
		for j := 0; j < len(outer); j++ {
			c, d := outer[j], outer[(j+1)%len(outer)]
			if segRelation(a, b, c, d) != segNone {
				return false
			}
		}
	}
	return true
}

type scanEvent struct {
	xnum  int // intersection x = xnum/den in doubled coords
	den   int // always > 0
	delta int // nonzero winding contribution
}

// fillGrid classifies every pixel center under the nonzero fill rule of the
// given oriented loops.  Boundary centers are ink.  Returns grid[y][x].
func fillGrid(loops [][]Point, w, h int) [][]bool {
	grid := make([][]bool, h)
	for y := 0; y < h; y++ {
		grid[y] = make([]bool, w)
		yy := 2*y + 1 // doubled center-row coordinate (odd)
		events := []scanEvent{}
		for _, ring := range loops {
			n := len(ring)
			for i := 0; i < n; i++ {
				a := d2(ring[i])
				b := d2(ring[(i+1)%n])
				if a.Y < yy && yy < b.Y { // algebraically upward crossing
					den := b.Y - a.Y
					xnum := a.X*den + (yy-a.Y)*(b.X-a.X)
					events = append(events, scanEvent{xnum: xnum, den: den, delta: +1})
				} else if b.Y < yy && yy < a.Y { // downward crossing
					den := a.Y - b.Y
					xnum := a.X*den + (a.Y-yy)*(b.X-a.X)
					events = append(events, scanEvent{xnum: xnum, den: den, delta: -1})
				}
			}
		}
		// exact rational sort by xnum/den
		sortEvents(events)
		// merge equal-x groups
		type group struct {
			xnum, den, delta int
		}
		groups := []group{}
		for _, e := range events {
			if len(groups) > 0 {
				g := groups[len(groups)-1]
				if e.xnum*g.den == g.xnum*e.den {
					groups[len(groups)-1] = group{g.xnum, g.den, g.delta + e.delta}
					continue
				}
			}
			groups = append(groups, group{e.xnum, e.den, e.delta})
		}
		total := 0
		for _, g := range groups {
			total += g.delta
		}
		gi, left := 0, 0
		for x := 0; x < w; x++ {
			px := 2*x + 1
			boundary := false
			for gi < len(groups) {
				g := groups[gi]
				cmp := g.xnum - px*g.den
				if cmp < 0 {
					left += g.delta
					gi++
				} else if cmp == 0 {
					boundary = true
					break
				} else {
					break
				}
			}
			if boundary {
				grid[y][x] = true
			} else {
				grid[y][x] = (total - left) != 0
			}
		}
	}
	return grid
}

func sortEvents(ev []scanEvent) {
	// insertion sort is fine for the small per-row event counts; use sort
	// package via a simple comparator to avoid an extra import cycle.
	for i := 1; i < len(ev); i++ {
		for j := i; j > 0 && ev[j-1].xnum*ev[j].den > ev[j].xnum*ev[j-1].den; j-- {
			ev[j-1], ev[j] = ev[j], ev[j-1]
		}
	}
}

// fillAt reports whether one pixel center is ink under the path.  It is used
// for the small set of circled/neighbour pixels; flip accounting uses fillGrid.
func fillAt(loops [][]Point, cx, cy int) bool {
	p := c2(cx, cy)
	winding := 0
	for _, ring := range loops {
		n := len(ring)
		for i := 0; i < n; i++ {
			a := d2(ring[i])
			b := d2(ring[(i+1)%n])
			if onSeg2(p, a, b) {
				return true
			}
			if a.Y <= p.Y {
				if b.Y > p.Y && cross2(a, b, p) > 0 {
					winding++
				}
			} else {
				if b.Y <= p.Y && cross2(a, b, p) < 0 {
					winding--
				}
			}
		}
	}
	return winding != 0
}
