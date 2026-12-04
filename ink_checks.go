package main

import "fmt"

func domainChecks() error {
	in := demo()
	t, e := convert(in)
	if e != nil || len(t.Islands) != 2 || t.Discarded != 1 || t.Islands[0].Holes != 1 {
		return fmt.Errorf("trace topology: %v %v", t, e)
	}
	old := t.Islands[0].Vertices
	in.Simplify = false
	t, e = convert(in)
	if e != nil || t.Islands[0].Vertices <= old || t.Islands[0].Area != float64(t.Islands[0].PixelArea) {
		return fmt.Errorf("simplification conservation")
	}
	m := [][]bool{{true, false}, {false, true}}
	if len(components(m)) != 2 {
		return fmt.Errorf("4-connectivity")
	}
	return nil
}
