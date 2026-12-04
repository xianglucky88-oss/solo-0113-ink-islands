package main

import (
	"fmt"
	"math"
)

func visualize(in Input, t Tracing) string {
	d := picture(720, 360)
	d.rect(0, 0, 720, 360, "#f7f2e5")
	scale := math.Min(320/float64(t.W), 285/float64(t.H))
	d.text(20, 26, "输入像素", "#32312e")
	d.text(370, 26, "可编辑墨迹组件", "#32312e")
	for y, row := range in.Pixels {
		for x, v := range row {
			c := fmt.Sprintf("#%02x%02x%02x", v, v, v)
			d.rect(20+float64(x)*scale, 45+float64(y)*scale, scale+.02, scale+.02, c)
		}
	}
	colors := []string{"#39755a", "#815b40", "#476c91", "#947a3c"}
	for i, s := range t.Islands {
		d.path(vectorPath(s, 370, 45, scale), colors[i%len(colors)], "#32312e", .45)
	}
	d.text(20, 345, "保留组件按独立路径着色", "#32312e")
	return d.done()
}
