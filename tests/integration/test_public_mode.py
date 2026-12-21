"""OTSHIELD_PUBLIC_DEMO=1 must remove every control that edits the lab or exposes local files."""
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from otshield.core.seed import init_database
from otshield.dashboard import common
from otshield.database import Database
from otshield.virtual_lab import control

APP = str(Path(common.__file__).with_name("app.py"))
EDIT_BUTTONS = ("save", "delete", "remove", "assign", "enable", "disable", "restore", "reset", "backup", "apply",
                "load misconfig", "stop lab", "sync")


@pytest.fixture
def open_page(tmp_path, monkeypatch):
    """Render a dashboard page against a temporary database, with the lab reported as running."""
    db = Database(tmp_path / "ui.db")
    init_database(db)
    common.get_db.clear()
    monkeypatch.setattr(common, "DEFAULT_DB_PATH", tmp_path / "ui.db")
    monkeypatch.setattr(control, "is_running", lambda *a, **k: True)
    monkeypatch.setattr(control, "start_lab", lambda *a, **k: pytest.fail("a UI test must not start the real lab"))

    def _open(page, public):
        monkeypatch.setenv("OTSHIELD_PUBLIC_DEMO", "1" if public else "0")
        at = AppTest.from_file(APP, default_timeout=60)
        at.query_params["page"] = page
        at.run()
        assert not at.exception, at.exception
        return at
    yield _open
    common.get_db.clear()
    db.close()
    shutil.rmtree(tmp_path, ignore_errors=True)


def _edit_controls(at):
    return [b.label for b in at.button if any(w in b.label.lower() for w in EDIT_BUTTONS)]


def test_normal_mode_offers_editing(open_page):
    assert "settings" in open_page("overview", public=False).radio[0].options or \
        any("Settings" in o for o in open_page("overview", public=False).radio[0].options)
    assert _edit_controls(open_page("policies", public=False))


@pytest.mark.parametrize("page", ["overview", "demo", "topology", "zones", "assets", "policies", "analysis",
                                  "validation", "logs", "reports"])
def test_public_mode_has_no_edit_controls(open_page, page):
    at = open_page(page, public=True)
    # Scenario 10 restores the rule it changes, so its button is the one permitted exception.
    assert [x for x in _edit_controls(at) if "Scenario 10" not in x] == []
    assert not any("Settings" in o for o in at.radio[0].options)


def test_public_mode_settings_url_falls_back_to_overview(open_page):
    at = open_page("settings", public=True)
    assert any("Assets (simulated)" == m.label for m in at.metric)


def test_public_mode_hides_local_paths(open_page, tmp_path):
    db = Database(tmp_path / "ui.db")
    db.add_report("technical_report_pdf", "D:\\private\\place\\report.pdf", "x")
    db.close()
    assert "path" in open_page("reports", public=False).dataframe[0].value.columns
    assert "path" not in open_page("reports", public=True).dataframe[0].value.columns
