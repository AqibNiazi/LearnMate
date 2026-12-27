"""REAL Docker tests. Skipped unless RUN_DOCKER_TESTS=1; requires the built runner image."""
import os
import subprocess
import threading

import pytest

from app.execution.config import ExecutionSettings
from app.execution.docker_manager import COMPONENT_LABEL, DockerExecutor
from app.execution.exceptions import ExecutionCancelled
from app.execution.schemas import ExecutionRequest, ExecutionStatus as S

pytestmark = pytest.mark.skipif(os.getenv("RUN_DOCKER_TESTS") != "1", reason="set RUN_DOCKER_TESTS=1")


def executor(**kw) -> DockerExecutor:
    return DockerExecutor(ExecutionSettings(_env_file=None, **kw))


def leftovers() -> str:
    done = subprocess.run(
        ["docker", "ps", "-aq", "--filter", f"label={COMPONENT_LABEL}"],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return done.stdout.strip()


@pytest.mark.parametrize(
    ("source", "stdin", "status", "code", "stdout"),
    [
        ("print(int(input()) * 2)", "21\n", S.COMPLETED, 0, "42\n"),
        ("import sys\nsys.exit(3)", "", S.COMPLETED, 3, ""),
        ("1/0", "", S.RUNTIME_ERROR, 1, ""),
        ("print(", "", S.SYNTAX_ERROR, 1, ""),
        ("import os\nos._exit(7)", "", S.RUNTIME_ERROR, 7, ""),
        ("import os\nprint(os.getuid())", "", S.COMPLETED, 0, "10001\n"),
        ("import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), 1)\nexcept OSError:\n    print('blocked')",
         "", S.COMPLETED, 0, "blocked\n"),
    ],
)
def test_docker_outcomes(source, stdin, status, code, stdout) -> None:
    r = executor().execute(ExecutionRequest(source_code=source, stdin=stdin))
    assert (r.status, r.exit_code, r.stdout) == (status, code, stdout), r
    assert not leftovers()


@pytest.mark.parametrize(
    ("source", "status", "kw"),
    [
        ("while True: pass", S.TIMEOUT, {"timeout_seconds": 1}),
        ("while True: print('x' * 1000)", S.OUTPUT_LIMIT_EXCEEDED, {}),
        ("data = b'x' * (512 * 1024 * 1024)", S.MEMORY_LIMIT_EXCEEDED, {"memory_mb": 64}),
    ],
)
def test_docker_limits(source, status, kw) -> None:
    r = executor(**kw).execute(ExecutionRequest(source_code=source))
    assert r.status is status, r
    assert not leftovers()


def test_docker_timeout_keeps_output_from_both_streams() -> None:
    source = "import sys\nprint('out')\nprint('err', file=sys.stderr)\nwhile True: pass"
    r = executor(timeout_seconds=1).execute(ExecutionRequest(source_code=source))
    assert (r.status, r.stdout, r.stderr) == (S.TIMEOUT, "out\n", "err\n"), r
    assert not leftovers()


def test_docker_init_and_ulimits_apply() -> None:
    source = (
        "import resource\n"
        "print(open('/proc/1/comm').read().strip())\n"
        "print(resource.getrlimit(resource.RLIMIT_NOFILE)[1], resource.getrlimit(resource.RLIMIT_FSIZE)[1])"
    )
    r = executor().execute(ExecutionRequest(source_code=source))
    assert r.status is S.COMPLETED, r
    assert r.stdout.splitlines() == ["docker-init", "64 1048576"], r


def test_docker_cancellation() -> None:
    cancel = threading.Event()
    threading.Timer(3, cancel.set).start()
    with pytest.raises(ExecutionCancelled):
        executor(timeout_seconds=20).execute(ExecutionRequest(source_code="while True: pass"), cancel)
    assert not leftovers()


def test_docker_missing_image() -> None:
    r = executor(image="learnmate-does-not-exist:0").execute(ExecutionRequest(source_code="print(1)"))
    assert r.status is S.INFRASTRUCTURE_ERROR
    assert not leftovers()
