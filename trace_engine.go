package main

func convert(in Input) (Tracing, error) {
	m := mask(in)
	c := components(m)
	t := Tracing{W: len(m[0]), H: len(m)}
	for _, component := range c {
		n := len(component.Cells)
		t.Foreground += n
		if n < in.MinArea {
			t.Discarded++
			continue
		}
		s, e := describe(component, in.Simplify)
		if e != nil {
			return Tracing{}, e
		}
		t.Islands = append(t.Islands, s)
		t.Kept += n
	}
	return t, nil
}
