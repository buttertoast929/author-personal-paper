"""FastAPI 应用入口。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.archive import router as archive_router
from app.api.archive_entries import router as archive_entries_router
from app.api.archive_governance import router as archive_governance_router
from app.api.archive_ocr import router as archive_ocr_router
from app.api.archive_origins import router as archive_origins_router
from app.api.auth import router as auth_router
from app.api.echoes import router as echoes_router
from app.api.health import router as health_router
from app.api.invitations import router as invitations_router
from app.api.origins import router as origins_router
from app.api.pool import admin_router as pool_admin_router
from app.api.pool import router as pool_router
from app.api.users import router as users_router
from app.core.config import Settings, get_settings
from app.core.rate_limit import RateLimiter
from app.db.session import create_db_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    """应用工厂：测试可注入独立配置，避免接触本地开发数据库。"""

    app_settings = settings or get_settings()
    engine = create_db_engine(app_settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    application = FastAPI(
        title="回声机制 API",
        summary="让每一段被留下的文字，都有可能在未来得到回应。",
        description=(
            "回声机制阶段 4 API：在账号认证、原声、审核授权、回声关系树、延迟公开与"
            "回声池内容发现之上，新增北秋漂流本 manifest 独立档案导入（默认私有、预览后导入）。"
        ),
        version=app_settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    application.state.settings = app_settings
    application.state.engine = engine
    application.state.rate_limiter = RateLimiter()

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request, exception: RequestValidationError
    ) -> JSONResponse:
        message = "提交的内容格式不正确，请检查必填项和格式。"
        errors = exception.errors()
        if errors:
            raw = str(errors[0].get("msg", ""))
            raw = raw.removeprefix("Value error, ")
            if any("\u4e00" <= ch <= "\u9fff" for ch in raw):
                message = raw
        return JSONResponse(status_code=422, content={"detail": message})

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Content-Type", "X-CSRF-Token"],
    )
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(users_router, prefix="/api/v1")
    application.include_router(origins_router, prefix="/api/v1")
    application.include_router(echoes_router, prefix="/api/v1")
    application.include_router(invitations_router, prefix="/api/v1")
    application.include_router(admin_router, prefix="/api/v1")
    application.include_router(archive_router, prefix="/api/v1")
    application.include_router(archive_ocr_router, prefix="/api/v1")
    application.include_router(archive_entries_router, prefix="/api/v1")
    application.include_router(archive_governance_router, prefix="/api/v1")
    application.include_router(archive_origins_router, prefix="/api/v1")
    application.include_router(pool_router, prefix="/api/v1")
    application.include_router(pool_admin_router, prefix="/api/v1")

    @application.get("/", include_in_schema=False)
    def api_index() -> dict[str, str]:
        return {
            "name": "回声机制 API",
            "version": app_settings.app_version,
            "health": "/api/v1/health",
            "docs": "/docs",
        }

    return application


app = create_app()
