import contextlib
import datetime
import importlib
import json
import os
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

MODULE_NAME = "scan_module"  # rename to match your original .py filename
DATA_DIR = Path("data")
LEDGER_PATH = DATA_DIR / "drift_ledger.jsonl"
LOCK_PATH = DATA_DIR / ".controller.lock"

TIME_DILATION_RATIO = 6000.0  # 1:6000 scaling factor
EXPECTED_CADENCE_S = None     # optional: e.g. 60.0 to measure schedule drift
DELTA_DRIFT_ALERT_THRESHOLD = 0.25
LOCK_TIMEOUT_S = float(os.getenv("CONTROLLER_LOCK_TIMEOUT_S", "30.0"))


@contextlib.contextmanager
def _file_lock(lock_path: Path = LOCK_PATH, timeout_s: float = LOCK_TIMEOUT_S):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    with lock_path.open("a+", encoding="utf-8") as fh:
        fh.seek(0)
        if os.name == "nt":
            fh.write("0")
            fh.seek(0)
            while True:
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out waiting for lock: {lock_path}")
                    time.sleep(0.05)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            while True:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out waiting for lock: {lock_path}")
                    time.sleep(0.05)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _parse_ts(value: str) -> datetime.datetime:
    return datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _safe_float(val):
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def run_with_drift_control():
    mod = importlib.import_module(MODULE_NAME)
    call_durations = []

    if os.getenv("UESP_SKIP_SCAN") != "1":
        client = getattr(mod, "nim_client", None)
        orig_create = None
        if client is not None:
            orig_create = client.chat.completions.create

            def metered_create(*args, **kwargs):
                t0 = time.monotonic()
                try:
                    return orig_create(*args, **kwargs)
                finally:
                    call_durations.append(time.monotonic() - t0)

            client.chat.completions.create = metered_create

        wall_start = time.monotonic()
        try:
            mod.execute_scan()
        finally:
            if client is not None and orig_create is not None:
                client.chat.completions.create = orig_create
        wall_elapsed_s = time.monotonic() - wall_start
    else:
        wall_elapsed_s = 0.0

    session_id = os.getenv("SESSION_ID", "manual_test")
    out_path = DATA_DIR / f"session_{session_id}.json"
    if not out_path.exists():
        out_path = DATA_DIR / "resonance_output.json"

    with _file_lock():
        current = json.loads(out_path.read_text(encoding="utf-8"))
        curr_ts = _parse_ts(current["timestamp"])

        prev = None
        if LEDGER_PATH.exists():
            lines = [ln for ln in LEDGER_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                prev = json.loads(lines[-1])

        cadence_gap_s = None
        tti_drift = None
        shi_drift = None
        delta_drift = None
        delta_drift_per_scaled_s = None
        model_changed = False

        if prev:
            prev_ts = _parse_ts(prev["timestamp"])
            cadence_gap_s = max(0.0, (curr_ts - prev_ts).total_seconds())

            curr_tti = _safe_float(current.get("tti"))
            curr_shi = _safe_float(current.get("shi"))
            curr_delta = _safe_float(current.get("delta"))

            prev_tti = _safe_float(prev.get("tti"))
            prev_shi = _safe_float(prev.get("shi"))
            prev_delta = _safe_float(prev.get("delta"))

            if curr_tti is not None and prev_tti is not None:
                tti_drift = curr_tti - prev_tti
            if curr_shi is not None and prev_shi is not None:
                shi_drift = curr_shi - prev_shi
            if curr_delta is not None and prev_delta is not None:
                delta_drift = curr_delta - prev_delta

            model_changed = prev.get("nim_model") != current.get("nim_model")

        scaled_wall_s = wall_elapsed_s / TIME_DILATION_RATIO
        dilated_wall_s = wall_elapsed_s * TIME_DILATION_RATIO

        scaled_cadence_s = None
        dilated_cadence_s = None
        schedule_drift_scaled_s = None

        if cadence_gap_s is not None:
            scaled_cadence_s = cadence_gap_s / TIME_DILATION_RATIO
            dilated_cadence_s = cadence_gap_s * TIME_DILATION_RATIO

            if EXPECTED_CADENCE_S is not None:
                expected_scaled_s = EXPECTED_CADENCE_S / TIME_DILATION_RATIO
                schedule_drift_scaled_s = scaled_cadence_s - expected_scaled_s

            if delta_drift is not None and scaled_cadence_s > 0:
                delta_drift_per_scaled_s = delta_drift / scaled_cadence_s

        drift_alert = (
            delta_drift is not None and abs(delta_drift) >= DELTA_DRIFT_ALERT_THRESHOLD
        )

        record = {
            "session_id": current.get("session_id", session_id),
            "timestamp": current["timestamp"],
            "dilation_ratio": f"1:{int(TIME_DILATION_RATIO)}",
            "wall_elapsed_s": round(wall_elapsed_s, 4),
            "wall_elapsed_scaled_s": round(scaled_wall_s, 8),
            "wall_elapsed_dilated_s": round(dilated_wall_s, 2),
            "nim_call_count": len(call_durations),
            "nim_total_s": round(sum(call_durations), 4),
            "cadence_gap_s": round(cadence_gap_s, 4) if cadence_gap_s is not None else None,
            "cadence_gap_scaled_s": round(scaled_cadence_s, 8) if scaled_cadence_s is not None else None,
            "cadence_gap_dilated_s": round(dilated_cadence_s, 2) if dilated_cadence_s is not None else None,
            "schedule_drift_scaled_s": round(schedule_drift_scaled_s, 8) if schedule_drift_scaled_s is not None else None,
            "tti": current.get("tti"),
            "shi": current.get("shi"),
            "delta": current.get("delta"),
            "tti_drift": round(tti_drift, 6) if tti_drift is not None else None,
            "shi_drift": round(shi_drift, 6) if shi_drift is not None else None,
            "delta_drift": round(delta_drift, 6) if delta_drift is not None else None,
            "delta_drift_per_scaled_s": round(delta_drift_per_scaled_s, 6) if delta_drift_per_scaled_s is not None else None,
            "drift_alert": drift_alert,
            "model_changed": model_changed,
            "nim_model": current.get("nim_model"),
        }

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with LEDGER_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    return record


if __name__ == "__main__":
    print(json.dumps(run_with_drift_control(), indent=2))
