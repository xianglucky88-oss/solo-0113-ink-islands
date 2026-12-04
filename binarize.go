package main

func mask(in Input) [][]bool {
	out := make([][]bool, len(in.Pixels))
	for y, row := range in.Pixels {
		out[y] = make([]bool, len(row))
		for x, v := range row {
			if in.Invert {
				v = 255 - v
			}
			out[y][x] = v <= in.Threshold
		}
	}
	return out
}
