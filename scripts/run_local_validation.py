"""Run fixed local checks through HexStrike's in-process Flask API.

No listener is opened and no target enumeration or autonomous scan is invoked.
Run with tools/hexstrike-ai/.venv/bin/python scripts/run_local_validation.py.
"""

import importlib.metadata
import importlib.util
import json
import logging
import os
import platform
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HEXSTRIKE = ROOT / "tools" / "hexstrike-ai"
APP_PYTHON = ROOT / ".venv" / "bin" / "python"


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = ROOT / "document" / "minh_chung" / f"local-validation-{stamp}"
    report.mkdir(parents=True, exist_ok=False)
    # HexStrike creates a log and workspace relative to its working directory.
    os.chdir(report)
    spec = importlib.util.spec_from_file_location(
        "hexstrike_server", HEXSTRIKE / "hexstrike_server.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for handler in logging.getLogger().handlers:
        if type(handler) is logging.StreamHandler:
            handler.setLevel(logging.ERROR)
    os.chdir(ROOT)
    module.app.config["TESTING"] = True
    client = module.app.test_client()
    records = []

    def check(name, argv):
        command = shlex.join([str(arg) for arg in argv])
        response = client.post(
            "/api/command", json={"command": command, "use_cache": False}
        )
        result = response.get_json()
        entry = {
            "name": name,
            "http_status": response.status_code,
            "command": command,
            "result": result,
        }
        records.append(entry)
        (report / f"{name}.json").write_text(
            json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            f"CHECK {name}: HTTP {response.status_code}, return_code={result.get('return_code')}, success={result.get('success')}",
            flush=True,
        )

    check(
        "tests",
        [
            "env",
            "QT_QPA_PLATFORM=offscreen",
            APP_PYTHON,
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-v",
        ],
    )
    # Restrict static checks to execution, deserialization, file permissions,
    # temporary files, swallowed exceptions and template handling.
    checks = "B102,B103,B108,B110,B112,B201,B301,B302,B307,B403,B404,B602,B603,B604,B605,B606,B607,B609,B701,B702,B703"
    check(
        "bandit",
        [
            sys.executable,
            "-m",
            "bandit",
            "-r",
            "yao",
            "ui",
            "app.py",
            "benchmark.py",
            "-t",
            checks,
            "-f",
            "json",
        ],
    )
    check(
        "ruff",
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--isolated",
            "--select",
            "E4,E7,E9,F,I,UP,BLE",
            "--target-version",
            "py312",
            "yao",
            "ui",
            "app.py",
            "benchmark.py",
            "--output-format",
            "json",
        ],
    )
    check("dependencies", [APP_PYTHON, "-m", "pip", "check"])
    with tempfile.TemporaryDirectory(prefix="yao-validation-benchmark-") as tmp:
        check(
            "benchmark",
            [
                APP_PYTHON,
                "benchmark.py",
                "--root",
                Path(tmp) / "datasets",
                "--output-prefix",
                Path(tmp) / "backup",
            ],
        )
    metadata = {
        "timestamp_utc": stamp,
        "hexstrike_commit": subprocess.check_output(
            ["git", "-C", str(HEXSTRIKE), "rev-parse", "HEAD"], text=True
        ).strip(),
        "platform": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "python": sys.version,
        "tools": {
            name: importlib.metadata.version(name)
            for name in ("flask", "bandit", "ruff")
        },
        "app_packages": json.loads(
            subprocess.check_output(
                [str(APP_PYTHON), "-m", "pip", "list", "--format=json"], text=True
            )
        ),
        "scope": "Local application functionality and selected non-cryptographic static checks; no EXE packaging",
        "transport": "HexStrike Flask test_client /api/command, no listening port, no cache",
        "checks": [
            {
                "name": r["name"],
                "http_status": r["http_status"],
                "success": r["result"].get("success"),
            }
            for r in records
        ],
    }
    (report / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"REPORT_DIR={report}", flush=True)
    return (
        0
        if all(r["http_status"] == 200 and r["result"].get("success") for r in records)
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
