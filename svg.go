package main

import (
	"fmt"
	"html"
	"strings"
)

type drawing struct {
	b    strings.Builder
	w, h int
}

func picture(w, h int) *drawing {
	d := &drawing{w: w, h: h}
	fmt.Fprintf(&d.b, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">`, w, h, w, h)
	return d
}
func (d *drawing) rect(x, y, w, h float64, fill string) {
	fmt.Fprintf(&d.b, `<rect x="%.3f" y="%.3f" width="%.3f" height="%.3f" fill="%s"/>`, x, y, w, h, html.EscapeString(fill))
}
func (d *drawing) line(x1, y1, x2, y2 float64, c string, width float64) {
	fmt.Fprintf(&d.b, `<line x1="%.3f" y1="%.3f" x2="%.3f" y2="%.3f" stroke="%s" stroke-width="%.2f"/>`, x1, y1, x2, y2, html.EscapeString(c), width)
}
func (d *drawing) path(data, fill, stroke string, width float64) {
	fmt.Fprintf(&d.b, `<path d="%s" fill="%s" stroke="%s" stroke-width="%.2f" fill-rule="evenodd"/>`, html.EscapeString(data), html.EscapeString(fill), html.EscapeString(stroke), width)
}
func (d *drawing) text(x, y float64, text, c string) {
	fmt.Fprintf(&d.b, `<text x="%.3f" y="%.3f" font-family="sans-serif" font-size="12" fill="%s">%s</text>`, x, y, html.EscapeString(c), html.EscapeString(text))
}
func (d *drawing) done() string { return d.b.String() + "</svg>" }
