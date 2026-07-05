# Architecture

Aegis has one core boundary: convert hostile generated Python code into one
constrained local Docker execution and return structured results. The public
wedge is intentionally narrow: local, unprivileged, network-disabled,
Docker-based, Python-first, and no SaaS required.

## Current Components

- `SandboxRequest`: code and a safe relative Python filename for one execution.
- `SandboxPolicy`: container image, local image-pull policy, and isolation
  settings.
- `SandboxLimits`: memory, CPU, PID, timeout, and output-capture limits.
- `DockerSandbox`: command construction plus a minimal execution wrapper.
- `ExecutionResult`: bounded stdout/stderr, truncation metadata, exit code,
  timeout flag, success flag, error category, and JSON serialization.
- `aegis run`: CLI wrapper for inline code and file inputs, with optional JSON
  output.

## Current Execution Flow

1. Caller submits Python code through `DockerSandbox.run_python()` or
   `aegis run`.
2. Aegis validates the requested filename and writes the code to a per-run
   temporary directory.
3. `DockerSandbox.build_command()` builds a Docker argument list with the
   configured policy and limits.
4. Aegis invokes Docker with bounded stdout/stderr pipe draining and a
   subprocess timeout.
5. Aegis returns `ExecutionResult`.

## Implemented Defaults

Product code currently includes:

- network mode `none`;
- local image policy `--pull never`;
- non-root user `65534:65534`;
- read-only container root filesystem;
- dropped Linux capabilities;
- `no-new-privileges`;
- memory, CPU, and PID limits;
- one read-only bind mount for the temporary workspace;
- safe relative Python filename validation before the host script write.
- host workspace/script permissions that allow the unprivileged container user
  to read the generated script without granting write access;
- bounded stdout/stderr capture with deterministic truncation metadata.

## Planned Architecture Work

The roadmap still needs:

- workspace cleanup tests across success and failure paths;
- Docker integration tests that prove each default at runtime;
- hostile-code regression fixtures;
- richer result taxonomy for OOM and broader policy violations;
- stdin support and schema docs for `aegis run --json`;
- public synthetic agent-integration examples.

## Design Rules

- Treat generated code as hostile.
- Keep command construction testable without Docker.
- Keep defaults network-disabled and unprivileged.
- Do not mount the project root, home directory, Docker socket, credential
  stores, or private corp paths into the sandbox.
- Execution results must be serializable and attributable to one run.
- Security claims must be backed by tests or documented as planned work.
