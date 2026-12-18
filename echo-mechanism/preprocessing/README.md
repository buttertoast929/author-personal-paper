# 北秋漂流本预处理脚本（Echo Mechanism 复制件）

本目录保存用户在本地提供的 `预处理扫描文档.py` 的只读审查副本。它不是 Echo Mechanism
导入模块的运行时依赖：档案导入只读取已经生成的 `manifest.json` 与预处理输出文件。

## 本轮最小兼容性修补

原脚本的功能与整体结构保留；仅修补以下与 OpenCV/NumPy 版本有关的兼容点：

1. `cv2.findContours` 返回值兼容 OpenCV 3 的三返回值和 OpenCV 4/5 的两返回值。
2. `cv2.findNonZero` 前把布尔阈值掩码显式转成单通道 `uint8`，不依赖不同版本对 bool 的隐式转换。
3. `cv2.HoughLinesP` 输出显式兼容 `(N, 1, 4)` 与 OpenCV 5 实测的 `(N, 4)` 两种形状；空结果或异常形状有明确处理。
4. 读取/保存仍沿用 `np.fromfile + cv2.imdecode`、`cv2.imencode + ndarray.tofile`，支持中文/空格路径，不依赖
   在部分 Windows 安装下对中文路径不可靠的 `cv2.imread/imwrite`。

本机实测环境：Python 3.11.3、OpenCV 5.0.0.93、NumPy 2.4.6。版本号固定在
`requirements.txt`；CI 使用同版本的官方 `opencv-python-headless` 轮子运行同一测试。

## 运行方式（Windows）

在 `echo-mechanism` 目录，用已经安装 OpenCV 与 NumPy 的 Python：

```powershell
py -3 .\preprocessing\预处理扫描文档.py "虚构原图目录" "预处理输出目录"
```

脚本不会覆盖原图；`pages/`、`regions/` 与 `manifest.json` 都写到输出目录。真实扫描与 OCR 内容只留本地，
不要复制到 Git 或提交到 Issue。

## 兼容性测试（只用虚构图片）

需要上述依赖（或 CI 中安装的 headless 同版本）：

```powershell
py -3 -m unittest discover -s .\preprocessing\tests -v
```

测试在系统临时目录创建虚构的白色页面、黑色边、倾斜线条和文本，不读取任何真实扫描图片或真实 OCR 文本。
