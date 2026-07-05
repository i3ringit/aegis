import json
from io import StringIO
from pathlib import Path

import pytest

import aegis.cli as cli
from aegis import DockerSandbox, ExecutionResult, SandboxRequest


class FakeSandbox:
    def __init__(self, result: ExecutionResult) -> None:
        self.result = result
        self.calls: list[tuple[str, str]] = []

    def run_python(self, code: str, filename: str = "main.py") -> ExecutionResult:
        self.calls.append((code, filename))
        return self.result


class RaisingSandbox:
    def run_python(self, code: str, filename: str = "main.py") -> ExecutionResult:
        raise RuntimeError("runner exploded")


def test_help_text_exposes_run_command(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.run(["--help"])

    captured = capsys.readouterr()
    assert exc.value.code == 0
    assert "run" in captured.out
    assert "restrictive Docker sandbox" in captured.out


def test_run_help_text_lists_inputs(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.run(["run", "--help"])

    captured = capsys.readouterr()
    assert exc.value.code == 0
    assert "--code" in captured.out
    assert "--json" in captured.out
    assert "path" in captured.out


def test_run_code_human_output_uses_injected_sandbox() -> None:
    sandbox = FakeSandbox(ExecutionResult.from_completed_process(0, "hello\n", ""))
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--code", "print('hello')"],
        sandbox_factory=lambda: sandbox,
        stdout=stdout,
        stderr=stderr,
    )

    assert exit_code == 0
    assert stdout.getvalue() == "hello\n"
    assert stderr.getvalue() == ""
    assert sandbox.calls == [("print('hello')", "main.py")]


def test_run_file_human_output_uses_file_name(tmp_path: Path) -> None:
    source = tmp_path / "case.py"
    source.write_text("print('from file')\n", encoding="utf-8")
    sandbox = FakeSandbox(ExecutionResult.from_completed_process(0, "from file\n", ""))
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", str(source)],
        sandbox_factory=lambda: sandbox,
        stdout=stdout,
        stderr=stderr,
    )

    assert exit_code == 0
    assert stdout.getvalue() == "from file\n"
    assert stderr.getvalue() == ""
    assert sandbox.calls == [("print('from file')\n", "case.py")]


def test_json_output_contains_deterministic_result_fields() -> None:
    sandbox = FakeSandbox(ExecutionResult.from_completed_process(0, "ok\n", ""))
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--json", "--code", "print('ok')"],
        sandbox_factory=lambda: sandbox,
        stdout=stdout,
        stderr=stderr,
    )

    payload = json.loads(stdout.getvalue())
    assert exit_code == 0
    assert stderr.getvalue() == ""
    assert payload == {
        "error_category": "success",
        "exit_code": 0,
        "stderr": "",
        "stderr_bytes": 0,
        "stderr_omitted_bytes": 0,
        "stderr_truncated": False,
        "stdout": "ok\n",
        "stdout_bytes": 3,
        "stdout_omitted_bytes": 0,
        "stdout_truncated": False,
        "succeeded": True,
        "timed_out": False,
    }


def test_json_output_contains_failure_result_fields() -> None:
    sandbox = FakeSandbox(ExecutionResult.from_completed_process(9, "", "bad\n"))
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--json", "--code", "raise SystemExit(9)"],
        sandbox_factory=lambda: sandbox,
        stdout=stdout,
        stderr=stderr,
    )

    payload = json.loads(stdout.getvalue())
    assert exit_code == 9
    assert stderr.getvalue() == ""
    assert payload["exit_code"] == 9
    assert payload["stderr"] == "bad\n"
    assert payload["stdout"] == ""
    assert payload["timed_out"] is False
    assert payload["error_category"] == "nonzero_exit"


def test_missing_input_is_deterministic_without_traceback() -> None:
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(["run"], stdout=stdout, stderr=stderr)

    assert exit_code == 2
    assert stdout.getvalue() == ""
    assert "missing input" in stderr.getvalue()
    assert "Traceback" not in stderr.getvalue()


def test_conflicting_input_json_is_deterministic(tmp_path: Path) -> None:
    source = tmp_path / "case.py"
    source.write_text("print(1)\n", encoding="utf-8")
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--json", "--code", "print(2)", str(source)],
        stdout=stdout,
        stderr=stderr,
    )

    payload = json.loads(stdout.getvalue())
    assert exit_code == 2
    assert stderr.getvalue() == ""
    assert payload["error_category"] == "conflicting_input"
    assert payload["exit_code"] == 2
    assert "Traceback" not in payload["stderr"]


def test_nonexistent_file_json_is_deterministic(tmp_path: Path) -> None:
    missing = tmp_path / "missing.py"
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--json", str(missing)],
        stdout=stdout,
        stderr=stderr,
    )

    payload = json.loads(stdout.getvalue())
    assert exit_code == 2
    assert stderr.getvalue() == ""
    assert payload["error_category"] == "file_not_found"
    assert str(missing) in payload["stderr"]
    assert "Traceback" not in payload["stderr"]


def test_sandbox_exception_becomes_structured_execution_failure() -> None:
    stdout = StringIO()
    stderr = StringIO()

    exit_code = cli.run(
        ["run", "--json", "--code", "print(1)"],
        sandbox_factory=RaisingSandbox,
        stdout=stdout,
        stderr=stderr,
    )

    payload = json.loads(stdout.getvalue())
    assert exit_code == 1
    assert stderr.getvalue() == ""
    assert payload["error_category"] == "execution_failed"
    assert "runner exploded" in payload["stderr"]
    assert "Traceback" not in payload["stderr"]


def test_default_sandbox_factory_uses_restrictive_policy() -> None:
    sandbox = cli.default_sandbox_factory()
    command = sandbox.build_command(Path("/tmp/aegis-case"), SandboxRequest("print(1)"))

    assert isinstance(sandbox, DockerSandbox)
    assert command[command.index("--network") + 1] == "none"
    assert command[command.index("--pull") + 1] == "never"
    assert command[command.index("--user") + 1] == "65534:65534"
    assert "--read-only" in command
    assert command[command.index("--cap-drop") + 1] == "ALL"
    assert command[command.index("--security-opt") + 1] == "no-new-privileges"
