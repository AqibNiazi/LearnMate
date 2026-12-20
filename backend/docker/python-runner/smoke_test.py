"""Manual smoke test for the runner image (not part of the pytest suite).

Usage (PowerShell, from the repo root, venv active):
    python .\\backend\\docker\\python-runner\\smoke_test.py [image]

Every case, including the isolation checks, runs INSIDE a container started with the hardened flags
below. Stage 2.2.2 adds the real host-side engine; this only checks the image and the protocol.
"""
import json
import re
import secrets
import struct
import subprocess
import sys

DEFAULT_IMAGE = "learnmate-python-runner:1"
DOCKER_FLAGS = [
    "--rm", "-i", "--pull", "never", "--network", "none", "--read-only",
    "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges", "--memory", "128m", "--memory-swap", "128m",
    "--pids-limit", "32", "--user", "10001:10001",
]
RUNNER_ARGS = ["--max-source-bytes", "65536", "--max-stdin-bytes", "65536"]

CASES = [  # (name, source, stdin, isolation_only, check)
    ("print", 'print("hi")', "", False, lambda r: r["stdout"] == "hi\n" and (r["outcome"], r["code"]) == ("exit", 0)),
    ("stdin", "print(int(input()) * 2)", "21\n", False, lambda r: r["stdout"] == "42\n"),
    ("exception", "print('a')\n1 / 0", "", False,
     lambda r: r["outcome"] == "exception" and "ZeroDivisionError" in r["stderr"] and "line 2" in r["stderr"]
     and "runner.py" not in r["stderr"] and r["exit"] == 1),
    ("syntax_error", "print(", "", False, lambda r: r["outcome"] == "syntax_error" and "SyntaxError" in r["stderr"]),
    ("system_exit_3", "import sys\nsys.exit(3)", "", False, lambda r: (r["outcome"], r["code"], r["exit"]) == ("exit", 3, 3)),
    ("system_exit_1_vs_exception", "raise SystemExit(1)", "", False, lambda r: (r["outcome"], r["code"]) == ("exit", 1)),
    ("non_root", "import os\nprint(os.getuid())", "", True, lambda r: r["stdout"] == "10001\n"),
    ("read_only_fs", "try:\n    open('/x', 'w')\nexcept OSError:\n    print('blocked')", "", True, lambda r: r["stdout"] == "blocked\n"),
    ("no_network", "import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=2)\nexcept OSError:\n    print('no network')",
     "", True, lambda r: r["stdout"] == "no network\n"),
]


def build_frame(nonce: bytes, source: str, stdin: str) -> bytes:
    src, inp = source.encode(), stdin.encode()
    return b"LMX1" + nonce + struct.pack(">II", len(src), len(inp)) + src + inp


def execute(cmd: list[str], source: str, stdin: str = "") -> dict:
    nonce = secrets.token_hex(8).encode()
    proc = subprocess.run(cmd, input=build_frame(nonce, source, stdin), capture_output=True, timeout=60)
    ready = b"@@LM-READY " + nonce + b"@@\n"
    if not proc.stdout.startswith(ready):
        return {"error": f"no READY marker (exit {proc.returncode}): {proc.stderr[-300:]!r}"}
    match = re.search(rb"\n@@LM-END " + nonce + rb" (\{.*?\})@@\n\Z", proc.stderr, re.S)
    if not match:
        return {"error": f"no END trailer (exit {proc.returncode}): {proc.stderr[-300:]!r}"}
    meta = json.loads(match.group(1))
    return {
        "stdout": proc.stdout[len(ready):].decode(errors="replace"),
        "stderr": proc.stderr[: match.start()].decode(errors="replace"),
        "outcome": meta["outcome"], "code": meta["code"], "exit": proc.returncode,
    }


def main() -> int:
    image = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_IMAGE
    cmd = ["docker", "run", *DOCKER_FLAGS, image, *RUNNER_ARGS]
    failures = 0
    for name, source, stdin, _isolation_only, check in CASES:
        result = execute(cmd, source, stdin)
        ok = "error" not in result and check(result)
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  -> {result}"))
    print(f"\n{len(CASES) - failures}/{len(CASES)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
