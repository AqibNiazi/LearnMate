import uuid
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExecutionStatus(str, Enum):
    """Outcome of one execution. Exactly one status per result.

    completed              Program ended without an uncaught exception, including an explicit
                           SystemExit. `exit_code` is the real code (may be non-zero).
    runtime_error          Uncaught Python exception (traceback in stderr), or abnormal termination
                           (e.g. fatal signal) that is not a timeout, OOM or output overflow.
    syntax_error           The source could not be compiled. Nothing was executed.
    timeout                Wall-clock limit exceeded; the host killed the container.
    output_limit_exceeded  stdout or stderr passed its byte limit; the host killed the container.
    memory_limit_exceeded  Docker reported the container as OOM-killed.
    infrastructure_error   Docker/runner failure. Says nothing about the learner's code; no output.
    rejected               Request refused before any container started (empty/oversized/invalid).
    """

    COMPLETED = "completed"
    RUNTIME_ERROR = "runtime_error"
    SYNTAX_ERROR = "syntax_error"
    TIMEOUT = "timeout"
    OUTPUT_LIMIT_EXCEEDED = "output_limit_exceeded"
    MEMORY_LIMIT_EXCEEDED = "memory_limit_exceeded"
    INFRASTRUCTURE_ERROR = "infrastructure_error"
    REJECTED = "rejected"


class ExecutionRequest(BaseModel):
    """Learner-controlled input. Size and content checks happen in the executor (-> `rejected`),
    so oversized input yields a structured result instead of a validation exception."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_code: str
    stdin: str = ""


class ExecutionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_id: str = Field(default_factory=lambda: uuid.uuid4().hex, pattern=r"^[0-9a-f]{32}$")
    status: ExecutionStatus
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = Field(default=None, ge=0, le=255)
    # Host-measured wall time from the runner's READY marker to process exit (or kill).
    # Excludes Docker/container startup time.
    execution_time_ms: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    stdout_truncated: bool = False
    stderr_truncated: bool = False

    @model_validator(mode="after")
    def _consistent(self) -> "ExecutionResult":
        s = self.status
        if s in (ExecutionStatus.REJECTED, ExecutionStatus.INFRASTRUCTURE_ERROR):
            if not self.error_message:
                raise ValueError(f"{s.value} requires error_message")
            if self.stdout or self.stderr or self.exit_code is not None or self.execution_time_ms is not None:
                raise ValueError(f"{s.value} must not carry output, exit code or timing")
        if s is ExecutionStatus.COMPLETED:
            if self.exit_code is None:
                raise ValueError("completed requires exit_code")
            if self.error_message is not None:
                raise ValueError("completed must not carry error_message")
        truncated = self.stdout_truncated or self.stderr_truncated
        if truncated != (s is ExecutionStatus.OUTPUT_LIMIT_EXCEEDED):
            raise ValueError("truncation flags are set if and only if status is output_limit_exceeded")
        return self
