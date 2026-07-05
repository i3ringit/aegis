# Open Questions

- Should Aegis support rootless Docker as a first-class runtime?
- Is Podman support in scope for the first public release?
- Which base image cadence should be used for CVE updates?
- What schema versioning should JSON output use before the first public release?
- What minimum security review is required before a `1.0` claim?
- Should the default 64 KiB stdout/stderr cap be tuned before first release?
- Should the default workspace remain read-only for execution, or should a later
  packet introduce a separate writable scratch mount with strict cleanup tests?
- Which Docker versions and host platforms are required for the first public
  integration-test matrix?
