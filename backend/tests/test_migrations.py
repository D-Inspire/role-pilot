"""Migrations apply cleanly, match the models, and DB triggers mirror the Python state machines."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).parent.parent


def _migration():
    spec = importlib.util.spec_from_file_location("m0001", BACKEND / "alembic" / "versions" / "0001_initial_schema.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_trigger_tables_mirror_state_machines():
    from app.applications.policy import TRANSITIONS
    from app.policy.state_machine import DRAFT_TRANSITIONS

    m = _migration()
    assert {k: set(v) for k, v in m.DRAFT_TRANSITIONS.items()} == DRAFT_TRANSITIONS
    assert {k: set(v) for k, v in m.APPLICATION_TRANSITIONS.items()} == TRANSITIONS


def test_upgrade_check_downgrade(tmp_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{(tmp_path / 'm.db').as_posix()}"}
    alembic = [sys.executable, "-m", "alembic"]
    for args in (["upgrade", "head"], ["check"], ["downgrade", "base"]):
        r = subprocess.run(alembic + args, cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-2000:]
