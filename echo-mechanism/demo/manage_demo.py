"""《未寄出的四季》Alpha 独立体验环境管理器（Windows 初学者友好）。"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .fictional_book import ADMIN_ACCOUNT, BOOK_TITLE, PARTICIPANTS

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
RUNTIME = ROOT / "demo" / "runtime"
FIXTURE = RUNTIME / "fixtures" / BOOK_TITLE
ACCOUNTS = RUNTIME / "accounts.json"
ACCOUNTS_TEXT = RUNTIME / "演示账号-请勿提交.txt"
PATHS_TEXT = RUNTIME / "体验路径-请勿提交.txt"
STATE = RUNTIME / "state.json"
BACKEND_PYTHON = BACKEND / ".venv" / "Scripts" / "python.exe"
VITE_JS = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"

MODES: dict[str, dict[str, Any]] = {
    "a": {
        "dir": "a",
        "label": "模式 A · 从零体验",
        "title": "未寄出的四季 · 模式 A 从零体验（只含虚构样本与模拟OCR）",
        "web_port": 5181,
        "api_port": 8101,
        "cookie": "echo_wjds_a",
    },
    "b": {
        "dir": "b",
        "label": "模式 B · 完整体验",
        "title": "未寄出的四季 · 模式 B 完整体验（预置正式流程数据）",
        "web_port": 5182,
        "api_port": 8102,
        "cookie": "echo_wjds_b",
    },
}


def _mode_dir(mode: str) -> Path:
    return RUNTIME / MODES[mode]["dir"]


def _say(text: str = "") -> None:
    print(text, flush=True)


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def _find_pil_command() -> list[str] | None:
    candidates: list[list[str]] = []
    if os.environ.get("ECHO_PIL_PYTHON"):
        candidates.append([os.environ["ECHO_PIL_PYTHON"]])
    candidates.append([sys.executable])
    python = shutil.which("python")
    if python:
        candidates.append([python])
    py = shutil.which("py")
    if py:
        candidates.append([py, "-3"])
    for command in candidates:
        try:
            result = subprocess.run(
                [*command, "-c", "import PIL; print(PIL.__version__)"],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if result.returncode == 0:
                return command
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


def _require_installed() -> None:
    if not BACKEND_PYTHON.exists():
        raise RuntimeError(
            "找不到 backend/.venv。请先按 README 运行 scripts\\setup_windows.bat 完成安装。"
        )
    if not VITE_JS.exists():
        raise RuntimeError(
            "找不到 frontend/node_modules。请先运行 scripts\\setup_windows.bat 或 npm ci 完成安装。"
        )
    if (
        not shutil.which("node")
        and not Path(r"C:\Program Files\nodejs\node.exe").exists()
    ):
        raise RuntimeError(
            "找不到 Node.js。请按 README 安装 Node 26，然后重新运行创建环境。"
        )


def _node_exe() -> str:
    return shutil.which("node") or r"C:\Program Files\nodejs\node.exe"


def _generate_accounts() -> dict[str, Any]:
    if ACCOUNTS.exists():
        document = _read_json(ACCOUNTS)
        if (
            document
            and document.get("password")
            and len(document.get("accounts", [])) == 13
        ):
            return document
    password = "Wjds-" + secrets.token_urlsafe(12) + "9!"
    accounts = []
    for entry in (ADMIN_ACCOUNT, *PARTICIPANTS):
        accounts.append(
            {
                **entry,
                "password": password,
                "role": "admin" if entry["key"] == "admin" else "user",
            }
        )
    document = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "password": password,
        "notice": "只适用于 echo-mechanism/demo/runtime 内的全虚构演示数据库，不是正式服务凭据；不要提交到 Git。",
        "accounts": accounts,
    }
    _write_json(ACCOUNTS, document)
    lines = [
        "《未寄出的四季》全虚构 Alpha 体验环境 · 演示账号",
        "=" * 56,
        "所有人物、邮箱、帖子、日期均为虚构。此文件只在本机 demo/runtime，已被 .gitignore 忽略，请勿提交或对外分享。",
        f"统一本地演示密码：{password}",
        "",
        "模式 A（从零体验，只有模拟样本/账号）：http://127.0.0.1:5181",
        "模式 B（完整体验，预置完整虚构数据）：http://127.0.0.1:5182",
        "",
        "登录时填写下面的“邮箱”。当前模型只有 admin/user 两种角色；管理员由首注册 admin 承担，也兼任档案整理，无独立档案整理角色。",
        "",
    ]
    for account in accounts:
        lines += [
            f"【{account['label']}】",
            f"  显示名：{account['display_name']}",
            f"  登录邮箱：{account['email']}",
            f"  用户名：{account['username']}",
            "",
        ]
    ACCOUNTS_TEXT.write_text("\n".join(lines), encoding="utf-8")
    return document


def _generate_fixture() -> dict[str, Any]:
    if (FIXTURE / "manifest.json").exists() and (
        FIXTURE / "sample-summary.json"
    ).exists():
        return _read_json(FIXTURE / "sample-summary.json")
    command = _find_pil_command()
    if command is None:
        raise RuntimeError(
            "找不到可用的 Pillow 图像环境。请在本机 Python 3.11 安装 Pillow（py -3 -m pip install Pillow），或设置 ECHO_PIL_PYTHON。"
        )
    RUNTIME.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [*command, "-m", "demo.generate_fixture", "--output", str(FIXTURE)],
        cwd=str(ROOT),
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("生成《未寄出的四季》样本失败。")
    return _read_json(FIXTURE / "sample-summary.json")


def _write_paths_file(fixture: dict[str, Any]) -> None:
    PATHS_TEXT.write_text(
        "《未寄出的四季》从零体验 · 导入表单要填写的三条本机路径\n" + "=" * 62 + "\n"
        "在“档案批量导入”页面逐条复制粘贴（不要在路径两边加引号）：\n\n"
        f"清单 manifest 路径：\n{fixture['manifest_path']}\n\n"
        f"预处理输出目录：\n{fixture['output_dir']}\n\n"
        f"模拟 OCR 目录：\n{fixture['ocr_data_dir']}\n\n"
        "说明：这是完全虚构的模拟 OCR 与模拟纸张，不是真实北秋资料或真实 OCR。\n"
        "只读预览应显示：清单 24 页、可新增 24、重复 0、失败/冲突 0。\n"
        "校对参考答案（可选，只供老师/验收者核对 24 处模拟错误）：\n"
        f"{FIXTURE / '校对参考-全虚构.json'}\n",
        encoding="utf-8",
    )


def _config_values(mode: str) -> dict[str, str]:
    info = MODES[mode]
    mode_dir = _mode_dir(mode)
    database = mode_dir / "data" / "echo-mechanism.db"
    storage = mode_dir / "data" / "archive_files"
    database_url = "sqlite:///" + database.as_posix()
    return {
        "ECHO_ENVIRONMENT": "development",
        "ECHO_APP_NAME": f"回声机制 · {info['title']}",
        "ECHO_DATABASE_URL": database_url,
        "ECHO_ARCHIVE_STORAGE_DIR": str(storage),
        "ECHO_SESSION_COOKIE_NAME": info["cookie"],
        "ECHO_COOKIE_SECURE": "false",
        "ECHO_DEMO_MODE": mode.upper(),
        "ECHO_DEMO_WEB_PORT": str(info["web_port"]),
        "ECHO_DEMO_API_PORT": str(info["api_port"]),
    }


def _write_config(mode: str) -> Path:
    mode_dir = _mode_dir(mode)
    (mode_dir / "data" / "archive_files").mkdir(parents=True, exist_ok=True)
    (mode_dir / "logs").mkdir(parents=True, exist_ok=True)
    config = mode_dir / "demo.env"
    values = _config_values(mode)
    config.write_text(
        "# 《未寄出的四季》独立演示配置。只允许 demo/runtime 下的独立数据库和附件目录。\n"
        + "\n".join(f"{key}={value}" for key, value in values.items())
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return config


def _launch_env(mode: str) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("ECHO_")
    }
    env.update(_config_values(mode))
    env["PYTHONUTF8"] = "1"
    env["VITE_DEMO_LABEL"] = MODES[mode]["title"]
    return env


def _health(mode: str) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{MODES[mode]['api_port']}/api/v1/health", timeout=3
        ) as response:
            payload = json.load(response)
        return (
            response.status == 200
            and payload.get("status") == "ok"
            and payload.get("database", {}).get("schema_revision")
            == "0009_archive_origin_links"
        )
    except (OSError, ValueError):
        return False


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _wait_http(url: str, timeout: float = 70) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                if response.status == 200:
                    return True
        except (OSError, ValueError):
            time.sleep(0.4)
            continue
        time.sleep(0.4)
    return False


def _save_state(state: dict[str, Any]) -> None:
    _write_json(STATE, state)


def _load_state() -> dict[str, Any]:
    return _read_json(STATE, {}) or {}


def _process_cmdline(pid: int) -> str:
    powershell = shutil.which("powershell") or "powershell"
    try:
        result = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-Command",
                f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _stop_one(mode: str, state: dict[str, Any]) -> None:
    record = state.get(mode)
    if not record:
        return
    pids = [record.get("backend_pid"), record.get("frontend_pid")]
    taskkill = shutil.which("taskkill") or r"C:\Windows\System32\taskkill.exe"
    for role, pid in zip(("backend", "frontend"), pids):
        if not isinstance(pid, int):
            continue
        command = _process_cmdline(pid).lower()
        expected = "uvicorn" if role == "backend" else "vite"
        if command and expected not in command:
            _say(f"[保护] PID {pid} 看起来不是本次演示的 {role} 进程，未终止。")
            continue
        subprocess.run(
            [taskkill, "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    state.pop(mode, None)
    _save_state(state)


def _create_mode(
    mode: str, fixture: dict[str, Any], accounts: dict[str, Any], *, quiet: bool = False
) -> dict[str, Any]:
    mode_dir = _mode_dir(mode)
    summary_path = mode_dir / "seed-summary.json"
    if summary_path.exists() and (mode_dir / "demo.env").exists():
        if not quiet:
            _say(
                f"[已存在] {MODES[mode]['label']} 已有数据，不覆盖。需要恢复初始状态请使用重置。"
            )
        return _read_json(summary_path)
    _say(f"\n[创建] {MODES[mode]['label']} …")
    _write_config(mode)
    env = _launch_env(mode)
    _say("  → 迁移独立空数据库到 0009 …")
    migrated = subprocess.run(
        [str(BACKEND_PYTHON), "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND),
        env=env,
        check=False,
    )
    if migrated.returncode != 0:
        raise RuntimeError("演示数据库迁移失败；请查看上方信息。")
    _say(
        "  → 通过正式 API 注册虚构账号"
        + (
            "并创建完整流程数据"
            if mode == "b"
            else "（模式 A 只有账号与模拟样本，不预置业务数据）"
        )
        + " …"
    )
    seeded = subprocess.run(
        [
            str(BACKEND_PYTHON),
            "-m",
            "demo.seed_demo",
            "--mode",
            mode,
            "--fixture",
            str(FIXTURE),
            "--accounts",
            str(ACCOUNTS),
            "--summary",
            str(summary_path),
        ],
        cwd=str(ROOT),
        env=env,
        check=False,
    )
    if seeded.returncode != 0:
        raise RuntimeError("写入演示数据失败；请查看上方信息。")
    _say("  → 完成。")
    return _read_json(summary_path)


def command_create(args: argparse.Namespace) -> int:
    _require_installed()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    _say("=" * 62)
    _say(f"  《{BOOK_TITLE}》 Alpha 独立体验环境 · 创建/检查")
    _say("  全虚构资料 · 只使用独立演示数据库/附件目录 · 不触碰正式数据")
    _say("=" * 62)
    accounts = _generate_accounts()
    fixture = _generate_fixture()
    _write_paths_file(fixture)
    _say("[样本] 24 页 / 32 分区 / 24 处模拟 OCR 错误；模拟 OCR，非真实识别结果。")
    _say(f"[路径] {RUNTIME}")
    for mode in ("a", "b"):
        _create_mode(mode, fixture, accounts)
    _say("\n[完成] 两个独立演示环境已就绪。")
    _say(f"[账号] 本机账号说明（含密码，请勿提交）：{ACCOUNTS_TEXT}")
    _say("体验请双击：Demo-2-启动从零体验.bat 或 Demo-3-启动完整体验.bat")
    return 0


def _start(mode: str, *, open_browser: bool) -> int:
    _require_installed()
    info = MODES[mode]
    info_dir = _mode_dir(mode)
    if (
        not (info_dir / "seed-summary.json").exists()
        or not (info_dir / "demo.env").exists()
    ):
        _say("[未创建] 请先双击 Demo-1-创建体验环境.bat。")
        return 2
    state = _load_state()
    if _health(mode):
        _say(f"[已在运行] {info['label']}：http://127.0.0.1:{info['web_port']}")
        if open_browser:
            webbrowser.open(f"http://127.0.0.1:{info['web_port']}/")
        return 0
    if mode in state:
        _stop_one(mode, state)
    for port in (info["api_port"], info["web_port"]):
        if not _port_free(port):
            _say(f"[端口被占用] {port}。未关闭其他程序；请先停止占用该端口的程序。")
            return 1
    logs = info_dir / "logs"
    backend_log = open(logs / "backend.log", "wb")  # noqa: SIM115 - Popen needs an open handle
    frontend_log = open(logs / "frontend.log", "wb")  # noqa: SIM115 - Popen needs an open handle
    env = _launch_env(mode)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
    )
    backend_process = None
    frontend_process = None
    try:
        _say(f"[启动] {info['label']} 后端 127.0.0.1:{info['api_port']} …")
        backend_process = subprocess.Popen(
            [
                str(BACKEND_PYTHON),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(info["api_port"]),
            ],
            cwd=str(BACKEND),
            env=env,
            stdout=backend_log,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        if not _wait_http(f"http://127.0.0.1:{info['api_port']}/api/v1/health"):
            raise RuntimeError("后端未就绪。请查看 " + str(logs / "backend.log"))
        _say(f"[启动] {info['label']} 网页 127.0.0.1:{info['web_port']} …")
        frontend_process = subprocess.Popen(
            [
                _node_exe(),
                str(VITE_JS),
                "--host",
                "127.0.0.1",
                "--port",
                str(info["web_port"]),
                "--strictPort",
            ],
            cwd=str(FRONTEND),
            env=env,
            stdout=frontend_log,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        if not _wait_http(f"http://127.0.0.1:{info['web_port']}/"):
            raise RuntimeError("前端未就绪。请查看 " + str(logs / "frontend.log"))
    except Exception as error:  # noqa: BLE001 - 统一回滚启动失败并给初学者中文信息
        for process in (frontend_process, backend_process):
            if process is not None and process.poll() is None:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
        _say(f"[启动失败] {error}")
        return 1
    finally:
        backend_log.close()
        frontend_log.close()
    state[mode] = {
        "mode": mode,
        "label": info["label"],
        "backend_pid": backend_process.pid,
        "frontend_pid": frontend_process.pid,
        "api_url": f"http://127.0.0.1:{info['api_port']}",
        "web_url": f"http://127.0.0.1:{info['web_port']}",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_state(state)
    _say("=" * 62)
    _say(f"  [启动成功] {info['label']}")
    _say(f"  打开这个网页：http://127.0.0.1:{info['web_port']}")
    _say(f"  其他演示身份可在网页右上角退出后重新登录；账号密码见：{ACCOUNTS_TEXT}")
    _say("  停止：双击 Demo-4-停止演示.bat（只停止本工具记录的演示进程）。")
    _say("=" * 62)
    if open_browser:
        webbrowser.open(f"http://127.0.0.1:{info['web_port']}/")
    return 0


def command_start(args: argparse.Namespace) -> int:
    return _start(args.mode, open_browser=not args.no_browser)


def command_stop(_: argparse.Namespace) -> int:
    state = _load_state()
    for mode in ("a", "b"):
        if mode in state:
            _say(f"[停止] {MODES[mode]['label']} …")
            _stop_one(mode, state)
    _say("[已停止] 仅停止本管理器记录的演示进程；正式服务/其他程序不受影响。")
    return 0


def command_status(_: argparse.Namespace) -> int:
    for mode in ("a", "b"):
        info = MODES[mode]
        summary = _read_json(_mode_dir(mode) / "seed-summary.json")
        state_text = "运行中" if _health(mode) else "未运行"
        if summary:
            _say(
                f"{info['label']}：{state_text}  http://127.0.0.1:{info['web_port']}  数据页={summary.get('pages')} 条目={summary.get('entries')} 原声={summary.get('origins')} 回声={summary.get('echoes')} 时间胶囊={summary.get('time_capsules')}"
            )
        else:
            _say(f"{info['label']}：{state_text}（尚未创建）")
    return 0


def command_accounts(_: argparse.Namespace) -> int:
    if not ACCOUNTS_TEXT.exists():
        _say("尚未创建演示账号，请先运行 Demo-1-创建体验环境.bat。")
        return 1
    _say(f"演示账号文件（仅本机，含密码，请勿提交）：{ACCOUNTS_TEXT}")
    _say("用记事本打开即可查看全部邮箱与统一本地演示密码。")
    try:
        os.startfile(ACCOUNTS_TEXT)  # type: ignore[attr-defined]
    except OSError:
        _say("（未能自动打开记事本，请手动打开上方文件。）")
    return 0


def command_paths(_: argparse.Namespace) -> int:
    if not PATHS_TEXT.exists():
        _say("尚未创建体验路径，请先运行 Demo-1-创建体验环境.bat。")
        return 1
    _say(f"体验路径文件（仅本机，请勿提交）：{PATHS_TEXT}")
    _say("用记事本打开即可复制 manifest/输出目录/模拟 OCR 三条路径。")
    try:
        os.startfile(PATHS_TEXT)  # type: ignore[attr-defined]
    except OSError:
        _say("（未能自动打开记事本，请手动打开上方文件。）")
    return 0


def command_reset(args: argparse.Namespace) -> int:
    if not args.yes:
        _say("=" * 62)
        _say("  重置《未寄出的四季》独立体验环境")
        _say(
            "  将停止演示服务，只重建 echo-mechanism/demo/runtime 下的 a 与 b 演示数据。"
        )
        _say("  不会删除正式数据库、真实档案或项目源码。")
        _say("=" * 62)
        try:
            answer = input("输入“确认重置”后按回车（其他任何内容都会取消）：").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer != "确认重置":
            _say("已取消，没有删除任何文件。")
            return 1
    state = _load_state()
    for mode in ("a", "b"):
        if mode in state:
            _stop_one(mode, state)
    modes = ("a", "b") if args.mode == "both" else (args.mode,)
    runtime_resolved = RUNTIME.resolve()
    for mode in modes:
        directory = _mode_dir(mode).resolve()
        if directory.parent != runtime_resolved or directory.name not in {"a", "b"}:
            raise RuntimeError("安全校验失败：拒绝删除演示根之外或非 a/b 的路径。")
        if directory.exists():
            shutil.rmtree(directory)
    _require_installed()
    RUNTIME.mkdir(parents=True, exist_ok=True)
    accounts = _generate_accounts()
    fixture = _generate_fixture()
    _write_paths_file(fixture)
    for mode in modes:
        _create_mode(mode, fixture, accounts)
    _say("\n[重置完成] 只重建了 demo/runtime 中选定的演示环境；正式数据未触碰。")
    _say("请重新双击 Demo-2 或 Demo-3 启动环境（重置期间已停止演示服务）。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="《未寄出的四季》独立 Alpha 体验环境管理"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create", help="生成虚构样本并通过正式API创建两个独立环境")
    for name in ("start-a", "start-b"):
        sub = commands.add_parser(name, help="启动指定模式")
        sub.add_argument("--no-browser", action="store_true")
    commands.add_parser("stop", help="只停止本演示环境记录的进程")
    commands.add_parser("status", help="查看两个模式状态与数量")
    commands.add_parser("accounts", help="在记事本里打开本机演示账号文件")
    commands.add_parser("paths", help="在记事本里打开模式A导入路径文件")
    reset = commands.add_parser("reset", help="仅重置演示目录下的模式 A/B")
    reset.add_argument("--yes", action="store_true")
    reset.add_argument("--mode", choices=["a", "b", "both"], default="both")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "create":
            return command_create(args)
        if args.command == "start-a":
            args.mode = "a"
            return command_start(args)
        if args.command == "start-b":
            args.mode = "b"
            return command_start(args)
        if args.command == "stop":
            return command_stop(args)
        if args.command == "status":
            return command_status(args)
        if args.command == "accounts":
            return command_accounts(args)
        if args.command == "paths":
            return command_paths(args)
        if args.command == "reset":
            return command_reset(args)
    except Exception as error:  # noqa: BLE001 - Windows 初学者需要看到简短中文错误
        _say(f"\n[错误] {error}")
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
