import contextlib
import datetime
import importlib
import json
import math
import os
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

MODULE_NAME = "scan_module"  # rename to match your original .py filename
DATA_DIR = Path("data")
STATE_PATH = DATA_DIR / "equilibrium_state.json"
LEDGER_PATH = DATA_DIR / "drift_ledger.jsonl"
LOCK_PATH = DATA_DIR / ".controller.lock"

DILATION_RATIO = 6000.0          # 1:6000 ratio
TAU_CONSTANT_S = 1.0             # damping constant in scaled (1:6000) seconds
DRIFT_TOLERANCE = 0.25           # normalization scale for equilibrium score
LOOP_INTERVAL_S = float(os.getenv("EQUILIBRIUM_INTERVAL_S", "0"))  # 0 = single run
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


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f"{path.suffix}.{os.getpid()}.tmp")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def _parse_ts(value: str) -> datetime.datetime:
    return datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _safe_float(val):
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "equilibrium_delta": None,
        "equilibrium_tti": None,
        "equilibrium_shi": None,
        "last_timestamp": None,
        "last_delta": None,
        "last_tti": None,
        "last_shi": None,
        "samples": 0,
    }


def _damped_update(prev_eq, curr_val, prev_val, dt_scaled_s: float):
    if curr_val is None:
        return prev_eq, None, None
    if prev_eq is None:
        return curr_val, 0.0, 0.0

    # Damped gain scales smoothly with dilated elapsed time (1:6000)
    alpha = 1.0 - math.exp(-max(dt_scaled_s, 1e-9) / TAU_CONSTANT_S)
    error = curr_val - prev_eq
    next_eq = prev_eq + alpha * error
    step_drift = curr_val - prev_val if prev_val is not None else 0.0
    return next_eq, error, step_drift


def step_equilibrium() -> dict:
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

        t_start = time.monotonic()
        try:
            mod.execute_scan()
        finally:
            if client is not None and orig_create is not None:
                client.chat.completions.create = orig_create
        wall_elapsed_s = time.monotonic() - t_start
    else:
        wall_elapsed_s = 0.0

    dt_scaled_s = wall_elapsed_s / DILATION_RATIO
    dt_dilated_s = wall_elapsed_s * DILATION_RATIO

    session_id = os.getenv("SESSION_ID", "manual_test")
    out_path = DATA_DIR / f"session_{session_id}.json"
    if not out_path.exists():
        out_path = DATA_DIR / "resonance_output.json"

    with _file_lock():
        current = json.loads(out_path.read_text(encoding="utf-8"))
        curr_ts = _parse_ts(current["timestamp"])
        state = _load_state()

        cadence_gap_s = None
        if state.get("last_timestamp"):
            cadence_gap_s = max(0.0, (curr_ts - _parse_ts(state["last_timestamp"])).total_seconds())

        curr_tti = _safe_float(current.get("tti"))
        curr_shi = _safe_float(current.get("shi"))
        curr_delta = _safe_float(current.get("delta"))

        eq_delta, err_delta, drift_delta = _damped_update(
            state.get("equilibrium_delta"), curr_delta, state.get("last_delta"), dt_scaled_s
        )
        eq_tti, err_tti, drift_tti = _damped_update(
            state.get("equilibrium_tti"), curr_tti, state.get("last_tti"), dt_scaled_s
        )
        eq_shi, err_shi, drift_shi = _damped_update(
            state.get("equilibrium_shi"), curr_shi, state.get("last_shi"), dt_scaled_s
        )

        abs_err = abs(err_delta) if err_delta is not None else 0.0
        equilibrium_score = round(1.0 / (1.0 + (abs_err / DRIFT_TOLERANCE)), 6)
        correction_vector = round(
            -(err_delta or 0.0) * (1.0 - math.exp(-max(dt_scaled_s, 1e-9) / TAU_CONSTANT_S)), 6
        )

        record = {
            "timestamp": current["timestamp"],
            "session_id": current.get("session_id", session_id),
            "node": current.get("node"),
            "dilation_ratio": "1:6000",
            "wall_elapsed_s": round(wall_elapsed_s, 6),
            "dt_scaled_1_6000_s": dt_scaled_s,
            "dt_dilated_6000x_s": round(dt_dilated_s, 2),
            "cadence_gap_s": cadence_gap_s,
            "cadence_gap_scaled_1_6000_s": (cadence_gap_s / DILATION_RATIO) if cadence_gap_s is not None else None,
            "nim_calls": len(call_durations),
            "nim_total_s": round(sum(call_durations), 6),
            "tti": curr_tti,
            "shi": curr_shi,
            "delta": curr_delta,
            "drift_tti": drift_tti,
            "drift_shi": drift_shi,
            "drift_delta": drift_delta,
            "equilibrium_tti": round(eq_tti, 6) if eq_tti is not None else None,
            "equilibrium_shi": round(eq_shi, 6) if eq_shi is not None else None,
            "equilibrium_delta": round(eq_delta, 6) if eq_delta is not None else None,
            "error_delta": round(err_delta, 6) if err_delta is not None else None,
            "correction_vector": correction_vector,
            "equilibrium_score": equilibrium_score,
            "in_equilibrium": equilibrium_score >= 0.75,
            "nim_model": current.get("nim_model"),
        }

        next_state = {
            "equilibrium_delta": eq_delta,
            "equilibrium_tti": eq_tti,
            "equilibrium_shi": eq_shi,
            "last_timestamp": current["timestamp"],
            "last_delta": curr_delta,
            "last_tti": curr_tti,
            "last_shi": curr_shi,
            "samples": int(state.get("samples", 0)) + 1,
        }

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _atomic_write_text(STATE_PATH, json.dumps(next_state, indent=2))
        with LEDGER_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        _atomic_write_text(DATA_DIR / "equilibrium_output.json", json.dumps(record, indent=2))

    return record


def run_realtime_loop(interval_s: float = LOOP_INTERVAL_S):
    if interval_s <= 0:
        print(json.dumps(step_equilibrium(), indent=2))
        return
    while True:
        rec = step_equilibrium()
        print(json.dumps(rec), flush=True)
        time.sleep(interval_s)


if __name__ == "__main__":
    run_realtime_loop()
