package main

func cellsBounds(cells []Point) Box {
	b := Box{cells[0], cells[0]}
	for _, p := range cells {
		b.Min.X = min(b.Min.X, p.X)
		b.Min.Y = min(b.Min.Y, p.Y)
		b.Max.X = max(b.Max.X, p.X+1)
		b.Max.Y = max(b.Max.Y, p.Y+1)
	}
	return b
}
