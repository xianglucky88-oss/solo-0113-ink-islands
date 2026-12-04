package main

import (
	"fmt"
	"math"
)

func describe(c Component, doSimplify bool) (Island, error) {
	paths, e := trace(edges(c))
	if e != nil {
		return Island{}, e
	}
	s := Island{ID: c.ID, PixelArea: len(c.Cells), Bounds: c.Box}
	for _, p := range paths {
		if doSimplify {
			p = simplify(p)
		}
		a := signedArea(p)
		if a < 0 {
			s.Holes++
		}
		s.Area += a
		s.Perimeter += perimeter(p)
		s.Vertices += len(p)
		s.Loops = append(s.Loops, Loop{p, a})
	}
	if math.Abs(s.Area-float64(s.PixelArea)) > 1e-8 {
		return Island{}, fmt.Errorf("component %d has incompatible vector area", c.ID)
	}
	return s, nil
}
