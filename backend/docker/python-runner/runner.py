"""Trusted in-container runner for LearnMate (standard library only).

Never import anything from the LearnMate backend here: this file is the only code copied into the image.

Protocol (documented in docs/execution.md)
  host -> container stdin, one frame:
      b"LMX1" | nonce (16 ASCII hex) | source_len (u32 BE) | stdin_len (u32 BE) | source | learner stdin
  container -> host:
      stdout: b"@@LM-READY <nonce>@@\\n" first, then the learner program's stdout
      stderr: the learner program's stderr, then b"\\n@@LM-END <nonce> {json}@@\\n"
      json:   {"outcome": "exit" | "exception" | "syntax_error", "code": <0-255>}
  Runner-level failures (bad frame) exit with 97 before READY is written.

The nonce only stops accidental or naive marker collisions; it is not a security boundary, because the
learner's code runs in this process. Results are learner feedback, not tamper-proof assessment.
"""
import argparse
import io
import json
import linecache
import os
import re
import struct
import sys
import traceback

MAGIC = b"LMX1"
NONCE_LEN = 16
SIZES = struct.Struct(">II")
HEADER_LEN = len(MAGIC) + NONCE_LEN + SIZES.size
EXIT_PROTOCOL_ERROR = 97
SOURCE_NAME = "main.py"
_NONCE_RE = re.compile(rb"[0-9a-f]{16}")


def _write_fd(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


def _protocol_error(message: str) -> None:
    _write_fd(2, f"runner protocol error: {message}\n".encode())
    os._exit(EXIT_PROTOCOL_ERROR)


def _read_exact(stream, size: int) -> bytes:
    chunks, remaining = [], size
    while remaining:
        chunk = stream.read(min(remaining, 65536))
        if not chunk:
            _protocol_error("truncated frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _exit_code(exc: SystemExit) -> int:
    """Mirror CPython: None -> 0, int -> int (mod 256), anything else is printed and gives 1."""
    code = exc.code
    if code is None:
        return 0
    if isinstance(code, int):
        return code & 0xFF
    _write_fd(2, f"{code}\n".encode(errors="replace"))
    return 1


def _run_learner_code(source: str, stdin_text: str) -> tuple[str, int]:
    sys.stdin = io.StringIO(stdin_text)
    # Let tracebacks show the learner's own source lines.
    linecache.cache[SOURCE_NAME] = (len(source), None, source.splitlines(keepends=True), SOURCE_NAME)
    try:
        code = compile(source, SOURCE_NAME, "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        sys.__stderr__.write("".join(traceback.format_exception_only(type(exc), exc)))
        return "syntax_error", 1
    try:
        exec(code, {"__name__": "__main__"})
    except SystemExit as exc:
        return "exit", _exit_code(exc)
    except BaseException as exc:  # noqa: BLE001 - everything the learner raises is reported
        tb = exc.__traceback__.tb_next if exc.__traceback__ else None  # hide runner frames
        traceback.print_exception(type(exc), exc, tb, file=sys.__stderr__)
        return "exception", 1
    return "exit", 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-source-bytes", type=int, required=True)
    parser.add_argument("--max-stdin-bytes", type=int, required=True)
    args = parser.parse_args()

    stream = sys.stdin.buffer
    header = _read_exact(stream, HEADER_LEN)
    if header[:4] != MAGIC:
        _protocol_error("bad magic")
    nonce = header[4 : 4 + NONCE_LEN]
    if not _NONCE_RE.fullmatch(nonce):
        _protocol_error("bad nonce")
    source_len, stdin_len = SIZES.unpack(header[4 + NONCE_LEN :])
    if source_len > args.max_source_bytes or stdin_len > args.max_stdin_bytes:
        _protocol_error("declared size exceeds limit")
    source_bytes = _read_exact(stream, source_len)
    stdin_bytes = _read_exact(stream, stdin_len)
    if stream.read(1):
        _protocol_error("trailing data after frame")
    try:
        source, stdin_text = source_bytes.decode("utf-8"), stdin_bytes.decode("utf-8", errors="replace")
    except UnicodeDecodeError:
        _protocol_error("source is not valid UTF-8")

    _write_fd(1, b"@@LM-READY " + nonce + b"@@\n")  # host starts the learner-code timer here
    outcome, code = _run_learner_code(source, stdin_text)

    for stream_ in (sys.__stdout__, sys.__stderr__):
        try:
            stream_.flush()
        except Exception:  # noqa: BLE001 - learner code may have closed the streams
            pass
    trailer = json.dumps({"outcome": outcome, "code": code}, separators=(",", ":")).encode()
    _write_fd(2, b"\n@@LM-END " + nonce + b" " + trailer + b"@@\n")
    os._exit(code)  # skips interpreter teardown so stray learner threads cannot keep the container alive


if __name__ == "__main__":
    main()
