# 墨岛描摹台

美术制作者导入黑白或灰阶线稿，通过阈值与连通域获取组件，沿格点边界构建轮廓，按有向面积、嵌套和拓扑校验输出可编辑 SVG。

## 运行

需要 Go 1.22 或更高版本，Linux 或 macOS 均可构建。不需要外部包。

```sh
mkdir -p build
go build -o build/ink-islands .
./build/ink-islands -check
./build/ink-islands -addr 127.0.0.1:8080
```
打开浏览器 http://127.0.0.1:8080 。编辑输入，计算校样并下载产物；载入样例可恢复原始输入。工作流检查使用内置样例和真实 HTTP 处理函数。单元测试建设暂缓。

## 约束短路径规划（墨岛精简验收）

在原「阈值→四邻域组件→格点边界→有向环追踪→仅压平共线」工作流之上，
新增 `POST /api/plan`：输入灰度格与每个指定墨岛的圈定外转角 `anchors`、
圈定白孔像素组 `holeGroups`、每岛 `maxVertices`（成品顶点上限）与 `maxFlips`
（黑↔白像素中心总数上限），只允许删除压平轮廓上的点、保留点按原序连接，
按成品 `fill-rule="nonzero"` 与「中心恰在边上算落墨」做精确判定，
穷举求「同色格最多、打平点更少」的合格路径，并校验孔环归属/分离、
环间不新增相交相切、不覆盖邻岛黑格。

- `GET /api/plan-demo`：返回题目验收夹具（两个相距一格、斜阶梯外边+小孔的墨岛及圈注/预算）。
- `GET /api/plan-acceptance`：运行完整确定性套件——S1 最优方案、
  「单点合格组合越界」预算陷阱、「组合关闭同一小孔」拓扑陷阱、
  无法交稿组 G3/G3b 及「只去顶点上限 / 只去像素误差上限」两种放宽结论；
  `./build/workbench -check` 会执行同一套件（37 条断言）与新端点 HTTP 冒烟。
- 浏览器首页底部「约束短路径方案」面板可查看结论并下载 `ink-islands-plan.svg`。
- 独立 Python 参考/回查工具在 `tools/`：`inklab.py`（参考求解）、
  `audit_svg.py`（回查实际下载的 SVG）、`crosscheck.py`（Go↔Python 对照）、
  `opt.py`（场景与放宽分析）。完整结论见 `DELIVERY_REPORT.md`，证据在 `deliverables/`。

可上传 PNG、JPEG 或 WebP。浏览器将透明背景合成到白底并转换为灰度；宽、高须在 3 到 160 像素之间。
