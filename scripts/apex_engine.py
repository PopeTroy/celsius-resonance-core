import os
import json
import datetime
import subprocess
import sys
from pathlib import Path
from openai import OpenAI

# NVIDIA NIM Microservices client & 33° Nemotron endpoints
NIM_BASE_URL = os.getenv("NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1")
NIM_API_KEY = os.environ.get("NVIDIA_API_KEY", "")
nim_client = OpenAI(base_url=NIM_BASE_URL, api_key=NIM_API_KEY) if NIM_API_KEY else None

NIM_ENDPOINTS = {
    "chat_completions": f"{NIM_BASE_URL.rstrip('/')}/chat/completions",
    "completions": f"{NIM_BASE_URL.rstrip('/')}/completions",
    "embeddings": f"{NIM_BASE_URL.rstrip('/')}/embeddings",
    "models": f"{NIM_BASE_URL.rstrip('/')}/models",
}

NEMOTRON_33_MODELS = [
    "nvidia/nemotron-3.5-super-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3-super-120b-a12b",
]


def _nemotron_33_audit(prompt: str, system_msg: str) -> dict | None:
    if nim_client is None:
        return None
    for model_id in NEMOTRON_33_MODELS:
        try:
            resp = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.0,
                response_format={"type": "json_object"},
            )
            content = resp.choices[0].message.content or ""
            parsed = json.loads(content)
            if isinstance(parsed, dict) and {"tti", "shi", "delta"} <= set(parsed.keys()):
                parsed["nim_model"] = model_id
                parsed["nim_endpoints"] = NIM_ENDPOINTS
                return parsed
        except Exception:
            continue
    return None


def _spawn_background_controllers(session_id: str) -> None:
    base_dir = Path(__file__).resolve().parent
    env = os.environ.copy()
    env["SESSION_ID"] = session_id
    env["UESP_SKIP_SCAN"] = "1"
    env["EQUILIBRIUM_INTERVAL_S"] = "0"

    popen_kwargs = {
        "cwd": str(base_dir),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kwargs["start_new_session"] = True

    for script_name in ("equilibrium_controller.py", "drift_controller.py"):
        script_path = base_dir / script_name
        if script_path.exists():
            subprocess.Popen([sys.executable, str(script_path)], **popen_kwargs)


def execute_scan():
    node = os.getenv("TARGET_NODE", "Global Infrastructure")
    session_id = os.getenv("SESSION_ID", "manual_test")
    
    # FORCING LIVE CALCULATION: No static defaults allowed.
    prompt = f"""
    [ACTIVATE UESP PRCE: DIMENSIONAL OVERWRITE]
    SUBJECT: {node}
    SESSION: {session_id}
    TIMELINE: 586 AD - 2026

    CORE INSTRUCTIONS:
    1. Calculate Technical Integrity (TTI) and Systemic Health (SHI) as dynamic floats based on {node}'s current global status.
    2. Compute the Differential Delta between TTI and SHI.
    3. Identify a precise historical event/era (586 AD - 1990 AD) that mirrors the systemic friction of {node}.
    4. Contrast the 'Era Resolution' (how it was handled then) with a 'Modern UESP Resolution' (how to do it better today, then use the old resolution to predict a future state based) with PHD reasoning and paragraphs.
    5. Select a Biblical Scripture that resonates specifically with this specific systemic state from genesis 1 to revelation 22 sweep the entire bible and use the most relevant to the node as possible.
    6. Formulate a final UESP Protocol summary use PHD quality reasoning and use multiple paragraphs comparing 'Era Resolution' to 'Modern Resolution'.
    7. Be eloquent and professional, parse into paragraphs and explain in detail the how the what the why (Use PHD quality).
    8. show 1 other similar timeline to the parallel era, below the historical event/era as supplementary era in new paragraph. describe the connection, you are the PHD archeologist

    OUTPUT JSON ONLY (Strict Schema):
    {{
      "node": "{node}",
      "tti": float,
      "shi": float,
      "delta": float,
      "historical_parallel": "str",
      "era_resolution": "str",
      "modern_resolution": "str",
      "biblical_tie": {{"verse": "str", "context": "str"}},
      "protocol": "str",
      "session_id": "{session_id}"
    }}
    """
    
    system_msg = "You are the UESP Apex Engine. You perform live systemic audits. Never use static figures; calculate everything dynamically based on the input node."

    # 33° Nemotron NIM microservices calculation
    data = _nemotron_33_audit(prompt, system_msg)
    if data is None:
        if nim_client is None:
            raise RuntimeError("NVIDIA_API_KEY is missing and Groq fallback has been removed.")
        completion = nim_client.chat.completions.create(
            model=NEMOTRON_33_MODELS[0],
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        data = json.loads(completion.choices[0].message.content)
        data["nim_model"] = NEMOTRON_33_MODELS[0]
        data["nim_endpoints"] = NIM_ENDPOINTS

    data['timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    os.makedirs('data', exist_ok=True)
    with open(f"data/session_{session_id}.json", "w") as f:
        json.dump(data, f)
    with open("data/resonance_output.json", "w") as f:
        json.dump(data, f)

    _spawn_background_controllers(session_id)


if __name__ == "__main__":
    execute_scan()
