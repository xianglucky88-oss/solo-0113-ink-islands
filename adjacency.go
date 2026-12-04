package main

var neighbors = []Point{{1, 0}, {0, 1}, {-1, 0}, {0, -1}}

func add(a, b Point) Point          { return Point{a.X + b.X, a.Y + b.Y} }
func sub(a, b Point) Point          { return Point{a.X - b.X, a.Y - b.Y} }
func inside(p Point, w, h int) bool { return p.X >= 0 && p.X < w && p.Y >= 0 && p.Y < h }
