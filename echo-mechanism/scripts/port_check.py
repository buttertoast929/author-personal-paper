"""检查本机 IPv4 端口是否空闲；退出码 0 表示可用，1 表示被占用。"""

from __future__ import annotations

import socket
import sys


def is_port_free(port: int) -> bool:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(0.4)
    try:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            return False
    finally:
        probe.close()

    candidate = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        candidate.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        candidate.close()


def main() -> int:
    try:
        port = int(sys.argv[1])
    except (IndexError, ValueError):
        print("[错误] 用法：port_check.py 端口号", file=sys.stderr)
        return 2
    if is_port_free(port):
        print(f"[正常] 本机端口 {port} 空闲。")
        return 0
    print(
        f"[冲突] 本机端口 {port} 已被其他程序占用。"
        "如果回声机制已在运行，请直接打开现有地址；否则请关闭占用端口的程序后再试。",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
