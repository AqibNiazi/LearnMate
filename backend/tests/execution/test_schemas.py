import pytest
from pydantic import ValidationError

from app.execution.exceptions import DockerUnavailableError, InfrastructureError
from app.execution.schemas import ExecutionRequest, ExecutionResult, ExecutionStatus

S = ExecutionStatus


def test_request_defaults_and_immutability() -> None:
    req = ExecutionRequest(source_code="print(1)")
    assert req.stdin == ""
    with pytest.raises(ValidationError):
        req.source_code = "other"


def test_request_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        ExecutionRequest(source_code="x", image="evil", docker_args=["--privileged"])


def test_request_accepts_empty_and_large_source_for_the_executor_to_judge() -> None:
    ExecutionRequest(source_code="")
    ExecutionRequest(source_code="x" * 1_000_000)


def test_completed_result_requires_exit_code_and_allows_nonzero() -> None:
    assert ExecutionResult(status=S.COMPLETED, exit_code=3, stdout="a").exit_code == 3
    with pytest.raises(ValidationError):
        ExecutionResult(status=S.COMPLETED)
    with pytest.raises(ValidationError):
        ExecutionResult(status=S.COMPLETED, exit_code=0, error_message="boom")


@pytest.mark.parametrize("status", [S.REJECTED, S.INFRASTRUCTURE_ERROR])
def test_nothing_ran_results_carry_message_but_no_output(status: S) -> None:
    ExecutionResult(status=status, error_message="why")
    for bad in ({}, {"error_message": "x", "stdout": "fabricated"}, {"error_message": "x", "exit_code": 0},
                {"error_message": "x", "execution_time_ms": 5}):
        with pytest.raises(ValidationError):
            ExecutionResult(status=status, **bad)


@pytest.mark.parametrize("status", [S.RUNTIME_ERROR, S.SYNTAX_ERROR, S.TIMEOUT, S.MEMORY_LIMIT_EXCEEDED])
def test_other_failure_statuses_may_keep_partial_output(status: S) -> None:
    r = ExecutionResult(status=status, stdout="partial", stderr="err", exit_code=1, execution_time_ms=10)
    assert r.stdout == "partial"


def test_truncation_flags_match_output_limit_status() -> None:
    ExecutionResult(status=S.OUTPUT_LIMIT_EXCEEDED, stdout_truncated=True)
    with pytest.raises(ValidationError):
        ExecutionResult(status=S.OUTPUT_LIMIT_EXCEEDED)  # must say what was truncated
    with pytest.raises(ValidationError):
        ExecutionResult(status=S.TIMEOUT, stderr_truncated=True)


def test_ids_are_unique_hex_and_validated() -> None:
    a, b = (ExecutionResult(status=S.RUNTIME_ERROR) for _ in range(2))
    assert a.execution_id != b.execution_id and len(a.execution_id) == 32
    with pytest.raises(ValidationError):
        ExecutionResult(status=S.RUNTIME_ERROR, execution_id="not-hex")


def test_exit_code_and_time_ranges() -> None:
    for bad in ({"exit_code": 256}, {"exit_code": -1}, {"execution_time_ms": -1}):
        with pytest.raises(ValidationError):
            ExecutionResult(status=S.RUNTIME_ERROR, **bad)


def test_status_set_is_the_agreed_one() -> None:
    assert {s.value for s in S} == {
        "completed", "runtime_error", "syntax_error", "timeout", "output_limit_exceeded",
        "memory_limit_exceeded", "infrastructure_error", "rejected",
    }


def test_infrastructure_errors_keep_detail_private() -> None:
    err = DockerUnavailableError("npipe:////./pipe/dockerDesktopLinuxEngine not found")
    assert isinstance(err, InfrastructureError)
    assert "npipe" in err.detail and "npipe" not in err.public_message
