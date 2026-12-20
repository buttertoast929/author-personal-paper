"""Windows 本地长期 Alpha 环境的启动/停止/检查/备份入口。

应用代码与运行数据/数据库/图片/日志完全分离。所有写入只在指定 runtime；
不会结束其他工作区/演示/用户的进程，也不会自动升级数据库或下载模型。
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import http.server
import importlib
import json
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, unquote

SCRIPT_DIR = Path(__file__).resolve().parent
APP_ROOT = SCRIPT_DIR.parent
BACKEND = APP_ROOT / "backend"
FRONTEND_DIST = APP_ROOT / "frontend" / "dist"
VENV_PYTHON = BACKEND / ".venv" / "Scripts" / "python.exe"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

EXPECTED_SCHEMA = "0012_archive_legacy_provenance"


class ControlError(RuntimeError):
    pass


def configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def load_config(runtime: Path) -> dict[str, str]:
    """Read Alpha-only config; never print secret values."""
    from dotenv import dotenv_values

    path = runtime / "config" / "alpha.env"
    if not path.is_file():
        raise ControlError(f"找不到 Alpha 配置文件：{path}")
    values = {k: str(v) for k, v in dotenv_values(path).items() if v is not None}
    if not values.get("ECHO_DATABASE_URL"):
        raise ControlError("Alpha 配置缺少 ECHO_DATABASE_URL。")
    return values


def child_env(cfg: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    env.update(cfg)
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def int_cfg(cfg: dict[str, str], key: str, default: int) -> int:
    try:
        return int(cfg.get(key, str(default)))
    except ValueError as error:
        raise ControlError(f"配置 {key} 必须是整数。") from error


def paths(cfg: dict[str, str], runtime: Path) -> dict[str, Path]:
    db_url = cfg["ECHO_DATABASE_URL"]
    if not db_url.startswith("sqlite:///"):
        raise ControlError("Alpha 一键工具只支持 sqlite:/// 本地数据库。")
    db = Path(db_url[len("sqlite:///"):])
    return {
        "db": db,
        "archive": Path(cfg["ECHO_ARCHIVE_STORAGE_DIR"]),
        "logs": Path(cfg.get("ECHO_ALPHA_LOG_DIR", str(runtime / "logs"))),
        "run": Path(cfg.get("ECHO_ALPHA_RUN_DIR", str(runtime / "run"))),
        "backup": Path(cfg.get("ECHO_ALPHA_BACKUP_DIR", str(runtime / "backups"))),
    }


def state_path(cfg: dict[str, str], runtime: Path) -> Path:
    return paths(cfg, runtime)["run"] / "alpha_state.json"


def no_proxy_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch_json(url: str, timeout: float = 2.0):
    with no_proxy_opener().open(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def api_url(cfg: dict[str, str]) -> str:
    return f"http://127.0.0.1:{int_cfg(cfg, 'ECHO_ALPHA_API_PORT', 8765)}"


def web_url(cfg: dict[str, str]) -> str:
    return f"http://127.0.0.1:{int_cfg(cfg, 'ECHO_ALPHA_WEB_PORT', 8766)}/"


def health(cfg: dict[str, str], timeout: float = 2.0) -> dict | None:
    try:
        return fetch_json(api_url(cfg) + "/api/v1/health", timeout)
    except Exception:
        return None


def alpha_healthy(cfg: dict[str, str]) -> bool:
    h = health(cfg)
    return bool(
        h
        and h.get("status") == "ok"
        and h.get("service") == cfg.get("ECHO_APP_NAME")
        and h.get("database", {}).get("status") == "ok"
        and h.get("database", {}).get("schema_revision") == EXPECTED_SCHEMA
    )


def web_healthy(cfg: dict[str, str]) -> bool:
    try:
        with no_proxy_opener().open(web_url(cfg), timeout=2) as response:
            body = response.read(4096).decode("utf-8", "replace")
            return response.status == 200 and "id=\"app\"" in body
    except Exception:
        return False


def read_state(runtime: Path, cfg: dict[str, str]) -> dict | None:
    p = state_path(cfg, runtime)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        if not ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == 259  # STILL_ACTIVE
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def command_line(pid: int) -> str:
    script = (
        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
        "$OutputEncoding=[Text.UTF8Encoding]::new($false);"
        f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}' -ErrorAction SilentlyContinue).CommandLine"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=12,
        )
        return result.stdout.strip()
    except Exception:
        return ""


def is_own_role_process(pid: int, role: str) -> bool:
    if not pid_alive(pid):
        return False
    cmd = command_line(pid).lower()
    return "alpha_control.py" in cmd and f"serve-{role}" in cmd


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def check_schema(db_path: Path) -> tuple[str | None, str]:
    """Return (alembic_revision, integrity_check)."""
    if not db_path.is_file():
        raise ControlError(f"找不到数据库：{db_path}")
    try:
        con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True, timeout=8)
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                return None, f"完整性检查失败：{integrity}"
            row = con.execute("SELECT version_num FROM alembic_version").fetchone()
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "archive_ocr_runs" not in tables:
                return (row[0] if row else None), "缺少 archive_ocr_runs 表"
            return (row[0] if row else None), "ok"
        finally:
            con.close()
    except Exception as error:
        raise ControlError(f"数据库无法读取：{error}") from error


def check_runtime(cfg: dict[str, str], runtime: Path, *, for_start: bool = False) -> bool:
    """Detailed Chinese status. Returns True when hard checks pass."""
    print("=" * 56)
    print("  回声机制 · 本地 Alpha 环境检查")
    print("=" * 56)
    ok = True
    def good(msg): print("[正常]", msg)
    def warn(msg): print("[警告]", msg)
    def bad(msg):
        nonlocal ok
        ok = False
        print("[错误]", msg)

    print("Python:", sys.executable)
    print("Python 版本:", platform.python_version())
    if sys.version_info[:2] < (3, 11):
        bad("需要 Python 3.11 或更新。")
    else:
        good("Python 版本符合要求。")
    print("应用目录:", APP_ROOT)
    print("运行目录:", runtime)
    print("应用版本:", cfg.get("ECHO_APP_VERSION", "未配置"))
    print("应用源码基线:", cfg.get("ECHO_ALPHA_APP_COMMIT", "未记录"))

    for label, path, want_dir in [
        ("后端入口", BACKEND / "app" / "main.py", False),
        ("前端生产构建", FRONTEND_DIST / "index.html", False),
        ("Alpha 虚拟环境", VENV_PYTHON, False),
        ("Alpha 配置", runtime / "config" / "alpha.env", False),
    ]:
        if path.exists():
            good(f"{label}存在。")
        else:
            bad(f"缺少{label}：{path}")
    for module in ("fastapi", "uvicorn", "sqlalchemy", "alembic", "pydantic", "argon2", "dotenv"):
        try:
            importlib.import_module(module)
        except Exception as error:
            bad(f"缺少依赖 {module}：{error}")
    if ok:
        good("关键依赖可导入。")
    try:
        p = paths(cfg, runtime)
    except Exception as error:
        bad(str(error))
        return False
    for label, key in [("数据库", "db"), ("档案图片目录", "archive"), ("日志目录", "logs"), ("启动记录目录", "run")]:
        path = p[key]
        if key == "db":
            try:
                rev, integ = check_schema(path)
                if rev != EXPECTED_SCHEMA:
                    bad(f"数据库 schema 不匹配：实际 {rev}，期望 {EXPECTED_SCHEMA}。请勿自动启动升级；先备份并按升级流程处理。")
                elif integ != "ok":
                    bad(f"数据库检查失败：{integ}")
                else:
                    good(f"数据库存在、可读、integrity_check=ok，schema={rev}。")
            except ControlError as error:
                bad(str(error))
        else:
            if path.is_dir():
                good(f"{label}存在：{path}")
            else:
                bad(f"缺少{label}：{path}")
    if p["archive"].is_dir():
        try:
            probe = p["archive"] / ".alpha-write-check.tmp"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            good("档案图片目录可写。")
        except Exception as error:
            bad(f"档案图片目录不可写：{error}")
    backup_dir = p["backup"]
    print("备份目录:", backup_dir, "(存在)" if backup_dir.is_dir() else "(将在首次备份时创建)")

    api_port = int_cfg(cfg, "ECHO_ALPHA_API_PORT", 8765)
    web_port = int_cfg(cfg, "ECHO_ALPHA_WEB_PORT", 8766)
    running_api = alpha_healthy(cfg)
    running_web = web_healthy(cfg)
    st = read_state(runtime, cfg)
    if running_api and running_web:
        good(f"Alpha 正在运行：网页 {web_url(cfg)}；后端 {api_url(cfg)}。")
    else:
        if port_free(api_port):
            good(f"后端端口 {api_port} 空闲。")
        elif running_api:
            warn(f"后端端口 {api_port} 正在响应同一 Alpha 的 health，但前端端口尚未通过。")
        else:
            bad(f"端口 {api_port} 被其他程序占用；不会终止其他进程。")
        if port_free(web_port):
            good(f"前端端口 {web_port} 空闲。")
        elif running_web and running_api:
            good(f"前端端口 {web_port} 由同一 Alpha 响应。")
        elif running_web:
            bad(f"端口 {web_port} 被其他网页服务占用；不会终止其他进程。")
        else:
            warn(f"前端端口 {web_port} 暂时被占用或尚未就绪。")
        if st and st.get("api_pid") and pid_alive(st["api_pid"]) and not running_api:
            warn("存在上次启动的 Alpha 进程记录但健康检查失败；请先运行停止入口，再查看日志。")
    external = str(cfg.get("ECHO_OCR_ENABLE_EXTERNAL", "false")).strip().lower() in {"1", "true", "yes", "on"}
    mock = str(cfg.get("ECHO_OCR_ENABLE_MOCK", "false")).strip().lower() in {"1", "true", "yes", "on"}
    if external:
        bad("ECHO_OCR_ENABLE_EXTERNAL 不是 false；为保护本地资料，拒绝启动云端 OCR。")
    else:
        good("云端 OCR 开关 ECHO_OCR_ENABLE_EXTERNAL=false。")
    if mock:
        bad("ECHO_OCR_ENABLE_MOCK 为 true；正式 Alpha 不应启用 Mock。")
    else:
        good("Mock OCR 开关 ECHO_OCR_ENABLE_MOCK=false。")
    for key in ("ECHO_OCR_QWEN_API_KEY", "ECHO_OCR_GLM_API_KEY"):
        if cfg.get(key):
            warn(f"{key} 有值（不输出内容）；外部开关已关闭，不会调用。如果不需要请清空。")
    print("OCR 配置:", "Ollama=" + str(cfg.get("ECHO_OCR_OLLAMA_ENABLED")), "地址=" + str(cfg.get("ECHO_OCR_OLLAMA_BASE_URL")), "模型=" + str(cfg.get("ECHO_OCR_OLLAMA_MODEL")))

    ollama_ok = False
    try:
        tags = fetch_json(str(cfg.get("ECHO_OCR_OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/") + "/api/tags", timeout=2)
        names = [str(m.get("name", "")) for m in tags.get("models", [])]
        model = str(cfg.get("ECHO_OCR_OLLAMA_MODEL", ""))
        if model in names:
            good(f"本地 Ollama 已连接，指定模型存在：{model}。")
            ollama_ok = True
        elif names:
            warn(f"本地 Ollama 有模型，但找不到指定模型 {model}；OCR 不可用。")
        else:
            warn("本地 Ollama 已连接但模型列表为空；OCR 不可用。")
    except Exception as error:
        warn(f"本地 Ollama 未就绪：{error}。档案管理/人工校对仍可使用；OCR 暂不可用。")
    print("提示: 本地 Ollama 状态仅用于提示；它不可用时不会阻止档案管理启动。")
    print("=" * 56)
    return ok


def verify_basic_start_files(cfg: dict[str, str], runtime: Path) -> bool:
    print("[检查] 应用、配置、数据库、端口、OCR 开关与本地 Ollama……")
    for required in (BACKEND / "app" / "main.py", FRONTEND_DIST / "index.html", VENV_PYTHON):
        if not required.is_file():
            print(f"[错误] 缺少必要文件：{required}")
            return False
    if sys.version_info[:2] < (3, 11):
        print("[错误] Python 版本太低，需要 3.11 或更新。")
        return False
    p = paths(cfg, runtime)
    try:
        rev, integ = check_schema(p["db"])
    except ControlError as error:
        print(f"[错误] {error}")
        return False
    if rev != EXPECTED_SCHEMA or integ != "ok":
        print(f"[错误] 数据库检查未通过：revision={rev}；{integ}。不会自动升级数据库，也不会删除/重建它。")
        return False
    if not p["archive"].is_dir():
        print(f"[错误] 缺少档案图片目录：{p['archive']}")
        return False
    if str(cfg.get("ECHO_OCR_ENABLE_EXTERNAL", "false")).lower() not in {"false", "0", "no", "off", ""}:
        print("[错误] 云端 OCR 开关不是 false。出于隐私保护，拒绝启动。")
        return False
    if str(cfg.get("ECHO_OCR_ENABLE_MOCK", "false")).lower() not in {"false", "0", "no", "off", ""}:
        print("[错误] Mock OCR 开关不是 false。正式 Alpha 拒绝启动。")
        return False
    print("[正常] 必要文件、Python、数据库 schema 与存储目录检查通过。")
    return True


def spawn_role(role: str, runtime: Path, env: dict[str, str], log_file: Path, cwd: Path) -> subprocess.Popen:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with log_file.open("ab") as log:
        log.write(f"\n===== {datetime.now().isoformat(timespec='seconds')} start {role} =====\n".encode("utf-8"))
        process = subprocess.Popen(
            [str(VENV_PYTHON), str(Path(__file__).resolve()), f"serve-{role}", "--runtime", str(runtime)],
            cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            close_fds=True, creationflags=flags,
        )
    return process


def wait_until(predicate, timeout: float, interval: float = 0.4) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(interval)
    return False


def cleanup_failed_start(procs: list[tuple[subprocess.Popen, str]]) -> None:
    for process, role in reversed(procs):
        try:
            if process.poll() is None:
                if is_own_role_process(process.pid, role):
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            print(f"[清理] 已尝试停止本次启动的 {role} 进程 PID {process.pid}（不涉及其他进程）。")
        except Exception:
            pass


def open_browser(url: str) -> bool:
    if os.environ.get("ECHO_ALPHA_NO_BROWSER") == "1":
        print("[信息] 已设置 ECHO_ALPHA_NO_BROWSER=1，跳过自动打开浏览器；请手动访问", url)
        return True
    try:
        result = bool(webbrowser.open(url))
        print("[正常] 已请求默认浏览器打开：", url if result else "（浏览器未确认，请手动打开上面的地址）")
        return result
    except Exception as error:
        print("[提示] 未成功自动打开浏览器；请手动复制地址：", url, "（", error, "）")
        return False


def cmd_start(runtime: Path) -> int:
    cfg = load_config(runtime); runtime = runtime.resolve()
    st = read_state(runtime, cfg)
    if st and alpha_healthy(cfg) and web_healthy(cfg):
        print("[正常] 同一个 Alpha 已经在运行，不重复启动。")
        print("测试页面:", web_url(cfg))
        open_browser(web_url(cfg))
        return 0
    if st and (pid_alive(st.get("api_pid", -1)) or pid_alive(st.get("web_pid", -1))):
        print("[错误] 检测到上次 Alpha 进程记录，但健康检查未通过；不重复启动。请先运行停止入口并查看日志。")
        return 1
    if st:
        try: state_path(cfg, runtime).unlink()
        except OSError: pass
    api_port = int_cfg(cfg, "ECHO_ALPHA_API_PORT", 8765); web_port = int_cfg(cfg, "ECHO_ALPHA_WEB_PORT", 8766)
    if not port_free(api_port) or not port_free(web_port):
        print(f"[错误] 端口冲突：Alpha 需要 {api_port}（API）与 {web_port}（网页）。不会终止其他进程。")
        print("请检查是否已有其他工作区/演示服务占用端口；确认后关闭该程序，或由维护者调整 Alpha 端口配置。")
        return 1
    if not verify_basic_start_files(cfg, runtime):
        return 1
    # Hard refresh env and paths after check.
    env = child_env(cfg); p = paths(cfg, runtime); p["logs"].mkdir(parents=True, exist_ok=True); p["run"].mkdir(parents=True, exist_ok=True)
    backend_log = p["logs"] / "backend.log"; frontend_log = p["logs"] / "frontend.log"
    procs: list[tuple[subprocess.Popen, str]] = []
    print(f"[启动] 启动后端 127.0.0.1:{api_port} ……")
    backend = spawn_role("backend", runtime, env, backend_log, BACKEND); procs.append((backend, "backend"))
    if not wait_until(lambda: alpha_healthy(cfg) or backend.poll() is not None, 45):
        print("[错误] 后端没有在 45 秒内就绪。"); print("后端日志:", backend_log); cleanup_failed_start(procs); return 1
    if backend.poll() is not None or not alpha_healthy(cfg):
        print("[错误] 后端启动失败。请查看运行日志：", backend_log); cleanup_failed_start(procs); return 1
    print("[正常] 后端 health 已就绪。")
    print(f"[启动] 启动本机网页服务 127.0.0.1:{web_port} ……")
    web = spawn_role("frontend", runtime, env, frontend_log, APP_ROOT); procs.append((web, "frontend"))
    if not wait_until(lambda: web_healthy(cfg) or web.poll() is not None, 20) or web.poll() is not None:
        print("[错误] 网页服务启动失败。请查看运行日志：", frontend_log); cleanup_failed_start(procs); return 1
    print("[正常] 网页服务已就绪。")
    state = {"runtime": str(runtime), "app_root": str(APP_ROOT), "app_version": cfg.get("ECHO_APP_VERSION"), "app_commit": cfg.get("ECHO_ALPHA_APP_COMMIT"), "api_port": api_port, "web_port": web_port, "api_pid": backend.pid, "web_pid": web.pid, "started_at": datetime.now(timezone.utc).isoformat(), "schema_revision": EXPECTED_SCHEMA}
    state_path(cfg, runtime).write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[启动成功] 回声机制 Alpha 已运行：")
    print("  网页：", web_url(cfg)); print("  后端：", api_url(cfg)); print("  日志：", p["logs"]); print("  停止：请双击 停止回声机制.bat（只停止本次 Alpha 记录的两个进程）。")
    open_browser(web_url(cfg))
    return 0


def cmd_stop(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); p = paths(cfg, runtime); state_file = state_path(cfg, runtime)
    state = read_state(runtime, cfg)
    if not state:
        print("[信息] 没有找到本 Alpha 的启动记录；不停止任何进程。")
        return 0
    stopped = []
    for key, role in (("web_pid", "frontend"), ("api_pid", "backend")):
        pid = int(state.get(key, 0) or 0)
        if not pid_alive(pid):
            print(f"[信息] 记录的 {role} PID {pid} 已不在运行。"); continue
        if not is_own_role_process(pid, role):
            print(f"[警告] PID {pid} 不再能确认是本次 Alpha 的 {role} 进程，未停止它。请人工检查。"); return 1
        result = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            print(f"[警告] 停止 {role} PID {pid} 返回 {result.returncode}。未扩大范围、不会全局杀死 Python。")
        else:
            stopped.append((role, pid)); print(f"[已停止] 本次 Alpha {role} PID {pid}（及其子进程）。")
    if stopped:
        time.sleep(0.6)
    try: state_file.unlink()
    except OSError: pass
    # If backend remains healthy after killing only our recorded tree, do not widen the kill scope.
    if alpha_healthy(cfg):
        print("[警告] 后端仍响应；可能还有未记录的进程，未擅自终止其他进程。请重新打开检查或报告问题。"); return 1
    print("[完成] 本次 Alpha 已停止。其他工作区、演示环境与 Ollama 服务未被批量结束。")
    return 0


def cmd_check(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); return 0 if check_runtime(cfg, runtime) else 1


def cmd_backup(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); p = paths(cfg, runtime); p["backup"].mkdir(parents=True, exist_ok=True)
    if str(BACKEND) not in sys.path: sys.path.insert(0, str(BACKEND))
    repo_scripts = APP_ROOT / "scripts"
    if str(repo_scripts) not in sys.path: sys.path.insert(0, str(repo_scripts))
    from backup_database import create_backup
    print("[备份] 读取当前 Alpha 数据库与档案图片，创建一致性备份……")
    try:
        result = create_backup(cfg["ECHO_DATABASE_URL"], p["backup"], p["archive"])
    except Exception as error:
        print(f"[错误] 备份失败：{error}"); return 1
    def sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for block in iter(lambda: fh.read(1024 * 1024), b""): h.update(block)
        return h.hexdigest()
    manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "database": result.database.name, "database_sha256": sha256(result.database), "database_bytes": result.database.stat().st_size, "archive_dir": result.archive_files.name if result.archive_files else None, "archive_file_count": len([x for x in result.archive_files.rglob("*") if x.is_file()]) if result.archive_files else 0, "app_version": cfg.get("ECHO_APP_VERSION"), "app_commit": cfg.get("ECHO_ALPHA_APP_COMMIT"), "schema_revision": EXPECTED_SCHEMA, "note": "SQLite online backup + archive_files copies; keep DB and -archive_files directory together."}
    manifest_path = result.database.with_name(result.database.name + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[完成] 备份已保存并通过完整性校验。"); print("数据库备份：", result.database); print("备份清单：", manifest_path)
    if result.archive_files: print("档案图片副本：", result.archive_files, "（恢复时必须和数据库一起使用）")
    print("备份目录：", p["backup"])
    return 0


def cmd_open_data(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); p = paths(cfg, runtime)
    target = p["archive"] if p["archive"].is_dir() else p["db"].parent
    if not target.exists():
        print("[错误] 找不到数据目录。"); return 1
    print("数据目录：", target)
    try:
        os.startfile(str(target))
    except Exception as error:
        print("[错误] 无法打开目录：", error); return 1
    return 0


def cmd_logs(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); logdir = paths(cfg, runtime)["logs"]
    if not logdir.exists():
        print("[信息] 还没有日志目录。启动一次后会自动创建。"); return 0
    files = sorted([p for p in logdir.glob("*.log") if p.is_file()], key=lambda p: p.stat().st_mtime, reverse=True)
    print("日志目录：", logdir)
    if not files:
        print("还没有日志文件。"); return 0
    for p in files[:2]:
        print("\n===== ", p.name, " =====")
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            print("\n".join(lines[-60:]))
        except Exception as error: print("读取失败：", error)
    return 0


def cmd_init(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); p = paths(cfg, runtime)
    for key in ("logs", "run"):
        p[key].mkdir(parents=True, exist_ok=True)
    if p["db"].exists():
        print("[信息] 数据库文件已存在，不重建/覆盖：", p["db"])
        return 0
    p["db"].parent.mkdir(parents=True, exist_ok=True); p["archive"].mkdir(parents=True, exist_ok=True)
    print("[初始化] 新建空白 Alpha 数据库并执行 Alembic upgrade head……")
    result = subprocess.run([str(VENV_PYTHON), "-m", "alembic", "upgrade", "head"], cwd=str(BACKEND), env=child_env(cfg))
    if result.returncode != 0: print("[错误] 数据库初始化失败。"); return result.returncode
    rev, integ = check_schema(p["db"])
    if rev != EXPECTED_SCHEMA or integ != "ok": print(f"[错误] 初始化后检查未通过：{rev} / {integ}"); return 1
    print("[完成] 空白 Alpha 数据库已创建，schema=", rev); return 0


class SpaHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, directory, **kwargs):
        super().__init__(*args, directory=str(directory), **kwargs)

    def do_GET(self):
        raw_path = unquote(urlsplit(self.path).path)
        candidate = (Path(self.directory) / raw_path.lstrip("/")).resolve()
        try: candidate.relative_to(Path(self.directory).resolve())
        except ValueError: self.send_error(403); return
        if raw_path not in ("", "/") and candidate.is_file():
            return super().do_GET()
        if raw_path.startswith("/assets/") and not candidate.is_file():
            self.send_error(404); return
        self.path = "/index.html"
        return super().do_GET()

    def log_message(self, fmt, *args):
        sys.stderr.write("[网页] " + (fmt % args) + "\n"); sys.stderr.flush()


def cmd_serve_backend(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime)
    os.environ.update(cfg)
    if str(BACKEND) not in sys.path: sys.path.insert(0, str(BACKEND))
    os.chdir(str(BACKEND))
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=int_cfg(cfg, "ECHO_ALPHA_API_PORT", 8765), log_level="info")
    return 0


def cmd_serve_frontend(runtime: Path) -> int:
    runtime = runtime.resolve(); cfg = load_config(runtime); p = paths(cfg, runtime)
    dist = Path(cfg.get("ECHO_ALPHA_FRONTEND_DIST", str(FRONTEND_DIST)))
    if not (dist / "index.html").is_file():
        print("[错误] 找不到生产前端文件：", dist); return 1
    server = http.server.ThreadingHTTPServer(("127.0.0.1", int_cfg(cfg, "ECHO_ALPHA_WEB_PORT", 8766)), lambda *a, **k: SpaHandler(*a, directory=dist, **k))
    print(f"[网页] 127.0.0.1:{int_cfg(cfg, 'ECHO_ALPHA_WEB_PORT', 8766)} 提供 {dist}")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
    return 0


def main() -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description="回声机制本地 Alpha 控制工具")
    parser.add_argument("command", choices=["start", "stop", "check", "backup", "open-data", "logs", "init", "serve-backend", "serve-frontend"])
    parser.add_argument("--runtime", default=os.environ.get("ECHO_ALPHA_RUNTIME", ""))
    args = parser.parse_args()
    if not args.runtime:
        print("[错误] 请通过 --runtime 指定本地 Alpha 运行目录。")
        return 2
    runtime = Path(args.runtime)
    try:
        if args.command == "start": return cmd_start(runtime)
        if args.command == "stop": return cmd_stop(runtime)
        if args.command == "check": return cmd_check(runtime)
        if args.command == "backup": return cmd_backup(runtime)
        if args.command == "open-data": return cmd_open_data(runtime)
        if args.command == "logs": return cmd_logs(runtime)
        if args.command == "init": return cmd_init(runtime)
        if args.command == "serve-backend": return cmd_serve_backend(runtime)
        if args.command == "serve-frontend": return cmd_serve_frontend(runtime)
    except ControlError as error:
        print("[错误]", error); return 1
    except Exception as error:
        print("[错误] 控制工具发生未预期错误：", type(error).__name__, error); return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
