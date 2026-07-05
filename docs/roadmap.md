# Roadmap

Aegis is an open-source wedge for local, unprivileged, network-disabled
execution of AI-generated Python. Hosted sandbox products validate the need for
safe agent execution; this roadmap keeps Aegis focused on the local/no-SaaS path
and separates implemented behavior from planned hardening.

Checkboxes are delivery state, not aspiration. A box is checked only after the
task's acceptance checks pass, completion evidence is recorded, and the packet is
archived. Task definitions live in [task-packets.md](tasks/task-packets.md);
completed packets should move into `docs/tasks/archive/`.

## Current Foundation

Implemented in the extraction-stage scaffold:

- typed request, policy, limit, and result models;
- Docker command construction with restrictive defaults;
- minimal `DockerSandbox.run_python()` execution wrapper;
- initial `aegis run` CLI for inline code and file inputs;
- deterministic JSON serialization for execution results;
- local-only image pull policy and bounded stdout/stderr capture metadata;
- unit tests for command construction, result categories, and CLI behavior.

Not yet implemented: stdin CLI input, Docker integration test suite,
full hostile-code regression corpus, release gates, broader OOM taxonomy, and
agent-framework adapters. Open roadmap packets stay unchecked until their full
acceptance checks and completion evidence are recorded.

## Phase 0 - Public Project Foundation

Exit gate: a first-time contributor understands the wedge, the security
boundary, and the task lifecycle without reading private Kastor context.

- [ ] `P00-T001` Establish security charter and threat model.
- [ ] `P00-T002` Harden repository workflow and documentation contract.
- [ ] `P00-T003` Define supported runtime matrix and Docker baseline.
- [ ] `P00-T004` Stabilize minimal Python API, CLI, and command builder docs.

## Phase 1 - Sandbox Execution MVP

Exit gate: a Python snippet can run through the public API in a constrained
Docker container, with deterministic result fields and cleanup behavior.

- [ ] `P01-T001` Implement execution workspace lifecycle and cleanup guarantees.
- [ ] `P01-T002` Preserve restrictive Docker command construction as a public
  contract.
- [ ] `P01-T003` Stabilize structured execution-result schema and error taxonomy.
- [ ] `P01-T004` Add public examples for safe local Python execution.

## Phase 2 - Docker Integration Proof

Exit gate: real Docker tests prove the default controls in environments where
Docker is available and skip clearly where it is not.

- [ ] `P02-T001` Add Docker integration test harness and skip policy.
- [ ] `P02-T002` Prove default network denial and non-root execution.
- [ ] `P02-T003` Prove capability drop, `no-new-privileges`, and read-only root
  filesystem behavior.
- [ ] `P02-T004` Prove memory, CPU, PID, and timeout behavior with documented
  result mapping.

## Phase 3 - Hostile-Code Regression Corpus

Exit gate: synthetic hostile-code fixtures cover the main abuse classes without
copying private Kastor logic or relying on external services.

- [ ] `P03-T001` Add filesystem and mount-policy hostile fixtures.
- [ ] `P03-T002` Add network-exfiltration and package-install hostile fixtures.
- [ ] `P03-T003` Add process, memory, CPU, timeout, and output-flood fixtures.
- [ ] `P03-T004` Document known non-goals and suspected-escape response policy.

## Phase 4 - CLI, JSON Output, And Agent Integration

Exit gate: agent frameworks can call Aegis as a local execution backend through
a stable command-line surface and parse machine-readable results.

- [ ] `P04-T001` Complete `aegis run` CLI for files, stdin, and inline snippets.
- [ ] `P04-T002` Stabilize JSON output mode for orchestration systems.
- [ ] `P04-T003` Add public synthetic agent-integration examples.
- [ ] `P04-T004` Publish package metadata, release checklist, and first public
  tag.

## Release Claim Rule

The README, package metadata, and release notes may claim only behavior backed by
completed packets and recorded evidence. Stronger security language stays in the
roadmap until integration tests and hostile-code regressions prove it.
