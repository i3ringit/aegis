# aegis

**Agentic Execution Guardrail & Isolation Sandbox**

A secure, unprivileged Docker sandbox for evaluating LLM-generated Python code.
Features strict glibc memory limits and air-gapped network isolation for safe
autonomous execution.

---

## Security features

| Hardening layer | Mechanism |
|---|---|
| Unprivileged execution | Container runs as uid/gid 65534 (`nobody`); all Linux capabilities dropped (`--cap-drop=ALL`) |
| No privilege escalation | `--security-opt=no-new-privileges` |
| Air-gapped networking | `--network=none` – no inbound or outbound connectivity |
| Strict memory limits | `--memory` + `--memory-swap` set to the same value (swap disabled); glibc tuned via `MALLOC_ARENA_MAX=1` and `MALLOC_MMAP_THRESHOLD_=131072` inside the image |
| Read-only filesystem | `--read-only` with a small `tmpfs` at `/tmp` |
| PID / fork-bomb protection | `--pids-limit` |
| CPU throttle | `--cpus` |

---

## Quick start

### 1. Build the sandbox image

```bash
docker build -t aegis-sandbox .
```

### 2. Install the Python package

```bash
pip install -e ".[dev]"
```

### 3. Run code

```python
from aegis import run

result = run("print('hello from the sandbox!')")
print(result.stdout)   # hello from the sandbox!
print(result.success)  # True
```

---

## API

```python
aegis.run(
    code: str,
    *,
    image: str = "aegis-sandbox",   # Docker image to use
    memory: str = "128m",           # Memory cap (swap is disabled)
    timeout: int = 10,              # Seconds before container is killed
    pids_limit: int = 64,           # Max PIDs inside the container
    cpus: str = "0.5",              # Fractional CPU cores
) -> ExecutionResult
```

`ExecutionResult` fields:

| Field | Type | Description |
|---|---|---|
| `stdout` | `str` | Captured standard output |
| `stderr` | `str` | Captured standard error |
| `returncode` | `int` | Process exit code |
| `success` | `bool` | `True` when `returncode == 0` |

A `SandboxError` is raised when the container times out or when Docker cannot be invoked.

---

## Running the tests

```bash
# Unit tests (no Docker required)
pytest

# Integration tests (require live Docker + aegis-sandbox image)
pytest -m integration
```
