"""The launcher must never mistake, or kill, a process that does not belong to this project."""
import json
import os
import subprocess
import sys

from otshield.utils.paths import load_lab_config
from otshield.virtual_lab import VirtualLab, control


def _write_state(path, port, token):
    path.write_text(json.dumps({"pid": 1, "gateway_port": port, "token": token, "services": 0}), encoding="utf-8")


def test_lab_of_another_instance_is_not_reported_as_ours(lab, tmp_path):
    state = tmp_path / "state.json"
    _write_state(state, lab.gateway.port, "token-of-a-previous-run")
    assert control.ping(lab.gateway.port)["status"] == "ok"  # something answers on that port...
    assert control.is_running(state) is False                # ...but it is not our lab
    _write_state(state, lab.gateway.port, "test-token")
    assert control.is_running(state) is True


def test_stop_lab_leaves_another_instance_running(lab, tmp_path):
    state = tmp_path / "state.json"
    _write_state(state, lab.gateway.port, "token-of-a-previous-run")
    r = control.stop_lab(state_path=state, wait_s=2)
    assert r["stopped"] is False and "another" in r["reason"]
    assert control.ping(lab.gateway.port)["status"] == "ok"
    assert not state.exists()  # the stale state file is cleaned up


def test_start_lab_reports_occupied_gateway_port(lab, db, tmp_path):
    r = control.start_lab(db_path=db.path, state_path=tmp_path / "s.json", gateway_port=lab.gateway.port,
                          device_port_base=0, wait_s=20)
    assert r["started"] is False and "exited with code 2" in r["error"]
    assert isinstance(lab, VirtualLab) and control.ping(lab.gateway.port)["status"] == "ok"


def test_unrelated_pid_is_not_recognised_as_dashboard():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert control.is_dashboard_process(p.pid) is False
        assert control.is_dashboard_process(os.getpid()) is False
        assert control.is_dashboard_process(None) is False
    finally:
        p.kill()
        p.wait()


def test_ports_can_be_overridden_by_environment(monkeypatch):
    monkeypatch.setenv("OTSHIELD_GATEWAY_PORT", "47110")
    monkeypatch.setenv("OTSHIELD_DEVICE_PORT_BASE", "47300")
    monkeypatch.setenv("OTSHIELD_DASHBOARD_PORT", "8511")
    cfg = load_lab_config()
    assert (cfg["gateway_port"], cfg["device_port_base"], cfg["dashboard_port"]) == (47110, 47300, 8511)
    monkeypatch.setenv("OTSHIELD_DASHBOARD_PORT", "80")  # privileged / invalid values are ignored
    assert load_lab_config()["dashboard_port"] != 80
    assert cfg["bind_host"] == "127.0.0.1"
