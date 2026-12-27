# Execution engine (Stage 2.2)

Runs untrusted learner Python inside an ephemeral Docker container. Independent of FastAPI and PostgreSQL.
**Status:** 2.2.1 (image, runner, settings, schemas) verified. 2.2.2 (host-side manager) written; its real-Docker
tests have not been run yet. See PROGRESS.md for what was actually executed.

## Deviation from the original spec (approved)
The spec asked for a temporary host workspace mounted read-only. LearnMate instead sends the source and the
learner's stdin to the container as one length-prefixed frame on **stdin**. Reasons: no bind mounts (no Windows
path or file-sharing problems, no host directory exposed), no workspace to clean up, and the root filesystem stays
read-only. The source is never on a command line and never written to disk (it lives in memory inside the container).
Source and stdin are separate fields; the learner program reads stdin from an in-memory buffer.

## Protocol (host <-> `runner.py`)
Host -> container stdin, one frame:

    "LMX1" | nonce (16 hex chars, random per run) | source_len u32 BE | stdin_len u32 BE | source | stdin

The runner rejects bad magic, bad nonce, sizes above `--max-source-bytes/--max-stdin-bytes`, truncated or trailing
data, and non-UTF-8 source with exit code 97 *before* READY. Container -> host:

- stdout: `@@LM-READY <nonce>@@\n` as the very first bytes, then the learner's stdout.
- stderr: the learner's stderr, then `\n@@LM-END <nonce> {"outcome":..., "code":N}@@\n`.
  `outcome` is `exit` (including SystemExit, exact code preserved mod 256), `exception` or `syntax_error`.

The trailer is needed because an exception and `sys.exit(1)` both end with exit code 1. The nonce only prevents
accidental collisions: learner code runs in the runner's process and could forge markers. That only affects the
learner's own feedback; results are not tamper-proof assessments.

## Timing
The host starts the learner-code timer when it reads READY (`EXEC_TIMEOUT_SECONDS`, default 5 s) and kills the
container **by name** on expiry. Before READY a separate startup limit applies (`EXEC_STARTUP_TIMEOUT_SECONDS`,
default 15 s); no READY in time means `infrastructure_error`. `execution_time_ms` is host-measured from READY to exit
(or kill) and **excludes Docker startup**. There is no in-container watchdog: the host is the only timeout authority.

## Host manager (`app/execution/docker_manager.py`)
`get_executor().execute(request, cancel=None)` is blocking and returns an `ExecutionResult`.
- One `docker run` per execution, named `learnmate-exec-<execution_id>` and labelled
  `app.learnmate.component=execution`. No mounts. `--log-driver none` keeps learner output out of Docker's host logs.
- No `--rm`: the container must still exist so `docker inspect` can report `OOMKilled`. `docker rm -f` runs on every
  exit path; if startup is aborted it runs twice, one second apart, in case the daemon was still creating it.
- Threads drain stdout and stderr with fixed buffer caps. On timeout or cap overflow the manager runs `docker kill`,
  waits (bounded) for both streams to reach EOF, then builds the result and removes the container.
- `--init` puts a small init process at PID 1 to forward signals and reap child processes. Fixed limits:
  `--ulimit nofile=64` (open files) and `fsize=1 MiB` (largest file written); neither is configurable.
- Truncation flags can only be set with `output_limit_exceeded`, so a timeout whose streams could not be drained
  returns partial output unflagged (a warning is logged).
- Setting `cancel` raises `ExecutionCancelled` (no result). Async callers: use `asyncio.to_thread` and set the event.
- `EXEC_MAX_CONCURRENT_EXECUTIONS` applies per executor, so per backend process. A run that waits longer than
  `EXEC_STARTUP_TIMEOUT_SECONDS` for a slot returns `infrastructure_error`.
- No END trailer after READY (e.g. `os._exit`): `memory_limit_exceeded` if OOM-killed, else `runtime_error`,
  keeping the real exit code.
- OOM is only checked when the trailer is missing: if only a learner's child process is OOM-killed and the main
  program finishes, the run is not reported as `memory_limit_exceeded`.

## Tests
- `tests/execution/test_docker_manager.py`: no Docker (fakes, plus the real `runner.py` as an unisolated host process).
- `tests/execution/test_docker_integration.py`: real Docker; needs `RUN_DOCKER_TESTS=1`.

## Statuses
See `ExecutionStatus` in `backend/app/execution/schemas.py` (docstring defines each). Out-of-memory is detected from
Docker's container state (`OOMKilled`), not from the exit code alone.

## Build and check the image (PowerShell, repo root)
```powershell
docker version --format "{{.Server.Version}}"      # daemon reachable
docker info --format "{{.OSType}}"                 # must print: linux
docker build -t learnmate-python-runner:1 .\backend\docker\python-runner
python .\backend\docker\python-runner\smoke_test.py   # venv active; 9 cases run inside containers
```
The base image is pinned to `python:3.13.6-slim-bookworm` (`--build-arg PYTHON_IMAGE=...` to override, e.g. a digest).
Images are never pulled at run time (`--pull never`), so build it first.

## Settings (`EXEC_*`, hard caps enforced; see `app/execution/config.py`)
`EXEC_TIMEOUT_SECONDS=5` (max 30), `EXEC_STARTUP_TIMEOUT_SECONDS=15`, `EXEC_MEMORY_MB=128` (max 512),
`EXEC_CPUS=0.5` (max 2), `EXEC_PIDS_LIMIT=32`, `EXEC_MAX_SOURCE_BYTES/STDIN/STDOUT/STDERR=65536`,
`EXEC_MAX_CONCURRENT_EXECUTIONS=2`, `EXEC_IMAGE`, `EXEC_DOCKER_BINARY`. Learners cannot influence any of them.

## Known limitations (so far)
If the backend process is killed hard, a running container is left behind (there is no in-container watchdog).
List leftovers with `docker ps -a --filter label=app.learnmate.component=execution`.
Docker flags reduce risk; they do not guarantee safety (kernel or container-escape bugs are out of scope). Local
Docker gives the backend host-level power, so this setup is for development, not an internet-facing service, which
would need a stronger sandbox (gVisor, Firecracker or a hosted execution service).
