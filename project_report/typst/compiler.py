from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import subprocess
import time


def sha256_file(path: Path) -> str:
    """Return the lowercase SHA-256 digest for one existing file."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class CompileAttempt:
    """Complete process and file-hash evidence for one Typst invocation."""

    command: tuple[str, ...]
    exit_code: int | None
    stdout: str
    stderr: str
    source_hash: str | None
    output_hash: str | None
    timed_out: bool = False
    launch_error: str | None = None
    duration_seconds: float = 0.0

    @property
    def succeeded(self) -> bool:
        return self.exit_code == 0 and self.output_hash is not None


def _decoded_stream(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def compile_typst(
    executable: Path,
    source: Path,
    output: Path,
    root: Path,
    *,
    timeout_seconds: float = 120,
) -> CompileAttempt:
    """Compile one task-local Typst source and retain exact failure evidence."""

    executable = Path(executable)
    source = Path(source)
    output = Path(output)
    root = Path(root)
    command = (
        str(executable),
        "compile",
        "--root",
        str(root),
        str(source),
        str(output),
    )
    source_hash = sha256_file(source) if source.is_file() else None
    output.unlink(missing_ok=True)
    started = time.monotonic()
    try:
        completed = subprocess.run(
            list(command),
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        return CompileAttempt(
            command=command,
            exit_code=None,
            stdout=_decoded_stream(error.output),
            stderr=_decoded_stream(error.stderr),
            source_hash=source_hash,
            output_hash=sha256_file(output) if output.is_file() else None,
            timed_out=True,
            duration_seconds=time.monotonic() - started,
        )
    except OSError as error:
        details = f"{type(error).__name__}: {error}"
        return CompileAttempt(
            command=command,
            exit_code=None,
            stdout="",
            stderr=details,
            source_hash=source_hash,
            output_hash=sha256_file(output) if output.is_file() else None,
            launch_error=details,
            duration_seconds=time.monotonic() - started,
        )
    return CompileAttempt(
        command=command,
        exit_code=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
        source_hash=source_hash,
        output_hash=sha256_file(output) if output.is_file() else None,
        duration_seconds=time.monotonic() - started,
    )


__all__ = ["CompileAttempt", "compile_typst", "sha256_file"]
