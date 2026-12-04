package main

func simplify(points []Point) []Point {
	out := make([]Point, 0, len(points))
	n := len(points)
	for i, p := range points {
		a, b := sub(p, points[(i+n-1)%n]), sub(points[(i+1)%n], p)
		cross := a.X*b.Y - a.Y*b.X
		dot := a.X*b.X + a.Y*b.Y
		if cross != 0 || dot <= 0 {
			out = append(out, p)
		}
	}
	return out
}
