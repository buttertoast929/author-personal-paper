"""单进程内存限流器（适用于本地/单 worker 阶段 2）。

多进程生产部署需更换为共享存储；当前不依赖 Redis。
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

REGISTER_LIMIT = (5, 60)
LOGIN_LIMIT = (8, 60)
WRITE_LIMIT = (60, 60)


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def consume(self, key: str, limit: int, window_seconds: int) -> int | None:
        now = self._clock()
        with self._lock:
            events = self._events[key]
            cutoff = now - window_seconds
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                return max(1, math.ceil(window_seconds - (now - events[0])))
            events.append(now)
        return None


def client_subject(request: Request) -> str:
    return request.client.host if request.client is not None else "local"


def enforce_rate_limit(
    request: Request, bucket: str, subject: str, limit: int, window_seconds: int
) -> None:
    retry_after = request.app.state.rate_limiter.consume(
        f"{bucket}:{subject}", limit, window_seconds
    )
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"操作过于频繁，请在 {retry_after} 秒后再试。",
            headers={"Retry-After": str(retry_after)},
        )
