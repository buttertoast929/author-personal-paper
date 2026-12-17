"""健康检查：同时验证数据库可连接且迁移版本正确。"""

import logging
from typing import cast

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import Settings
from app.db.models import utc_now
from app.db.schema import CURRENT_SCHEMA_REVISION
from app.schemas.health import DatabaseHealth, HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["系统"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="服务与数据库健康检查",
    responses={
        503: {"model": HealthResponse, "description": "数据库不可用或迁移版本不匹配"}
    },
)
def health_check(request: Request, response: Response) -> HealthResponse:
    settings = cast(Settings, request.app.state.settings)
    engine = cast(Engine, request.app.state.engine)
    checked_at = utc_now()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version LIMIT 1")
            ).scalar_one_or_none()

        if revision != CURRENT_SCHEMA_REVISION:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return HealthResponse(
                status="degraded",
                service=settings.app_name,
                version=settings.app_version,
                checked_at=checked_at,
                database=DatabaseHealth(
                    status="error",
                    dialect=engine.dialect.name,
                    schema_revision=revision,
                    detail="数据库迁移版本与当前程序不匹配，请运行数据库迁移。",
                ),
            )

        return HealthResponse(
            status="ok",
            service=settings.app_name,
            version=settings.app_version,
            checked_at=checked_at,
            database=DatabaseHealth(
                status="ok",
                dialect=engine.dialect.name,
                schema_revision=revision,
            ),
        )
    except Exception:  # noqa: BLE001 - 健康检查必须把任何数据库异常转成不含内部细节的 503
        # 不把数据库地址、查询内容或堆栈返回给前端；仅记录一条不含敏感数据的告警。
        logger.warning("健康检查失败：数据库不可用或尚未完成迁移")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status="degraded",
            service=settings.app_name,
            version=settings.app_version,
            checked_at=checked_at,
            database=DatabaseHealth(
                status="error",
                dialect=engine.dialect.name,
                detail="数据库暂时不可用或尚未完成初始化，请检查服务端日志。",
            ),
        )
