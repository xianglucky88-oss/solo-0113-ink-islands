package main

import "fmt"

func report(in Input, t Tracing) Result {
	holes, vertices := 0, 0
	for _, s := range t.Islands {
		holes += s.Holes
		vertices += s.Vertices
	}
	o := Result{Metrics: []Metric{{"墨迹像素", fmt.Sprint(t.Foreground)}, {"矢量面积", fmt.Sprint(t.Kept)}, {"保留组件", fmt.Sprint(len(t.Islands))}, {"过滤组件", fmt.Sprint(t.Discarded)}, {"孔洞数", fmt.Sprint(holes)}, {"路径顶点", fmt.Sprint(vertices)}}, Columns: []string{"组件", "像素面积", "有向面积", "周长", "孔洞", "顶点"}, Rows: make([][]string, 0, len(t.Islands)), Preview: visualize(in, t)}
	for _, s := range t.Islands {
		o.Rows = append(o.Rows, []string{fmt.Sprint(s.ID), fmt.Sprint(s.PixelArea), num(s.Area), num(s.Perimeter), fmt.Sprint(s.Holes), fmt.Sprint(s.Vertices)})
	}
	o.Artifacts = []Artifact{artifact("ink-islands.svg", "image/svg+xml", []byte(export(t))), jsonArtifact("trace-evidence.json", t)}
	return o
}
