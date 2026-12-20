from __future__ import annotations

from pathlib import Path

import pytest

from agent_ablation.workspace import load_tree

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "target"


@pytest.fixture(scope="session")
def base_tree():
    return load_tree(TARGET)


@pytest.fixture
def evaluation_deps():
    """The target repository's own tests need fastapi and httpx (and the task set needs requests to be importable)."""
    for name in ("fastapi", "httpx", "requests"):
        pytest.importorskip(name)
