# R4-OCR-1A · Windows 本地 OCR 安装与配置教程

日期：2026-12-20。适用：`echo-mechanism` Windows x64 本地开发/体验环境；不要在生产数据库上直接试装。

> **补充任务更新**：本地传统 RapidOCR 的安装保留；本地视觉模型（推荐 Ollama + `qwen3-vl:4b-instruct-q4_K_M`，尚未下载/安装）及 Qwen `qwen3-vl-plus` 的配置见 [模型选择与部署](R4-OCR-模型选择与部署.md) 与 [硬件适配报告](R4-OCR-硬件适配报告.md)。下方原始默认模型已由补充文档更新。

## 1. 本机资源实测（只读检查）

| 项目 | 实测 |
| --- | --- |
| 操作系统 | Windows 11 家庭中文版，版本 10.0.26300 |
| CPU | Intel Core Ultra 9 290HX Plus，24 逻辑处理器 |
| 内存 | 约 31.4 GB（检查时空闲约 16 GB） |
| GPU | NVIDIA GeForce RTX 5060 Laptop GPU，约 8 GB 显存；另有 Intel 核显/虚拟显示 |
| 磁盘 | C 盘约 161 GB 空闲 |
| Python | 系统 Python 3.11.3（64-bit）；已有 Echo 后端 `.venv` |
| 原本地 OCR | 未找到 Tesseract、PaddleOCR、EasyOCR、RapidOCR 等可执行程序 |

选择：**RapidOCR 3.10.1 + onnxruntime 1.32.0（CPU，wheel 内置 PP-OCRv6 small 检测/识别/方向分类模型）**。放独立 `backend\.ocr-venv`，不要装进 Echo 后端 `.venv`，不改系统 PATH，不下载 GPU 专用几 GB 框架。

实际安装的干净 OCR venv 约 **319 MB**；下载 wheel 约 150–300 MB（取决于缓存/版本）。模型总计约 30.4 MiB：`PP-OCRv6_det_small.onnx` 9.5 MiB、`PP-OCRv6_rec_small.onnx` 20.3 MiB、`ch_ppocr_mobile_v2.0_cls_mobile.onnx` 0.6 MiB；CPU 推理，建议空闲内存 ≥ 1 GB。未发现需要 GPU。**不保证通用 OCR 对中文手写有可接受质量**：本次仅用完全虚构印刷体图做了真实精度验证，手写待所有者提供虚构手写样本。

## 2. 一键安装（推荐）

在 `echo-mechanism` 项目根目录打开 Windows Terminal/PowerShell/cmd：

```bat
scripts\check_ocr_environment.bat --no-pause
scripts\setup_ocr_windows.bat
```

第一次安装运行第二个脚本；它需要系统已有可用的 Python 3.11（现有 `_detect_python.bat` 会先用 `py -3`，再用 PATH 的 `python`，不修改系统级 PATH）。步骤：

1. 创建独立 `backend\.ocr-venv`（不是 `backend\.venv`，不是系统 Python 全局安装）；
2. 安装固定 `rapidocr==3.10.1`、`onnxruntime==1.32.0` 及它们声明的依赖；
3. 运行 `check_ocr_environment.py`，确认导入、版本、模型文件、外部开关状态。

若 PyPI 下载慢，可以只给本脚本临时指定镜像（不会改全局 pip 配置）：

```powershell
$env:ECHO_OCR_PIP_INDEX_URL = "https://pypi.tuna.tsinghua.edu.cn/simple"
scripts\setup_ocr_windows.bat
```

安装完成后再运行检查：

```bat
scripts\check_ocr_environment.bat --no-pause
```

预期看到：`rapidocr=3.10.1`、`onnxruntime=1.32.0`、`providers=...CPUExecutionProvider`、三个内置 `.onnx` 模型、`外部 OCR 开关 ECHO_OCR_ENABLE_EXTERNAL： false`、Qwen/GLM Key“未设置”，退出码 0。此检查**不读取真实档案、不调用任何 API、不显示任何 Key 值**。

## 3. 不使用批处理时的等价步骤（排错）

先确认 Python 3.11 可用：

```powershell
py -3 --version
```

在 `echo-mechanism` 根目录（PowerShell）：

```powershell
$ocrVenv = ".\backend\.ocr-venv"
py -3 -m venv $ocrVenv
& "$ocrVenv\Scripts\python.exe" -m pip install rapidocr==3.10.1 onnxruntime==1.32.0
& "$ocrVenv\Scripts\python.exe" -m pip check
& "$ocrVenv\Scripts\python.exe" scripts\check_ocr_environment.py
```

兼容中文/含空格路径：批处理和 Python 脚本均用完整引号路径/`pathlib`；不要手动改路径为未加引号的命令字符串。不要删除或覆盖已有 `backend\.venv`；不要执行 `pip install` 到系统 Python 替代独立环境。

## 4. 配置项

全部是**后端环境变量**，可写进项目根目录 `.env`（已被 gitignore，模板见 `.env.example`）。不要把任何真实 Key 写进前端、Git、数据库记录或普通日志。

```dotenv
# 默认：本地可用、外部关闭
ECHO_OCR_LOCAL_PYTHON=
ECHO_OCR_LOCAL_TIMEOUT_SECONDS=180
ECHO_OCR_ENABLE_MOCK=false
ECHO_OCR_ENABLE_EXTERNAL=false
ECHO_OCR_REMOTE_TIMEOUT_SECONDS=120

# 只有后续明确配置/授权后才填写外部 Provider（本教程不要求填写）
ECHO_OCR_QWEN_API_KEY=
ECHO_OCR_QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
ECHO_OCR_QWEN_MODEL=qwen3-vl-plus
ECHO_OCR_GLM_API_KEY=
ECHO_OCR_GLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions
ECHO_OCR_GLM_MODEL=glm-4.6v
```

- `ECHO_OCR_LOCAL_PYTHON` 仅在管理员服务器上可选覆盖；默认会自动找 `backend\.ocr-venv\Scripts\python.exe`。**网页 API 永远不接受任意程序路径或命令**，worker 脚本路径是代码内固定的。
- 本地超时 5–900 秒；外部超时 5–600 秒。
- 默认模型 ID 是我在 2026-12-20 查阅官方文档后设置的默认值，可被环境变量覆盖；详见架构文档的官方引用。不要凭记忆改模型名，使用前以官方最新文档为准。
- 修改 `.env` 后需重启当前 Echo 后端进程；`scripts\start_windows.bat` 的现有流程会读取 `.env`。
- 默认 `ECHO_OCR_ENABLE_EXTERNAL=false`，即使误填了 Key 也不会把外部 Provider 标为可用；`ECHO_OCR_ENABLE_MOCK` 只能用于测试，绝不能作为真实验收引擎。

管理员可在登录后访问 `GET /api/v1/admin/archive/ocr/providers` 查看只含非秘密信息的状态（模型、版本、reason、是否可用）；UI 的“识别引擎”下拉框只允许选可用 Provider。

## 5. 启动/重启与验证

1. 确认当前运行的是**包含 R4-OCR-1A 的新代码**进程；旧的 R3 演示后端进程不会自动热更新为本分支代码。未经所有者确认不要中断正在使用的旧演示服务；可在独立端口/独立临时数据库验证，合并后再按既有启动步骤重启。
2. 运行 `scripts\check_ocr_environment.bat --no-pause` 应退出 0。
3. 打开一条**独立虚构档案**页面的管理员人工校对工作台：引擎下拉应出现本地 OCR，状态显示“本地 CPU 推理……不会离开本机”；点击“识别本页”后查看 OCR 区与历史。
4. 终端如需直接跑固定 worker（只读验证，不需要写库）：

```powershell
$img = "<完全虚构的本地测试图片路径>"
& .\backend\.ocr-venv\Scripts\python.exe .\backend\app\services\ocr\local_worker.py --image $img
```

真实运行结果与已知差异见 `R4-OCR-单页识别验收报告.md`。不要在命令行测试中传入真实私人扫描的路径给会被展示/记录的日志；真实10页未经所有者明确确认本轮不执行识别。

## 6. 常见问题

| 现象 | 处理 |
| --- | --- |
| UI 显示“未安装独立本地 OCR 环境” | 在 `echo-mechanism` 根运行 `scripts\setup_ocr_windows.bat`；确认路径是 `backend\.ocr-venv\Scripts\python.exe` |
| 安装下载超时/很慢 | 设置会话级 `ECHO_OCR_PIP_INDEX_URL` 为可用 PyPI 镜像后重试；不要动系统级 pip 配置 |
| `rapidocr` 导入失败/模型文件缺失 | 删除并重建**仅** `backend\.ocr-venv`（本项目自己创建的环境）后重跑 setup；不要删数据/其他 `.venv` |
| 外部 Provider 一直是“未配置” | 这是默认安全状态：需管理员在服务端设置 `ECHO_OCR_ENABLE_EXTERNAL=true`、对应 API Key/端点/模型；且还要通过档案 external_ai 授权和请求确认 |
| 识别成功但文本为空 | 表示引擎返回空文本（例如图片没有可识别文字）；真实引擎结果按空保存，不伪造文字；看原图/尝试正确来源 |
| 识别超时/失败 | 识别历史保留 `timeout`/`failed` 与脱敏错误；旧 OCR/人工校对仍可见；检查环境/网络后用户可再次显式点击，不会自动循环重试扣费 |
| 手写识别不准 | 通用 OCR 对手写有局限；本轮尚未做手写准确率验收。可后续用虚构手写样本评估外部视觉模型，但这需要另外授权、配置和费用确认，不能以 Mock 或印刷体结果替代 |

## 7. 磁盘/隐私/卸载

- 独立 `backend\.ocr-venv` 已被 `.gitignore` 忽略，不提交 GitHub，不进入 R2 数据库备份（运行环境本身可重装；OCR 结果在 DB 中随现有备份保存）。
- 卸载/重建：停止使用该 OCR 的服务后，只删除经核实的 `backend\.ocr-venv`，不影响用户数据或其他 venv；再次运行 setup 可重建。
- 本地 OCR 不调用网络 API；但它是自动文字识别，**不等于已获外部 AI 处理授权**。没有配置外部 Key、没有 `ECHO_OCR_ENABLE_EXTERNAL=true`、没有通过 `external_ai` 检查，任何图片都不会发送到 Qwen/GLM Provider。
