from functools import lru_cache
from typing import Annotated

from pydantic import Field, StringConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import ROOT_DIR

ImageName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._\-/:@]*$", max_length=200)]


class ExecutionSettings(BaseSettings):
    """Execution limits. Read from EXEC_* environment variables or the root .env file.

    Every value has a hard upper cap so a bad configuration cannot disable the limits.
    These settings are trusted operator configuration, never client input.
    """

    model_config = SettingsConfigDict(
        env_prefix="EXEC_", env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    docker_binary: str = Field(default="docker", min_length=1, max_length=260)
    image: ImageName = "learnmate-python-runner:1"

    timeout_seconds: float = Field(default=5.0, gt=0, le=30)  # student code, counted from READY
    startup_timeout_seconds: float = Field(default=15.0, gt=0, le=120)  # until READY
    cleanup_timeout_seconds: float = Field(default=10.0, gt=0, le=60)  # docker inspect/rm calls

    memory_mb: int = Field(default=128, ge=16, le=512)
    cpus: float = Field(default=0.5, gt=0, le=2)
    pids_limit: int = Field(default=32, ge=8, le=256)
    tmpfs_size_mb: int = Field(default=16, ge=1, le=64)

    max_source_bytes: int = Field(default=64 * 1024, ge=1, le=256 * 1024)
    max_stdin_bytes: int = Field(default=64 * 1024, ge=0, le=256 * 1024)
    max_stdout_bytes: int = Field(default=64 * 1024, ge=1, le=1024 * 1024)
    max_stderr_bytes: int = Field(default=64 * 1024, ge=1, le=1024 * 1024)

    max_concurrent_executions: int = Field(default=2, ge=1, le=16)


@lru_cache
def get_execution_settings() -> ExecutionSettings:
    return ExecutionSettings()
