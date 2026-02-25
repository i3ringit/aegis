"""Core sandbox runner.

Executes arbitrary Python code inside a hardened, unprivileged Docker
container with:

* Air-gapped networking  (--network none)
* Strict glibc memory limits via Docker --memory / --memory-swap and the
  MALLOC_ARENA_MAX / MALLOC_MMAP_THRESHOLD_ env-vars baked into the image
* All Linux capabilities dropped (--cap-drop ALL)
* Privilege-escalation prevention (--security-opt no-new-privileges)
* Read-only root filesystem with a small tmpfs scratch area
* PID and CPU limits to prevent fork/resource bombs
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Public constants – callers may override these per-invocation
# ---------------------------------------------------------------------------

#: Docker image produced by the project Dockerfile.
DEFAULT_IMAGE: str = "aegis-sandbox"

#: Maximum resident-set size the container may allocate (Docker --memory).
DEFAULT_MEMORY: str = "128m"

#: Wall-clock seconds before the container is forcibly killed.
DEFAULT_TIMEOUT: int = 10

#: Maximum number of processes/threads the container may spawn.
DEFAULT_PIDS_LIMIT: int = 64

#: CPU share (fractional cores) granted to the container.
DEFAULT_CPUS: str = "0.5"


# ---------------------------------------------------------------------------
# Result & error types
# ---------------------------------------------------------------------------


@dataclass
class ExecutionResult:
    """Structured output from a sandbox run."""

    stdout: str
    stderr: str
    returncode: int

    @property
    def success(self) -> bool:
        """True when the process exited with code 0."""
        return self.returncode == 0


class SandboxError(RuntimeError):
    """Raised when the sandbox infrastructure itself fails (not user code)."""


# ---------------------------------------------------------------------------
# Main entry-point
# ---------------------------------------------------------------------------


def run(
    code: str,
    *,
    image: str = DEFAULT_IMAGE,
    memory: str = DEFAULT_MEMORY,
    timeout: int = DEFAULT_TIMEOUT,
    pids_limit: int = DEFAULT_PIDS_LIMIT,
    cpus: str = DEFAULT_CPUS,
) -> ExecutionResult:
    """Execute *code* inside a secure Docker sandbox.

    Parameters
    ----------
    code:
        Python source code to evaluate.
    image:
        Docker image name built from the project Dockerfile.
    memory:
        Maximum memory (applies to both --memory and --memory-swap so swap
        is effectively disabled).  Accepts Docker size strings, e.g. "128m".
    timeout:
        Seconds to wait before the container is killed.  A
        :class:`SandboxError` is raised on expiry.
    pids_limit:
        Maximum number of PIDs allowed inside the container.
    cpus:
        Fractional CPU cores to grant, e.g. "0.5".

    Returns
    -------
    ExecutionResult
        Captured stdout, stderr, and the exit code of the Python process.

    Raises
    ------
    SandboxError
        When the container times out or when Docker itself cannot be invoked.
    """
    cmd = [
        "docker", "run",
        "--rm",
        # ── Network isolation ────────────────────────────────────────────
        "--network=none",
        # ── Memory limits (swap == memory ⇒ no swap) ────────────────────
        "--memory", memory,
        "--memory-swap", memory,
        # ── CPU throttle ────────────────────────────────────────────────
        f"--cpus={cpus}",
        # ── PID limit ───────────────────────────────────────────────────
        f"--pids-limit={pids_limit}",
        # ── Capability & privilege hardening ────────────────────────────
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        # ── Filesystem hardening ────────────────────────────────────────
        "--read-only",
        "--tmpfs=/tmp:size=64m,mode=1777",
        # ── Image & code ────────────────────────────────────────────────
        image,
        code,
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(
            f"Container exceeded the {timeout}s timeout"
        ) from exc
    except FileNotFoundError as exc:
        raise SandboxError(
            "Docker executable not found – is Docker installed and on PATH?"
        ) from exc

    return ExecutionResult(
        stdout=proc.stdout,
        stderr=proc.stderr,
        returncode=proc.returncode,
    )
