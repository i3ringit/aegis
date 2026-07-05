import json
import stat
import sys
from pathlib import Path

import aegis.sandbox as sandbox_mod
from aegis import (
    DockerSandbox,
    ExecutionResult,
    SandboxLimits,
    SandboxPolicy,
    SandboxRequest,
)


def test_build_command_uses_restrictive_defaults() -> None:
    sandbox = DockerSandbox()
    workdir = Path("/tmp/aegis-case")
    command = sandbox.build_command(workdir, SandboxRequest("print(1)"))

    assert command[0:2] == ["docker", "run"]
    assert _option_value(command, "--pull") == "never"
    assert _option_value(command, "--network") == "none"
    assert _option_value(command, "--user") == "65534:65534"
    assert _option_value(command, "--memory") == "256m"
    assert _option_value(command, "--cpus") == "1.0"
    assert _option_value(command, "--pids-limit") == "128"
    assert _option_value(command, "--workdir") == "/workspace"
    assert "--read-only" in command
    assert "--cap-drop" in command
    assert "ALL" in command
    assert "--security-opt" in command
    assert "no-new-privileges" in command

    mounts = _option_values(command, "--mount")
    assert mounts == [f"type=bind,src={workdir},dst=/workspace,readonly"]


def test_build_command_accepts_custom_limits() -> None:
    policy = SandboxPolicy(limits=SandboxLimits(memory="128m", cpus="0.5", pids=64))
    command = DockerSandbox(policy).build_command(
        Path("/tmp/aegis-case"), SandboxRequest("print(1)")
    )

    assert "128m" in command
    assert "0.5" in command
    assert "64" in command


def test_execution_result_serializes_success_and_nonzero_exit() -> None:
    success = ExecutionResult.from_completed_process(
        exit_code=0,
        stdout="ok\n",
        stderr="",
    )
    nonzero = ExecutionResult.from_completed_process(
        exit_code=7,
        stdout="",
        stderr="boom\n",
    )

    assert success.succeeded is True
    assert success.error_category == "success"
    assert success.to_dict() == {
        "exit_code": 0,
        "stdout": "ok\n",
        "stderr": "",
        "timed_out": False,
        "error_category": "success",
        "succeeded": True,
        "stdout_truncated": False,
        "stderr_truncated": False,
        "stdout_bytes": 3,
        "stderr_bytes": 0,
        "stdout_omitted_bytes": 0,
        "stderr_omitted_bytes": 0,
    }
    assert json.loads(success.to_json()) == success.to_dict()

    assert nonzero.succeeded is False
    assert nonzero.error_category == "nonzero_exit"
    assert json.loads(nonzero.to_json())["exit_code"] == 7


def test_execution_result_serializes_failure_categories() -> None:
    timeout = ExecutionResult.timeout(stdout="partial\n")
    docker = ExecutionResult.docker_unavailable("Docker executable was not found.")
    generic = ExecutionResult.execution_failed("Sandbox execution could not start.")

    assert timeout.to_dict()["error_category"] == "timeout"
    assert timeout.to_dict()["timed_out"] is True
    assert timeout.to_dict()["exit_code"] == 124

    assert docker.to_dict()["error_category"] == "docker_unavailable"
    assert docker.to_dict()["exit_code"] == 127

    assert generic.to_dict()["error_category"] == "execution_failed"
    assert generic.to_dict()["exit_code"] == 1


def test_existing_execution_result_constructor_infers_category() -> None:
    result = ExecutionResult(exit_code=5, stdout="", stderr="bad\n")

    assert result.error_category == "nonzero_exit"
    assert result.to_dict()["error_category"] == "nonzero_exit"


def test_run_python_uses_timeout_limit_without_requiring_docker(monkeypatch) -> None:
    calls = []

    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        calls.append((command, timeout_seconds, output_limit_bytes))
        return _process_result(exit_code=0, stdout="hello\n", stderr="")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("print('hello')")

    assert result.error_category == "success"
    assert result.stdout == "hello\n"
    assert calls[0][1] == 10
    assert calls[0][2] == 64 * 1024
    assert calls[0][0][0:2] == ["docker", "run"]


def test_run_python_safe_filename_reaches_command_construction(monkeypatch) -> None:
    calls = []

    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        calls.append((command, timeout_seconds, output_limit_bytes))
        return _process_result(exit_code=0, stdout="safe\n", stderr="")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("print('safe')", filename="main.py")

    assert result.error_category == "success"
    assert result.stdout == "safe\n"
    assert calls[0][0][-2:] == ["python", "main.py"]


def test_run_python_rejects_absolute_filename_without_host_write(
    monkeypatch,
    tmp_path: Path,
) -> None:
    outside_script = tmp_path / "aegis-outside.py"

    def fail_if_called(*args, **kwargs):
        raise AssertionError("unsafe filename should not invoke Docker")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fail_if_called)

    result = DockerSandbox().run_python(
        "print('outside')\n",
        filename=str(outside_script),
    )

    assert result.exit_code == 2
    assert result.error_category == "invalid_filename"
    assert result.stdout == ""
    assert "absolute paths are not allowed" in result.stderr
    assert "Traceback" not in result.stderr
    assert not outside_script.exists()


def test_run_python_rejects_unsafe_filenames_before_docker(
    monkeypatch,
    tmp_path: Path,
) -> None:
    calls = []
    outside_parent = tmp_path / "aegis-parent-escape.py"
    assert not outside_parent.exists()

    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        calls.append((command, timeout_seconds, output_limit_bytes))
        return _process_result(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    cases = [
        "",
        "../aegis-parent-escape.py",
        "nested/main.py",
        "nested\\main.py",
        "main",
        "main.pyc",
        "case..py",
        "-m.py",
        ".hidden.py",
        " main.py",
    ]

    for filename in cases:
        result = DockerSandbox().run_python("print('blocked')\n", filename=filename)

        assert result.exit_code == 2
        assert result.error_category == "invalid_filename"
        assert result.stdout == ""
        assert "Invalid sandbox filename" in result.stderr
        assert "Traceback" not in result.stderr

    assert calls == []
    assert not outside_parent.exists()


def test_run_python_prepares_workspace_for_unprivileged_readonly_mount(
    monkeypatch,
) -> None:
    observations = {}

    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        mount = _option_value(command, "--mount")
        source = _mount_source(mount)
        workdir = Path(source)
        script = workdir / "main.py"

        observations["mount"] = mount
        observations["workdir_parent"] = workdir.parent
        observations["workdir_mode"] = stat.S_IMODE(workdir.stat().st_mode)
        observations["script_mode"] = stat.S_IMODE(script.stat().st_mode)
        observations["script_text"] = script.read_text(encoding="utf-8")
        return _process_result(exit_code=0, stdout="ok\n", stderr="")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("print('ok')\n")

    assert result.error_category == "success"
    assert observations["mount"].endswith(",readonly")
    if sandbox_mod._WORKSPACE_PARENT.is_dir():
        assert observations["workdir_parent"] == sandbox_mod._WORKSPACE_PARENT
    assert observations["workdir_mode"] & stat.S_IROTH
    assert observations["workdir_mode"] & stat.S_IXOTH
    assert not observations["workdir_mode"] & stat.S_IWOTH
    assert observations["script_mode"] & stat.S_IROTH
    assert not observations["script_mode"] & stat.S_IWOTH
    assert observations["script_text"] == "print('ok')\n"


def test_run_python_maps_bounded_timeout(monkeypatch) -> None:
    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        return _process_result(
            exit_code=-9,
            stdout="partial\n",
            stderr="",
            timed_out=True,
            stdout_truncated=True,
            stdout_total_bytes=20,
            stdout_omitted_bytes=12,
        )

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("while True: pass")

    assert result.exit_code == 124
    assert result.timed_out is True
    assert result.error_category == "timeout"
    assert result.stdout == "partial\n"
    assert result.stderr == "Sandbox execution timed out."
    assert result.stdout_truncated is True
    assert result.stdout_bytes == 20
    assert result.stdout_omitted_bytes == 12


def test_run_python_maps_docker_unavailable(monkeypatch) -> None:
    def fake_run(*args, **kwargs):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("print(1)")

    assert result.exit_code == 127
    assert result.error_category == "docker_unavailable"
    assert "Docker executable was not found" in result.stderr


def test_run_python_maps_generic_execution_failure(monkeypatch) -> None:
    def fake_run(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox().run_python("print(1)")

    assert result.exit_code == 1
    assert result.error_category == "execution_failed"
    assert "could not start" in result.stderr


def test_run_python_exposes_bounded_output_metadata(monkeypatch) -> None:
    policy = SandboxPolicy(limits=SandboxLimits(output_limit_bytes=5))

    def fake_run(command, *, timeout_seconds, output_limit_bytes):
        assert output_limit_bytes == 5
        return _process_result(
            exit_code=0,
            stdout="aaaaa",
            stderr="bbbbb",
            stdout_truncated=True,
            stderr_truncated=True,
            stdout_total_bytes=12,
            stderr_total_bytes=9,
            stdout_omitted_bytes=7,
            stderr_omitted_bytes=4,
        )

    monkeypatch.setattr(sandbox_mod, "_run_bounded_process", fake_run)

    result = DockerSandbox(policy).run_python("print('flood')")

    assert result.stdout == "aaaaa"
    assert result.stderr == "bbbbb"
    assert result.stdout_truncated is True
    assert result.stderr_truncated is True
    assert result.stdout_bytes == 12
    assert result.stderr_bytes == 9
    assert result.stdout_omitted_bytes == 7
    assert result.stderr_omitted_bytes == 4
    assert json.loads(result.to_json())["stdout_truncated"] is True


def test_bounded_process_capture_truncates_stdout_and_stderr() -> None:
    result = sandbox_mod._run_bounded_process(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "sys.stdout.write('A' * 20); "
                "sys.stderr.write('B' * 13)"
            ),
        ],
        timeout_seconds=5,
        output_limit_bytes=5,
    )

    assert result.exit_code == 0
    assert result.stdout.text == "AAAAA"
    assert result.stderr.text == "BBBBB"
    assert result.stdout.truncated is True
    assert result.stderr.truncated is True
    assert result.stdout.total_bytes == 20
    assert result.stderr.total_bytes == 13
    assert result.stdout.omitted_bytes == 15
    assert result.stderr.omitted_bytes == 8


def test_negative_output_limit_is_rejected() -> None:
    try:
        SandboxLimits(output_limit_bytes=-1)
    except ValueError as exc:
        assert "output_limit_bytes" in str(exc)
    else:
        raise AssertionError("negative output limits should be rejected")


def _option_value(command: list[str], option: str) -> str:
    return command[command.index(option) + 1]


def _option_values(command: list[str], option: str) -> list[str]:
    return [command[index + 1] for index, value in enumerate(command) if value == option]


def _mount_source(mount: str) -> str:
    for part in mount.split(","):
        if part.startswith("src="):
            return part.removeprefix("src=")
    raise AssertionError(f"mount has no src= entry: {mount}")


def _process_result(
    *,
    exit_code: int,
    stdout: str,
    stderr: str,
    timed_out: bool = False,
    stdout_truncated: bool = False,
    stderr_truncated: bool = False,
    stdout_total_bytes: int | None = None,
    stderr_total_bytes: int | None = None,
    stdout_omitted_bytes: int = 0,
    stderr_omitted_bytes: int = 0,
) -> sandbox_mod._BoundedProcessResult:
    stdout_bytes = (
        len(stdout.encode("utf-8", errors="replace"))
        if stdout_total_bytes is None
        else stdout_total_bytes
    )
    stderr_bytes = (
        len(stderr.encode("utf-8", errors="replace"))
        if stderr_total_bytes is None
        else stderr_total_bytes
    )
    return sandbox_mod._BoundedProcessResult(
        exit_code=exit_code,
        stdout=sandbox_mod._CapturedOutput(
            text=stdout,
            truncated=stdout_truncated,
            total_bytes=stdout_bytes,
            omitted_bytes=stdout_omitted_bytes,
        ),
        stderr=sandbox_mod._CapturedOutput(
            text=stderr,
            truncated=stderr_truncated,
            total_bytes=stderr_bytes,
            omitted_bytes=stderr_omitted_bytes,
        ),
        timed_out=timed_out,
    )
