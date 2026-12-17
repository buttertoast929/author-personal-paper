"""FastAPI 应用入口。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import Settings, get_settings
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
            "阶段 1 最小可运行后端：当前仅提供健康检查与接口文档。"
            "用户、原声、回声等业务接口将在阶段 2 实现。"
        ),
        version=app_settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    application.state.settings = app_settings
    application.state.engine = engine

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept", "Content-Type"],
    )
    application.include_router(health_router, prefix="/api/v1")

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
