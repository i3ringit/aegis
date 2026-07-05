"""Command line interface for Aegis."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from .sandbox import DockerSandbox, ExecutionResult, SandboxPolicy


CLI_MISSING_INPUT = "missing_input"
CLI_CONFLICTING_INPUT = "conflicting_input"
CLI_FILE_NOT_FOUND = "file_not_found"
CLI_FILE_READ_FAILED = "file_read_failed"
USAGE_EXIT_CODE = 2

SandboxFactory = Callable[[], DockerSandbox]


def default_sandbox_factory() -> DockerSandbox:
    """Create the production sandbox with restrictive defaults."""

    return DockerSandbox(policy=SandboxPolicy())


def build_parser() -> argparse.ArgumentParser:
    """Build the Aegis argument parser."""

    parser = argparse.ArgumentParser(
        prog="aegis",
        description="Run Python code in a restrictive Docker sandbox.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser(
        "run",
        help="Run Python code in the Docker sandbox.",
        description="Run Python code in a restrictive Docker sandbox.",
    )
    run_parser.add_argument(
        "path",
        nargs="?",
        help="Path to a Python file to execute.",
    )
    run_parser.add_argument(
        "--code",
        help="Python code to execute.",
    )
    run_parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Emit structured JSON instead of human-readable output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Console-script entrypoint."""

    return run(argv)


def run(
    argv: Sequence[str] | None = None,
    *,
    sandbox_factory: SandboxFactory | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the CLI with injectable streams and sandbox factory for tests."""

    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    sandbox_factory = (
        default_sandbox_factory if sandbox_factory is None else sandbox_factory
    )

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        return _run_command(args, sandbox_factory, stdout, stderr)

    parser.error(f"unknown command: {args.command}")
    return USAGE_EXIT_CODE


def _run_command(
    args: argparse.Namespace,
    sandbox_factory: SandboxFactory,
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    source = _source_from_args(args)
    if isinstance(source, ExecutionResult):
        return _emit_result(
            source,
            json_output=args.json_output,
            stdout=stdout,
            stderr=stderr,
        )

    code, filename = source

    try:
        result = sandbox_factory().run_python(code, filename=filename)
    except Exception as exc:
        result = ExecutionResult.execution_failed(
            f"aegis: sandbox execution failed: {exc}."
        )

    return _emit_result(result, json_output=args.json_output, stdout=stdout, stderr=stderr)


def _source_from_args(args: argparse.Namespace) -> tuple[str, str] | ExecutionResult:
    has_code = args.code is not None
    has_path = args.path is not None

    if not has_code and not has_path:
        return _cli_error(CLI_MISSING_INPUT, "missing input; provide --code or a file path.")

    if has_code and has_path:
        return _cli_error(CLI_CONFLICTING_INPUT, "provide --code or a file path, not both.")

    if has_code:
        return args.code, "main.py"

    path = Path(args.path)
    if not path.is_file():
        return _cli_error(CLI_FILE_NOT_FOUND, f"file does not exist: {path}")

    try:
        return path.read_text(encoding="utf-8"), path.name
    except (OSError, UnicodeDecodeError) as exc:
        return _cli_error(CLI_FILE_READ_FAILED, f"could not read file {path}: {exc}")


def _cli_error(error_category: str, message: str) -> ExecutionResult:
    return ExecutionResult(
        exit_code=USAGE_EXIT_CODE,
        stdout="",
        stderr=f"aegis: {message}\n",
        timed_out=False,
        error_category=error_category,
    )


def _emit_result(
    result: ExecutionResult,
    *,
    json_output: bool,
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    if json_output:
        stdout.write(f"{result.to_json()}\n")
        return _process_exit_code(result.exit_code)

    if result.stdout:
        stdout.write(result.stdout)
    if result.stderr:
        stderr.write(result.stderr)

    if not result.succeeded and not result.stderr:
        stderr.write(
            "aegis: execution failed "
            f"({result.error_category}, exit code {result.exit_code}).\n"
        )

    return _process_exit_code(result.exit_code)


def _process_exit_code(exit_code: int) -> int:
    if exit_code == 0:
        return 0
    if 1 <= exit_code <= 255:
        return exit_code
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
