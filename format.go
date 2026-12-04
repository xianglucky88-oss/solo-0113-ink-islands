package main

import (
	"fmt"
	"math"
)

func num(x float64) string            { return fmt.Sprintf("%.4f", x) }
func finite(x float64) bool           { return !math.IsNaN(x) && !math.IsInf(x, 0) }
func clamp(x, lo, hi float64) float64 { return math.Max(lo, math.Min(hi, x)) }
