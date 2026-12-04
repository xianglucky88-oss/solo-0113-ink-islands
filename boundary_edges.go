package main

func edges(c Component) []Edge {
	set := map[Point]bool{}
	for _, p := range c.Cells {
		set[p] = true
	}
	out := []Edge{}
	for _, p := range c.Cells {
		x, y := p.X, p.Y
		a, b, d, e := p, Point{x + 1, y}, Point{x + 1, y + 1}, Point{x, y + 1}
		for i, n := range []Point{{0, -1}, {1, 0}, {0, 1}, {-1, 0}} {
			if !set[add(p, n)] {
				out = append(out, []Edge{{a, b}, {b, d}, {d, e}, {e, a}}[i])
			}
		}
	}
	return out
}
