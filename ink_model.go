package main

const productName = "墨岛描摹台"
const productDescription = "将灰度线稿提取为可继续编辑的墨迹路径。以组件、断边连接、有向轮廓和像素面积核验导出的矢量几何。"

var fieldLabels = map[string]string{"pixels": "灰度线稿（0..255 二维格）", "threshold": "墨迹阈值（含边界）", "minArea": "最小保留像素面积", "invert": "反相（亮色视为墨迹）", "simplify": "合并共线边"}

type Point struct{ X, Y int }
type Edge struct{ A, B Point }
type Input struct {
	Pixels    [][]int `json:"pixels"`
	Threshold int     `json:"threshold"`
	MinArea   int     `json:"minArea"`
	Invert    bool    `json:"invert"`
	Simplify  bool    `json:"simplify"`
}
type Component struct {
	ID    int
	Cells []Point
	Box   Box
}
type Box struct{ Min, Max Point }
type Loop struct {
	Points []Point
	Area   float64
}
type Island struct {
	ID, PixelArea   int
	Bounds          Box
	Loops           []Loop
	Vertices, Holes int
	Perimeter, Area float64
}
type Tracing struct {
	W, H, Foreground, Kept int
	Islands                []Island
	Discarded              int
}
