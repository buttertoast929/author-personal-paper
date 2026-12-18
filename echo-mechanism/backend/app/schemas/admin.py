"""管理员后台的组合响应模型。"""

from __future__ import annotations

from app.schemas.auth import UserOut
from app.schemas.common import ApiModel
from app.schemas.echo import EchoOut
from app.schemas.origin import OriginDetailOut


class AdminOverviewOut(ApiModel):
    users: list[UserOut]
    pending_origins: list[OriginDetailOut]
    pending_echoes: list[EchoOut]
    total_users: int
    total_origins: int
    total_echoes: int
