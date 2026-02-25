"""Tests for aegis.sandbox.

Unit tests mock the Docker subprocess; integration tests require a live
Docker daemon and the aegis-sandbox image to be built first:

    docker build -t aegis-sandbox .
    pytest -m integration

By default only the unit tests run.
"""

from __future__ import annotations

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from aegis.sandbox import (
    DEFAULT_CPUS,
    DEFAULT_IMAGE,
    DEFAULT_MEMORY,
    DEFAULT_PIDS_LIMIT,
    DEFAULT_TIMEOUT,
    ExecutionResult,
    SandboxError,
    run,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_completed(stdout="", stderr="", returncode=0):
    cp = MagicMock(spec=subprocess.CompletedProcess)
    cp.stdout = stdout
    cp.stderr = stderr
    cp.returncode = returncode
    return cp


# ---------------------------------------------------------------------------
# Unit tests (no Docker required)
# ---------------------------------------------------------------------------


class TestExecutionResult:
    def test_success_true_on_zero(self):
        r = ExecutionResult(stdout="hi\n", stderr="", returncode=0)
        assert r.success is True

    def test_success_false_on_nonzero(self):
        r = ExecutionResult(stdout="", stderr="err", returncode=1)
        assert r.success is False


class TestRunCommandConstruction:
    """Verify that run() builds the correct docker CLI command."""

    def _run_and_capture_cmd(self, code="print('ok')", **kwargs):
        with patch("aegis.sandbox.subprocess.run", return_value=_make_completed("ok\n")) as mock:
            run(code, **kwargs)
            return mock.call_args[0][0]  # first positional arg = cmd list

    def test_network_none(self):
        cmd = self._run_and_capture_cmd()
        assert "--network=none" in cmd

    def test_memory_flags(self):
        cmd = self._run_and_capture_cmd(memory="256m")
        idx = cmd.index("--memory")
        assert cmd[idx + 1] == "256m"
        idx_swap = cmd.index("--memory-swap")
        assert cmd[idx_swap + 1] == "256m", "swap must equal memory (no swap)"

    def test_cap_drop_all(self):
        cmd = self._run_and_capture_cmd()
        assert "--cap-drop=ALL" in cmd

    def test_no_new_privileges(self):
        cmd = self._run_and_capture_cmd()
        assert "--security-opt=no-new-privileges" in cmd

    def test_read_only_filesystem(self):
        cmd = self._run_and_capture_cmd()
        assert "--read-only" in cmd

    def test_tmpfs_present(self):
        cmd = self._run_and_capture_cmd()
        assert any(arg.startswith("--tmpfs=") for arg in cmd)

    def test_pids_limit(self):
        cmd = self._run_and_capture_cmd(pids_limit=32)
        assert f"--pids-limit=32" in cmd

    def test_cpus(self):
        cmd = self._run_and_capture_cmd(cpus="1.0")
        assert "--cpus=1.0" in cmd

    def test_image_and_code_are_last(self):
        code = "x = 1"
        cmd = self._run_and_capture_cmd(code=code, image="my-image")
        assert cmd[-2] == "my-image"
        assert cmd[-1] == code

    def test_rm_flag(self):
        cmd = self._run_and_capture_cmd()
        assert "--rm" in cmd


class TestRunReturnValues:
    def test_returns_execution_result(self):
        with patch("aegis.sandbox.subprocess.run", return_value=_make_completed("hello\n", "", 0)):
            result = run("print('hello')")
        assert isinstance(result, ExecutionResult)
        assert result.stdout == "hello\n"
        assert result.stderr == ""
        assert result.returncode == 0

    def test_nonzero_exit_propagated(self):
        with patch("aegis.sandbox.subprocess.run", return_value=_make_completed("", "NameError", 1)):
            result = run("undefined_name")
        assert result.returncode == 1
        assert result.success is False


class TestRunErrorHandling:
    def test_timeout_raises_sandbox_error(self):
        with patch("aegis.sandbox.subprocess.run", side_effect=subprocess.TimeoutExpired("docker", 10)):
            with pytest.raises(SandboxError, match="timeout"):
                run("import time; time.sleep(999)")

    def test_docker_not_found_raises_sandbox_error(self):
        with patch("aegis.sandbox.subprocess.run", side_effect=FileNotFoundError):
            with pytest.raises(SandboxError, match="Docker executable not found"):
                run("print('x')")


class TestDefaults:
    """Smoke-test that module-level defaults have sensible values."""

    def test_default_image(self):
        assert DEFAULT_IMAGE == "aegis-sandbox"

    def test_default_memory_nonzero(self):
        assert DEFAULT_MEMORY

    def test_default_timeout_positive(self):
        assert DEFAULT_TIMEOUT > 0

    def test_default_pids_limit_positive(self):
        assert DEFAULT_PIDS_LIMIT > 0

    def test_default_cpus_nonzero(self):
        assert float(DEFAULT_CPUS) > 0


# ---------------------------------------------------------------------------
# Integration tests (require live Docker + built image)
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_integration_hello_world():
    result = run("print('hello, aegis')")
    assert result.success
    assert "hello, aegis" in result.stdout


@pytest.mark.integration
def test_integration_no_network():
    """Container must not be able to reach the internet."""
    result = run(
        "import urllib.request; urllib.request.urlopen('http://example.com', timeout=3)"
    )
    assert not result.success


@pytest.mark.integration
def test_integration_memory_oom():
    """Allocating beyond the memory limit should cause the process to be killed."""
    result = run(
        "data = []\nwhile True:\n    data.append(b'x' * 10**6)",
        memory="32m",
        timeout=15,
    )
    assert not result.success
