import pytest
from pydantic import ValidationError

from app.execution.config import ExecutionSettings


def make(**kwargs) -> ExecutionSettings:
    return ExecutionSettings(_env_file=None, **kwargs)  # ignore any local .env


def test_defaults_match_design() -> None:
    s = make()
    assert (s.timeout_seconds, s.memory_mb, s.cpus, s.pids_limit) == (5.0, 128, 0.5, 32)
    assert s.max_source_bytes == s.max_stdout_bytes == s.max_stderr_bytes == 64 * 1024
    assert s.image == "learnmate-python-runner:1"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("timeout_seconds", 0), ("timeout_seconds", 31), ("startup_timeout_seconds", 0),
        ("memory_mb", 8), ("memory_mb", 1024), ("cpus", 0), ("cpus", 8),
        ("pids_limit", 1), ("pids_limit", 10_000), ("tmpfs_size_mb", 0),
        ("max_source_bytes", 0), ("max_source_bytes", 10**9), ("max_stdout_bytes", 0),
        ("max_stdout_bytes", 10**9), ("max_stderr_bytes", 10**9), ("max_concurrent_executions", 0),
        ("image", ""), ("image", "bad image"), ("image", "img; rm -rf /"), ("image", "-v/:/host"),
    ],
)
def test_out_of_range_values_are_rejected(field: str, value) -> None:
    with pytest.raises(ValidationError):
        make(**{field: value})


def test_environment_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXEC_TIMEOUT_SECONDS", "10")
    monkeypatch.setenv("EXEC_MEMORY_MB", "256")
    s = make()
    assert (s.timeout_seconds, s.memory_mb) == (10.0, 256)


def test_environment_cannot_exceed_hard_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXEC_TIMEOUT_SECONDS", "999")
    with pytest.raises(ValidationError):
        make()
