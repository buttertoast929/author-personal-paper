"""等待本机服务返回成功状态，供一键启动脚本使用。"""

from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request


def main() -> int:
    if len(sys.argv) < 3:
        print("[错误] 用法：wait_for_url.py 地址 超时秒数", file=sys.stderr)
        return 2
    url = sys.argv[1]
    try:
        timeout = float(sys.argv[2])
    except ValueError:
        print("[错误] 超时秒数必须是数字。", file=sys.stderr)
        return 2

    deadline = time.monotonic() + timeout
    last_message = "尚未收到响应"
    while time.monotonic() < deadline:
        try:
            request = urllib.request.Request(
                url, headers={"Accept": "application/json, text/html"}
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                if 200 <= response.status < 300:
                    print(f"[正常] 服务已响应：{url}")
                    return 0
                last_message = f"HTTP {response.status}"
        except urllib.error.HTTPError as error:
            last_message = f"HTTP {error.code}"
            if error.code == 503:
                try:
                    body = error.read().decode("utf-8")
                    if "迁移" in body:
                        last_message = "HTTP 503，数据库尚未完成迁移"
                except Exception:  # noqa: BLE001 - 读取错误响应失败只影响提示文字，不终止等待
                    last_message = "HTTP 503"
        except Exception as error:  # noqa: BLE001 - 连接尚未建立时继续等待
            last_message = type(error).__name__
        time.sleep(0.5)

    print(
        f"[超时] 等待 {url} 超过 {timeout:g} 秒仍未就绪，最后一次结果：{last_message}。",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
