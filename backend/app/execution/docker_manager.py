"""Host-side execution of learner code in one ephemeral Docker container per run.

Standard library + Docker CLI only. Threads and `subprocess.Popen` are used instead of asyncio
subprocesses, which need a specific event loop on Windows. Async callers should use
`asyncio.to_thread` and set the `cancel` event when their task is cancelled.
"""
import json
import logging
import secrets
import struct
import subprocess
import threading
import time
import uuid
from functools import lru_cache

from app.execution.config import ExecutionSettings, get_execution_settings
from app.execution.exceptions import (
    DockerUnavailableError,
    ExecutionCancelled,
    InfrastructureError,
    RunnerImageMissingError,
    RunnerProtocolError,
)
from app.execution.schemas import ExecutionRequest, ExecutionResult, ExecutionStatus

logger = logging.getLogger(__name__)

CONTAINER_PREFIX = "learnmate-exec-"
COMPONENT_LABEL = "app.learnmate.component=execution"
EXECUTION_ID_LABEL = "app.learnmate.execution-id"
CONTAINER_USER = "10001:10001"
# Fixed per-process limits inside the container. Not configurable, never taken from a request.
NOFILE_LIMIT = 64  # open file descriptors
FSIZE_LIMIT_BYTES = 1024 * 1024  # largest file the learner can write (only /tmp is writable)

_MAGIC = b"LMX1"
_PROTOCOL_EXIT_CODE = 97
_TRAILER_ALLOWANCE = 256  # room in the stderr buffer for the END trailer
_POLL_SECONDS = 0.01
_LATE_CREATE_GRACE_SECONDS = 1.0
_KILL_FAILED_GRACE_SECONDS = 1.0
_OUTCOMES = {
    "exit": ExecutionStatus.COMPLETED,
    "exception": ExecutionStatus.RUNTIME_ERROR,
    "syntax_error": ExecutionStatus.SYNTAX_ERROR,
}


class _Capture:
    """Drains one pipe on a thread, keeping at most `cap` bytes."""

    def __init__(self, pipe, cap: int, ready: bytes | None = None) -> None:
        self.pipe, self.cap, self.ready = pipe, cap, ready
        self.data = bytearray()
        self.overflow = False
        self.bad_start = False
        self.ready_at: float | None = None
        self.thread = threading.Thread(target=self._drain, daemon=True)

    def _drain(self) -> None:
        try:
            while chunk := self.pipe.read(65536):
                room = self.cap - len(self.data)
                self.data += chunk[:room]
                self._check_ready()
                if len(chunk) > room:
                    self.overflow = True  # keep reading (and discarding) so the writer never blocks
        except (OSError, ValueError):  # pipe torn down during cleanup
            pass

    def _check_ready(self) -> None:
        if self.ready is None or self.ready_at is not None or self.bad_start:
            return
        if self.data.startswith(self.ready):
            self.ready_at = time.monotonic()
        elif not self.ready.startswith(bytes(self.data)):
            self.bad_start = True


def _write_frame(pipe, frame: bytes) -> None:
    """Send the frame and close stdin (the runner requires EOF after the frame)."""
    try:
        view = memoryview(frame)
        while view:
            view = view[pipe.write(view) or 0:]
    except (OSError, ValueError):  # container/CLI already gone; reported via its exit
        pass
    finally:
        try:
            pipe.close()
        except (OSError, ValueError):
            pass


def _cli_failure(exit_code: int | None, stderr: bytes) -> InfrastructureError:
    """Classify a failure that happened before READY, so no learner code has run."""
    text = stderr[-2000:].decode(errors="replace")
    detail = f"exit {exit_code}: {text.strip()}"
    lowered = text.lower()
    if "no such image" in lowered or "unable to find image" in lowered:
        return RunnerImageMissingError(detail)
    if any(s in lowered for s in (
        "cannot connect to the docker daemon", "error during connect",
        "daemon is not running", "failed to connect to the docker",
    )):
        return DockerUnavailableError(detail)
    if exit_code == _PROTOCOL_EXIT_CODE:
        return RunnerProtocolError(detail)
    return InfrastructureError(f"no READY marker; {detail}")


class DockerExecutor:
    """Create one instance per process: it holds the concurrency limit."""

    def __init__(self, settings: ExecutionSettings, *, popen=subprocess.Popen, run=subprocess.run) -> None:
        self.settings = settings
        self._popen = popen
        self._run = run
        self._slots = threading.BoundedSemaphore(settings.max_concurrent_executions)

    def build_command(self, name: str, execution_id: str) -> list[str]:
        s = self.settings
        return [
            s.docker_binary, "run", "--name", name,
            "--label", COMPONENT_LABEL, "--label", f"{EXECUTION_ID_LABEL}={execution_id}",
            "-i", "--pull", "never", "--log-driver", "none",
            "--network", "none", "--read-only",
            "--tmpfs", f"/tmp:rw,noexec,nosuid,size={s.tmpfs_size_mb}m",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--memory", f"{s.memory_mb}m", "--memory-swap", f"{s.memory_mb}m",
            "--cpus", str(s.cpus), "--pids-limit", str(s.pids_limit),
            "--user", CONTAINER_USER,
            "--init",
            "--ulimit", f"nofile={NOFILE_LIMIT}:{NOFILE_LIMIT}",
            "--ulimit", f"fsize={FSIZE_LIMIT_BYTES}:{FSIZE_LIMIT_BYTES}",
            s.image,
            "--max-source-bytes", str(s.max_source_bytes),
            "--max-stdin-bytes", str(s.max_stdin_bytes),
        ]

    def execute(self, request: ExecutionRequest, cancel: threading.Event | None = None) -> ExecutionResult:
        """Blocking. Raises ExecutionCancelled if `cancel` is set; all other outcomes are results."""
        execution_id = uuid.uuid4().hex
        cancel = cancel or threading.Event()

        def refused(status: ExecutionStatus, message: str) -> ExecutionResult:
            return ExecutionResult(execution_id=execution_id, status=status, error_message=message)

        try:
            source = request.source_code.encode("utf-8")
            stdin = request.stdin.encode("utf-8")
        except UnicodeEncodeError:
            return refused(ExecutionStatus.REJECTED, "Code and input must be valid text.")
        if not source.strip():
            return refused(ExecutionStatus.REJECTED, "There is no code to run.")
        if len(source) > self.settings.max_source_bytes:
            return refused(ExecutionStatus.REJECTED, "Your code is too large.")
        if len(stdin) > self.settings.max_stdin_bytes:
            return refused(ExecutionStatus.REJECTED, "The program input is too large.")

        try:
            self._acquire_slot(cancel)
            try:
                return self._run_container(execution_id, source, stdin, cancel)
            finally:
                self._slots.release()
        except InfrastructureError as exc:
            logger.error("execution %s failed (%s): %s", execution_id, type(exc).__name__, exc.detail)
            return refused(ExecutionStatus.INFRASTRUCTURE_ERROR, exc.public_message)

    def _acquire_slot(self, cancel: threading.Event) -> None:
        deadline = time.monotonic() + self.settings.startup_timeout_seconds
        while not cancel.is_set():
            if self._slots.acquire(timeout=0.05):
                return
            if time.monotonic() >= deadline:
                raise InfrastructureError("all execution slots stayed busy")
        raise ExecutionCancelled()

    def _run_container(
        self, execution_id: str, source: bytes, stdin: bytes, cancel: threading.Event
    ) -> ExecutionResult:
        s = self.settings
        if cancel.is_set():
            raise ExecutionCancelled()
        name = CONTAINER_PREFIX + execution_id
        nonce = secrets.token_hex(8).encode()
        ready = b"@@LM-READY " + nonce + b"@@\n"
        frame = _MAGIC + nonce + struct.pack(">II", len(source), len(stdin)) + source + stdin
        try:
            proc = self._popen(
                self.build_command(name, execution_id),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
            )
        except OSError as exc:
            raise DockerUnavailableError(f"cannot start docker CLI: {exc}") from exc

        out = err = None
        try:
            out = _Capture(proc.stdout, len(ready) + s.max_stdout_bytes, ready)
            err = _Capture(proc.stderr, s.max_stderr_bytes + _TRAILER_ALLOWANCE)
            out.thread.start()
            err.thread.start()
            threading.Thread(target=_write_frame, args=(proc.stdin, frame), daemon=True).start()
            reason = self._wait(proc, out, err, cancel)
            ended = time.monotonic()
            if reason == "exited":
                deadline = ended + s.cleanup_timeout_seconds
                for capture in (out, err):
                    capture.thread.join(max(0.0, deadline - time.monotonic()))
                    if capture.thread.is_alive():
                        raise InfrastructureError("output pipes did not close after exit")
            elif reason in ("timeout", "overflow"):
                self._kill_and_drain(name, proc, out, err)
            return self._build_result(execution_id, name, nonce, proc, out, err, reason, ended)
        finally:
            self._destroy(name, proc, started=out is not None and out.ready_at is not None)
            for capture in (out, err):
                if capture is not None and capture.thread.ident is not None:
                    capture.thread.join(1.0)
                    if not capture.thread.is_alive():
                        capture.pipe.close()

    def _wait(self, proc, out: _Capture, err: _Capture, cancel: threading.Event) -> str:
        s = self.settings
        began = time.monotonic()
        while True:
            if cancel.is_set():
                raise ExecutionCancelled()
            # The pipes are read independently: stderr can fill before READY is seen on stdout.
            if (out.overflow or err.overflow) and out.ready_at is not None:
                return "overflow"
            if out.bad_start:
                return "bad_start"
            if proc.poll() is not None:
                return "exited"
            now = time.monotonic()
            if out.ready_at is None:
                if now - began >= s.startup_timeout_seconds:
                    return "startup_timeout"
            elif now - out.ready_at >= s.timeout_seconds:
                return "timeout"
            time.sleep(_POLL_SECONDS)

    def _build_result(self, execution_id, name, nonce, proc, out, err, reason, ended) -> ExecutionResult:
        s = self.settings
        if reason == "bad_start" or out.bad_start:
            raise RunnerProtocolError("stdout did not start with the READY marker")
        if reason == "startup_timeout":
            raise InfrastructureError(f"no READY within {s.startup_timeout_seconds}s")
        if out.ready_at is None:
            raise _cli_failure(proc.poll(), bytes(err.data))

        stdout = bytes(out.data[len(out.ready):])
        stderr = bytes(err.data)
        trailer = None
        marker = b"\n@@LM-END " + nonce + b" "
        start = stderr.rfind(marker)  # last occurrence: the runner writes it after learner output
        if start >= 0:
            end = stderr.find(b"@@\n", start + len(marker))
            if end >= 0:
                trailer = stderr[start + len(marker):end]
                stderr = stderr[:start]

        def result(status: ExecutionStatus, **extra) -> ExecutionResult:
            return ExecutionResult(
                execution_id=execution_id,
                status=status,
                stdout=stdout[: s.max_stdout_bytes].decode(errors="replace"),
                stderr=stderr[: s.max_stderr_bytes].decode(errors="replace"),
                execution_time_ms=max(0, int((ended - out.ready_at) * 1000)),
                **extra,
            )

        stdout_over = out.overflow or len(stdout) > s.max_stdout_bytes
        stderr_over = err.overflow or len(stderr) > s.max_stderr_bytes
        if reason == "overflow":  # a stream that could not be drained is incomplete too
            stdout_over = stdout_over or out.thread.is_alive()
            stderr_over = stderr_over or err.thread.is_alive()
        if stdout_over or stderr_over:
            return result(
                ExecutionStatus.OUTPUT_LIMIT_EXCEEDED,
                stdout_truncated=stdout_over, stderr_truncated=stderr_over,
                error_message="Your program produced too much output.",
            )
        if reason == "timeout":
            return result(ExecutionStatus.TIMEOUT, error_message="Your program ran for too long.")

        if trailer is not None:
            try:
                meta = json.loads(trailer)
                status, code = _OUTCOMES[meta["outcome"]], meta["code"]
                if type(code) is not int or not 0 <= code <= 255:
                    raise ValueError("bad exit code")
            except (ValueError, KeyError, TypeError) as exc:
                raise RunnerProtocolError("malformed END trailer") from exc
            return result(status, exit_code=code)

        # READY but no trailer: the process was killed or ended itself (e.g. os._exit).
        oom_killed, code = self._inspect(name)
        if oom_killed:
            return result(
                ExecutionStatus.MEMORY_LIMIT_EXCEEDED, exit_code=code,
                error_message="Your program used too much memory.",
            )
        return result(
            ExecutionStatus.RUNTIME_ERROR, exit_code=code,
            error_message="Your program ended unexpectedly.",
        )

    def _kill_and_drain(self, name: str, proc, out: _Capture, err: _Capture) -> None:
        """Stop the container, then let the CLI flush and the capture threads reach EOF.

        `docker kill` (not the CLI process) so output still in flight is delivered. The container is
        removed later by _destroy. Every wait is bounded; the CLI is killed if it does not exit.
        """
        grace = _KILL_FAILED_GRACE_SECONDS
        try:
            if self._docker("kill", name).returncode == 0:
                grace = self.settings.cleanup_timeout_seconds
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("docker kill failed for %s: %s", name, exc)
        deadline = time.monotonic() + grace
        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            proc.kill()
            deadline = time.monotonic() + _KILL_FAILED_GRACE_SECONDS
        for capture in (out, err):
            capture.thread.join(max(0.0, deadline - time.monotonic()))
            if capture.thread.is_alive():
                logger.warning("output of %s was not fully drained", name)

    def _docker(self, *args: str) -> subprocess.CompletedProcess:
        return self._run(
            [self.settings.docker_binary, *args],
            capture_output=True, timeout=self.settings.cleanup_timeout_seconds,
        )

    def _inspect(self, name: str) -> tuple[bool, int]:
        try:
            done = self._docker(
                "inspect", "--format",
                "{{.State.Status}} {{.State.OOMKilled}} {{.State.ExitCode}}", name,
            )
            status, oom, code = done.stdout.decode().split()
            if done.returncode != 0 or status != "exited" or not 0 <= int(code) <= 255:
                raise ValueError(f"unexpected state {status!r}")
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise InfrastructureError(f"docker inspect failed: {exc}") from exc
        return oom == "true", int(code)

    def _destroy(self, name: str, proc, *, started: bool) -> None:
        """Kill the CLI and force-remove the container. Never raises for Docker errors."""
        # Killing the CLI does not stop the container. If it is aborted during startup, the daemon
        # may still be creating the container, so remove a second time after a short grace period.
        late_create_possible = not started and proc.poll() is None
        try:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=self.settings.cleanup_timeout_seconds)
        except (OSError, subprocess.TimeoutExpired):
            logger.warning("could not stop docker CLI for %s", name)
        self._remove(name)
        if late_create_possible:
            time.sleep(_LATE_CREATE_GRACE_SECONDS)
            self._remove(name)

    def _remove(self, name: str) -> None:
        try:
            done = self._docker("rm", "-f", name)
            if done.returncode != 0 and b"no such container" not in done.stderr.lower():
                logger.error("failed to remove %s: %s", name, done.stderr[-500:])
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("failed to remove %s: %s", name, exc)


@lru_cache
def get_executor() -> DockerExecutor:
    return DockerExecutor(get_execution_settings())
