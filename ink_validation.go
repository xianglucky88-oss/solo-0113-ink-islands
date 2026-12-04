package main

import "fmt"

func validate(in Input) error {
	h := len(in.Pixels)
	if h < 3 || h > 160 {
		return fmt.Errorf("height must be 3..160")
	}
	w := len(in.Pixels[0])
	if w < 3 || w > 160 || in.Threshold < 0 || in.Threshold > 255 || in.MinArea < 1 || in.MinArea > w*h {
		return fmt.Errorf("invalid width or threshold or area")
	}
	for _, r := range in.Pixels {
		if len(r) != w {
			return fmt.Errorf("ragged row")
		}
		for _, v := range r {
			if v < 0 || v > 255 {
				return fmt.Errorf("gray value outside 0..255")
			}
		}
	}
	return nil
}
