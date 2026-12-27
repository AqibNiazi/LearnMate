"""Manager tests WITHOUT Docker.

"mocked" tests replace both the docker CLI process and `docker inspect/rm` with fakes.
"local runner" tests run the real runner.py as a host subprocess in place of `docker run`:
they check the protocol and pipe handling, but provide NO isolation and test nothing about Docker.
"""
import json
import queue
import struct
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from app.execution import docker_manager as dm
from app.execution.config import ExecutionSettings
from app.execution.exceptions import ExecutionCancelled
from app.execution.schemas import ExecutionRequest, ExecutionStatus as S

RUNNER = Path(__file__).resolve().parents[2] / "docker" / "python-runner" / "runner.py"


def settings(**kw) -> ExecutionSettings:
    return ExecutionSettings(_env_file=None, **kw)


class FakePipe:
    def __init__(self) -> None:
        self.chunks: queue.Queue = queue.Queue()

    def read(self, _size: int) -> bytes:
        return self.chunks.get()

    def close(self) -> None:
        pass


class FakeProc:
    """`script(proc, nonce)` runs once the manager closes stdin."""

    def __init__(self, script) -> None:
        self.script, self.returncode, self.frame = script, None, b""
        self.stdout, self.stderr = FakePipe(), FakePipe()
        self.stdin = self

    def write(self, data) -> int:
        self.frame += bytes(data)
        return len(data)

    def close(self) -> None:
        self.script(self, self.frame[4:20])

    def finish(self, code: int) -> None:
        if self.returncode is None:
            self.returncode = code
            self.stdout.chunks.put(b"")
            self.stderr.chunks.put(b"")

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def kill(self) -> None:
        self.finish(-9)


class FakeDocker:
    def __init__(self, script=None, inspect=b"exited false 0", popen_error=None, **kw) -> None:
        self.script, self.inspect_output, self.popen_error = script, inspect, popen_error
        self.calls: list[list[str]] = []
        self.on_kill = None  # output still "in the pipe" when the container is killed
        self.proc = None
        self.command: list[str] = []
        self.executor = dm.DockerExecutor(settings(**kw), popen=self.popen, run=self.run)

    def popen(self, command, **_):
        if self.popen_error:
            raise self.popen_error
        self.command, self.proc = command, FakeProc(self.script)
        return self.proc

    def run(self, command, **_):
        self.calls.append(command)
        if command[1] == "kill":
            if self.on_kill:
                self.on_kill(self.proc)
            self.proc.finish(137)
        output = self.inspect_output if command[1] == "inspect" else b""
        return subprocess.CompletedProcess(command, 0, output, b"")

    def execute(self, source="print(1)", stdin="", cancel=None):
        return self.executor.execute(ExecutionRequest(source_code=source, stdin=stdin), cancel)

    def removed(self) -> bool:
        name = self.command[self.command.index("--name") + 1]
        return ["docker", "rm", "-f", name] in self.calls


def runner_like(outcome="exit", code=0, stdout=b"", stderr=b"", trailer=True, exit_code=None, hang=False):
    def script(proc: FakeProc, nonce: bytes) -> None:
        proc.stdout.chunks.put(b"@@LM-READY " + nonce + b"@@\n" + stdout)
        if stderr:
            proc.stderr.chunks.put(stderr)
        if hang:
            return
        if trailer:
            meta = json.dumps({"outcome": outcome, "code": code}).encode()
            proc.stderr.chunks.put(b"\n@@LM-END " + nonce + b" " + meta + b"@@\n")
        proc.finish(code if exit_code is None else exit_code)

    return script


# ---- mocked


def test_mocked_command_is_hardened_and_has_no_learner_data() -> None:
    d = FakeDocker(runner_like())
    d.execute("print('SECRET_SOURCE')", stdin="SECRET_STDIN")
    cmd = " ".join(d.command)
    for flag in (
        "--network none", "--read-only", "--cap-drop ALL", "--security-opt no-new-privileges",
        "--memory 128m", "--memory-swap 128m", "--cpus 0.5", "--pids-limit 32", "--user 10001:10001",
        "--pull never", "--log-driver none", "--tmpfs /tmp:rw,noexec,nosuid,size=16m",
        "--label app.learnmate.component=execution",
        "--init", "--ulimit nofile=64:64", "--ulimit fsize=1048576:1048576",
    ):
        assert flag in cmd
    assert "SECRET" not in cmd
    assert not {"-v", "--volume", "--mount", "--privileged", "--rm"} & set(d.command)


def test_mocked_frame_matches_lmx1() -> None:
    d = FakeDocker(runner_like())
    d.execute("print('é')", stdin="in\n")
    frame = d.proc.frame
    source = "print('é')".encode()
    assert frame[:4] == b"LMX1" and len(frame[4:20]) == 16
    assert frame[20:28] == struct.pack(">II", len(source), 3)
    assert frame[28:] == source + b"in\n"


def test_mocked_names_are_unique() -> None:
    d = FakeDocker(runner_like())
    d.execute()
    first = d.command
    d.execute()
    assert first[3] != d.command[3]


@pytest.mark.parametrize(
    ("outcome", "code", "status"),
    [("exit", 0, S.COMPLETED), ("exit", 3, S.COMPLETED), ("exception", 1, S.RUNTIME_ERROR),
     ("syntax_error", 1, S.SYNTAX_ERROR)],
)
def test_mocked_outcomes(outcome, code, status) -> None:
    d = FakeDocker(runner_like(outcome, code, stdout=b"out", stderr=b"err"))
    r = d.execute()
    assert (r.status, r.exit_code, r.stdout, r.stderr) == (status, code, "out", "err")
    assert d.removed()


def test_mocked_timeout_keeps_partial_output() -> None:
    d = FakeDocker(runner_like(stdout=b"partial", hang=True), timeout_seconds=0.2)
    r = d.execute()
    assert (r.status, r.stdout, r.exit_code) == (S.TIMEOUT, "partial", None)
    assert d.removed()


def test_mocked_startup_timeout(monkeypatch) -> None:
    monkeypatch.setattr(dm, "_LATE_CREATE_GRACE_SECONDS", 0)
    d = FakeDocker(lambda proc, nonce: None, startup_timeout_seconds=0.2)
    assert d.execute().status is S.INFRASTRUCTURE_ERROR
    assert d.removed() and len(d.calls) == 2  # second removal covers a late create


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_mocked_output_limit(stream) -> None:
    d = FakeDocker(
        runner_like(**{stream: b"x" * 5000}, hang=True),
        max_stdout_bytes=100, max_stderr_bytes=100,
    )
    r = d.execute()
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED
    assert len(getattr(r, stream)) == 100 and getattr(r, f"{stream}_truncated")
    assert d.removed()


def test_mocked_exact_output_limit_is_allowed() -> None:
    d = FakeDocker(runner_like(stdout=b"x" * 100, stderr=b"y" * 100), max_stdout_bytes=100, max_stderr_bytes=100)
    assert d.execute().status is S.COMPLETED


def test_mocked_slight_stderr_overflow_is_detected_after_exit() -> None:
    d = FakeDocker(runner_like(stderr=b"y" * 101), max_stderr_bytes=100)
    r = d.execute()
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED and r.stderr_truncated


@pytest.mark.parametrize(
    ("inspect", "status"),
    [(b"exited true 137", S.MEMORY_LIMIT_EXCEEDED), (b"exited false 137", S.RUNTIME_ERROR)],
)
def test_mocked_no_trailer_uses_container_state(inspect, status) -> None:
    d = FakeDocker(runner_like(trailer=False, exit_code=137), inspect=inspect)
    r = d.execute()
    assert (r.status, r.exit_code) == (status, 137)
    assert d.removed()


def test_mocked_container_still_running_is_infrastructure_error() -> None:
    d = FakeDocker(runner_like(trailer=False, exit_code=1), inspect=b"running false 0")
    assert d.execute().status is S.INFRASTRUCTURE_ERROR
    assert d.removed()


@pytest.mark.parametrize(
    ("code", "message"),
    [(125, b"docker: Error response from daemon: No such image: x"),
     (1, b"Cannot connect to the Docker daemon"), (97, b"runner protocol error: bad magic")],
)
def test_mocked_failure_before_ready_hides_detail(code, message) -> None:
    def script(proc, nonce):
        proc.stderr.chunks.put(message)
        proc.finish(code)

    d = FakeDocker(script)
    r = d.execute()
    assert r.status is S.INFRASTRUCTURE_ERROR and not r.stderr
    assert message.decode() not in r.error_message
    assert d.removed()


def test_mocked_missing_docker_cli() -> None:
    d = FakeDocker(popen_error=FileNotFoundError("docker"))
    assert d.execute().status is S.INFRASTRUCTURE_ERROR


@pytest.mark.parametrize("trailer", [b"not json", b'{"outcome":"nope","code":0}', b'{"outcome":"exit","code":999}'])
def test_mocked_malformed_trailer(trailer) -> None:
    def script(proc, nonce):
        proc.stdout.chunks.put(b"@@LM-READY " + nonce + b"@@\n")
        proc.stderr.chunks.put(b"\n@@LM-END " + nonce + b" " + trailer + b"@@\n")
        proc.finish(0)

    assert FakeDocker(script).execute().status is S.INFRASTRUCTURE_ERROR


@pytest.mark.parametrize(
    ("source", "stdin"), [("", ""), ("  \n", ""), ("x" * 11, ""), ("x=1", "y" * 11), ("\ud800", "")]
)
def test_mocked_rejected_without_starting_anything(source, stdin) -> None:
    d = FakeDocker(runner_like(), max_source_bytes=10, max_stdin_bytes=10)
    assert d.execute(source, stdin).status is S.REJECTED
    assert d.proc is None and not d.calls


def test_mocked_cancellation_removes_container() -> None:
    cancel = threading.Event()

    def script(proc, nonce):
        proc.stdout.chunks.put(b"@@LM-READY " + nonce + b"@@\n")
        threading.Timer(0.1, cancel.set).start()

    d = FakeDocker(script)
    with pytest.raises(ExecutionCancelled):
        d.execute(cancel=cancel)
    assert d.removed() and d.proc.returncode == -9


def test_mocked_interrupt_removes_container_and_frees_slot(monkeypatch) -> None:
    d = FakeDocker(runner_like(), max_concurrent_executions=1)

    def interrupted(*_):
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(d.executor, "_wait", interrupted)
        m.setattr(dm, "_LATE_CREATE_GRACE_SECONDS", 0)
        with pytest.raises(KeyboardInterrupt):
            d.execute()
    assert d.removed()
    assert d.execute().status is S.COMPLETED


def test_mocked_busy_executor() -> None:
    d = FakeDocker(runner_like(), max_concurrent_executions=1, startup_timeout_seconds=0.2)
    d.executor._slots.acquire()
    assert d.execute().status is S.INFRASTRUCTURE_ERROR
    assert d.proc is None


def assert_drained(d: FakeDocker, before: set) -> None:
    kinds = [c[1] for c in d.calls]
    assert kinds.index("kill") < kinds.index("rm") and d.removed()
    assert not [t for t in set(threading.enumerate()) - before if t.is_alive()]


def test_mocked_timeout_collects_output_still_in_pipes() -> None:
    before = set(threading.enumerate())
    d = FakeDocker(runner_like(stdout=b"early ", hang=True), timeout_seconds=0.2)

    def late(proc):
        proc.stdout.chunks.put(b"late")
        proc.stderr.chunks.put(b"late-err")

    d.on_kill = late
    r = d.execute()
    assert (r.status, r.stdout, r.stderr) == (S.TIMEOUT, "early late", "late-err")
    assert not r.stdout_truncated and not r.stderr_truncated
    assert_drained(d, before)


def test_mocked_buffered_output_over_limit_at_timeout() -> None:
    d = FakeDocker(runner_like(hang=True), timeout_seconds=0.2, max_stdout_bytes=100)
    d.on_kill = lambda proc: proc.stdout.chunks.put(b"x" * 101)
    r = d.execute()
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED and r.stdout == "x" * 100
    assert r.stdout_truncated and not r.stderr_truncated


@pytest.mark.parametrize("err_size", [50, 5000])
def test_mocked_overflow_with_both_streams_active(err_size) -> None:
    before = set(threading.enumerate())
    d = FakeDocker(
        runner_like(stdout=b"x" * 5000, stderr=b"e" * 10, hang=True),
        max_stdout_bytes=100, max_stderr_bytes=100,
    )
    d.on_kill = lambda proc: proc.stderr.chunks.put(b"e" * (err_size - 10))
    r = d.execute()
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED
    assert r.stdout == "x" * 100 and r.stdout_truncated
    assert r.stderr == "e" * min(err_size, 100) and r.stderr_truncated == (err_size > 100)
    assert_drained(d, before)


def test_mocked_stderr_overflow_seen_before_ready() -> None:
    def script(proc, nonce):
        proc.stderr.chunks.put(b"e" * 5000)
        threading.Timer(0.1, proc.stdout.chunks.put, [b"@@LM-READY " + nonce + b"@@\n"]).start()

    r = FakeDocker(script, max_stderr_bytes=100).execute()
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED and r.stderr_truncated


def test_mocked_failed_kill_still_stops_cli_and_threads(monkeypatch) -> None:
    monkeypatch.setattr(dm, "_KILL_FAILED_GRACE_SECONDS", 0.1)
    before = set(threading.enumerate())
    d = FakeDocker(runner_like(stdout=b"partial", hang=True), timeout_seconds=0.2)

    def broken(command, **_):
        d.calls.append(command)
        return subprocess.CompletedProcess(command, int(command[1] == "kill"), b"", b"")

    def wait(timeout=None):
        if d.proc.returncode is None:
            raise subprocess.TimeoutExpired("docker", timeout)
        return d.proc.returncode

    d.executor._run = broken
    original = d.popen

    def popen(command, **options):
        proc = original(command, **options)
        proc.wait = wait
        return proc

    d.executor._popen = popen
    r = d.execute()
    assert (r.status, r.stdout) == (S.TIMEOUT, "partial")
    assert_drained(d, before)


# ---- local runner (real runner.py, real pipes, no Docker, no isolation; trusted code only)


def local_executor(**kw) -> dm.DockerExecutor:
    procs: list[subprocess.Popen] = []

    def popen(command, **options):
        args = command[command.index("--max-source-bytes"):]
        procs.append(subprocess.Popen([sys.executable, "-I", "-B", "-u", "-X", "utf8", str(RUNNER), *args], **options))
        return procs[-1]

    def run(command, **_):
        if command[1] == "kill":
            procs[-1].kill()
        return subprocess.CompletedProcess(command, 0, b"exited false 7", b"")

    return dm.DockerExecutor(settings(**kw), popen=popen, run=run)


def run_local(source: str, stdin: str = "", **kw):
    r = local_executor(**kw).execute(ExecutionRequest(source_code=source, stdin=stdin))
    return r, r.stdout.replace("\r\n", "\n")  # the host Python on Windows writes CRLF


@pytest.mark.parametrize(
    ("source", "stdin", "status", "code", "stdout"),
    [
        ("print(int(input()) * 2)", "21\n", S.COMPLETED, 0, "42\n"),
        ("import sys\nsys.exit(3)", "", S.COMPLETED, 3, ""),
        ("print('a')\n1/0", "", S.RUNTIME_ERROR, 1, "a\n"),
        ("print(", "", S.SYNTAX_ERROR, 1, ""),
        ("import os\nos._exit(7)", "", S.RUNTIME_ERROR, 7, ""),
    ],
)
def test_local_runner_outcomes(source, stdin, status, code, stdout) -> None:
    r, out = run_local(source, stdin)
    assert (r.status, r.exit_code, out) == (status, code, stdout)
    assert "@@LM-" not in r.stderr


def test_local_runner_timeout_and_overflow() -> None:
    r, out = run_local("print('go')\nwhile True: pass", timeout_seconds=0.5)
    assert (r.status, out) == (S.TIMEOUT, "go\n")
    r, _ = run_local("while True: print('x' * 1000)", max_stdout_bytes=2000)
    assert r.status is S.OUTPUT_LIMIT_EXCEEDED and len(r.stdout) == 2000
