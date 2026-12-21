import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from otshield.core.seed import init_database  # noqa: E402
from otshield.database import Database  # noqa: E402
from otshield.validation import ValidationEngine  # noqa: E402
from otshield.virtual_lab import VirtualLab  # noqa: E402


@pytest.fixture
def db(tmp_path) -> Database:
    d = Database(tmp_path / "test.db")
    init_database(d)
    yield d
    d.close()


@pytest.fixture
def empty_db(tmp_path) -> Database:
    d = Database(tmp_path / "empty.db")
    d.initialize()
    yield d
    d.close()


@pytest.fixture
def lab(db):
    """In-process virtual lab on ephemeral loopback ports (isolated from a running dashboard lab)."""
    lab = VirtualLab(db, gateway_port=0, device_port_base=0, admin_token="test-token")
    lab.start()
    yield lab
    lab.stop()


@pytest.fixture
def engine(db, lab) -> ValidationEngine:
    return ValidationEngine(db, lab.gateway.port)
