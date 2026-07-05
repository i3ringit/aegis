# Security Charter

Aegis exists to give AI agents a local, auditable execution boundary for
untrusted LLM-generated Python. The project starts narrow so its claims can be
tested: run one snippet in one constrained Docker container, return structured
results, and keep the host outside the temporary workspace out of reach.

## Actor

The primary actor is a developer, agent framework, or CI job that needs to run
Python code produced by an AI system. The code being executed is not trusted,
even when the prompt, model, or calling agent is trusted.

## Hostile-Code Assumption

Generated code may be malicious, confused, or dependency-influenced. It may try
to read host files, discover credentials, call network services, write outside
its workspace, spawn many processes, consume memory or CPU, hide output, or
probe container/runtime weaknesses. Aegis documentation and tests must assume
hostile behavior by default.

## Protected Assets

Aegis is designed to protect:

- host files outside the explicit temporary workspace;
- local credentials, SSH keys, cloud tokens, and agent secrets;
- internal network services and metadata endpoints;
- the operator's CPU, memory, process table, and wall-clock time;
- integrity of the package, tests, task packets, and security documentation;
- structured execution evidence: command, stdout, stderr, exit code, timeout
  state, error category, and JSON output.

## Implemented Controls

The current scaffold implements these controls in product code:

- `SandboxPolicy` defaults Docker networking to `none`.
- `SandboxPolicy` defaults Docker image handling to `--pull never`, so
  execution fails closed when the configured image is not already local.
- `SandboxPolicy` defaults the container user to `65534:65534`.
- `DockerSandbox.build_command()` includes memory, CPU, and PID limit flags.
- `DockerSandbox.build_command()` adds `--read-only` for the container root
  filesystem by default.
- `DockerSandbox.build_command()` drops all Linux capabilities by default.
- `DockerSandbox.build_command()` sets `no-new-privileges`.
- `DockerSandbox.build_command()` mounts only the per-run temporary workspace at
  `/workspace`, and mounts it read-only.
- `DockerSandbox.run_python()` accepts only safe relative Python filenames,
  writes the requested snippet to a temporary directory, prepares that directory
  and script for read-only access by the unprivileged container user, invokes
  the generated Docker command, captures bounded output, and maps subprocess
  timeouts to an `ExecutionResult` with `timed_out=True`.
- `ExecutionResult` exposes deterministic dictionary and JSON serialization
  with success, nonzero-exit, timeout, Docker-unavailable, invalid-filename,
  and generic execution-failure categories plus stdout/stderr truncation
  metadata.
- The `aegis run` CLI accepts inline code and file inputs and can emit JSON.
- Unit tests verify restrictive command construction, result categories, and CLI
  behavior without requiring Docker.

These are implemented defaults, not a completed security proof. Their real
runtime effect still needs Docker integration tests and hostile-code regression
coverage.

## Planned Hardening

Before Aegis can make stronger release claims, the roadmap must add:

- integration tests that prove network denial, non-root execution, dropped
  capabilities, read-only root filesystem behavior, PID limits, memory pressure
  behavior, and timeout behavior against a real Docker runtime;
- workspace lifecycle tests for success, failure, and timeout cleanup;
- a hostile-code regression corpus covering file, network, process, resource,
  and output-abuse scenarios;
- completion of the error taxonomy for OOM and broader policy violations;
- stdin support and schema documentation for CLI/JSON agent orchestration;
- release documentation that states the supported Docker/Python matrix and known
  limitations;
- an escape-response policy for suspected container/runtime vulnerabilities.

## Non-Goals

Aegis does not claim:

- production-grade security in the current extraction-stage repository;
- immunity to Docker, kernel, container runtime, or hardware vulnerabilities;
- protection from a malicious Docker daemon or privileged host operator;
- support for arbitrary languages, package installation, browsers, GPUs, or
  long-lived services in the initial public wedge;
- SaaS isolation, remote scheduling, multi-tenant quotas, or hosted control
  planes;
- private Kastor trading logic, datasets, prompts, or internal workflows.

## Documentation Contract

Security claims must stay testable. A claim belongs in "Implemented Controls"
only when product code and tests support it. A claim belongs in "Planned
Hardening" when it is intended but not proven. Roadmap, task packets, README,
and architecture docs must preserve that split.
