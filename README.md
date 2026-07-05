# Aegis

**Local execution guardrails for hostile AI-generated Python.**

AI coding agents increasingly need to run code they just wrote. That code can
read files, call internal services, fork processes, burn CPU, or try to exfiltrate
credentials unless the execution boundary is explicit. Hosted sandbox products
validate that this is a real category: teams are willing to route generated code
through hardened execution environments. Aegis takes the local-first wedge:
unprivileged Docker execution, air-gapped/network-disabled defaults,
Python-first APIs, and no SaaS dependency.

Aegis is for developers and agent frameworks that want a small open-source
sandbox layer they can inspect, test, and run on their own machine or CI worker.
It is not a production security claim yet.

## Quick Demo

From this checkout, with Docker available and the configured base image already
present locally, run a generated snippet locally:

```bash
uv run aegis run --code 'print(42)'
```

Aegis defaults Docker to `--pull never`, so it will not contact Docker Hub or
another registry during execution. If you are online and need the default image,
prepare it explicitly first:

```bash
docker pull python:3.12-slim
```

For air-gapped use, pre-pull or pre-build the configured image before entering
the offline environment and tag it with the image name in `SandboxPolicy`.

Expected shape:

```text
42
```

For machine-readable agent output:

```bash
uv run aegis run --json --code 'print("hello from aegis")'
```

## Synthetic Hostile Demo

The examples are synthetic and use the public `aegis run` surface. This demo
tries an outbound TCP connection to a reserved documentation address; under the
default `--network none` policy it should report that networking was blocked:

```bash
uv run aegis run examples/hostile_network_probe.py
```

Expected shape:

```text
network-blocked: OSError
```

## What Is Implemented Today

The current package provides the public foundation:

- typed sandbox request, policy, limit, and result objects;
- deterministic Docker command construction that is testable without Docker;
- restrictive default Docker flags in command construction:
  `--pull never`, `--network none`, non-root user `65534:65534`, dropped
  capabilities, `no-new-privileges`, read-only root filesystem, memory/CPU/PID
  limits, and a read-only temporary workspace mount;
- a minimal `DockerSandbox.run_python()` wrapper that accepts only safe relative
  Python filenames, writes a snippet into a temporary workspace prepared for the
  unprivileged container user, invokes Docker, and returns bounded `stdout`,
  bounded `stderr`, exit code, timeout state, success state, an error category,
  and truncation metadata;
- an initial `aegis run` CLI for inline `--code` and file inputs;
- deterministic JSON output for CLI and library results;
- a synthetic hostile-network demo using the public CLI surface;
- documentation scaffolding for the security charter, threat model, roadmap, and
  implementable task packets.

Docker integration proof, full hostile-code regression coverage, stdin CLI
input, release gates, broader OOM taxonomy, and agent-framework adapters are
roadmap work.

## Public Wedge

Aegis is deliberately narrow:

- **Local:** runs through a local Docker runtime instead of a hosted sandbox
  service.
- **Unprivileged:** defaults to a non-root container user with Linux capabilities
  dropped.
- **Network-disabled:** generated code should not get outbound network access by
  default.
- **Air-gapped by default:** the core path is designed for local execution
  without package download, hosted callbacks, or sandbox service accounts; the
  configured container image must already exist locally.
- **Docker-based:** uses a familiar container boundary and keeps command
  construction auditable.
- **Python-first:** starts with untrusted LLM-generated Python snippets because
  that is the common agent execution path.
- **No SaaS required:** no remote account, API key, or hosted control plane is
  required for the core execution path.

## Security Caveat

Aegis treats generated code as hostile, but this repository is still early. Do
not describe Aegis as production-grade, container-escape-proof, or a complete
malware sandbox. The current implementation builds and runs restrictive Docker
commands; the roadmap still needs real Docker integration tests, hostile-code
regressions, OOM policy work, and documented release gates.

See [docs/security-charter.md](docs/security-charter.md) and
[docs/threat-model.md](docs/threat-model.md) for the current security boundary.

## Intended Use

```python
from aegis import DockerSandbox, SandboxPolicy

sandbox = DockerSandbox(policy=SandboxPolicy())
result = sandbox.run_python("print('hello from aegis')")
print(result.exit_code, result.stdout)
```

## Documentation

- [Security charter](docs/security-charter.md): actor, protected assets,
  implemented controls, planned hardening, and non-goals.
- [Threat model](docs/threat-model.md): hostile-code scenarios and expected
  controls.
- [Architecture](docs/architecture.md): current component boundaries.
- [Roadmap](docs/roadmap.md): phased implementation path.
- [Task packets](docs/tasks/task-packets.md): actionable work packets and
  acceptance checks.

## Development

```bash
uv run --with pytest pytest tests
uv run --with ruff ruff check .
```

Docker is required for the execution demo and future integration tests. Command
construction unit tests do not require Docker.
