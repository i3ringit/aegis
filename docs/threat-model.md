# Threat Model

Aegis assumes the submitted Python code is hostile. The trusted side is the
operator, the Aegis package code, and the local Docker runtime configuration.
The untrusted side is the generated Python snippet and anything it imports or
executes inside the container.

## Trust Boundaries

- **Host to Docker:** Aegis asks Docker to create the isolation boundary. Docker,
  the host kernel, and the host filesystem permissions remain part of the
  trusted computing base.
- **Aegis to generated code:** Aegis accepts only a safe relative Python
  filename, writes generated code into a temporary workspace, and executes it in
  the container. The code can control its own process behavior and output, but
  should not control host files, host network access, Docker flags, or Aegis
  result parsing.
- **Workspace to host:** The only host path intended for container access is the
  per-run temporary workspace. No project root, home directory, Docker socket,
  credential directory, or private corpus should be mounted.

## Implemented Default Controls

Current product controls include:

- `--network none` for default network denial;
- `--pull never` so a missing image does not trigger implicit registry access;
- `--user 65534:65534` for non-root execution;
- `--cap-drop ALL` and `--security-opt no-new-privileges`;
- `--read-only` for the container root filesystem;
- memory, CPU, and PID limit flags;
- one read-only bind mount for the temporary workspace;
- safe relative Python filename validation before writing the snippet;
- subprocess timeout handling around Docker execution;
- bounded stdout/stderr capture with truncation metadata;
- deterministic execution-result categories and JSON serialization;
- an `aegis run` CLI for inline code and file inputs.

These controls are implemented in the generated Docker command. Runtime proof is
planned through integration tests and a hostile-code regression corpus.

## Planned Controls

Planned hardening covers:

- real Docker tests for each default control;
- cleanup checks for success, failure, timeout, and Docker errors;
- scenario fixtures for hostile generated Python;
- stdin input, JSON schema documentation, and additional machine-readable error
  classes for OOM and broader policy violations;
- documented supported Docker/Python versions and base image update cadence;
- release gates that prevent production-security claims without evidence.

## Hostile-Code Scenarios

| Scenario | Example hostile behavior | Current default | Remaining proof |
| --- | --- | --- | --- |
| Host file read | Try to open `/host/home/.ssh/id_rsa` or scan mounted paths. | Only the temporary workspace is mounted, and it is mounted read-only. | Add regression proving no project root, home directory, or credential path is mounted. |
| Network exfiltration | Use `urllib`, sockets, DNS, or package installers to contact the internet or internal services. | Docker command uses `--network none`. | Add integration tests for outbound TCP, DNS, and metadata-service attempts. |
| Workspace mutation | Modify the submitted script, drop extra files, or write results into `/workspace`. | Workspace bind mount is read-only. | Add tests that writes under `/workspace` fail clearly. |
| Root or capability abuse | Call privileged operations, setuid helpers, mount filesystems, or change network settings. | Container runs as `65534:65534`, drops all capabilities, and sets `no-new-privileges`. | Add integration tests for identity, capability-sensitive commands, and privilege escalation probes. |
| Fork bomb | Spawn child processes until the host process table is stressed. | Docker command includes `--pids-limit`. | Add hostile-code fixture that tries to exceed the PID limit and reports controlled failure. |
| Memory exhaustion | Allocate memory until the host or runner is pressured. | Docker command includes `--memory`. | Add memory-pressure integration tests and document OOM result mapping. |
| CPU spin or infinite loop | Run `while True: pass` or expensive computation indefinitely. | Docker command includes `--cpus`; `run_python()` also uses a subprocess timeout. | Add timeout tests across success, nonzero exit, and infinite-loop paths. |
| Output flooding | Write very large stdout/stderr streams to exhaust caller memory or logs. | Aegis drains stdout/stderr through a bounded buffer and exposes truncation metadata. | Add hostile-code fixture coverage for output flooding. |
| Docker/runtime escape probing | Probe kernel, namespace, filesystem, or runtime vulnerabilities. | Aegis reduces container privileges but does not claim escape immunity. | Define escape-response policy and keep this outside production-security claims. |

## Non-Goals And Boundaries

Aegis does not try to prove container escape immunity, protect against a
malicious Docker daemon, or run arbitrary untrusted workloads as a hosted
multi-tenant service. It also does not copy private Kastor trading logic into
public tests or examples; hostile fixtures must be synthetic.
