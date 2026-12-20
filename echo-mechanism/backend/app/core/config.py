"""环境配置。

所有秘密信息只从环境变量或未提交的 .env 读取；不在代码中提供默认密码。
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "echo-mechanism.db"


def default_database_url() -> str:
    """返回独立的本地 SQLite 地址；不依赖启动时的工作目录。"""

    return f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def default_archive_storage_dir() -> str:
    """本地档案导入的受保护文件存储目录；真实扫描副本不进入版本库。"""

    return str(PROJECT_ROOT / "data" / "archive_files")


class Settings(BaseSettings):
    """从 ECHO_ 开头的环境变量和项目根目录 .env 读取配置。"""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="ECHO_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "回声机制 API"
    app_version: str = "0.4.0"
    environment: Literal["development", "test", "production"] = "development"
    database_url: str = Field(default_factory=default_database_url)
    session_cookie_name: str = "echo_session"
    session_ttl_hours: int = Field(default=168, ge=1, le=24 * 30)
    cookie_secure: bool = False
    allow_first_user_admin: bool = True
    archive_storage_dir: str = Field(default_factory=default_archive_storage_dir)
    # OCR：本地识别默认使用独立 backend/.ocr-venv 的固定 worker；网页不能提交任意命令/程序路径。
    ocr_local_python: str = ""
    ocr_local_timeout_seconds: int = Field(default=180, ge=5, le=900)
    ocr_enable_mock: bool = False
    ocr_enable_external: bool = False
    ocr_remote_timeout_seconds: int = Field(default=120, ge=5, le=600)
    # 模型 ID 来自官方文档核对（2026-12-20），均可通过同名前缀 ECHO_OCR_* 环境变量覆盖。
    ocr_qwen_api_key: str | None = Field(default=None, repr=False)
    ocr_qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    # 自定义手写规范 + JSON Schema：官方结构化输出文档列出 qwen3-vl-plus（非思考、图像输入）。
    ocr_qwen_model: str = "qwen3-vl-plus"
    ocr_glm_api_key: str | None = Field(default=None, repr=False)
    ocr_glm_base_url: str = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    ocr_glm_model: str = "glm-4.6v"
    # 本地 VLM 通过 Ollama（独立本地服务）；默认只允许回环地址，不向公网开放。
    ocr_ollama_enabled: bool = True
    ocr_ollama_base_url: str = "http://127.0.0.1:11434"
    ocr_ollama_model: str = "qwen3-vl:4b-instruct-q4_K_M"
    ocr_ollama_timeout_seconds: int = Field(default=300, ge=5, le=1800)
    ocr_ollama_num_ctx: int = Field(default=8192, ge=2048, le=131072)
    ocr_ollama_num_predict: int = Field(default=4096, ge=256, le=32768)
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ]
    )

    @field_validator("database_url")
    @classmethod
    def database_url_must_not_be_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("ECHO_DATABASE_URL 不能为空")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for origin in value:
            origin = origin.strip().rstrip("/")
            if not origin.startswith(("http://", "https://")) or origin == "*":
                raise ValueError(
                    "ECHO_CORS_ORIGINS 必须是明确的 http(s) 来源列表，开发环境不要使用通配符"
                )
            cleaned.append(origin)
        return cleaned

    @field_validator("archive_storage_dir")
    @classmethod
    def archive_storage_dir_must_not_be_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("ECHO_ARCHIVE_STORAGE_DIR 不能为空")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
