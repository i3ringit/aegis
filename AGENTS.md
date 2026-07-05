# Aegis Agent Instructions

Aegis is security-sensitive infrastructure. Do not weaken default isolation for
convenience.

Rules:

- Treat user code and generated code as hostile.
- Keep defaults network-disabled and unprivileged.
- Never add host filesystem mounts beyond an explicit temporary workspace.
- Keep Docker command construction testable without requiring Docker.
- Separate security claims that are implemented from roadmap claims.
- Do not copy private Kastor trading logic into this package.
- Use synthetic examples only.

Before implementing a task, read `README.md`, `docs/roadmap.md`,
`docs/open-questions.md`, and `docs/tasks/task-packets.md`.
