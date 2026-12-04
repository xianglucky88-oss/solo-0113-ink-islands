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

可上传 PNG、JPEG 或 WebP。浏览器将透明背景合成到白底并转换为灰度；宽、高须在 3 到 160 像素之间。
