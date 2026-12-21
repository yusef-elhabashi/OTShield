"""OTShield launcher.

    python run.py                 verify env, init DB, start lab + dashboard (Ctrl+C stops both)
    python run.py --check         environment verification only
    python run.py --init-db       create schema / seed baseline if empty
    python run.py --start-lab     start the virtual lab process only
    python run.py --stop-lab      stop the virtual lab process
    python run.py --validate      run all validation scenarios headless (lab started if needed)
    python run.py --analyze       run policy analysis
    python run.py --report        generate Markdown + PDF technical report
    python run.py --reset         restore baseline demo configuration (backup taken first)
    python run.py --stop          stop a running dashboard and the virtual lab
"""
from __future__ import annotations

import argparse
import importlib
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

REQUIRED = ["streamlit", "pandas", "plotly", "networkx", "pydantic", "reportlab", "pytest"]


def check_env(verbose: bool = True) -> bool:
    ok = True
    venv = ROOT / ".venv"
    in_venv = Path(sys.prefix).resolve() == venv.resolve()
    if verbose:
        print(f"[check] Python {sys.version.split()[0]} at {sys.executable}")
        print(f"[check] virtual environment: {'OK (.venv)' if in_venv else 'NOT the project .venv'}")
    if not in_venv:
        ok = False
    if sys.version_info < (3, 11):
        print("[check] Python 3.11+ required")
        ok = False
    for mod in REQUIRED:
        try:
            m = importlib.import_module(mod)
            if verbose:
                print(f"[check] {mod:<10} {getattr(m, '__version__', 'ok')}")
        except ImportError:
            print(f"[check] MISSING dependency: {mod} (run scripts\\setup.ps1)")
            ok = False
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="OTShield launcher")
    for flag in ("check", "init-db", "start-lab", "stop-lab", "validate", "analyze", "report", "reset", "no-browser",
                 "stop"):
        ap.add_argument(f"--{flag}", action="store_true")
    args = ap.parse_args()

    if not check_env(verbose=args.check):
        if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve() and (ROOT / ".venv" / "Scripts" / "python.exe").exists():
            print("[run] re-launching with the project virtual environment...")
            return subprocess.call([str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "run.py")] + sys.argv[1:])
        print("[run] environment check failed")
        return 1
    if args.check:
        print("[check] environment OK")
        return 0

    from otshield.core.seed import init_database, reset_demo
    from otshield.database import Database
    from otshield.utils.paths import DEFAULT_DB_PATH, ensure_dirs, load_lab_config
    from otshield.virtual_lab import control

    ensure_dirs()
    db = Database(DEFAULT_DB_PATH)
    seeded = init_database(db)
    print(f"[run] database {DEFAULT_DB_PATH} schema v{db.schema_version()}{' (baseline seeded)' if seeded else ''}")
    if args.init_db:
        return 0
    if args.reset:
        r = reset_demo(db)
        print(f"[run] demo reset complete; backup {r['backup']}; counts {r['counts']}")
        if control.is_running():
            control.sync_lab()
        return 0
    if args.stop_lab:
        print(f"[run] {control.stop_lab()}")
        return 0
    if args.stop:
        app_state = ROOT / "data" / "app_state.json"
        if app_state.exists():
            import json
            pid = json.loads(app_state.read_text(encoding="utf-8")).get("dashboard_pid")
            if control.is_dashboard_process(pid):
                subprocess.call(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
                print(f"[run] dashboard (pid {pid}) stopped")
            else:
                print(f"[run] dashboard (pid {pid}) was not running")
            app_state.unlink(missing_ok=True)
        print(f"[run] lab: {control.stop_lab()}")
        return 0
    if args.analyze:
        from otshield.analysis import run_analysis
        f = run_analysis(db)
        print(f"[run] {len(f)} findings")
        for x in f:
            print(f"  {x['finding_id']} {x['severity']:<8} {x['name']} {x['affected_policies']}")
        return 0
    if args.report:
        from otshield.reporting import generate_reports
        print(f"[run] {generate_reports(db)}")
        return 0

    port = int(load_lab_config()["dashboard_port"])
    if not (args.start_lab or args.validate) and control.port_in_use(port):
        print(f"[run] ERROR port {port} is already in use (another dashboard?). Run 'python run.py --stop', or pick "
              f"other ports: set OTSHIELD_DASHBOARD_PORT, OTSHIELD_GATEWAY_PORT and OTSHIELD_DEVICE_PORT_BASE.")
        return 2
    r = control.start_lab()
    if not (r.get("started") or r.get("already_running")):
        print(f"[run] ERROR starting lab: {r}")
        return 2
    st_ = control.read_state()
    print(f"[run] virtual lab running: gateway 127.0.0.1:{st_['gateway_port']} ({st_['services']} services)")
    if args.start_lab:
        return 0
    if args.validate:
        from otshield.validation import ValidationEngine
        eng = ValidationEngine(db, st_["gateway_port"], use_aliases=bool(load_lab_config()["use_loopback_source_aliases"]))
        res = eng.run_all(triggered_by="cli")
        for x in res:
            print(f"  {x['scenario_id']} {x['expected_action']:<5} -> {str(x['actual_action']):<5} "
                  f"reach={bool(x['actual_reach'])!s:<5} {x['matched_policy'] or 'DEFAULT':<8} "
                  f"{'PASS' if x['passed'] else 'FAIL'}")
        print(f"[run] {sum(x['passed'] for x in res)}/{len(res)} scenarios passed")
        return 0 if all(x["passed"] for x in res) else 3

    env = dict(os.environ, PYTHONPATH=str(SRC))
    cmd = [sys.executable, "-m", "streamlit", "run", str(SRC / "otshield" / "dashboard" / "app.py"),
           "--server.port", str(port), "--server.address", "127.0.0.1", "--server.headless", "true",
           "--browser.gatherUsageStats", "false"]
    dash = subprocess.Popen(cmd, cwd=str(ROOT), env=env)
    import json
    (ROOT / "data" / "app_state.json").write_text(json.dumps({"dashboard_pid": dash.pid, "port": port}),
                                                  encoding="utf-8")
    url = f"http://localhost:{port}"
    print(f"[run] dashboard starting at {url}  (Ctrl+C to stop dashboard and lab)")
    if not args.no_browser:
        time.sleep(3)
        webbrowser.open(url)
    try:
        dash.wait()
    except KeyboardInterrupt:
        print("\n[run] shutting down...")
    finally:
        if dash.poll() is None:
            # The venv python.exe is a launcher on Windows: kill the whole tree (launcher + streamlit).
            if os.name == "nt":
                subprocess.call(["taskkill", "/PID", str(dash.pid), "/T", "/F"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                dash.terminate()
            try:
                dash.wait(timeout=8)
            except subprocess.TimeoutExpired:
                dash.kill()
        print(f"[run] lab: {control.stop_lab()}")
        (ROOT / "data" / "app_state.json").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
