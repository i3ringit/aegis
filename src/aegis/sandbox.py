"""Docker sandbox primitives for hostile Python code."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO


RESULT_SUCCESS = "success"
RESULT_NONZERO_EXIT = "nonzero_exit"
RESULT_TIMEOUT = "timeout"
RESULT_DOCKER_UNAVAILABLE = "docker_unavailable"
RESULT_EXECUTION_FAILED = "execution_failed"
RESULT_INVALID_FILENAME = "invalid_filename"
_SAFE_PYTHON_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.py$")
_DEFAULT_OUTPUT_LIMIT_BYTES = 64 * 1024
_READ_CHUNK_BYTES = 8192
_WORKSPACE_MODE = 0o755
_SCRIPT_MODE = 0o444
_WORKSPACE_PARENT = Path("/tmp")


@dataclass(frozen=True)
class SandboxLimits:
    """Resource limits for one sandbox execution."""

    memory: str = "256m"
    cpus: str = "1.0"
    pids: int = 128
    timeout_seconds: int = 10
    output_limit_bytes: int = _DEFAULT_OUTPUT_LIMIT_BYTES

    def __post_init__(self) -> None:
        if self.output_limit_bytes < 0:
            raise ValueError("output_limit_bytes must be greater than or equal to 0")


@dataclass(frozen=True)
class SandboxPolicy:
    """Container isolation policy."""

    image: str = "python:3.12-slim"
    image_pull_policy: str = "never"
    network: str = "none"
    user: str = "65534:65534"
    read_only_root: bool = True
    drop_capabilities: tuple[str, ...] = ("ALL",)
    security_options: tuple[str, ...] = ("no-new-privileges",)
    limits: SandboxLimits = field(default_factory=SandboxLimits)


@dataclass(frozen=True)
class SandboxRequest:
    """A Python snippet plus execution metadata."""

    code: str
    filename: str = "main.py"


@dataclass(frozen=True)
class ExecutionResult:
    """Structured result from a sandbox execution."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False
    error_category: str | None = None
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    stdout_bytes: int | None = None
    stderr_bytes: int | None = None
    stdout_omitted_bytes: int = 0
    stderr_omitted_bytes: int = 0

    def __post_init__(self) -> None:
        if self.error_category is None:
            object.__setattr__(self, "error_category", self._inferred_category())
        if self.stdout_bytes is None:
            object.__setattr__(
                self,
                "stdout_bytes",
                len(self.stdout.encode("utf-8", errors="replace")),
            )
        if self.stderr_bytes is None:
            object.__setattr__(
                self,
                "stderr_bytes",
                len(self.stderr.encode("utf-8", errors="replace")),
            )

    @property
    def succeeded(self) -> bool:
        """Whether execution completed successfully."""

        return (
            self.exit_code == 0
            and not self.timed_out
            and self.error_category == RESULT_SUCCESS
        )

    @classmethod
    def from_completed_process(
        cls,
        exit_code: int,
        stdout: str,
        stderr: str,
        *,
        stdout_truncated: bool = False,
        stderr_truncated: bool = False,
        stdout_bytes: int | None = None,
        stderr_bytes: int | None = None,
        stdout_omitted_bytes: int = 0,
        stderr_omitted_bytes: int = 0,
    ) -> ExecutionResult:
        """Build a result from a completed container process."""

        category = RESULT_SUCCESS if exit_code == 0 else RESULT_NONZERO_EXIT
        return cls(
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            timed_out=False,
            error_category=category,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            stdout_bytes=stdout_bytes,
            stderr_bytes=stderr_bytes,
            stdout_omitted_bytes=stdout_omitted_bytes,
            stderr_omitted_bytes=stderr_omitted_bytes,
        )

    @classmethod
    def timeout(
        cls,
        stdout: str = "",
        stderr: str = "Sandbox execution timed out.",
        *,
        stdout_truncated: bool = False,
        stderr_truncated: bool = False,
        stdout_bytes: int | None = None,
        stderr_bytes: int | None = None,
        stdout_omitted_bytes: int = 0,
        stderr_omitted_bytes: int = 0,
    ) -> ExecutionResult:
        """Build a timeout result."""

        return cls(
            exit_code=124,
            stdout=stdout,
            stderr=stderr,
            timed_out=True,
            error_category=RESULT_TIMEOUT,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            stdout_bytes=stdout_bytes,
            stderr_bytes=stderr_bytes,
            stdout_omitted_bytes=stdout_omitted_bytes,
            stderr_omitted_bytes=stderr_omitted_bytes,
        )

    @classmethod
    def docker_unavailable(cls, stderr: str) -> ExecutionResult:
        """Build a result for missing or unavailable Docker execution."""

        return cls(
            exit_code=127,
            stdout="",
            stderr=stderr,
            timed_out=False,
            error_category=RESULT_DOCKER_UNAVAILABLE,
        )

    @classmethod
    def execution_failed(cls, stderr: str) -> ExecutionResult:
        """Build a result for generic sandbox execution failures."""

        return cls(
            exit_code=1,
            stdout="",
            stderr=stderr,
            timed_out=False,
            error_category=RESULT_EXECUTION_FAILED,
        )

    @classmethod
    def invalid_filename(cls, stderr: str) -> ExecutionResult:
        """Build a result for an unsafe workspace script filename."""

        return cls(
            exit_code=2,
            stdout="",
            stderr=stderr,
            timed_out=False,
            error_category=RESULT_INVALID_FILENAME,
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic, JSON-ready result mapping."""

        return {
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "timed_out": self.timed_out,
            "error_category": self.error_category,
            "succeeded": self.succeeded,
            "stdout_truncated": self.stdout_truncated,
            "stderr_truncated": self.stderr_truncated,
            "stdout_bytes": self.stdout_bytes,
            "stderr_bytes": self.stderr_bytes,
            "stdout_omitted_bytes": self.stdout_omitted_bytes,
            "stderr_omitted_bytes": self.stderr_omitted_bytes,
        }

    def to_json(self) -> str:
        """Serialize the result as deterministic JSON."""

        return json.dumps(self.to_dict(), sort_keys=True)

    def _inferred_category(self) -> str:
        if self.timed_out:
            return RESULT_TIMEOUT
        if self.exit_code == 0:
            return RESULT_SUCCESS
        return RESULT_NONZERO_EXIT


class DockerSandbox:
    """Run Python snippets inside a constrained Docker container."""

    def __init__(self, policy: SandboxPolicy | None = None) -> None:
        self.policy = policy or SandboxPolicy()

    def build_command(self, workdir: Path, request: SandboxRequest) -> list[str]:
        """Build the Docker command without executing it."""

        policy = self.policy
        limits = policy.limits
        command = [
            "docker",
            "run",
            "--rm",
            "--pull",
            policy.image_pull_policy,
            "--network",
            policy.network,
            "--user",
            policy.user,
            "--memory",
            limits.memory,
            "--cpus",
            limits.cpus,
            "--pids-limit",
            str(limits.pids),
            "--workdir",
            "/workspace",
            "--mount",
            f"type=bind,src={workdir},dst=/workspace,readonly",
        ]

        if policy.read_only_root:
            command.append("--read-only")

        for capability in policy.drop_capabilities:
            command.extend(["--cap-drop", capability])

        for option in policy.security_options:
            command.extend(["--security-opt", option])

        command.extend([policy.image, "python", request.filename])
        return command

    def run_python(self, code: str, filename: str = "main.py") -> ExecutionResult:
        """Execute Python code in Docker and return a structured result."""

        filename_error = _validate_workspace_python_filename(filename)
        if filename_error is not None:
            return ExecutionResult.invalid_filename(filename_error)

        request = SandboxRequest(code=code, filename=filename)
        with tempfile.TemporaryDirectory(
            prefix="aegis-",
            dir=_workspace_parent_for_container(),
        ) as tmp:
            workdir = Path(tmp)
            script = workdir / filename
            try:
                script.write_text(code, encoding="utf-8")
                _prepare_workspace_for_container(workdir, script)
            except OSError as exc:
                return ExecutionResult.execution_failed(
                    f"Sandbox workspace could not be prepared: {exc}."
                )

            command = self.build_command(workdir, request)

            try:
                completed = _run_bounded_process(
                    command,
                    timeout_seconds=self.policy.limits.timeout_seconds,
                    output_limit_bytes=self.policy.limits.output_limit_bytes,
                )
            except subprocess.TimeoutExpired as exc:
                return ExecutionResult.timeout(
                    stdout=_as_text(exc.stdout),
                    stderr=_as_text(exc.stderr) or "Sandbox execution timed out.",
                )
            except FileNotFoundError as exc:
                return ExecutionResult.docker_unavailable(
                    f"Docker executable was not found: {exc}."
                )
            except OSError as exc:
                return ExecutionResult.execution_failed(
                    f"Sandbox execution could not start: {exc}."
                )
            except subprocess.SubprocessError as exc:
                return ExecutionResult.execution_failed(
                    f"Sandbox execution failed: {exc}."
                )

            if completed.timed_out:
                return ExecutionResult.timeout(
                    stdout=completed.stdout.text,
                    stderr=completed.stderr.text or "Sandbox execution timed out.",
                    stdout_truncated=completed.stdout.truncated,
                    stderr_truncated=completed.stderr.truncated,
                    stdout_bytes=completed.stdout.total_bytes,
                    stderr_bytes=completed.stderr.total_bytes,
                    stdout_omitted_bytes=completed.stdout.omitted_bytes,
                    stderr_omitted_bytes=completed.stderr.omitted_bytes,
                )

            return ExecutionResult.from_completed_process(
                exit_code=completed.exit_code,
                stdout=completed.stdout.text,
                stderr=completed.stderr.text,
                stdout_truncated=completed.stdout.truncated,
                stderr_truncated=completed.stderr.truncated,
                stdout_bytes=completed.stdout.total_bytes,
                stderr_bytes=completed.stderr.total_bytes,
                stdout_omitted_bytes=completed.stdout.omitted_bytes,
                stderr_omitted_bytes=completed.stderr.omitted_bytes,
            )


def _validate_workspace_python_filename(filename: str) -> str | None:
    if not isinstance(filename, str):
        return (
            "Invalid sandbox filename: expected a string filename ending in .py."
        )

    if filename == "":
        return "Invalid sandbox filename: filename must not be empty."

    if filename != filename.strip():
        return "Invalid sandbox filename: surrounding whitespace is not allowed."

    path = Path(filename)
    if path.is_absolute():
        return "Invalid sandbox filename: absolute paths are not allowed."

    if "/" in filename or "\\" in filename:
        return "Invalid sandbox filename: path separators are not allowed."

    if ".." in filename:
        return "Invalid sandbox filename: parent traversal is not allowed."

    if not _SAFE_PYTHON_FILENAME.fullmatch(filename):
        return (
            "Invalid sandbox filename: use a single relative Python file name "
            "such as main.py."
        )

    return None


@dataclass(frozen=True)
class _CapturedOutput:
    text: str
    truncated: bool
    total_bytes: int
    omitted_bytes: int


@dataclass(frozen=True)
class _BoundedProcessResult:
    exit_code: int
    stdout: _CapturedOutput
    stderr: _CapturedOutput
    timed_out: bool = False


class _BoundedOutputBuffer:
    def __init__(self, limit_bytes: int) -> None:
        self._limit_bytes = limit_bytes
        self._chunks: list[bytes] = []
        self._captured_bytes = 0
        self._total_bytes = 0
        self._lock = threading.Lock()

    def append(self, chunk: bytes) -> None:
        if not chunk:
            return

        with self._lock:
            remaining = max(self._limit_bytes - self._captured_bytes, 0)
            if remaining:
                captured = chunk[:remaining]
                self._chunks.append(captured)
                self._captured_bytes += len(captured)
            self._total_bytes += len(chunk)

    def to_output(self) -> _CapturedOutput:
        with self._lock:
            captured = b"".join(self._chunks)
            omitted_bytes = self._total_bytes - self._captured_bytes
            return _CapturedOutput(
                text=captured.decode("utf-8", errors="replace"),
                truncated=omitted_bytes > 0,
                total_bytes=self._total_bytes,
                omitted_bytes=omitted_bytes,
            )


def _prepare_workspace_for_container(workdir: Path, script: Path) -> None:
    workdir.chmod(_WORKSPACE_MODE)
    script.chmod(_SCRIPT_MODE)


def _workspace_parent_for_container() -> str | None:
    if _WORKSPACE_PARENT.is_dir():
        return str(_WORKSPACE_PARENT)
    return None


def _run_bounded_process(
    command: list[str],
    *,
    timeout_seconds: int,
    output_limit_bytes: int,
) -> _BoundedProcessResult:
    stdout_capture = _BoundedOutputBuffer(output_limit_bytes)
    stderr_capture = _BoundedOutputBuffer(output_limit_bytes)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    readers = []
    if process.stdout is not None:
        readers.append(
            threading.Thread(
                target=_drain_pipe,
                args=(process.stdout, stdout_capture),
                daemon=True,
            )
        )
    if process.stderr is not None:
        readers.append(
            threading.Thread(
                target=_drain_pipe,
                args=(process.stderr, stderr_capture),
                daemon=True,
            )
        )

    for reader in readers:
        reader.start()

    timed_out = False
    try:
        exit_code = process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        exit_code = process.wait()

    for reader in readers:
        reader.join(timeout=1)

    return _BoundedProcessResult(
        exit_code=exit_code,
        stdout=stdout_capture.to_output(),
        stderr=stderr_capture.to_output(),
        timed_out=timed_out,
    )


def _drain_pipe(pipe: BinaryIO, capture: _BoundedOutputBuffer) -> None:
    try:
        while True:
            chunk = pipe.read(_READ_CHUNK_BYTES)
            if not chunk:
                return
            capture.append(chunk)
    finally:
        pipe.close()


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return value
