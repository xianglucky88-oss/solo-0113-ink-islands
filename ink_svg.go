package main

import (
	"fmt"
	"strings"
)

func vectorPath(s Island, x, y, scale float64) string {
	var b strings.Builder
	for _, l := range s.Loops {
		for i, p := range l.Points {
			op := "L"
			if i == 0 {
				op = "M"
			}
			fmt.Fprintf(&b, "%s%.4f %.4f ", op, x+float64(p.X)*scale, y+float64(p.Y)*scale)
		}
		b.WriteString("Z ")
	}
	return b.String()
}
func export(t Tracing) string {
	var b strings.Builder
	fmt.Fprintf(&b, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">`, t.W, t.H)
	for _, s := range t.Islands {
		fmt.Fprintf(&b, `<path id="island-%d" d="%s" fill="#222" fill-rule="nonzero"/>`, s.ID, vectorPath(s, 0, 0, 1))
	}
	b.WriteString("</svg>")
	return b.String()
}
