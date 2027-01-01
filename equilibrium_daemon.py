import datetime
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import equilibrium_controller as ctrl

DATA_DIR = Path("data")
ALERT_LOG_PATH = DATA_DIR / "drift_alerts.jsonl"

INTERVAL_S = float(os.getenv("DAEMON_INTERVAL_S", "30"))
MAX_BACKOFF_S = float(os.getenv("DAEMON_MAX_BACKOFF_S", "300"))
EQUILIBRIUM_FLOOR = float(os.getenv("EQUILIBRIUM_FLOOR", "0.75"))
ALERT_COOLDOWN_S = float(os.getenv("ALERT_COOLDOWN_S", "120"))
WEBHOOK_URL = os.getenv("DRIFT_WEBHOOK_URL", "").strip()

_RUNNING = True
_LAST_ALERT_MONO = -1e18


def _handle_signal(signum, _frame):
    global _RUNNING
    _RUNNING = False
    sig_name = signal.Signals(signum).name if signum in signal._value2member_map_ else str(signum)
    print(f"\n[daemon] Caught {sig_name}; flushing state and exiting...", file=sys.stderr, flush=True)


def _emit_alert(payload: dict):
    global _LAST_ALERT_MONO
    now_mono = time.monotonic()
    if now_mono - _LAST_ALERT_MONO < ALERT_COOLDOWN_S:
        return
    _LAST_ALERT_MONO = now_mono

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with ALERT_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload) + "\n")

    print(f"[ALERT] {json.dumps(payload)}", file=sys.stderr, flush=True)

    if WEBHOOK_URL:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            WEBHOOK_URL,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"[ALERT_WEBHOOK_ERR] {exc}", file=sys.stderr, flush=True)


def _write_daemon_status(status: str, consecutive_errors: int, last_record: dict | None):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    snap = {
        "status": status,
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dilation_ratio": "1:6000",
        "interval_s": INTERVAL_S,
        "equilibrium_floor": EQUILIBRIUM_FLOOR,
        "consecutive_errors": consecutive_errors,
        "last_session_id": last_record.get("session_id") if last_record else None,
        "last_equilibrium_score": last_record.get("equilibrium_score") if last_record else None,
        "last_correction_vector": last_record.get("correction_vector") if last_record else None,
        "last_in_equilibrium": last_record.get("in_equilibrium") if last_record else None,
    }
    (DATA_DIR / "daemon_status.json").write_text(json.dumps(snap, indent=2), encoding="utf-8")


def run_daemon():
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    consecutive_errors = 0
    last_record = None
    _write_daemon_status("starting", 0, None)

    while _RUNNING:
        step_start = time.monotonic()
        try:
            record = ctrl.step_equilibrium()
            last_record = record
            consecutive_errors = 0

            score = record.get("equilibrium_score")
            if score is not None and score < EQUILIBRIUM_FLOOR:
                _emit_alert(
                    {
                        "event": "equilibrium_drift_breach",
                        "timestamp": record.get("timestamp"),
                        "session_id": record.get("session_id"),
                        "node": record.get("node"),
                        "dilation_ratio": record.get("dilation_ratio"),
                        "equilibrium_score": score,
                        "equilibrium_floor": EQUILIBRIUM_FLOOR,
                        "error_delta": record.get("error_delta"),
                        "correction_vector": record.get("correction_vector"),
                    }
                )

            _write_daemon_status("running", 0, record)
            print(json.dumps(record), flush=True)
            sleep_for = INTERVAL_S

        except Exception as exc:
            consecutive_errors += 1
            sleep_for = min(MAX_BACKOFF_S, INTERVAL_S * (2 ** min(consecutive_errors, 6)))
            _emit_alert(
                {
                    "event": "scan_step_error",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "error": str(exc),
                    "consecutive_errors": consecutive_errors,
                    "backoff_s": sleep_for,
                }
            )
            _write_daemon_status("degraded", consecutive_errors, last_record)

        deadline = time.monotonic() + sleep_for
        while _RUNNING and time.monotonic() < deadline:
            time.sleep(min(0.5, deadline - time.monotonic()))

    _write_daemon_status("stopped", consecutive_errors, last_record)


if __name__ == "__main__":
    run_daemon()
