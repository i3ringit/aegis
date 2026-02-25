"""Pytest configuration: skip @pytest.mark.integration tests unless
--run-integration is passed on the command line."""

import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests that require a live Docker daemon and the aegis-sandbox image.",
    )


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-integration"):
        skip = pytest.mark.skip(reason="Pass --run-integration to run these tests")
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip)
