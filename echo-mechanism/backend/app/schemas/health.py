"""健康检查响应模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DatabaseHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "error"]
    dialect: str | None = None
    schema_revision: str | None = None
    detail: str | None = None


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"]
    service: str
    version: str
    checked_at: datetime
    database: DatabaseHealth
