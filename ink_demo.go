package main

func demo() Input {
	w, h := 34, 24
	in := Input{Pixels: make([][]int, h), Threshold: 100, MinArea: 3, Simplify: true}
	for y := 0; y < h; y++ {
		in.Pixels[y] = make([]int, w)
		for x := 0; x < w; x++ {
			ink := (x >= 3 && x <= 14 && y >= 4 && y <= 19 && !(x >= 6 && x <= 11 && y >= 7 && y <= 16)) || (x >= 19 && x <= 28 && y >= 4 && y <= 18 && (x >= 26 || y <= 6 || y >= 15)) || (x == 31 && y == 21)
			v := 235
			if ink {
				v = 20
			}
			in.Pixels[y][x] = v
		}
	}
	return in
}
