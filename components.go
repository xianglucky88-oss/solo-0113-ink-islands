package main

func components(m [][]bool) []Component {
	w, h := len(m[0]), len(m)
	seen := make(map[Point]bool)
	out := []Component{}
	for y := 0; y < h; y++ {
		for x := 0; x < w; x++ {
			p := Point{x, y}
			if !m[y][x] || seen[p] {
				continue
			}
			q := []Point{p}
			seen[p] = true
			for i := 0; i < len(q); i++ {
				for _, v := range neighbors {
					n := add(q[i], v)
					if inside(n, w, h) && m[n.Y][n.X] && !seen[n] {
						seen[n] = true
						q = append(q, n)
					}
				}
			}
			out = append(out, Component{len(out) + 1, q, cellsBounds(q)})
		}
	}
	return out
}
