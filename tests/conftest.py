"""Exercise the real collector output and simulate GitHub's read-only endpoints."""

from contextlib import nullcontext

import pytest

import artifacts
import server
from analysis_engine import ROOT, connect
from artifacts import BROWSER_FILES, REQUIRED, unpack


@pytest.fixture
def bundle():
    return unpack((ROOT / ".local/evidence.zip").read_bytes(), REQUIRED | BROWSER_FILES)


@pytest.fixture
def db(monkeypatch):
    with connect() as connection, connection.transaction(force_rollback=True):
        for module in (server, artifacts):
            monkeypatch.setattr(module, "connect", lambda: nullcontext(connection))
        yield connection
