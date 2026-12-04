package main

import "math"

func signedArea(p []Point) float64 {
	s := 0
	for i, a := range p {
		b := p[(i+1)%len(p)]
		s += a.X*b.Y - a.Y*b.X
	}
	return float64(s) / 2
}
func perimeter(p []Point) float64 {
	s := 0.0
	for i, a := range p {
		b := p[(i+1)%len(p)]
		s += math.Hypot(float64(a.X-b.X), float64(a.Y-b.Y))
	}
	return s
}
