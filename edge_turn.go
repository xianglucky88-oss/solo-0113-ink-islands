package main

func turnPriority(previous, next Edge) int {
	v, w := sub(previous.B, previous.A), sub(next.B, next.A)
	cross := v.X*w.Y - v.Y*w.X
	dot := v.X*w.X + v.Y*w.Y
	if cross > 0 {
		return 0
	}
	if dot > 0 {
		return 1
	}
	if cross < 0 {
		return 2
	}
	return 3
}
