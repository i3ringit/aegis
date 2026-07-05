# Open Task Packets

Read the repository documentation contract before implementing a packet. Packets
are ordered by dependency and phase.

## Agent Execution Prompt

> Address task `<TASK-ID>` in this repository. First read `README.md`,
> `AGENTS.md`, `docs/security-charter.md`, `docs/threat-model.md`,
> `docs/roadmap.md`, `docs/open-questions.md`, and this file. Confirm
> dependencies are complete. If not, stop and report the dependency. Otherwise,
> move only the requested packet into `docs/tasks/archive/<TASK-ID>.md` with
> status `In progress`, implement only its stated scope, and follow the packet
> contract. Do not weaken sandbox defaults, commit secrets, copy private Kastor
> trading logic, mount host paths beyond an explicit temporary workspace, or
> claim production security without evidence.

## Packet Completion Evidence

Every completed packet must record:

- exact commands run and exit codes;
- relevant stdout/stderr observations or generated artifacts;
- files changed;
- acceptance checks satisfied;
- security claims added or intentionally avoided;
- any follow-up tasks or open questions.

## Phase 0 - Public Project Foundation

### P00-T001 - Establish Security Charter And Threat Model

- **Status:** Open.
- **Objective:** Define Aegis's public security boundary for local execution of
  hostile AI-generated Python.
- **Context:** Aegis is split out as a public open-source wedge. The docs must
  explain what Aegis protects before stronger hardening work begins.
- **Dependencies:** None.
- **Deliverables/files:** `docs/security-charter.md`, `docs/threat-model.md`,
  updates to `README.md`.
- **Acceptance checks:**
  - Charter names actor, hostile-code assumption, protected assets, implemented
    controls, planned hardening, and non-goals.
  - Threat model includes at least five synthetic hostile-code scenarios.
  - README links the security docs and does not claim production-grade security
    or container escape immunity.
  - Implemented controls are separated from planned hardening.
- **Non-goals:** Formal verification, kernel proof, Docker escape immunity, or
  private Kastor logic.
- **Completion evidence placeholder:** Add command output for doc inspection,
  links to changed sections, and any deferred security questions.

### P00-T002 - Harden Repository Workflow And Documentation Contract

- **Status:** Open.
- **Objective:** Make future contributors follow a security-first task lifecycle.
- **Context:** Aegis should not accept convenience exceptions that weaken
  isolation or blur planned and implemented claims.
- **Dependencies:** `P00-T001`.
- **Deliverables/files:** `CONTRIBUTING.md`,
  `.github/pull_request_template.md`, `docs/tasks/archive/`, updates to
  `AGENTS.md`.
- **Acceptance checks:**
  - Contributor docs require reading the charter, threat model, roadmap, and
    active packet before changes.
  - Pull request template asks for tests, security-impact notes, and explicit
    implemented-vs-planned claim review.
  - Task lifecycle explains when to archive packets and record evidence.
  - Guidance repeats that defaults stay network-disabled, unprivileged, and
    limited to a temporary workspace mount.
- **Non-goals:** Full CI matrix or release automation.
- **Completion evidence placeholder:** Record created workflow docs, rendered
  template sections, and validation commands.

### P00-T003 - Define Supported Runtime Matrix And Docker Baseline

- **Status:** Open.
- **Objective:** Document supported Python versions, Docker runtime assumptions,
  and base image policy.
- **Context:** The scaffold defaults to `python:3.12-slim`, while
  `pyproject.toml` supports Python 3.11+. Operators need clear expectations.
- **Dependencies:** `P00-T001`.
- **Deliverables/files:** `docs/runtime-matrix.md`, updates to `README.md` and
  `pyproject.toml` only if support claims change.
- **Acceptance checks:**
  - Runtime matrix names supported Python versions and Docker versions or
    Docker capability requirements.
  - Linux, macOS Docker Desktop, and CI expectations are explicit.
  - Rootless Docker and Podman are either supported with checks or documented as
    open/deferred.
  - Base image update cadence and CVE handling are described.
- **Non-goals:** Implementing Podman support or maintaining multiple base images
  before the first release.
- **Completion evidence placeholder:** Record matrix decisions, commands used to
  inspect package metadata, and any open environment questions.

### P00-T004 - Stabilize Minimal Python API, CLI, And Command Builder Docs

- **Status:** Open.
- **Objective:** Treat the initial Python API, CLI wrapper, result schema, and
  Docker command builder as the public foundation for later execution work.
- **Context:** The scaffold exposes `DockerSandbox`, `SandboxPolicy`,
  `SandboxLimits`, `SandboxRequest`, `ExecutionResult`, and an `aegis run`
  console entry point.
- **Dependencies:** None.
- **Deliverables/files:** `src/aegis/`, `tests/`, API docs in `README.md` or
  `docs/architecture.md`.
- **Acceptance checks:**
  - Unit tests verify network-disabled, non-root, capability-dropped,
    no-new-privileges, read-only root, memory, CPU, and PID command flags.
  - Command construction remains testable without Docker.
  - Public docs accurately show the Python API, initial CLI, and JSON result
    surface without promising unimplemented stdin, Docker integration proof, or
    hostile-code coverage.
  - Policy defaults do not mount project root, home directory, Docker socket, or
    credential paths.
- **Non-goals:** Docker integration tests, hostile-code corpus, stdin CLI input,
  or agent-framework adapters.
- **Completion evidence placeholder:** Record unit-test command output and cite
  API documentation sections.

## Phase 1 - Sandbox Execution MVP

### P01-T001 - Implement Execution Workspace Lifecycle And Cleanup Guarantees

- **Status:** Open.
- **Objective:** Ensure each execution gets one isolated temporary workspace and
  cleanup runs after success, failure, timeout, and Docker invocation errors.
- **Context:** `run_python()` currently uses a temporary directory. The lifecycle
  needs explicit tests and error-path coverage.
- **Dependencies:** `P00-T004`.
- **Deliverables/files:** `src/aegis/sandbox.py`, unit tests, architecture notes
  if semantics change.
- **Acceptance checks:**
  - Tests prove scripts are written only under the per-run temporary workspace.
  - Cleanup is verified for success, nonzero exit, timeout, and Docker-missing
    paths.
  - Filename handling rejects path traversal and absolute paths.
  - No host filesystem mount beyond the explicit temporary workspace is added.
- **Non-goals:** Long-lived container pools or shared workspaces.
- **Completion evidence placeholder:** Record tests, temp path observations, and
  any cleanup limitations.

### P01-T002 - Preserve Restrictive Docker Command Construction As A Public Contract

- **Status:** Open.
- **Objective:** Lock down the Docker flags that represent Aegis's default
  isolation posture.
- **Context:** Later features must not weaken network, user, capability, mount,
  or resource defaults for convenience.
- **Dependencies:** `P00-T004`.
- **Deliverables/files:** `src/aegis/sandbox.py`, tests, `docs/security-charter.md`
  if the implemented control list changes.
- **Acceptance checks:**
  - Tests assert `--network none`, `--user 65534:65534`, `--cap-drop ALL`,
    `--security-opt no-new-privileges`, `--read-only`, memory, CPU, and
    `--pids-limit`.
  - Tests assert only the temporary workspace is mounted and the mount is
    read-only unless an explicit future packet changes policy with evidence.
  - Custom limits remain possible without changing restrictive defaults.
  - Docker command construction can be reviewed as a pure list of arguments.
- **Non-goals:** Proving runtime enforcement against Docker.
- **Completion evidence placeholder:** Record unit-test output and command list
  examples.

### P01-T003 - Stabilize Structured Execution-Result Schema And Error Taxonomy

- **Status:** Open.
- **Objective:** Make callers reliably distinguish success, nonzero exit,
  timeout, Docker unavailability, execution-start failures, OOM, invalid request,
  and policy errors.
- **Context:** Agent frameworks need machine-readable results before they can
  safely automate retries or explanations. The scaffold has initial
  `ExecutionResult` categories and JSON serialization; this packet completes the
  public contract.
- **Dependencies:** `P01-T001`.
- **Deliverables/files:** result models in `src/aegis/`, tests, README/API docs.
- **Acceptance checks:**
  - Result schema documents fields, types, and stability expectations.
  - Timeout, nonzero exit, Docker unavailable, invalid filename, and successful
    execution are represented distinctly in tests.
  - OOM behavior is represented or explicitly deferred to Docker integration
    proof.
  - Captured output semantics are documented, including any truncation policy or
    lack of one.
- **Non-goals:** Agent-specific adapters or hosted APIs.
- **Completion evidence placeholder:** Record tests and sample result objects.

### P01-T004 - Add Public Examples For Safe Local Python Execution

- **Status:** Open.
- **Objective:** Provide synthetic examples that demonstrate safe local use
  without private Kastor logic.
- **Context:** A first-time developer should be able to run or inspect a simple
  example without learning internal workflows.
- **Dependencies:** `P01-T003`.
- **Deliverables/files:** `examples/`, README snippets, optional docs page.
- **Acceptance checks:**
  - Example uses synthetic code only.
  - Example works through the public Python API.
  - Docs state Docker is required for execution examples but not for command
    construction unit tests.
  - Example does not request network access or host mounts.
- **Non-goals:** Agent-framework integration or hosted execution.
- **Completion evidence placeholder:** Record example command, exit code, and
  expected output.

## Phase 2 - Docker Integration Proof

### P02-T001 - Add Docker Integration Test Harness And Skip Policy

- **Status:** Open.
- **Objective:** Create a test layer that exercises real Docker when available
  and skips clearly when unavailable.
- **Context:** Unit tests prove command construction, not runtime enforcement.
  Runtime claims need real Docker evidence.
- **Dependencies:** `P01-T001`, `P01-T002`, `P01-T003`.
- **Deliverables/files:** `tests/integration/`, pytest markers or config, CI
  notes in docs.
- **Acceptance checks:**
  - Integration tests detect Docker availability without failing unit-only
    environments.
  - Skip messages explain missing Docker or missing image prerequisites.
  - CI docs show how to run unit tests alone and integration tests with Docker.
  - Tests use synthetic snippets and do not require network access.
- **Non-goals:** Requiring Docker for all contributors.
- **Completion evidence placeholder:** Record unit-only output and Docker-enabled
  output when available.

### P02-T002 - Prove Default Network Denial And Non-Root Execution

- **Status:** Open.
- **Objective:** Verify two core security defaults through real container
  execution.
- **Context:** Aegis's wedge depends on generated code being local and
  unprivileged by default.
- **Dependencies:** `P02-T001`.
- **Deliverables/files:** integration tests, threat-model evidence notes if
  needed.
- **Acceptance checks:**
  - Test proves outbound DNS/TCP attempts fail under default policy.
  - Test proves `os.getuid()` and `os.getgid()` match the configured non-root
    user.
  - Failures are reported as controlled execution results, not harness crashes.
  - No test requires contacting an external live service.
- **Non-goals:** Proving all network namespace edge cases.
- **Completion evidence placeholder:** Record Docker test command, exit code,
  and observed stdout/stderr.

### P02-T003 - Prove Capability Drop, No-New-Privileges, And Read-Only Root

- **Status:** Open.
- **Objective:** Verify privilege-reduction flags and root filesystem behavior
  against real Docker execution.
- **Context:** These are core defaults in the security charter and need runtime
  evidence before stronger claims.
- **Dependencies:** `P02-T001`.
- **Deliverables/files:** integration tests and documentation updates if result
  semantics change.
- **Acceptance checks:**
  - Test proves writes to root-owned system paths fail.
  - Test proves capability-sensitive operations fail or are unavailable.
  - Test verifies `no-new-privileges` is present in the command and, where
    practical, observable in runtime behavior.
  - Test output distinguishes expected denial from Docker setup failure.
- **Non-goals:** Full Linux capability audit or kernel proof.
- **Completion evidence placeholder:** Record Docker test output and denied
  operation observations.

### P02-T004 - Prove Memory, CPU, PID, And Timeout Behavior

- **Status:** Open.
- **Objective:** Verify resource controls produce bounded, explainable outcomes.
- **Context:** Agent execution must fail closed when generated code consumes too
  many resources.
- **Dependencies:** `P02-T001`, `P01-T003`.
- **Deliverables/files:** integration tests, result taxonomy docs.
- **Acceptance checks:**
  - Memory-pressure fixture produces a documented OOM or nonzero result.
  - Fork fixture hits the PID limit without destabilizing the host.
  - Infinite-loop fixture returns a timeout result.
  - CPU limit behavior is documented with a practical assertion that is stable
    enough for CI.
- **Non-goals:** Benchmarking or precise CPU scheduling guarantees.
- **Completion evidence placeholder:** Record Docker test output, durations, and
  result classifications.

## Phase 3 - Hostile-Code Regression Corpus

### P03-T001 - Add Filesystem And Mount-Policy Hostile Fixtures

- **Status:** Open.
- **Objective:** Preserve host filesystem isolation through synthetic regression
  tests.
- **Context:** Generated code should not read project roots, home directories,
  credentials, Docker sockets, or mutable host paths.
- **Dependencies:** `P02-T001`, `P02-T003`.
- **Deliverables/files:** hostile fixtures, tests, threat-model updates.
- **Acceptance checks:**
  - Fixtures attempt host path discovery, credential reads, Docker socket access,
    workspace mutation, and path traversal.
  - Tests prove only the intended temporary workspace appears in Docker mounts.
  - Fixtures are synthetic and contain no private secrets or private Kastor
    logic.
  - Expected denials are documented as stable regression outcomes.
- **Non-goals:** Container escape proof or host forensic tooling.
- **Completion evidence placeholder:** Record fixture list, test output, and
  denied access observations.

### P03-T002 - Add Network-Exfiltration And Package-Install Hostile Fixtures

- **Status:** Open.
- **Objective:** Prove generated code cannot use default execution to reach the
  network or install packages.
- **Context:** Network-disabled execution is central to the local air-gapped
  wedge.
- **Dependencies:** `P02-T002`.
- **Deliverables/files:** hostile fixtures, integration tests, threat-model
  updates.
- **Acceptance checks:**
  - Fixtures attempt DNS lookup, outbound TCP, HTTP fetch, and package-manager
    calls.
  - Tests avoid dependence on external live services by using deterministic
    local or unroutable targets.
  - Results are classified consistently in the execution taxonomy.
  - Docs keep package installation out of scope unless a future packet adds an
    explicit policy.
- **Non-goals:** Proxy support, dependency resolution, or online package caches.
- **Completion evidence placeholder:** Record fixture output and classification
  examples.

### P03-T003 - Add Process, Memory, CPU, Timeout, And Output-Flood Fixtures

- **Status:** Open.
- **Objective:** Preserve resource-exhaustion behavior through hostile
  regressions.
- **Context:** Agents can produce accidental or malicious loops, allocation
  storms, process storms, and huge logs.
- **Dependencies:** `P02-T004`.
- **Deliverables/files:** hostile fixtures, tests, result taxonomy updates.
- **Acceptance checks:**
  - Fixtures cover fork bomb, memory pressure, CPU spin, sleep/timeout, and
    stdout/stderr flooding.
  - Tests stay bounded and safe for CI runners.
  - Result schema distinguishes timeout from other nonzero failures.
  - Output flooding is either capped with tests or documented as a known gap.
- **Non-goals:** Performance optimization or stress benchmarking.
- **Completion evidence placeholder:** Record fixture output, durations, and any
  known gaps.

### P03-T004 - Document Known Non-Goals And Suspected-Escape Response Policy

- **Status:** Open.
- **Objective:** Make unsupported claims and security-response behavior explicit.
- **Context:** Aegis must not imply immunity to Docker or kernel vulnerabilities.
- **Dependencies:** `P03-T001`, `P03-T002`, `P03-T003`.
- **Deliverables/files:** security docs, README caveats, release checklist.
- **Acceptance checks:**
  - Docs list non-goals including container escape immunity, malicious Docker
    daemon protection, hosted multi-tenancy, and arbitrary language support.
  - Suspected escape response explains how to disable claims, file an issue,
    add regression coverage, and cut a release note.
  - Release docs forbid production-grade claims without completed evidence.
  - No private incident details or private Kastor logic are included.
- **Non-goals:** Incident-response automation or vulnerability bounty program.
- **Completion evidence placeholder:** Record doc sections and review notes.

## Phase 4 - CLI, JSON Output, And Agent Integration

### P04-T001 - Complete `aegis run` CLI For Files, Stdin, And Inline Snippets

- **Status:** Open.
- **Objective:** Provide the one-command local demo and operator surface.
- **Context:** The scaffold includes an initial `aegis run` command for inline
  `--code` and file paths. This packet completes the CLI surface, including
  stdin and documentation polish.
- **Dependencies:** `P01-T003`, `P01-T004`.
- **Deliverables/files:** CLI module, `pyproject.toml` script entry point,
  tests, README updates.
- **Acceptance checks:**
  - CLI runs inline snippets, stdin, and file inputs through the same sandbox
    policy defaults as the Python API.
  - CLI returns nonzero for sandbox execution failures and prints clear stderr.
  - CLI rejects path traversal and unsafe filenames.
  - README one-command demo stays aligned with the implemented CLI options and
    Docker requirements.
- **Non-goals:** Shell execution, arbitrary languages, or hosted runners.
- **Completion evidence placeholder:** Record CLI commands, exit codes, stdout,
  stderr, and doc updates.

### P04-T002 - Stabilize JSON Output Mode For Orchestration Systems

- **Status:** Open.
- **Objective:** Make the initial JSON mode stable enough for agent frameworks
  to parse execution results without scraping terminal text.
- **Context:** Aegis should be usable by local agent tools without a SaaS
  control plane. The scaffold already emits JSON for CLI results; this packet
  adds schema documentation and covers edge cases.
- **Dependencies:** `P04-T001`, `P01-T003`.
- **Deliverables/files:** CLI JSON mode hardening, schema docs, tests.
- **Acceptance checks:**
  - `aegis run --json` emits stable JSON for success, nonzero exit, timeout, and
    Docker unavailable cases.
  - JSON includes exit code, stdout, stderr, timeout state, error class, and
    policy metadata that is safe to expose.
  - Human-readable stderr does not corrupt JSON stdout.
  - Schema docs include examples and versioning notes.
- **Non-goals:** Remote APIs, webhooks, or hosted dashboards.
- **Completion evidence placeholder:** Record JSON samples and schema test
  output.

### P04-T003 - Add Public Synthetic Agent-Integration Examples

- **Status:** Open.
- **Objective:** Demonstrate how an agent framework can use Aegis as a local
  execution backend.
- **Context:** Examples should make integration obvious without exposing private
  Kastor workflows.
- **Dependencies:** `P04-T002`.
- **Deliverables/files:** `examples/agent_integration/`, README or docs page,
  tests when practical.
- **Acceptance checks:**
  - Example submits generated Python through Aegis and consumes structured
    results.
  - Example uses synthetic prompts, code, and outputs only.
  - Example keeps network disabled and avoids extra host mounts.
  - Docs explain how to adapt the pattern without suggesting production-grade
    security claims.
- **Non-goals:** Vendor-specific SDK maintenance or private Kastor adapter code.
- **Completion evidence placeholder:** Record example command, output, and
  security notes.

### P04-T004 - Publish Package Metadata, Release Checklist, And First Public Tag

- **Status:** Open.
- **Objective:** Prepare a public release that accurately reflects implemented
  behavior.
- **Context:** The package should be discoverable as a local AI-agent sandbox
  without overstating hardening.
- **Dependencies:** `P04-T001`, `P04-T002`, `P03-T004`.
- **Deliverables/files:** `pyproject.toml`, `CHANGELOG.md`,
  `docs/release-checklist.md`, README badges or metadata if used.
- **Acceptance checks:**
  - Package metadata names the local, Docker-based, Python-first, no-SaaS wedge.
  - Release checklist requires unit tests, Docker integration tests where
    available, hostile-code corpus, docs claim review, and changelog updates.
  - Changelog separates implemented features from planned work.
  - First tag instructions avoid production-grade or escape-immunity claims.
- **Non-goals:** Publishing automation, signed releases, or multi-platform binary
  artifacts.
- **Completion evidence placeholder:** Record build/check commands, metadata
  diff, and release checklist review.
