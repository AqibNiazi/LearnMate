# Execution engine (Stage 2.2)

Runs untrusted learner Python inside an ephemeral Docker container. Independent of FastAPI and PostgreSQL.
**Status:** 2.2.1 written (image, runner, settings, schemas). The host-side Docker manager arrives in 2.2.2.
Nothing here has been verified against real Docker yet; see PROGRESS.md for what was actually executed.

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
Images are never pulled at run time (`--pull never` in 2.2.2), so build it first.

## Settings (`EXEC_*`, hard caps enforced; see `app/execution/config.py`)
`EXEC_TIMEOUT_SECONDS=5` (max 30), `EXEC_STARTUP_TIMEOUT_SECONDS=15`, `EXEC_MEMORY_MB=128` (max 512),
`EXEC_CPUS=0.5` (max 2), `EXEC_PIDS_LIMIT=32`, `EXEC_MAX_SOURCE_BYTES/STDIN/STDOUT/STDERR=65536`,
`EXEC_MAX_CONCURRENT_EXECUTIONS=2`, `EXEC_IMAGE`, `EXEC_DOCKER_BINARY`. Learners cannot influence any of them.

## Known limitations (so far)
Docker flags reduce risk; they do not guarantee safety (kernel or container-escape bugs are out of scope). Local
Docker gives the backend host-level power, so this setup is for development, not an internet-facing service, which
would need a stronger sandbox (gVisor, Firecracker or a hosted execution service).
