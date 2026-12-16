import os
import json
import re
import math
import asyncio
import datetime
import hashlib
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional, Dict, Any

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    requests = None
    HAS_REQUESTS = False

from pydantic import BaseModel, Field
from openai import OpenAI

# Safe NumPy import with pure Python fallback
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# Safe OpenTelemetry import with no-op fallback
try:
    from opentelemetry import trace
    _TRACER = trace.get_tracer("sweep.resonance.engine")
except ImportError:
    class _NoOpSpan:
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            return False
        def set_attribute(self, key, value):
            pass

    class _NoOpTracer:
        def start_as_current_span(self, name):
            return _NoOpSpan()

    _TRACER = _NoOpTracer()

NODES_BASE = 144_000.0
SWEEP_START_YEAR = 528

# UGPE & LDOW Telemetry Constants
PHI_NEWTON = 0.8635
PHI_EINSTEIN = 0.999
KAPPA_Q = 0.1312
G_UGPE_FULL_TELEMETRY = 2.6556
S_OMEGA_TELEMETRY = 103911.768
DRIFT_TOT_TELEMETRY = 0.307

# Cosmogenesis & LDOW Guardrail Constants
K_CONST = 0.666
G_ACCEL = 9.80665
D_CRIT = 6.66


def get_current_sweep_context():
    now = datetime.datetime.now()
    current_year = now.year
    current_iso = now.strftime("%Y-%m-%d %H:%M:%S")
    return current_year, current_iso, f"Sweep {SWEEP_START_YEAR} AD - {current_year} AD"


def format_parallel_era_with_dates(era_title: str, dates: List[str], current_year: int) -> str:
    """
    Ensures the parallel era string states the actual date/dates relating to the parallel era
    inside parentheses (...).
    """
    clean_title = re.sub(r"\s*\([^)]*\)\s*", " ", era_title or "").strip()
    if not clean_title:
        clean_title = "Historical & Structural Progression"

    extracted_dates: List[str] = []
    for d in (dates or []):
        m = re.search(r"\b(\d{3,4})\s*(?:AD|CE|BC|BCE)?\b", str(d), flags=re.IGNORECASE)
        if m:
            yr_str = f"{m.group(1)} AD"
            if yr_str not in extracted_dates:
                extracted_dates.append(yr_str)

    if not extracted_dates:
        extracted_dates = [f"{SWEEP_START_YEAR} AD", f"{current_year} AD"]

    date_span = extracted_dates[0] if len(extracted_dates) == 1 else f"{extracted_dates[0]} - {extracted_dates[-1]}"
    return f"{clean_title} ({date_span})"


# =====================================================================
# 1. SWEEP VECTORS & STABILIZING PROFILES (NO NAMED ENTITIES)
# =====================================================================
FRICTION_VECTORS = [
    (i + 1, round(3.33 * (i + 1), 3), f"Vector_{i + 1:02d}", f"Domain_{i + 1:02d}")
    for i in range(72)
]

STABILIZING_PROFILES = [
    (i + 1, round(4.045 * (i + 1), 3), f"Protocol_{i + 1:02d}", f"Stabilizer_{i + 1:02d}")
    for i in range(72)
]

# =====================================================================
# 2. NIM MODEL POOLS (GEMMA, NEMOTRON, PARAKEET & CODEGEMMA)
# =====================================================================
SWEEP_ENGINE_NIM_MODELS = [
    "nvidia/gemma-2-27b-instruct",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/gemma-2-9b-instruct",
    "nvidia/parakeet-tdt-0.6b-v2",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b"
]

EPOCH_NIM_MODELS = [
    "nvidia/gemma-2-27b-instruct",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/gemma-2-9b-instruct",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/parakeet-tdt-0.6b-v2",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b"
]

NARRATIVE_NIM_MODELS = [
    "nvidia/gemma-2-9b-instruct",
    "nvidia/gemma-2-27b-instruct",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/parakeet-tdt-0.6b-v2",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "mistralai/mixtral-8x22b-instruct-v0.1"
]

SCRIPTURE_NIM_MODELS = [
    "nvidia/gemma-2-9b-instruct",
    "nvidia/gemma-2-27b-instruct",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/parakeet-tdt-0.6b-v2",
    "qwen/qwen4-35b-a3b",
    "minimaxai/minimax-m3.1-flash"
]

JSON_REPAIR_NIM_MODELS = [
    "nvidia/codegemma-7b",
    "nvidia/gemma-2-9b-instruct",
    "nvidia/gemma-2-27b-instruct",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/parakeet-tdt-0.6b-v2"
]

DOWNLOADABLE_NIM_MANIFEST = {
    "registry": "nvcr.io/nim",
    "models": [
        {"role": "sweep_and_epoch_primary", "image": "nvcr.io/nim/google/gemma-2-27b-instruct:latest", "model_id": "nvidia/gemma-2-27b-instruct"},
        {"role": "narrative_and_scripture_primary", "image": "nvcr.io/nim/google/gemma-2-9b-instruct:latest", "model_id": "nvidia/gemma-2-9b-instruct"},
        {"role": "json_repair_agent", "image": "nvcr.io/nim/google/codegemma-7b:latest", "model_id": "nvidia/codegemma-7b"},
        {"role": "nemotron_lightning", "image": "nvcr.io/nim/nvidia/nemotron-3.5-lightning-30b-a3b:latest", "model_id": "nvidia/nemotron-3.5-lightning-30b-a3b"},
        {"role": "nemotron_bolt", "image": "nvcr.io/nim/nvidia/nemotron-3.5-bolt-e4b:latest", "model_id": "nvidia/nemotron-3.5-bolt-e4b"},
        {"role": "nemotron_super", "image": "nvcr.io/nim/nvidia/nemotron-3-super-120b-a12b:latest", "model_id": "nvidia/nemotron-3-super-120b-a12b"},
        {"role": "parakeet_nim", "image": "nvcr.io/nim/nvidia/parakeet-tdt-0.6b-v2:latest", "model_id": "nvidia/parakeet-tdt-0.6b-v2"}
    ]
}

RAG_LENSES = [
    ("sweep_dates_rag", "Trace concrete dates and turning points along the 528 AD to current sweep for the subject and explain what each date shift means."),
    ("parallel_era_rag", "Identify the parallel era and historical progression from 528 AD to current and connect it to the subject's current state."),
    ("execution_steps_rag", "Provide concrete, actionable steps for the subject based on the 528 AD to current sweep and calculated TTI_UGPE, SHI_UGPE, and Delta.")
]

_RESPONSE_CACHE = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=8)


def write_nim_manifest(output_path: str = "data/models_manifest.json") -> str:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(DOWNLOADABLE_NIM_MANIFEST, f, indent=2)
    return output_path


# =====================================================================
# 3. WORDPRESS ADAPTER MODULE (PYDANTIC SCHEMA + APPLICATION PASSWORDS)
# =====================================================================
class WPPostSchema(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    content: str = Field(..., min_length=1)
    status: str = Field(default="draft", pattern="^(publish|draft|pending|private|future)$")
    slug: Optional[str] = None
    excerpt: Optional[str] = None
    categories: List[int] = Field(default_factory=list)
    tags: List[int] = Field(default_factory=list)
    meta: Dict[str, Any] = Field(default_factory=dict)


class WordPressPublisher:
    def __init__(
        self,
        base_url: Optional[str] = None,
        username: Optional[str] = None,
        app_password: Optional[str] = None,
        timeout: float = 20.0
    ):
        self.base_url = (base_url or os.environ.get("WP_BASE_URL", "")).rstrip("/")
        self.username = username or os.environ.get("WP_USERNAME", "")
        self.app_password = app_password or os.environ.get("WP_APP_PASSWORD", "")
        self.timeout = timeout

    def publish_post(self, payload: WPPostSchema) -> Dict[str, Any]:
        validated = WPPostSchema.model_validate(payload)
        if not self.base_url or not self.username or not self.app_password:
            raise ValueError("Missing WP_BASE_URL, WP_USERNAME, or WP_APP_PASSWORD.")

        endpoint = f"{self.base_url}/wp-json/wp/v2/posts"
        body_dict = validated.model_dump(exclude_none=True)

        if HAS_REQUESTS:
            response = requests.post(
                endpoint,
                auth=(self.username, self.app_password),
                json=body_dict,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()

        import base64
        token = base64.b64encode(f"{self.username}:{self.app_password}".encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(body_dict).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {token}"
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"WordPress HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}") from exc


def build_wp_post_from_audit(audit_data: Dict[str, Any], status: str = "draft") -> WPPostSchema:
    node = audit_data.get("node", "Target Node")
    parallel_era = audit_data.get("parallel_era", "")
    dates_str = ", ".join(audit_data.get("sweep_dates", []))
    shi_ugpe = audit_data.get("shi_ugpe", audit_data.get("shi"))
    tti_ugpe = audit_data.get("tti_ugpe", audit_data.get("tti"))
    delta = audit_data.get("delta")
    verse = (audit_data.get("biblical_tie") or {}).get("verse", "")
    verse_ctx = (audit_data.get("biblical_tie") or {}).get("context", "")

    html_content = (
        f"<p><strong>Parallel Era:</strong> {parallel_era} ({dates_str})</p>"
        f"<p><strong>SHI_UGPE:</strong> {shi_ugpe} | <strong>TTI_UGPE:</strong> {tti_ugpe} | <strong>Delta:</strong> {delta}</p>"
        f"<h3>Sweep &amp; Era Reasoning</h3>"
        f"<p>{audit_data.get('era_resolution', '')}</p>"
        f"<p>{audit_data.get('modern_resolution', '')}</p>"
        f"<h3>Scripture Selection ({verse})</h3>"
        f"<p>{verse_ctx}</p>"
        f"<h3>Action Protocol</h3>"
        f"<p>{audit_data.get('protocol', '')}</p>"
    )

    return WPPostSchema(
        title=f"{node} — Sweep Diagnostic ({audit_data.get('era_year', '')} AD)",
        content=html_content,
        status=status,
        meta={
            "shi_ugpe": shi_ugpe,
            "tti_ugpe": tti_ugpe,
            "delta": delta,
            "sweep_dates": dates_str
        }
    )


def get_nim_client():
    api_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("GROQ_API_KEY") or ""
    return OpenAI(
        base_url=os.getenv("NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        api_key=api_key or "missing-key",
        timeout=45.0
    )


def resolve_geo_node():
    geo_key = "28f432dfb230488fa80a425c7ee60cdb"
    node_id = "GAUTENG_PRIMARY_NODE"
    try:
        url = f"https://api.geoapify.com/v1/ipinfo?apiKey={geo_key}"
        with urllib.request.urlopen(url, timeout=4) as resp:
            if resp.status == 200:
                g = json.loads(resp.read().decode("utf-8"))
                city_name = (g.get("city") or {}).get("name", "KEMPTON_PARK")
                iso_code = (g.get("country") or {}).get("iso_code", "SA")
                node_id = f"{city_name}_{iso_code}".upper()
    except Exception:
        pass
    return node_id


def repair_json_with_codegemma(broken_text: str, nim_client: Optional[OpenAI] = None) -> Dict[str, Any]:
    client = nim_client or get_nim_client()
    for model_id in JSON_REPAIR_NIM_MODELS:
        try:
            completion = client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Repair malformed JSON syntax and return strictly valid JSON only."},
                    {"role": "user", "content": broken_text[:4000]}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=1000
            )
            repaired = re.sub(r"<think>.*?</think>", "", completion.choices[0].message.content or "", flags=re.DOTALL).strip()
            match = re.search(r"\{.*\}", repaired, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            continue
    raise ValueError("Unable to parse or repair JSON payload.")


def clean_and_parse_json(raw_text, nim_client: Optional[OpenAI] = None):
    if not raw_text:
        raise ValueError("Empty response text.")
    text = re.sub(r"<think>.*?</think>", "", raw_text.strip(), flags=re.DOTALL)
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if code_block_match:
        json_str = code_block_match.group(1)
    else:
        bracket_match = re.search(r"\{.*\}", text, re.DOTALL)
        if not bracket_match:
            return repair_json_with_codegemma(text, nim_client=nim_client)
        json_str = bracket_match.group(0)
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([\]}])", r"\1", json_str)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return repair_json_with_codegemma(cleaned, nim_client=nim_client)


def sanitize_prose(text):
    if not isinstance(text, str) or not text.strip():
        return ""
    cleaned = re.sub(
        r"\bnvidia\b|\bnemotron\b|\bparakeet\b|\bnim\b|\brag\b|\buesp\b|\bprce\b|\bqcad\b|\bugpe\b|\bldow\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\b[NPFTBC]\s*=\s*[-+]?\d+(?:\.\d+)?(?:\s*,\s*)?",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r",\s*,", ",", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def compute_ugpe_spatial_epochs(node_hash: int) -> List[float]:
    epochs = []
    for k in range(1, 6):
        tau_k = ((node_hash >> (k * 13)) & 0xFFFF) / 65535.0
        angle = G_ACCEL * k * tau_k
        val_k = k * (
            (PHI_NEWTON * math.sin(angle)) + (KAPPA_Q * PHI_EINSTEIN * math.cos(angle))
        )
        epochs.append(round(val_k, 6))
    return epochs


def compute_shi_ugpe_value(s_omega: float = S_OMEGA_TELEMETRY, drift_tot: float = DRIFT_TOT_TELEMETRY) -> float:
    shi_norm = (s_omega / NODES_BASE) * (PHI_EINSTEIN / PHI_NEWTON) * (1.0 / (1.0 + drift_tot))
    return round(shi_norm * 100.0, 2)


def _fallback_sweep_and_math(node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node):
    with _TRACER.start_as_current_span("sweep.fallback.triggered") as span:
        current_year, current_iso, sweep_label = get_current_sweep_context()
        sweep_span = max(1, current_year - SWEEP_START_YEAR)
        node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)

        f_mean = sum(friction_freqs) / max(1, len(friction_freqs))
        s_mean = sum(stabilizer_freqs) / max(1, len(stabilizer_freqs))

        sweep_years = sorted({
            SWEEP_START_YEAR,
            min(current_year, SWEEP_START_YEAR + int(sweep_span * 0.22) + (node_hash % 60)),
            min(current_year, SWEEP_START_YEAR + int(sweep_span * 0.54) + ((node_hash >> 8) % 70)),
            min(current_year, SWEEP_START_YEAR + int(sweep_span * 0.81) + ((node_hash >> 16) % 45)),
            current_year
        })
        while len(sweep_years) < 5:
            candidate = SWEEP_START_YEAR + ((node_hash + len(sweep_years) * 197) % max(1, current_year - SWEEP_START_YEAR + 1))
            if candidate not in sweep_years:
                sweep_years.append(candidate)
                sweep_years.sort()

        spatial_epochs = compute_ugpe_spatial_epochs(node_hash)
        spatial_mean = round(sum(spatial_epochs) / 5.0, 6)
        spatial_spread = round(max(spatial_epochs) - min(spatial_epochs), 6)
        temporal_epoch = round((current_year - SWEEP_START_YEAR) / sweep_span, 6)

        n_val = round(NODES_BASE * (K_CONST + (1.0 - K_CONST) * (spatial_mean / max(1e-6, G_UGPE_FULL_TELEMETRY))), 2)
        p_val = round(max(1.0, protocols_count * (1.0 + s_mean / 300.0)), 4)
        f_val = round(max(1.0, sum(stabilizer_freqs)), 4)
        occupations = max(1, bottlenecks_count + ((node_hash >> 21) % 5))
        t_val = round(max(1.0, occupations * (1.0 + temporal_epoch + abs(spatial_spread))), 4)
        b_val = round(max(1.0, (bottlenecks_count / max(1, protocols_count)) * (1.0 + f_mean / 150.0) * 10.0), 4)
        c_val = round(max(1.0, sum(friction_freqs) * (1.0 + f_mean / 240.0)), 4)

        drift_tot = round(max(0.01, DRIFT_TOT_TELEMETRY * (0.85 + 0.15 * (s_node / 2.45))), 4)
        s_omega = round(S_OMEGA_TELEMETRY * (0.95 + 0.05 * (spatial_mean / max(1e-6, G_UGPE_FULL_TELEMETRY))), 3)

        shi_ugpe = compute_shi_ugpe_value(s_omega=s_omega, drift_tot=drift_tot)
        tti_ugpe = round(shi_ugpe * (1.0 - min(0.04, drift_tot * 0.08)), 2)
        delta_val = round(abs(shi_ugpe - tti_ugpe), 2)

        sweep_dates = [f"{y} AD" for y in sweep_years]
        parallel_era = format_parallel_era_with_dates(
            "Historical & Structural Progression", sweep_dates, current_year
        )

        with _TRACER.start_as_current_span("sweep.delta.calculated") as delta_span:
            delta_span.set_attribute("sweep.delta", delta_val)
            delta_span.set_attribute("sweep.d_crit", D_CRIT)

        span.set_attribute("sweep.node", node_name)
        span.set_attribute("sweep.shi_ugpe", shi_ugpe)
        span.set_attribute("sweep.tti_ugpe", tti_ugpe)

        return {
            "source": "deterministic_fallback",
            "solver_model": "deterministic_fallback",
            "sweep_range": sweep_label,
            "current_timestamp": current_iso,
            "active_year": current_year,
            "sweep_dates": sweep_dates,
            "parallel_era": parallel_era,
            "spatial_epochs": spatial_epochs,
            "spatial_mean": spatial_mean,
            "spatial_spread": spatial_spread,
            "temporal_epoch": temporal_epoch,
            "N": n_val,
            "N_base": NODES_BASE,
            "P": p_val,
            "F": f_val,
            "T": t_val,
            "B": b_val,
            "C": c_val,
            "S_Omega": s_omega,
            "Drift_tot": drift_tot,
            "timeline_occupations_count": occupations,
            "shi_ugpe": shi_ugpe,
            "tti_ugpe": tti_ugpe,
            "delta": delta_val
        }


def execute_model_sweep_and_math(
    nim_client,
    node_name,
    bottlenecks_count,
    protocols_count,
    friction_freqs,
    stabilizer_freqs,
    s_node,
    node_id="GAUTENG_PRIMARY_NODE"
):
    current_year, current_iso, sweep_label = get_current_sweep_context()
    fallback = _fallback_sweep_and_math(
        node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node
    )

    prompt = f"""
    Run a continuous sweep from {SWEEP_START_YEAR} AD to CURRENT ({current_iso}, year {current_year}) for subject "{node_name}" at node "{node_id}".
    Use telemetry constants Phi_Newton={PHI_NEWTON}, Phi_Einstein={PHI_EINSTEIN}, kappa_Q={KAPPA_Q}, k={K_CONST}, g={G_ACCEL}, D_crit={D_CRIT}.
    In parallel_era, state the actual date or date range belonging to that parallel era inside parentheses (...).
    Never mention demon names, angel names, choruses, QCAD, UGPE, or LDOW in prose fields.

    Inputs:
    - bottlenecks_count: {bottlenecks_count}
    - protocols_count: {protocols_count}
    - friction_weights: {friction_freqs}
    - stabilizer_weights: {stabilizer_freqs}
    - node_variance: {round(s_node, 4)}
    - ugpe_spatial_epochs: {fallback['spatial_epochs']}

    Return strictly valid JSON:
    {{
      "active_year": int between {SWEEP_START_YEAR} and {current_year},
      "sweep_dates": ["528 AD", "year AD", "year AD", "year AD", "{current_year} AD"],
      "parallel_era": "Era Title (Start Year AD - End Year AD)",
      "temporal_epoch": float,
      "N": float,
      "P": float,
      "F": float,
      "T": float,
      "timeline_occupations_count": int,
      "B": float,
      "C": float,
      "S_Omega": float,
      "Drift_tot": float,
      "tti_ugpe": float,
      "shi_ugpe": float,
      "delta": float
    }}
    """

    for model_name in SWEEP_ENGINE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "system",
                        "content": f"Execute a deterministic sweep from {SWEEP_START_YEAR} AD to current ({current_iso}). Calculate TTI_UGPE, SHI_UGPE, and Delta and format parallel_era with its dates in parentheses. Return valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
                top_p=0.01,
                max_tokens=1200
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)

            raw_dates = parsed.get("sweep_dates")
            clean_dates = []
            if isinstance(raw_dates, list):
                for d in raw_dates:
                    s = str(d).strip()
                    yr_match = re.search(r"\b(\d{3,4})\b", s)
                    if yr_match:
                        yr = max(SWEEP_START_YEAR, min(current_year, int(yr_match.group(1))))
                        clean_dates.append(f"{yr} AD")
            if not clean_dates:
                clean_dates = fallback["sweep_dates"]

            spatial_epochs = fallback["spatial_epochs"]
            spatial_mean = fallback["spatial_mean"]
            spatial_spread = fallback["spatial_spread"]
            temporal_epoch = round(float(parsed.get("temporal_epoch", fallback["temporal_epoch"])), 6)

            n_val = round(float(parsed.get("N", fallback["N"])), 2)
            p_val = round(float(parsed.get("P", fallback["P"])), 4)
            f_val = round(float(parsed.get("F", fallback["F"])), 4)
            t_val = round(float(parsed.get("T", fallback["T"])), 4)
            b_val = round(float(parsed.get("B", fallback["B"])), 4)
            c_val = round(float(parsed.get("C", fallback["C"])), 4)
            s_omega = round(float(parsed.get("S_Omega", fallback["S_Omega"])), 3)
            drift_tot = round(max(0.0, float(parsed.get("Drift_tot", fallback["Drift_tot"]))), 4)
            occupations = int(parsed.get("timeline_occupations_count", fallback["timeline_occupations_count"]))

            computed_shi = compute_shi_ugpe_value(s_omega=s_omega, drift_tot=drift_tot)
            shi_ugpe = round(float(parsed["shi_ugpe"]), 2) if parsed.get("shi_ugpe") is not None else computed_shi
            tti_ugpe = round(float(parsed["tti_ugpe"]), 2) if parsed.get("tti_ugpe") is not None else fallback["tti_ugpe"]
            delta_val = round(abs(shi_ugpe - tti_ugpe), 2)

            assert delta_val < D_CRIT, f"LDOW Boundary Breach: Delta={delta_val} >= {D_CRIT}"

            with _TRACER.start_as_current_span("sweep.delta.calculated") as delta_span:
                delta_span.set_attribute("sweep.delta", delta_val)
                delta_span.set_attribute("sweep.d_crit", D_CRIT)

            active_year = max(SWEEP_START_YEAR, min(current_year, int(parsed.get("active_year", current_year))))

            raw_era = sanitize_prose(str(parsed.get("parallel_era", "")))
            era_paren_match = re.search(r"\(([^)]+)\)", raw_era)
            era_dates = [era_paren_match.group(1).strip()] if era_paren_match else clean_dates
            parallel_era = format_parallel_era_with_dates(raw_era, era_dates, current_year)

            return {
                "source": f"nim_model:{model_name}",
                "solver_model": model_name,
                "sweep_range": sweep_label,
                "current_timestamp": current_iso,
                "active_year": active_year,
                "sweep_dates": clean_dates,
                "parallel_era": parallel_era,
                "spatial_epochs": spatial_epochs,
                "spatial_mean": spatial_mean,
                "spatial_spread": spatial_spread,
                "temporal_epoch": temporal_epoch,
                "N": n_val,
                "N_base": NODES_BASE,
                "P": p_val,
                "F": f_val,
                "T": t_val,
                "B": b_val,
                "C": c_val,
                "S_Omega": s_omega,
                "Drift_tot": drift_tot,
                "timeline_occupations_count": occupations,
                "shi_ugpe": shi_ugpe,
                "tti_ugpe": tti_ugpe,
                "delta": delta_val
            }
        except AssertionError:
            raise
        except Exception as err:
            print(f"[WARN] Sweep/math model ({model_name}): {str(err)}")

    assert fallback["delta"] < D_CRIT, f"LDOW Boundary Breach: Delta={fallback['delta']} >= {D_CRIT}"
    return fallback


def execute_chronos_timeline_sweep(node_name, bottlenecks_count, protocols_count, nim_client=None):
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)

    friction_freqs = [FRICTION_VECTORS[(node_hash + (i * 11)) % 72][1] for i in range(b)]
    stabilizer_freqs = [STABILIZING_PROFILES[(node_hash + (i * 17)) % 72][1] for i in range(p)]
    s_node = 1.05 + ((node_hash % 1400) / 1000.0)
    ratio = round(b / p, 4)
    node_id = resolve_geo_node()
    client_to_use = nim_client or get_nim_client()

    state = execute_model_sweep_and_math(
        client_to_use,
        node_name,
        b,
        p,
        friction_freqs,
        stabilizer_freqs,
        s_node,
        node_id=node_id
    )

    shi_ugpe = state["shi_ugpe"]
    tti_ugpe = state["tti_ugpe"]
    delta = state["delta"]
    dates_str = ", ".join(state["sweep_dates"])
    era_header = f"{state['parallel_era']} [{state['sweep_range']}]"

    era_res = (
        f"Across {dates_str} within {state['parallel_era']}, this structural pattern recurred across "
        f"{state['timeline_occupations_count']} sweep checkpoints up to {state['active_year']} AD."
    )
    modern_res = (
        f"For {node_name} across {dates_str} up to {state['active_year']} AD, the sweep yields TTI_UGPE {tti_ugpe}, "
        f"SHI_UGPE {shi_ugpe}, and a Delta of {delta} within the {D_CRIT} guardrail."
    )

    return {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "era_year": state["active_year"],
        "sweep_range": state["sweep_range"],
        "sweep_dates": state["sweep_dates"],
        "parallel_era": state["parallel_era"],
        "current_timestamp": state["current_timestamp"],
        "spatial_epochs": state["spatial_epochs"],
        "temporal_epoch": state["temporal_epoch"],
        "sweep_npftbc": {
            "N": state["N"],
            "N_base": state["N_base"],
            "P": state["P"],
            "F": state["F"],
            "T": state["T"],
            "B": state["B"],
            "C": state["C"],
            "S_Omega": state["S_Omega"],
            "Drift_tot": state["Drift_tot"],
            "timeline_occupations_count": state["timeline_occupations_count"]
        },
        "stoichiometric_ratio": ratio,
        "node_entropy_index": round(s_node, 3),
        "equation_solver_model": state["solver_model"],
        "qualitative_meanings": {
            "parallel_era_header": era_header,
            "old_resolution": era_res,
            "resolution_map": modern_res
        },
        "modern_uesp": {
            "tti_ugpe": tti_ugpe,
            "shi_ugpe": shi_ugpe,
            "delta": delta
        }
    }


def run_epoch_analysis(nim_client, node, calculated_metrics):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])

    prompt = f"""
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era: {calculated_metrics['parallel_era']}
    Calculated indices: TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    In "era_resolution", explicitly break down:
    1) How many times this pattern was found across the {calculated_metrics['sweep_range']} sweep (with dates from {dates_str}).
    2) How many times humanity succeeded against that pattern across those occurrences.
    3) The odds for a better summative resolution for {node} given TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, and Delta={modern['delta']}.

    In "modern_resolution", explain what TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']} mean for {node} across the sweep.

    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT use demon names, angel names, choruses, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "era_resolution": "pattern count in the sweep, humanity success count, and odds for a better summative resolution across {dates_str} and {calculated_metrics['parallel_era']}",
      "modern_resolution": "what TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']} mean for {node} across the sweep"
    }}
    """

    for model_id in EPOCH_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Break down pattern occurrences in the sweep, humanity success count, and odds for a better summative resolution alongside TTI_UGPE, SHI_UGPE, and Delta reasoning. Never dump raw variable lists or demon/angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
                top_p=0.01,
                max_tokens=1300
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if parsed:
                return parsed
        except Exception as err:
            print(f"[WARN] Epoch model ({model_id}): {str(err)}")
    return {}


def query_rag_instance(nim_client, model_name, lens_name, lens_directive, node, calculated_metrics):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    prompt = f"""
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era: {calculated_metrics['parallel_era']}
    Lens: {lens_name} — {lens_directive}
    Indices: TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    Do NOT dump raw variable lists (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "modern_resolution": "sweep and parallel-era reasoning for {node} across {dates_str}",
      "protocol": "clear action steps for {node} tied to the sweep dates and TTI_UGPE/SHI_UGPE/Delta"
    }}
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "Focus on sweep dates, parallel era, and actionable reasoning. Never dump raw variable formulas or demon/angel names. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
        top_p=0.01,
        max_tokens=1300
    )
    return clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)


def run_end_user_narratives(nim_client, node, calculated_metrics):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])

    prompt = f"""
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era: {calculated_metrics['parallel_era']}
    Indices: TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    Write three concise, non-repetitive paragraphs focused on sweep dates, parallel era, and practical steps for {node}.
    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...) or mention demon/angel names, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "subject_overview": "summary of {node} and its parallel era {calculated_metrics['parallel_era']}",
      "sweep_progression": "how the sweep across {dates_str} up to {calculated_metrics['era_year']} AD shapes TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']}",
      "action_protocol": "concrete next steps for {node}"
    }}
    """

    for model_id in NARRATIVE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Write three clear paragraphs focused on sweep dates, parallel era, and practical execution. Never dump raw variable formulas or demon/angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
                top_p=0.01,
                max_tokens=1300
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if parsed:
                return [parsed]
        except Exception as err:
            print(f"[WARN] Narrative model ({model_id}): {str(err)}")
    return []


def select_dynamic_prophetic_anchor(nim_client, node_name, calculated_metrics, epoch_data=None, narratives=None):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    current_year, current_iso, _ = get_current_sweep_context()

    reasoning_notes = []
    if isinstance(epoch_data, dict):
        for k in ("era_resolution", "modern_resolution"):
            if isinstance(epoch_data.get(k), str) and epoch_data[k].strip():
                reasoning_notes.append(epoch_data[k].strip())
    for n in (narratives or []):
        if isinstance(n, dict):
            for k in ("subject_overview", "sweep_progression", "action_protocol"):
                if isinstance(n.get(k), str) and n[k].strip():
                    reasoning_notes.append(n[k].strip())
    joined_reasoning = " | ".join(reasoning_notes[:2])[:550]

    prompt = f"""
    Select a fitting Bible verse (reference and exact verse text) for subject "{node_name}"
    based on the sweep dates, parallel era, and sweep reasoning below. Vary your verse selection
    across sweeps so it never becomes a stagnant repeat.

    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD ({current_iso})
    Parallel era: {calculated_metrics['parallel_era']}
    Indices: TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}
    Sweep reasoning: {joined_reasoning or calculated_metrics['qualitative_meanings'].get('resolution_map', '')}

    Do NOT dump raw variable lists (no N=..., P=..., F=..., T=..., B=..., C=...).
    Return strictly valid JSON:
    {{
      "reference": "Book Chapter:Verse",
      "text": "verse text",
      "justification": "why this verse fits {node_name}, the parallel era, and the {SWEEP_START_YEAR} AD - {current_year} sweep"
    }}
    """

    for model_id in SCRIPTURE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {
                        "role": "system",
                        "content": "Dynamically choose a fitting scripture verse for each sweep and justify why it fits the sweep dates, parallel era, and reasoning. Output valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
                top_p=0.01,
                max_tokens=700
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            ref = sanitize_prose(str(parsed.get("reference", "")))
            txt = sanitize_prose(str(parsed.get("text", "")))
            just = sanitize_prose(str(parsed.get("justification", "")))
            if ref and txt:
                return {
                    "reference": ref,
                    "text": txt,
                    "justification": just,
                    "source_model": model_id
                }
        except Exception as err:
            print(f"[WARN] Scripture NIM model ({model_id}): {str(err)}")

    raise RuntimeError("All NIM models failed to generate a dynamic scripture selection.")


def synthesize_detailed_report(nim_client, node, session_id, calculated_metrics, epoch_data, rag_results, narratives):
    modern = calculated_metrics["modern_uesp"]
    meanings = calculated_metrics["qualitative_meanings"]
    npftbc = calculated_metrics["sweep_npftbc"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    parallel_era = format_parallel_era_with_dates(
        calculated_metrics["parallel_era"],
        calculated_metrics["sweep_dates"],
        calculated_metrics["era_year"]
    )
    anchor = select_dynamic_prophetic_anchor(
        nim_client, node, calculated_metrics, epoch_data=epoch_data, narratives=narratives
    )

    raw_era_res = epoch_data.get("era_resolution", "") if isinstance(epoch_data, dict) else ""
    raw_modern_res = epoch_data.get("modern_resolution", "") if isinstance(epoch_data, dict) else ""
    raw_protocol = ""

    for item in rag_results:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("modern_resolution"), str) and len(item["modern_resolution"]) > len(raw_modern_res):
            raw_modern_res = item["modern_resolution"]
        if isinstance(item.get("protocol"), str) and len(item["protocol"]) > len(raw_protocol):
            raw_protocol = item["protocol"]

    extra_paragraphs = []
    for n_item in narratives:
        if not isinstance(n_item, dict):
            continue
        for key in ("subject_overview", "sweep_progression", "action_protocol"):
            val = n_item.get(key)
            if isinstance(val, str) and val.strip():
                extra_paragraphs.append(sanitize_prose(val))

    best_era_res = sanitize_prose(raw_era_res) or meanings["old_resolution"]
    best_modern_res = sanitize_prose(raw_modern_res) or meanings["resolution_map"]

    cleaned_protocol = sanitize_prose(raw_protocol)
    protocol_intro = (
        f"Action plan for {node} across {calculated_metrics['sweep_range']} ({dates_str}; active year {calculated_metrics['era_year']} AD) "
        f"with TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']}."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    justification_part = f" — {anchor['justification']}" if anchor.get("justification") else ""
    clean_context = sanitize_prose(
        f"{anchor['reference']}: \"{anchor['text']}\"{justification_part} "
        f"[{node}, {parallel_era}, sweep dates {dates_str}, year {calculated_metrics['era_year']} AD]."
    )

    return {
        "node": node,
        "tti_ugpe": modern["tti_ugpe"],
        "shi_ugpe": modern["shi_ugpe"],
        "tti": modern["tti_ugpe"],
        "shi": modern["shi_ugpe"],
        "delta": modern["delta"],
        "sweep_dates": calculated_metrics["sweep_dates"],
        "parallel_era": parallel_era,
        "sweep_npftbc": npftbc,
        "historical_parallel": parallel_era,
        "era_resolution": best_era_res,
        "modern_resolution": best_modern_res,
        "biblical_tie": {
            "verse": anchor["reference"],
            "context": clean_context
        },
        "protocol": final_protocol,
        "session_id": session_id
    }


async def _run_pipeline_async(node, session_id, bottlenecks_count, protocols_count):
    _, current_iso, _ = get_current_sweep_context()
    cache_key = hashlib.sha256(f"{node}|{bottlenecks_count}|{protocols_count}|{current_iso[:13]}".encode("utf-8")).hexdigest()
    cached_base = _RESPONSE_CACHE.get(cache_key)

    loop = asyncio.get_running_loop()
    nim_client = get_nim_client()

    if cached_base:
        calculated_metrics = cached_base["calculated_metrics"]
        epoch_data = cached_base["epoch_data"]
        rag_results = cached_base["rag_results"]
        narratives = cached_base["narratives"]
    else:
        calculated_metrics = await loop.run_in_executor(
            _EXECUTOR,
            lambda: execute_chronos_timeline_sweep(node, bottlenecks_count, protocols_count, nim_client=nim_client)
        )

        epoch_future = loop.run_in_executor(
            _EXECUTOR,
            lambda: run_epoch_analysis(nim_client, node, calculated_metrics)
        )
        rag_futures = [
            loop.run_in_executor(
                _EXECUTOR,
                lambda m=NARRATIVE_NIM_MODELS[idx % len(NARRATIVE_NIM_MODELS)], l=lens_name, d=lens_directive: query_rag_instance(
                    nim_client, m, l, d, node, calculated_metrics
                )
            )
            for idx, (lens_name, lens_directive) in enumerate(RAG_LENSES)
        ]
        narrative_future = loop.run_in_executor(
            _EXECUTOR,
            lambda: run_end_user_narratives(nim_client, node, calculated_metrics)
        )

        epoch_data = await epoch_future
        raw_rag = await asyncio.gather(*rag_futures, return_exceptions=True)
        rag_results = []
        for idx, item in enumerate(raw_rag):
            if isinstance(item, Exception):
                lens_name = RAG_LENSES[idx][0]
                print(f"[WARN] RAG instance ({lens_name}): {str(item)}")
            elif item:
                rag_results.append(item)

        raw_narratives = await narrative_future
        narratives = raw_narratives if isinstance(raw_narratives, list) else []

        _RESPONSE_CACHE[cache_key] = {
            "calculated_metrics": calculated_metrics,
            "epoch_data": epoch_data,
            "rag_results": rag_results,
            "narratives": narratives
        }

    audit_data = await loop.run_in_executor(
        _EXECUTOR,
        lambda: synthesize_detailed_report(
            nim_client, node, session_id, calculated_metrics, epoch_data, rag_results, narratives
        )
    )
    audit_data["timestamp"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return audit_data


def execute_scan():
    node = os.getenv("TARGET_NODE", "Global Infrastructure")
    session_id = os.getenv("SESSION_ID", "manual_test")
    bottlenecks_count = int(os.getenv("BOTTLENECK_COUNT", "7"))
    protocols_count = int(os.getenv("PROTOCOL_COUNT", "12"))

    try:
        write_nim_manifest("data/models_manifest.json")
        audit_data = asyncio.run(
            _run_pipeline_async(node, session_id, bottlenecks_count, protocols_count)
        )

        os.makedirs("data", exist_ok=True)
        with open(f"data/session_{session_id}.json", "w") as f:
            json.dump(audit_data, f)
        with open("data/resonance_output.json", "w") as f:
            json.dump(audit_data, f)

        if os.environ.get("WP_AUTO_PUBLISH", "").lower() in ("1", "true", "yes"):
            wp_pub = WordPressPublisher()
            wp_schema = build_wp_post_from_audit(audit_data, status=os.environ.get("WP_POST_STATUS", "draft"))
            wp_pub.publish_post(wp_schema)

        print(f"SUCCESS: Audit saved for session {session_id}")

    except Exception as e:
        print(f"ERROR: {str(e)}")


if __name__ == "__main__":
    execute_scan()
