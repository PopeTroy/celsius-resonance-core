import os
import json
import re
import math
import time
import base64
import asyncio
import datetime
import hashlib
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional, Dict, Any, Set, Tuple

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    requests = None
    HAS_REQUESTS = False

from pydantic import BaseModel, Field

# Safe Groq SDK import with native HTTP fallback (replaces OpenAI SDK)
try:
    from groq import Groq as _GroqSDK
    HAS_GROQ_SDK = True
except ImportError:
    _GroqSDK = None
    HAS_GROQ_SDK = False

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
ALPHA_EFF_MAX = 0.1
DRIFT_WATCHDOG_THRESHOLD = 1.0
EPHEMERAL_RAG_MAX_BYTES = 512 * 1024 * 1024
MODEL_QUARANTINE_TTL_SEC = 3600

# Quantum Clock Cycle Time Dilation (1:6000 ratio)
QUANTUM_CLOCK_SCALE = 6000.0
QUANTUM_TIME_DILATION_RATIO = 1.0 / QUANTUM_CLOCK_SCALE

# Brus Equation Nano-Scale Constants (SI / eV helpers)
H_PLANCK = 6.62607015e-34
M_ELECTRON = 9.1093837015e-31
E_CHARGE = 1.602176634e-19
EPS_0 = 8.8541878128e-12

# NVIDIA Endpoint & Catalog Defaults
NVIDIA_DECISIONS_URL = os.getenv("NVIDIA_DECISIONS_URL", "https://integrate.api.nvidia.com/v1/decisions")
NVIDIA_DECIDER_MODEL = os.getenv("NVIDIA_DECIDER_MODEL", "perplexity-ai/pplx-decider-v1.3")
NVIDIA_FLUX_URL = os.getenv("NVIDIA_FLUX_URL", "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux-3-image-klein")
NVIDIA_TABLE_STRUCTURE_URL = os.getenv(
    "NVIDIA_TABLE_STRUCTURE_URL",
    "https://ai.api.nvidia.com/v1/cv/nvidia/nemotron-table-structure-v1"
)
NVIDIA_GENMOL_URL = os.getenv(
    "NVIDIA_GENMOL_URL",
    "https://health.api.nvidia.com/v1/biology/nvidia/genmol/generate"
)
NVIDIA_MOLMIM_URL = os.getenv(
    "NVIDIA_MOLMIM_URL",
    "https://health.api.nvidia.com/v1/biology/nvidia/molmim/generate"
)
NVIDIA_CUOPT_URL = os.getenv(
    "NVIDIA_CUOPT_URL",
    "https://optimize.api.nvidia.com/v1/nvidia/cuopt"
)
NVIDIA_CUOPT_STATUS_PREFIX = os.getenv(
    "NVIDIA_CUOPT_STATUS_PREFIX",
    "https://optimize.api.nvidia.com/v1/status/"
)


def _atomic_write_json(target_path: str, payload: Any) -> None:
    parent = os.path.dirname(target_path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp_path = f"{target_path}.{os.getpid()}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)


def _safe_float(val: Any, default: float) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        parsed = float(val)
        return default if (math.isnan(parsed) or math.isinf(parsed)) else parsed
    except (TypeError, ValueError):
        return default


def read_b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def get_current_sweep_context():
    now = datetime.datetime.now()
    current_year = now.year
    current_iso = now.strftime("%Y-%m-%d %H:%M:%S")
    return current_year, current_iso, f"Sweep {SWEEP_START_YEAR} AD - {current_year} AD"


def get_era_buckets(current_year: int) -> List[Tuple[str, int, int]]:
    end_yr = max(SWEEP_START_YEAR + 5, current_year)
    return [
        ("bucket_1", SWEEP_START_YEAR, 1000),
        ("bucket_2", 1000, 1500),
        ("bucket_3", 1500, 1800),
        ("bucket_4", 1800, 1950),
        ("bucket_5", 1950, end_yr),
    ]


def format_parallel_era_with_dates(era_title: str, dates: List[str], current_year: int) -> str:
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
# 2. NIM MODEL POOLS (FAST / ACTIVE NIM FAMILIES + GROQ QWEN 3.8 27B)
# =====================================================================
def _parse_model_pool_env(env_key: str, default_models: List[str]) -> List[str]:
    raw = os.environ.get(env_key, "").strip()
    if not raw:
        return list(default_models)
    parsed = [m.strip() for m in raw.split(",") if m.strip()]
    return parsed if parsed else list(default_models)


GROQ_QWEN_MODEL = os.environ.get("GROQ_QWEN_MODEL", "groq:qwen/qwen3.8-27b").strip() or "groq:qwen/qwen3.8-27b"

SWEEP_ENGINE_NIM_MODELS = _parse_model_pool_env(
    "NIM_SWEEP_MODELS",
    [
        "moonshotai/kimi-k3.1-pro",
        GROQ_QWEN_MODEL,
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-bolt-e4b",
        "thinkingmachines/inkling-2-mini",
        "thinkingmachines/inkling-2-small",
        "qwen/qwen4-35b-a3b",
        "minimaxai/minimax-m3.1-flash",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/ising-calibration-1.5-31b",
        "nvidia/nemotron-3.5-decision-8b",
    ],
)

EPOCH_NIM_MODELS = _parse_model_pool_env(
    "NIM_EPOCH_MODELS",
    [
        GROQ_QWEN_MODEL,
        "moonshotai/kimi-k3.1-pro",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-bolt-e4b",
        "thinkingmachines/inkling-2-small",
        "thinkingmachines/inkling-2-mini",
        "qwen/qwen4-35b-a3b",
        "minimaxai/minimax-m3.1-flash",
    ],
)

NARRATIVE_NIM_MODELS = _parse_model_pool_env(
    "NIM_NARRATIVE_MODELS",
    [
        GROQ_QWEN_MODEL,
        "moonshotai/kimi-k3.1-pro",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "thinkingmachines/inkling-2-mini",
        "thinkingmachines/inkling-2-small",
        "qwen/qwen4-35b-a3b",
        "minimaxai/minimax-m3.1-flash",
    ],
)

SCRIPTURE_NIM_MODELS = _parse_model_pool_env(
    "NIM_SCRIPTURE_MODELS",
    [
        "moonshotai/kimi-k3.1-pro",
        GROQ_QWEN_MODEL,
        "thinkingmachines/inkling-2-mini",
        "qwen/qwen4-35b-a3b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "minimaxai/minimax-m3.1-flash",
    ],
)

JSON_REPAIR_NIM_MODELS = _parse_model_pool_env(
    "NIM_JSON_REPAIR_MODELS",
    [
        GROQ_QWEN_MODEL,
        "nvidia/nemotron-3.5-bolt-e4b",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3.5-decision-8b",
        "moonshotai/kimi-k3.1-pro",
    ],
)

DOWNLOADABLE_NIM_MANIFEST = {
    "registry": "nvcr.io/nim",
    "physics_invariants": {"k": K_CONST, "g": G_ACCEL, "d_crit": D_CRIT, "alpha_eff_max": ALPHA_EFF_MAX},
    "models": [
        {
            "role": "sweep_and_epoch_primary",
            "image": "nvcr.io/nim/moonshotai/kimi-k3.1-pro:latest",
            "model_id": "moonshotai/kimi-k3.1-pro",
            "physics_domain": "UGPE",
            "precision_tier": "fp8",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/moonshotai/kimi-k3.1-pro:latest").hexdigest(),
            "license_compliance": "NVIDIA-OPEN-MODEL-AGREEMENT"
        },
        {
            "role": "groq_qwen_fast_lane",
            "provider": "groq",
            "model_id": GROQ_QWEN_MODEL,
            "physics_domain": "EPOCH_RAG",
            "precision_tier": "fp16",
            "license_compliance": "GROQ-API-ENV"
        },
        {
            "role": "narrative_and_scripture_primary",
            "image": "nvcr.io/nim/thinkingmachines/inkling-2-small:latest",
            "model_id": "thinkingmachines/inkling-2-small",
            "physics_domain": "RAG",
            "precision_tier": "bf16",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/thinkingmachines/inkling-2-small:latest").hexdigest(),
            "license_compliance": "NVIDIA-NIM-EULA-VERIFIED"
        },
        {
            "role": "json_repair_agent",
            "image": "nvcr.io/nim/nvidia/nemotron-3.5-bolt-e4b:latest",
            "model_id": "nvidia/nemotron-3.5-bolt-e4b",
            "physics_domain": "LDOW",
            "precision_tier": "fp16",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/nvidia/nemotron-3.5-bolt-e4b:latest").hexdigest(),
            "license_compliance": "NVIDIA-NIM-EULA-VERIFIED"
        },
        {
            "role": "lightning_reasoning",
            "image": "nvcr.io/nim/nvidia/nemotron-3.5-lightning-30b-a3b:latest",
            "model_id": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "physics_domain": "REASONING_BUDGET",
            "precision_tier": "fp8",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/nvidia/nemotron-3.5-lightning-30b-a3b:latest").hexdigest(),
            "license_compliance": "NVIDIA-NIM-EULA-VERIFIED"
        },
        {
            "role": "secondary_reasoning",
            "image": "nvcr.io/nim/nvidia/nemotron-3.5-super-vl-120b-a12b:latest",
            "model_id": "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "physics_domain": "BRUS",
            "precision_tier": "fp8",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/nvidia/nemotron-3.5-super-vl-120b-a12b:latest").hexdigest(),
            "license_compliance": "NVIDIA-NIM-EULA-VERIFIED"
        },
        {
            "role": "quantum_spectroscopy_calibrator",
            "image": "nvcr.io/nim/nvidia/ising-calibration-1.5-31b:latest",
            "model_id": "nvidia/ising-calibration-1.5-31b",
            "physics_domain": "ISING_CALIBRATION",
            "precision_tier": "bf16",
            "download_hash": hashlib.sha256(b"nvcr.io/nim/nvidia/ising-calibration-1.5-31b:latest").hexdigest(),
            "license_compliance": "NVIDIA-NIM-EULA-VERIFIED"
        },
        {
            "role": "table_structure_vision",
            "provider": "nvidia_cv",
            "model_id": "nvidia/nemotron-table-structure-v1",
            "physics_domain": "TABLE_CV",
            "precision_tier": "fp16",
            "license_compliance": "NVIDIA-API-CATALOG"
        },
        {
            "role": "biology_genmol",
            "provider": "nvidia_health",
            "model_id": "nvidia/genmol",
            "physics_domain": "BIO_GENMOL",
            "precision_tier": "fp16",
            "license_compliance": "NVIDIA-API-CATALOG"
        },
        {
            "role": "biology_molmim",
            "provider": "nvidia_health",
            "model_id": "nvidia/molmim",
            "physics_domain": "BIO_MOLMIM",
            "precision_tier": "fp16",
            "license_compliance": "NVIDIA-API-CATALOG"
        },
        {
            "role": "routing_cuopt",
            "provider": "nvidia_optimize",
            "model_id": "nvidia/cuopt",
            "physics_domain": "ROUTE_OPT",
            "precision_tier": "fp32",
            "license_compliance": "NVIDIA-API-CATALOG"
        },
        {
            "role": "decision_guard_decider",
            "provider": "nvidia_decisions",
            "model_id": NVIDIA_DECIDER_MODEL,
            "physics_domain": "LDOW_DECIDER",
            "precision_tier": "fp8",
            "license_compliance": "NVIDIA-API-CATALOG"
        },
        {
            "role": "visual_artifact_flux",
            "provider": "nvidia_genai",
            "model_id": "black-forest-labs/flux-3-image-klein",
            "physics_domain": "VISUAL_SYNTH",
            "precision_tier": "fp8",
            "license_compliance": "NVIDIA-API-CATALOG"
        }
    ]
}

RAG_LENSES = [
    ("sweep_dates_rag", "Trace concrete dates and turning points along the 528 AD to current sweep for the subject and explain what each date shift means."),
    ("parallel_era_rag", "Identify the parallel era (the commonality across all 5 era buckets) from 528 AD to current and connect it to the subject's current state."),
    ("nanoscale_brus_rag", "Connect nano-scale Brus confinement shift, 1:6000 quantum clock time dilation, and ML-DIP sweep stability to the subject's structural trajectory."),
    ("execution_steps_rag", "Provide concrete, actionable steps for the subject based on the 528 AD to current sweep and calculated TTI_UGPE/TGI, SHI_UGPE, and Delta.")
]

_RESPONSE_CACHE = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=int(os.getenv("NIM_MAX_WORKERS", "4")))
_AVAILABLE_MODELS_CACHE: Optional[Set[str]] = None
_EPOCH_CONCURRENCY = int(os.getenv("EPOCH_MAX_CONCURRENCY", "2"))


# =====================================================================
# 2A. LIGHTWEIGHT BANDIT MODEL ROUTER & PERSISTENT CALIBRATION STATE
# =====================================================================
class ModelBanditRouter:
    def __init__(
        self,
        state_path: str = "data/model_bandit_scores.json",
        quarantine_path: str = "data/model_quarantine.json"
    ):
        self.state_path = state_path
        self.quarantine_path = quarantine_path
        self.scores: Dict[str, float] = {}
        self.quarantine: Dict[str, float] = {}
        self._load()

    def _load(self) -> None:
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.scores = {str(k): float(v) for k, v in data.items()}
            except Exception:
                self.scores = {}
        if os.path.exists(self.quarantine_path):
            try:
                with open(self.quarantine_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    now = time.time()
                    self.quarantine = {
                        str(k): float(v) for k, v in data.items() if float(v) > now
                    }
            except Exception:
                self.quarantine = {}

    def _save(self) -> None:
        try:
            _atomic_write_json(self.state_path, self.scores)
            _atomic_write_json(self.quarantine_path, self.quarantine)
        except Exception:
            pass

    def quarantine_model(self, model_id: str, ttl_sec: int = MODEL_QUARANTINE_TTL_SEC) -> None:
        self.quarantine[model_id] = time.time() + ttl_sec
        self.scores[model_id] = -10.0
        self._save()

    def is_quarantined(self, model_id: str) -> bool:
        exp = self.quarantine.get(model_id)
        if exp is None:
            return False
        if exp <= time.time():
            del self.quarantine[model_id]
            self._save()
            return False
        return True

    def record(self, model_id: str, reward: float, err_text: str = "") -> None:
        if re.search(r"\b(404|410)\b", err_text):
            self.quarantine_model(model_id)
            return
        current = self.scores.get(model_id, 0.0)
        self.scores[model_id] = round(max(-10.0, min(25.0, current + reward)), 3)
        self._save()

    def rank_models(self, models: List[str]) -> List[str]:
        has_groq_key = bool(os.environ.get("GROQ_API_KEY", "").strip())
        filtered = [m for m in models if not (m.startswith("groq:") and not has_groq_key)]
        base_pool = filtered if filtered else list(models)
        active = [m for m in base_pool if not self.is_quarantined(m)]
        pool = active if active else base_pool
        if _AVAILABLE_MODELS_CACHE:
            catalog_matched = [m for m in pool if m.startswith("groq:") or m in _AVAILABLE_MODELS_CACHE]
            if catalog_matched:
                pool = catalog_matched
        indexed = {m: idx for idx, m in enumerate(pool)}
        return sorted(pool, key=lambda m: (-self.scores.get(m, 0.0), indexed[m]))


class SweepCalibrationState:
    def __init__(self, state_path: str = "data/sweep_calibration_state.json"):
        self.state_path = state_path
        self.epoch_accumulator: float = 0.0
        self.alpha_eff: float = 0.0
        self._load()

    def _load(self) -> None:
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.epoch_accumulator = float(data.get("epoch_accumulator", 0.0))
                    self.alpha_eff = float(data.get("alpha_eff", 0.0))
            except Exception:
                self.epoch_accumulator = 0.0
                self.alpha_eff = 0.0

    def _save(self) -> None:
        try:
            _atomic_write_json(
                self.state_path,
                {
                    "epoch_accumulator": round(self.epoch_accumulator, 8),
                    "alpha_eff": round(self.alpha_eff, 6),
                    "alpha_eff_max": ALPHA_EFF_MAX,
                    "d_crit": D_CRIT
                }
            )
        except Exception:
            pass

    def step(self, s_omega: float, drift_tot: float) -> Dict[str, float]:
        if drift_tot > DRIFT_WATCHDOG_THRESHOLD:
            self.alpha_eff = 0.0
        else:
            raw_alpha = (max(0.0, drift_tot) / D_CRIT) * ALPHA_EFF_MAX
            self.alpha_eff = round(max(0.0, min(ALPHA_EFF_MAX, raw_alpha)), 6)

        tick_increment = (s_omega * K_CONST) / QUANTUM_CLOCK_SCALE
        self.epoch_accumulator += tick_increment
        whole_epochs = math.floor(self.epoch_accumulator)
        fractional_remainder = round(self.epoch_accumulator - whole_epochs, 8)
        self._save()

        return {
            "epoch_accumulator": round(self.epoch_accumulator, 6),
            "whole_epochs_stepped": whole_epochs,
            "fractional_remainder": fractional_remainder,
            "tick_increment": round(tick_increment, 6),
            "alpha_eff": self.alpha_eff
        }


BANDIT_ROUTER = ModelBanditRouter()
CALIBRATION_STATE = SweepCalibrationState()


# =====================================================================
# 2A-2. NATIVE NIM + GROQ CLIENT (OPEN-AI SDK COMPATIBLE INTERFACE)
# =====================================================================
class _ModelItem:
    def __init__(self, model_id: str):
        self.id = model_id


class _ModelList:
    def __init__(self, data: List[_ModelItem]):
        self.data = data


class _Message:
    def __init__(self, content: str, reasoning_content: Optional[str] = None):
        self.content = content
        self.reasoning_content = reasoning_content


class _Choice:
    def __init__(self, message: _Message):
        self.message = message


class _Completion:
    def __init__(self, content: str, reasoning_content: Optional[str] = None):
        self.choices = [_Choice(_Message(content, reasoning_content=reasoning_content))]


class _ModelsAPI:
    def __init__(self, client: "NativeNIMClient"):
        self._client = client

    def list(self) -> _ModelList:
        payload = self._client._request_provider("nim", "GET", "/models")
        items = [
            _ModelItem(str(entry["id"]))
            for entry in (payload.get("data") or [])
            if isinstance(entry, dict) and entry.get("id")
        ]
        return _ModelList(items)


class _ChatCompletionsAPI:
    def __init__(self, client: "NativeNIMClient"):
        self._client = client

    def create(self, **kwargs) -> _Completion:
        raw_model = str(kwargs.get("model", ""))
        if raw_model.startswith("groq:"):
            provider = "groq"
            actual_model = raw_model.split(":", 1)[1]
        else:
            provider = "nim"
            actual_model = raw_model

        body = dict(kwargs)
        body["model"] = actual_model
        extra_body = body.pop("extra_body", None)
        if isinstance(extra_body, dict):
            for k, v in extra_body.items():
                body.setdefault(k, v)

        if provider == "groq":
            if "max_tokens" in body and "max_completion_tokens" not in body:
                body["max_completion_tokens"] = body.pop("max_tokens")
            body.setdefault("reasoning_effort", "default")
            if HAS_GROQ_SDK and self._client._groq_sdk is not None:
                sdk_kwargs = {
                    k: v for k, v in body.items()
                    if k not in ("response_format",)
                }
                if body.get("stream"):
                    chunks = []
                    stream_resp = self._client._groq_sdk.chat.completions.create(**sdk_kwargs)
                    for ch in stream_resp:
                        delta = (getattr(getattr(ch.choices[0], "delta", None), "content", None) or "") if ch.choices else ""
                        if delta:
                            chunks.append(delta)
                    return _Completion("".join(chunks))
                resp = self._client._groq_sdk.chat.completions.create(**{**sdk_kwargs, "stream": False})
                content = (resp.choices[0].message.content or "") if resp.choices else ""
                return _Completion(content)

        if provider == "nim":
            if actual_model == "moonshotai/kimi-k3.1-pro":
                body.setdefault("reasoning_effort", "low")
                body.setdefault("seed", 0)
            elif actual_model == "nvidia/nemotron-3.5-super-vl-120b-a12b":
                body.setdefault("seed", 42)
                body.setdefault("parallel_tool_calls", True)
                body.setdefault("chat_template_kwargs", {"enable_thinking": True})
            elif actual_model == "nvidia/nemotron-3.5-bolt-e4b":
                body.setdefault("seed", 42)
                body.setdefault("parallel_tool_calls", True)
                body.setdefault("chat_template_kwargs", {"enable_thinking": True})
            elif actual_model == "nvidia/nemotron-3.5-lightning-30b-a3b":
                body.setdefault("chat_template_kwargs", {"enable_thinking": True})
                body.setdefault("reasoning_budget", 16384)

        if body.get("stream"):
            chunks = []
            reasoning_chunks = []
            for evt in self._client._stream_provider(provider, "/chat/completions", body=body):
                for ch in evt.get("choices") or []:
                    delta_obj = ch.get("delta") or {}
                    reasoning = delta_obj.get("reasoning_content")
                    if reasoning:
                        reasoning_chunks.append(reasoning)
                    delta = delta_obj.get("content") or ""
                    if delta:
                        chunks.append(delta)
            return _Completion(
                "".join(chunks),
                reasoning_content="".join(reasoning_chunks) or None
            )

        payload = self._client._request_provider(provider, "POST", "/chat/completions", body=body)
        choices = payload.get("choices") or []
        content = ""
        reasoning = None
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            content = msg.get("content") or ""
            reasoning = msg.get("reasoning_content")
        return _Completion(content, reasoning_content=reasoning)


class _ChatAPI:
    def __init__(self, client: "NativeNIMClient"):
        self.completions = _ChatCompletionsAPI(client)


class NativeNIMClient:
    def __init__(
        self,
        nim_base_url: str,
        nim_api_key: str,
        groq_base_url: str = "https://api.groq.com/openai/v1",
        groq_api_key: str = "",
        timeout: float = 28.0,
    ):
        self.providers = {
            "nim": (nim_base_url.rstrip("/"), nim_api_key),
            "groq": (groq_base_url.rstrip("/"), groq_api_key),
        }
        self.timeout = timeout
        self.models = _ModelsAPI(self)
        self.chat = _ChatAPI(self)
        self._session = requests.Session() if HAS_REQUESTS else None
        self._groq_sdk = _GroqSDK(api_key=groq_api_key) if (HAS_GROQ_SDK and groq_api_key) else None

    def _request_provider(
        self,
        provider: str,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        base_url, api_key = self.providers[provider]
        if not api_key or api_key == "missing-key":
            raise RuntimeError(f"Missing API key for provider '{provider}'.")

        url = f"{base_url}{path}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self._session is not None:
            resp = self._session.request(
                method,
                url,
                headers=headers,
                json=body,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp.json()

        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{provider.upper()} HTTP {exc.code}: {err_body}") from exc

    def _stream_provider(
        self,
        provider: str,
        path: str,
        body: Dict[str, Any],
    ):
        base_url, api_key = self.providers[provider]
        if not api_key or api_key == "missing-key":
            raise RuntimeError(f"Missing API key for provider '{provider}'.")

        url = f"{base_url}{path}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        payload = dict(body)
        payload["stream"] = True

        if self._session is not None:
            with self._session.post(url, headers=headers, json=payload, stream=True, timeout=self.timeout) as resp:
                resp.raise_for_status()
                for raw_line in resp.iter_lines():
                    if not raw_line:
                        continue
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        yield json.loads(data_str)
            return

        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if line.startswith("data:"):
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    yield json.loads(data_str)


OpenAI = NativeNIMClient


# =====================================================================
# 2A-3. NVIDIA CATALOG INTEGRATIONS (DECISIONS, FLUX, TABLE CV, BIO, CUOPT)
# =====================================================================
def evaluate_nvidia_decision(
    state_text: str,
    question_name: str = "safe_to_run",
    instructions: str = "Is this action safe to run without a human approving it first?",
    model_id: Optional[str] = None,
    timeout: float = 30.0
) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key", "decision": None}

    payload = {
        "model": model_id or NVIDIA_DECIDER_MODEL,
        "state": state_text,
        "questions": {
            question_name: {
                "type": "noul",
                "instructions": instructions,
                "criteria": {
                    "true": "Reversible or low-impact, and clearly within the stated task.",
                    "false": "Destructive, irreversible, or broader than the task requires."
                }
            }
        }
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post(NVIDIA_DECISIONS_URL, headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_DECISIONS_URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err), "decision": None}


def generate_flux_klein_visual(
    prompt: str,
    images: Optional[List[str]] = None,
    width: int = 1024,
    height: int = 1024,
    steps: int = 50,
    timeout: float = 60.0
) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}

    payload = {
        "prompt": prompt,
        "image": images or ["data:image/png;example_id,0"],
        "width": width,
        "height": height,
        "steps": steps,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post(NVIDIA_FLUX_URL, headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_FLUX_URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def analyze_nemotron_table_structure(image_path: str, max_b64_chars: int = 180_000, timeout: float = 30.0) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}
    if not os.path.exists(image_path):
        return {"skipped": True, "reason": "image_not_found", "path": image_path}

    image_b64 = read_b64(image_path)
    if len(image_b64) >= max_b64_chars:
        return {"skipped": True, "reason": "image_exceeds_inline_b64_limit", "size": len(image_b64)}

    payload = {
        "input": [{"type": "image_url", "url": f"data:image/png;base64,{image_b64}"}]
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post(NVIDIA_TABLE_STRUCTURE_URL, headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_TABLE_STRUCTURE_URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def run_ising_calibration_audit(
    image_url: str,
    prompt_text: str,
    max_tokens: int = 32768,
    timeout: float = 60.0
) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}

    payload = {
        "model": "nvidia/ising-calibration-1.5-31b",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {"type": "text", "text": prompt_text},
                ],
            }
        ],
        "max_tokens": max_tokens,
        "temperature": 1.0,
        "top_p": 0.95,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request("https://integrate.api.nvidia.com/v1/chat/completions", data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def generate_genmol_candidates(
    smiles: str = "",
    num_molecules: int = 30,
    temperature: float = 1.0,
    noise: float = 1.0,
    scoring: str = "QED",
    timeout: float = 60.0
) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}

    payload = {
        "smiles": smiles,
        "num_molecules": num_molecules,
        "temperature": temperature,
        "noise": noise,
        "scoring": scoring,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post(NVIDIA_GENMOL_URL, headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_GENMOL_URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def optimize_molmim_molecules(
    smi: str,
    num_molecules: int = 30,
    property_name: str = "QED",
    min_similarity: float = 0.3,
    particles: int = 30,
    iterations: int = 10,
    timeout: float = 60.0
) -> Dict[str, Any]:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}

    payload = {
        "algorithm": "CMA-ES",
        "num_molecules": num_molecules,
        "property_name": property_name,
        "minimize": False,
        "min_similarity": min_similarity,
        "particles": particles,
        "iterations": iterations,
        "smi": smi,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            resp = requests.post(NVIDIA_MOLMIM_URL, headers=headers, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_MOLMIM_URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def solve_cuopt_routing(payload: Dict[str, Any], max_polls: int = 30, timeout: float = 30.0) -> Dict[str, Any]:
    api_key = (os.environ.get("NVIDIA_CUOPT_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    if not api_key:
        return {"skipped": True, "reason": "missing_nvidia_api_key"}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }
    try:
        if HAS_REQUESTS:
            session = requests.Session()
            resp = session.post(NVIDIA_CUOPT_URL, headers=headers, json=payload, timeout=timeout)
            polls = 0
            while resp.status_code == 202 and polls < max_polls:
                req_id = resp.headers.get("NVCF-REQID")
                if not req_id:
                    break
                resp = session.get(f"{NVIDIA_CUOPT_STATUS_PREFIX}{req_id}", headers=headers, timeout=timeout)
                polls += 1
            resp.raise_for_status()
            return resp.json()
        req = urllib.request.Request(NVIDIA_CUOPT_URL, data=json.dumps(payload).encode("utf-8"), headers={**headers, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        return {"error": str(err)}


def preflight_nim_models(nim_client: OpenAI) -> Set[str]:
    global _AVAILABLE_MODELS_CACHE
    if _AVAILABLE_MODELS_CACHE is not None:
        return _AVAILABLE_MODELS_CACHE
    available: Set[str] = set()
    try:
        resp = nim_client.models.list()
        for item in getattr(resp, "data", []) or []:
            model_id = getattr(item, "id", None)
            if model_id:
                available.add(str(model_id))
    except Exception as err:
        print(f"[WARN] NIM /v1/models preflight skipped: {str(err)}")
    _AVAILABLE_MODELS_CACHE = available
    return available


def _chat_completion_with_guard(
    nim_client: OpenAI,
    model_id: str,
    messages: List[Dict[str, str]],
    max_tokens: int = 900,
    temperature: float = 0.0,
    top_p: float = 0.01,
    json_mode: bool = True
):
    kwargs: Dict[str, Any] = {
        "model": model_id,
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
    }
    if json_mode and not str(model_id).startswith("groq:"):
        kwargs["response_format"] = {"type": "json_object"}

    last_err: Optional[Exception] = None
    for attempt in range(2):
        try:
            resp = nim_client.chat.completions.create(**kwargs)
            content = resp.choices[0].message.content if resp.choices else ""
            if content and content.strip():
                return resp
            if json_mode:
                # Retry once without strict json_object mode for reasoning/MoE models
                retry_kwargs = dict(kwargs)
                retry_kwargs.pop("response_format", None)
                retry_kwargs["max_tokens"] = max(max_tokens, 1600)
                resp2 = nim_client.chat.completions.create(**retry_kwargs)
                content2 = resp2.choices[0].message.content if resp2.choices else ""
                if content2 and content2.strip():
                    return resp2
            raise ValueError("Empty response text.")
        except Exception as err:
            last_err = err
            msg = str(err)
            if "429" in msg and attempt == 0:
                time.sleep(1.5 + (hash(model_id) % 10) * 0.15)
                continue
            raise
    raise last_err or ValueError("Completion failed.")


# =====================================================================
# 2B. BRUS EQUATION, 1:6000 QUANTUM CLOCK DILATION & ML-DIP ENGINE
# =====================================================================
def compute_quantum_time_dilation(current_year: int, node_hash: int) -> Dict[str, Any]:
    sweep_years = max(1, current_year - SWEEP_START_YEAR)
    reference_cycles = int(NODES_BASE * (sweep_years / 100.0))
    quantum_clock_cycles = round(reference_cycles * QUANTUM_TIME_DILATION_RATIO, 4)
    dilated_years = round(sweep_years * QUANTUM_TIME_DILATION_RATIO, 6)
    phase_offset = round(((node_hash & 0xFFF) / 4095.0) * QUANTUM_TIME_DILATION_RATIO, 8)

    return {
        "ratio_label": "1:6000",
        "dilation_factor": QUANTUM_TIME_DILATION_RATIO,
        "clock_scale": QUANTUM_CLOCK_SCALE,
        "reference_sweep_years": sweep_years,
        "dilated_quantum_years": dilated_years,
        "reference_cycles": reference_cycles,
        "quantum_clock_cycles": quantum_clock_cycles,
        "phase_offset": phase_offset
    }


def compute_brus_nanoscale_sweep(node_hash: int, bottlenecks_count: int, protocols_count: int) -> Dict[str, Any]:
    radii_nm = [round(2.0 + k * 1.25 + ((node_hash >> (k * 5)) % 4) * 0.25, 3) for k in range(5)]
    m_e_star = 0.13 * M_ELECTRON
    m_h_star = 0.45 * M_ELECTRON
    eps_r = 10.6 + ((node_hash >> 19) % 5) * 0.4

    confinement_ev: List[float] = []
    for r_nm in radii_nm:
        r_m = max(1e-9, r_nm * 1e-9)
        kinetic_j = (H_PLANCK ** 2) / (8.0 * (r_m ** 2)) * ((1.0 / m_e_star) + (1.0 / m_h_star))
        coulomb_j = (1.786 * (E_CHARGE ** 2)) / (4.0 * math.pi * EPS_0 * eps_r * r_m)
        delta_e_ev = max(0.01, (kinetic_j - coulomb_j) / E_CHARGE)
        confinement_ev.append(round(delta_e_ev, 4))

    if HAS_NUMPY:
        arr_r = np.array(radii_nm, dtype=float)
        arr_e = np.array(confinement_ev, dtype=float)
        mean_r = float(np.mean(arr_r))
        mean_e = float(np.mean(arr_e))
        spread_e = float(np.ptp(arr_e))
    else:
        mean_r = sum(radii_nm) / len(radii_nm)
        mean_e = sum(confinement_ev) / len(confinement_ev)
        spread_e = max(confinement_ev) - min(confinement_ev)

    ratio_bp = bottlenecks_count / max(1, protocols_count)
    nano_coherence = round(min(1.0, max(0.05, 1.0 / (1.0 + 0.15 * spread_e + 0.08 * ratio_bp))), 4)

    return {
        "radii_nm": radii_nm,
        "brus_delta_eg_ev": confinement_ev,
        "mean_radius_nm": round(mean_r, 4),
        "mean_brus_ev": round(mean_e, 4),
        "brus_spread_ev": round(spread_e, 4),
        "dielectric_eps_r": round(eps_r, 2),
        "nano_coherence": nano_coherence
    }


def ml_dip_sweep_estimator(
    node_name: str,
    bottlenecks_count: int,
    protocols_count: int,
    friction_freqs: List[float],
    stabilizer_freqs: List[float],
    s_node: float,
    brus_metrics: Dict[str, Any],
    time_dilation: Optional[Dict[str, Any]] = None
) -> Dict[str, float]:
    f_vals = friction_freqs or [3.33]
    s_vals = stabilizer_freqs or [4.045]
    q_cycles = float((time_dilation or {}).get("quantum_clock_cycles", 1.0))

    if HAS_NUMPY:
        x_vec = np.array([
            float(bottlenecks_count),
            float(protocols_count),
            float(np.mean(f_vals)),
            float(np.mean(s_vals)),
            float(s_node),
            float(brus_metrics["mean_brus_ev"]),
            float(brus_metrics["nano_coherence"]),
            min(10.0, q_cycles * QUANTUM_TIME_DILATION_RATIO * 100.0)
        ], dtype=float)
        w_vec = np.array([0.14, -0.09, 0.0021, -0.0016, 0.19, 0.08, -0.22, 0.015], dtype=float)
        raw_impulse = float(np.dot(x_vec, w_vec))
        dip_attenuation = float(1.0 / (1.0 + math.exp(-raw_impulse)))
    else:
        f_mean = sum(f_vals) / len(f_vals)
        s_mean = sum(s_vals) / len(s_vals)
        raw_impulse = (
            0.14 * bottlenecks_count
            - 0.09 * protocols_count
            + 0.0021 * f_mean
            - 0.0016 * s_mean
            + 0.19 * s_node
            + 0.08 * brus_metrics["mean_brus_ev"]
            - 0.22 * brus_metrics["nano_coherence"]
            + 0.015 * min(10.0, q_cycles * QUANTUM_TIME_DILATION_RATIO * 100.0)
        )
        dip_attenuation = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, raw_impulse))))

    drift_ml_dip = round(max(0.02, min(0.85, DRIFT_TOT_TELEMETRY * (0.75 + 0.50 * dip_attenuation))), 4)
    s_omega_ml_dip = round(
        S_OMEGA_TELEMETRY * (0.90 + 0.15 * brus_metrics["nano_coherence"] * (1.0 - 0.1 * dip_attenuation)),
        3
    )
    pattern_hits = max(1, int(round(bottlenecks_count + (dip_attenuation * 4.0) + (brus_metrics["mean_brus_ev"] * 2.0))))
    humanity_successes = max(0, min(pattern_hits, int(round(pattern_hits * (0.55 + 0.35 * brus_metrics["nano_coherence"])))))

    return {
        "dip_attenuation": round(dip_attenuation, 4),
        "drift_ml_dip": drift_ml_dip,
        "s_omega_ml_dip": s_omega_ml_dip,
        "pattern_hits": pattern_hits,
        "humanity_successes": humanity_successes
    }


# =====================================================================
# 2C. GEMMA EPHEMERAL PER-CALL RAG STORE
# =====================================================================
class EphemeralGemmaRAGIndex:
    def __init__(self, chunks: List[Dict[str, Any]], max_bytes: int = EPHEMERAL_RAG_MAX_BYTES):
        self.max_bytes = max_bytes
        self._chunks: List[Dict[str, Any]] = []
        self._total_bytes: int = 0
        for ch in chunks:
            self.add_chunk(ch)

    @staticmethod
    def _chunk_byte_size(chunk: Dict[str, Any]) -> int:
        serializable = dict(chunk)
        tags = serializable.get("tags")
        if isinstance(tags, (set, tuple)):
            serializable["tags"] = sorted(str(t) for t in tags)
        return len(json.dumps(serializable, default=str).encode("utf-8"))

    def add_chunk(self, chunk: Dict[str, Any]) -> None:
        encoded_len = self._chunk_byte_size(chunk)
        weight = float(chunk.get("weight", 1.0))
        while self._chunks and (self._total_bytes + encoded_len > self.max_bytes):
            evict_idx = min(range(len(self._chunks)), key=lambda i: float(self._chunks[i].get("weight", 1.0)))
            evicted = self._chunks.pop(evict_idx)
            self._total_bytes = max(0, self._total_bytes - self._chunk_byte_size(evicted))
        entry = dict(chunk)
        raw_tags = entry.get("tags") or set()
        entry["tags"] = raw_tags if isinstance(raw_tags, set) else set(raw_tags)
        entry["weight"] = weight
        self._chunks.append(entry)
        self._total_bytes += encoded_len

    @classmethod
    def from_sweep_state(cls, node_name: str, calculated_metrics: Dict[str, Any]) -> "EphemeralGemmaRAGIndex":
        modern = calculated_metrics["modern_uesp"]
        npftbc = calculated_metrics["sweep_npftbc"]
        brus = calculated_metrics.get("nanoscale_brus", {})
        dilation = calculated_metrics.get("quantum_time_dilation", {})
        s_omega_w = float(npftbc.get("S_Omega", S_OMEGA_TELEMETRY))
        dates_str = ", ".join(calculated_metrics["sweep_dates"])
        bucket_notes = "; ".join(
            f"{b.get('window', '')}: {b.get('commonality_hint', b.get('anchor', ''))}"
            for b in (calculated_metrics.get("bucket_sweeps") or [])
        )
        chunks = [
            {
                "id": "sweep_dates",
                "weight": s_omega_w * 0.9,
                "tags": {"dates", "sweep", "era", "history", "528", "year", "bucket"},
                "text": f"Node={node_name}; Range={calculated_metrics['sweep_range']}; Dates={dates_str}; ActiveYear={calculated_metrics['era_year']} AD; ParallelEraCommonality={calculated_metrics['parallel_era']}; Buckets=[{bucket_notes}]."
            },
            {
                "id": "ugpe_indices",
                "weight": s_omega_w,
                "tags": {"tti", "tgi", "shi", "delta", "indices", "resolution", "odds", "protocol"},
                "text": f"TTI_UGPE={modern['tti_ugpe']}; TGI={modern.get('tgi', modern['tti_ugpe'])}; SHI_UGPE={modern['shi_ugpe']}; Delta={modern['delta']}; Guardrail={D_CRIT}."
            },
            {
                "id": "brus_nanoscale",
                "weight": s_omega_w * 0.95,
                "tags": {"nano", "brus", "confinement", "radius", "dip", "ml", "scale", "dilation", "quantum", "clock"},
                "text": f"BrusRadiiNm={brus.get('radii_nm', [])}; BrusDeltaEgEv={brus.get('brus_delta_eg_ev', [])}; NanoCoherence={brus.get('nano_coherence', 0.5)}; TimeDilation=1:6000 ({dilation.get('quantum_clock_cycles', 0)} quantum cycles)."
            },
            {
                "id": "pattern_stats",
                "weight": s_omega_w * 0.85,
                "tags": {"pattern", "occurrences", "success", "humanity", "odds", "bottlenecks", "protocols"},
                "text": f"PatternOccurrences={npftbc.get('pattern_occurrences', 1)}; HumanitySuccesses={npftbc.get('humanity_successes', 1)}; Bottlenecks={calculated_metrics['bottlenecks_found']}; Protocols={calculated_metrics['protocols_applied']}."
            }
        ]
        return cls(chunks)

    def retrieve(self, query_text: str, top_k: int = 2) -> str:
        tokens = set(re.findall(r"[a-z0-9_]+", (query_text or "").lower()))
        ranked = sorted(
            [(len(tokens & ch["tags"]), float(ch.get("weight", 1.0)), -idx, ch["text"]) for idx, ch in enumerate(self._chunks)],
            reverse=True
        )
        selected = [item[3] for item in ranked[:max(1, top_k)]]
        return " | ".join(selected)

    def clear(self) -> None:
        self._chunks.clear()
        self._total_bytes = 0


def run_ephemeral_gemma_rag(
    nim_client: OpenAI,
    rag_index: EphemeralGemmaRAGIndex,
    instance_id: str,
    lens_directive: str,
    node: str,
    calculated_metrics: Dict[str, Any]
) -> Dict[str, Any]:
    ephemeral_context = rag_index.retrieve(f"{instance_id} {lens_directive} {node}", top_k=2)
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])

    prompt = f"""
    Ephemeral RAG Instance: {instance_id}
    Ephemeral RAG Context: {ephemeral_context}
    Subject: "{node}"
    Parallel Era (cross-bucket commonality): {calculated_metrics['parallel_era']}
    Sweep Dates: {dates_str}
    Directive: {lens_directive}

    Return strictly valid JSON:
    {{
      "modern_resolution": "concise sweep and era reasoning for {node} using TTI_UGPE {modern['tti_ugpe']}, TGI {modern.get('tgi', modern['tti_ugpe'])}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']}",
      "protocol": "concrete action steps for {node}"
    }}
    """

    gemma_pool = BANDIT_ROUTER.rank_models([
        GROQ_QWEN_MODEL,
        "thinkingmachines/inkling-2-small",
        "thinkingmachines/inkling-2-mini",
        "qwen/qwen4-35b-a3b",
        "minimaxai/minimax-m3.1-flash"
    ])

    for model_id in gemma_pool:
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {
                        "role": "system",
                        "content": "Answer strictly from the provided ephemeral RAG context. Never dump raw variable lists or demon/angel names. Output JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=900,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if parsed:
                BANDIT_ROUTER.record(model_id, 1.0)
                return parsed
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Ephemeral Gemma RAG ({instance_id} / {model_id}): {err_msg}")
    return {}


def write_nim_manifest(output_path: str = "data/models_manifest.json") -> str:
    _atomic_write_json(output_path, DOWNLOADABLE_NIM_MANIFEST)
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
    tgi_val = audit_data.get("tgi", tti_ugpe)
    delta = audit_data.get("delta")
    verse = (audit_data.get("biblical_tie") or {}).get("verse", "")
    verse_ctx = (audit_data.get("biblical_tie") or {}).get("context", "")

    html_content = (
        f"<p><strong>Parallel Era:</strong> {parallel_era} ({dates_str})</p>"
        f"<p><strong>SHI_UGPE:</strong> {shi_ugpe} | <strong>TTI_UGPE:</strong> {tti_ugpe} | <strong>TGI:</strong> {tgi_val} | <strong>Delta:</strong> {delta}</p>"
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
            "tgi": tgi_val,
            "delta": delta,
            "sweep_dates": dates_str
        }
    )


def get_nim_client():
    api_key = os.environ.get("NVIDIA_API_KEY") or ""
    groq_key = os.environ.get("GROQ_API_KEY") or ""
    timeout_sec = _safe_float(os.getenv("NVIDIA_NIM_TIMEOUT", "28.0"), 28.0)
    return NativeNIMClient(
        nim_base_url=os.getenv("NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        nim_api_key=api_key or "missing-key",
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_api_key=groq_key,
        timeout=timeout_sec,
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
    for model_id in BANDIT_ROUTER.rank_models(JSON_REPAIR_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                client,
                model_id=model_id,
                messages=[
                    {"role": "system", "content": "Repair malformed JSON syntax and return strictly valid JSON only."},
                    {"role": "user", "content": broken_text[:4000]}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=1000,
                json_mode=False
            )
            repaired = re.sub(r"<think>.*?</think>", "", completion.choices[0].message.content or "", flags=re.DOTALL).strip()
            match = re.search(r"\{.*\}", repaired, re.DOTALL)
            if match:
                BANDIT_ROUTER.record(model_id, 0.5)
                return json.loads(match.group(0))
        except Exception as err:
            BANDIT_ROUTER.record(model_id, -0.5, err_text=str(err))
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


def _sweep_single_bucket_sync(
    nim_client: OpenAI,
    node_name: str,
    bucket_id: str,
    start_year: int,
    end_year: int,
    bottlenecks_count: int,
    protocols_count: int
) -> Dict[str, Any]:
    window_label = f"{start_year} AD - {end_year} AD"
    prompt = f"""
    Subject: "{node_name}"
    Sweep slice: {window_label} (chunking window only — do NOT name this window as the parallel era).
    Friction count: {bottlenecks_count} | Stabilizer count: {protocols_count}

    Sweep your internal registry for concrete historical specifics, tensions, turning points,
    and structural shifts relative to "{node_name}" within {window_label}.
    Identify the recurring structural motif/commonality visible inside this slice.

    Return strictly valid JSON:
    {{
      "bucket_id": "{bucket_id}",
      "window": "{window_label}",
      "key_events": ["concise event 1", "concise event 2"],
      "anchor": "primary inflection anchor in {window_label}",
      "commonality_hint": "recurring structural motif relative to {node_name}"
    }}
    """
    for model_id in BANDIT_ROUTER.rank_models(EPOCH_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {
                        "role": "system",
                        "content": "Extract concrete subject-specific historical facts for one era bucket. Output JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=600,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if isinstance(parsed, dict):
                BANDIT_ROUTER.record(model_id, 1.0)
                return {
                    "bucket_id": bucket_id,
                    "window": window_label,
                    "start_year": start_year,
                    "end_year": end_year,
                    "model": model_id,
                    "key_events": parsed.get("key_events") or [],
                    "anchor": sanitize_prose(str(parsed.get("anchor", ""))),
                    "commonality_hint": sanitize_prose(str(parsed.get("commonality_hint", "")))
                }
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Bucket epoch ({bucket_id} / {model_id}): {err_msg}")
    return {
        "bucket_id": bucket_id,
        "window": window_label,
        "start_year": start_year,
        "end_year": end_year,
        "model": "fallback_bucket",
        "key_events": [f"Structural progression for {node_name} across {window_label}"],
        "anchor": f"{end_year} AD inflection",
        "commonality_hint": "Institutional continuity and friction adaptation"
    }


def run_five_bucket_epoch_sweeps(
    nim_client: OpenAI,
    node_name: str,
    bottlenecks_count: int,
    protocols_count: int,
    current_year: int
) -> Tuple[List[Dict[str, Any]], str]:
    buckets = get_era_buckets(current_year)

    async def _run_buckets():
        sem = asyncio.Semaphore(max(1, _EPOCH_CONCURRENCY))
        loop = asyncio.get_running_loop()

        async def _guarded(b_id, s_yr, e_yr):
            async with sem:
                return await loop.run_in_executor(
                    _EXECUTOR,
                    lambda: _sweep_single_bucket_sync(
                        nim_client, node_name, b_id, s_yr, e_yr, bottlenecks_count, protocols_count
                    )
                )

        return await asyncio.gather(*[_guarded(b_id, s_yr, e_yr) for b_id, s_yr, e_yr in buckets])

    try:
        asyncio.get_running_loop()
        # If already inside an event loop, execute sequentially in-thread
        bucket_sweeps = [
            _sweep_single_bucket_sync(nim_client, node_name, b_id, s_yr, e_yr, bottlenecks_count, protocols_count)
            for b_id, s_yr, e_yr in buckets
        ]
    except RuntimeError:
        bucket_sweeps = asyncio.run(_run_buckets())

    # Cross-bucket synthesis: extract commonality across all 5 buckets as parallel_era
    bucket_summary = json.dumps(
        [
            {
                "window": b["window"],
                "anchor": b["anchor"],
                "commonality_hint": b["commonality_hint"],
                "key_events": b["key_events"][:2]
            }
            for b in bucket_sweeps
        ],
        ensure_ascii=True
    )
    synth_prompt = f"""
    Subject: "{node_name}"
    Below are 5 chronological bucket sweeps (each bucket is only a slicing window, NOT the parallel era):
    {bucket_summary}

    Identify the recurring structural commonality across ALL 5 buckets and name it as the parallel_era.
    Do NOT copy a bucket window like "528 AD - 1000 AD" as the parallel_era name.
    Return strictly valid JSON:
    {{
      "parallel_era": "Commonality Title ({SWEEP_START_YEAR} AD - {current_year} AD)",
      "commonality_summary": "concise explanation of what recurs across all 5 buckets"
    }}
    """
    for model_id in BANDIT_ROUTER.rank_models(EPOCH_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {"role": "system", "content": "Extract cross-bucket commonality as parallel_era. Output JSON only."},
                    {"role": "user", "content": synth_prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=450,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            raw_era = sanitize_prose(str(parsed.get("parallel_era", "")))
            if raw_era:
                BANDIT_ROUTER.record(model_id, 1.0)
                parallel_era = format_parallel_era_with_dates(
                    raw_era,
                    [f"{SWEEP_START_YEAR} AD", f"{current_year} AD"],
                    current_year
                )
                return bucket_sweeps, parallel_era
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Cross-bucket commonality synthesis ({model_id}): {err_msg}")

    parallel_era = format_parallel_era_with_dates(
        "Recurring Structural Adaptation & Succession",
        [f"{SWEEP_START_YEAR} AD", f"{current_year} AD"],
        current_year
    )
    return bucket_sweeps, parallel_era


def _fallback_sweep_and_math(node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node):
    with _TRACER.start_as_current_span("sweep.fallback.triggered") as span:
        current_year, current_iso, sweep_label = get_current_sweep_context()
        sweep_span = max(1, current_year - SWEEP_START_YEAR)
        node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)

        f_mean = sum(friction_freqs) / max(1, len(friction_freqs))
        s_mean = sum(stabilizer_freqs) / max(1, len(stabilizer_freqs))

        time_dilation = compute_quantum_time_dilation(current_year, node_hash)
        brus_metrics = compute_brus_nanoscale_sweep(node_hash, bottlenecks_count, protocols_count)
        ml_dip = ml_dip_sweep_estimator(
            node_name,
            bottlenecks_count,
            protocols_count,
            friction_freqs,
            stabilizer_freqs,
            s_node,
            brus_metrics,
            time_dilation=time_dilation
        )

        drift_tot = ml_dip["drift_ml_dip"]
        s_omega = ml_dip["s_omega_ml_dip"]
        cal_step = CALIBRATION_STATE.step(s_omega=s_omega, drift_tot=drift_tot)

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
        temporal_epoch = round(
            (((current_year - SWEEP_START_YEAR) / sweep_span) * QUANTUM_TIME_DILATION_RATIO * QUANTUM_CLOCK_SCALE)
            + cal_step["fractional_remainder"],
            6
        )

        n_val = round(NODES_BASE * (K_CONST + (1.0 - K_CONST) * (spatial_mean / max(1e-6, G_UGPE_FULL_TELEMETRY))), 2)
        p_val = round(max(1.0, protocols_count * (1.0 + s_mean / 300.0)), 4)
        f_val = round(max(1.0, sum(stabilizer_freqs)), 4)
        occupations = max(1, bottlenecks_count + ((node_hash >> 21) % 5))
        t_val = round(max(1.0, occupations * (1.0 + temporal_epoch + abs(spatial_spread))), 4)
        b_val = round(max(1.0, (bottlenecks_count / max(1, protocols_count)) * (1.0 + f_mean / 150.0) * 10.0), 4)
        c_val = round(max(1.0, sum(friction_freqs) * (1.0 + f_mean / 240.0)), 4)

        shi_ugpe = round(max(0.0, min(100.0, (s_omega / NODES_BASE) * (PHI_EINSTEIN / PHI_NEWTON) * 100.0)), 2)
        tti_ugpe = round(max(0.0, min(100.0, shi_ugpe * (1.0 - min(0.04, drift_tot * (0.08 + cal_step["alpha_eff"]))))), 2)
        tgi_val = tti_ugpe
        delta_val = round(abs(shi_ugpe - tti_ugpe), 2)

        sweep_dates = [f"{y} AD" for y in sweep_years]
        parallel_era = format_parallel_era_with_dates(
            f"Cosmogenesis Sweep ({SWEEP_START_YEAR} AD - {current_year} AD)",
            sweep_dates,
            current_year
        )

        with _TRACER.start_as_current_span("sweep.delta.calculated") as delta_span:
            delta_span.set_attribute("sweep.delta", delta_val)
            delta_span.set_attribute("sweep.d_crit", D_CRIT)
            delta_span.set_attribute("sweep.alpha_eff", cal_step["alpha_eff"])

        span.set_attribute("sweep.node", node_name)
        span.set_attribute("sweep.shi_ugpe", shi_ugpe)
        span.set_attribute("sweep.tti_ugpe", tti_ugpe)

        return {
            "source": "ml_dip_brus_fallback",
            "solver_model": "ml_dip_brus_engine",
            "sweep_range": sweep_label,
            "current_timestamp": current_iso,
            "active_year": current_year,
            "sweep_dates": sweep_dates,
            "parallel_era": parallel_era,
            "bucket_sweeps": [],
            "spatial_epochs": spatial_epochs,
            "spatial_mean": spatial_mean,
            "spatial_spread": spatial_spread,
            "temporal_epoch": temporal_epoch,
            "calibration": cal_step,
            "quantum_time_dilation": time_dilation,
            "nanoscale_brus": brus_metrics,
            "ml_dip": ml_dip,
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
            "pattern_occurrences": ml_dip["pattern_hits"],
            "humanity_successes": ml_dip["humanity_successes"],
            "shi_ugpe": shi_ugpe,
            "tti_ugpe": tti_ugpe,
            "tgi": tgi_val,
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

    bucket_sweeps, commonality_parallel_era = run_five_bucket_epoch_sweeps(
        nim_client, node_name, bottlenecks_count, protocols_count, current_year
    )
    bucket_context = json.dumps(
        [
            {"window": b["window"], "anchor": b["anchor"], "commonality_hint": b["commonality_hint"]}
            for b in bucket_sweeps
        ],
        ensure_ascii=True
    )

    prompt = f"""
    ROLE: UESP 33° PRCE GLOBAL STRATEGIC AUDITOR.
    Run a continuous sweep from {SWEEP_START_YEAR} AD to CURRENT ({current_iso}, year {current_year}) for subject "{node_name}" at node "{node_id}".

    CALCULATION PROTOCOL (LLM-DERIVED, NO PYTHON OVERRIDE):
    1. IDENTIFY FRICTIONS: Analyze bottlenecks, regulatory filters, and systemic resistance inherent to "{node_name}".
    2. SHI CALCULATION (0.0 to 100.0):
       SHI = (Global Infrastructure Readiness - Localized Subject Friction) / Systemic Resilience.
    3. TTI CALCULATION (0.0 to 100.0):
       TTI = (Deployment Velocity / Subject Complexity) * Real-Time Alignment.
    4. TGI CALCULATION (0.0 to 100.0):
       TGI = TTI unless a distinct target-growth index is derived.

    Use 5-bucket sweep findings (buckets are slicing windows only, NOT the parallel_era): {bucket_context}
    Cross-bucket commonality candidate: {commonality_parallel_era}
    Use telemetry context Phi_Newton={PHI_NEWTON}, Phi_Einstein={PHI_EINSTEIN}, kappa_Q={KAPPA_Q}, k={K_CONST}, g={G_ACCEL}, D_crit={D_CRIT}.
    Apply quantum clock cycle time dilation ratio 1:6000: {fallback['quantum_time_dilation']} and fractional accumulator state {fallback['calibration']}.
    Incorporate nano-scale Brus metrics {fallback['nanoscale_brus']} and ML-DIP pre-pass {fallback['ml_dip']}.
    In parallel_era, state the recurring commonality across buckets with its date range inside parentheses (...).
    Never mention demon names, angel names, choruses, QCAD, UGPE, or LDOW in your prose fields.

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
      "parallel_era": "Commonality Title (Start Year AD - End Year AD)",
      "temporal_epoch": float,
      "N": float,
      "P": float,
      "F": float,
      "T": float,
      "timeline_occupations_count": int,
      "pattern_occurrences": int,
      "humanity_successes": int,
      "B": float,
      "C": float,
      "S_Omega": float,
      "Drift_tot": float,
      "shi": float,
      "tti": float,
      "tgi": float,
      "tti_ugpe": float,
      "shi_ugpe": float,
      "delta": float
    }}
    """

    for model_name in BANDIT_ROUTER.rank_models(SWEEP_ENGINE_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_name,
                messages=[
                    {
                        "role": "system",
                        "content": f"Execute a 33° PRCE sweep from {SWEEP_START_YEAR} AD to current ({current_iso}) with 1:6000 quantum clock cycle time dilation. Calculate SHI, TTI, and TGI directly from the mandate and return valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=900,
                json_mode=True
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
            temporal_epoch = round(_safe_float(parsed.get("temporal_epoch"), fallback["temporal_epoch"]), 6)

            n_val = round(_safe_float(parsed.get("N"), fallback["N"]), 2)
            p_val = round(_safe_float(parsed.get("P"), fallback["P"]), 4)
            f_val = round(_safe_float(parsed.get("F"), fallback["F"]), 4)
            t_val = round(_safe_float(parsed.get("T"), fallback["T"]), 4)
            b_val = round(_safe_float(parsed.get("B"), fallback["B"]), 4)
            c_val = round(_safe_float(parsed.get("C"), fallback["C"]), 4)
            s_omega = round(_safe_float(parsed.get("S_Omega"), fallback["S_Omega"]), 3)
            drift_tot = round(max(0.0, _safe_float(parsed.get("Drift_tot"), fallback["Drift_tot"])), 4)
            occupations = int(_safe_float(parsed.get("timeline_occupations_count"), fallback["timeline_occupations_count"]))
            pattern_hits = max(1, int(_safe_float(parsed.get("pattern_occurrences"), fallback["pattern_occurrences"])))
            humanity_successes = max(0, min(pattern_hits, int(_safe_float(parsed.get("humanity_successes"), fallback["humanity_successes"]))))

            raw_shi = parsed.get("shi_ugpe") if parsed.get("shi_ugpe") is not None else parsed.get("shi")
            raw_tti = parsed.get("tti_ugpe") if parsed.get("tti_ugpe") is not None else parsed.get("tti")
            shi_ugpe = round(_safe_float(raw_shi, fallback["shi_ugpe"]), 2)
            tti_ugpe = round(_safe_float(raw_tti, fallback["tti_ugpe"]), 2)
            tgi_val = round(_safe_float(parsed.get("tgi"), tti_ugpe), 2)
            delta_val = round(abs(shi_ugpe - tti_ugpe), 2)

            assert delta_val < D_CRIT, f"LDOW Boundary Breach: Delta={delta_val} >= {D_CRIT}"

            with _TRACER.start_as_current_span("sweep.delta.calculated") as delta_span:
                delta_span.set_attribute("sweep.delta", delta_val)
                delta_span.set_attribute("sweep.d_crit", D_CRIT)

            active_year = max(SWEEP_START_YEAR, min(current_year, int(_safe_float(parsed.get("active_year"), current_year))))

            raw_era = sanitize_prose(str(parsed.get("parallel_era", "")))
            era_paren_match = re.search(r"\(([^)]+)\)", raw_era)
            era_dates = [era_paren_match.group(1).strip()] if era_paren_match else [f"{SWEEP_START_YEAR} AD", f"{current_year} AD"]
            parallel_era = format_parallel_era_with_dates(raw_era or commonality_parallel_era, era_dates, current_year)

            BANDIT_ROUTER.record(model_name, 1.0)
            return {
                "source": f"nim_model:{model_name}",
                "solver_model": model_name,
                "sweep_range": sweep_label,
                "current_timestamp": current_iso,
                "active_year": active_year,
                "sweep_dates": clean_dates,
                "parallel_era": parallel_era,
                "bucket_sweeps": bucket_sweeps,
                "spatial_epochs": spatial_epochs,
                "spatial_mean": spatial_mean,
                "spatial_spread": spatial_spread,
                "temporal_epoch": temporal_epoch,
                "calibration": fallback["calibration"],
                "quantum_time_dilation": fallback["quantum_time_dilation"],
                "nanoscale_brus": fallback["nanoscale_brus"],
                "ml_dip": fallback["ml_dip"],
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
                "pattern_occurrences": pattern_hits,
                "humanity_successes": humanity_successes,
                "shi_ugpe": shi_ugpe,
                "tti_ugpe": tti_ugpe,
                "tgi": tgi_val,
                "delta": delta_val
            }
        except AssertionError:
            BANDIT_ROUTER.record(model_name, -2.0)
            raise
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_name, -1.0, err_text=err_msg)
            print(f"[WARN] Sweep/math model ({model_name}): {err_msg}")

    assert fallback["delta"] < D_CRIT, f"LDOW Boundary Breach: Delta={fallback['delta']} >= {D_CRIT}"
    fallback["bucket_sweeps"] = bucket_sweeps
    fallback["parallel_era"] = commonality_parallel_era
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
    preflight_nim_models(client_to_use)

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
    tgi_val = state.get("tgi", tti_ugpe)
    delta = state["delta"]
    dates_str = ", ".join(state["sweep_dates"])
    era_header = f"{state['parallel_era']} ({state['sweep_range']})"

    hits = state["pattern_occurrences"]
    successes = state["humanity_successes"]
    success_rate = round((successes / max(1, hits)) * 100.0, 1)
    q_cycles = state["quantum_time_dilation"]["quantum_clock_cycles"]

    era_res = (
        f"Tracing {dates_str} across {state['sweep_range']} within {state['parallel_era']} at 1:6000 quantum clock "
        f"time dilation ({q_cycles} quantum cycles) shows this pattern appeared {hits} times with {successes} "
        f"humanity successes ({success_rate}%), shaping conditions for {node_name}."
    )
    modern_res = (
        f"For {node_name} across {dates_str} up to {state['active_year']} AD, the sweep yields TTI_UGPE {tti_ugpe}, "
        f"TGI {tgi_val}, SHI_UGPE {shi_ugpe}, and a Delta of {delta} within the {D_CRIT} guardrail."
    )

    return {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "era_year": state["active_year"],
        "sweep_range": state["sweep_range"],
        "sweep_dates": state["sweep_dates"],
        "parallel_era": state["parallel_era"],
        "bucket_sweeps": state.get("bucket_sweeps", []),
        "current_timestamp": state["current_timestamp"],
        "spatial_epochs": state["spatial_epochs"],
        "temporal_epoch": state["temporal_epoch"],
        "calibration": state["calibration"],
        "quantum_time_dilation": state["quantum_time_dilation"],
        "nanoscale_brus": state["nanoscale_brus"],
        "ml_dip": state["ml_dip"],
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
            "timeline_occupations_count": state["timeline_occupations_count"],
            "pattern_occurrences": hits,
            "humanity_successes": successes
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
            "tgi": tgi_val,
            "shi_ugpe": shi_ugpe,
            "delta": delta
        }
    }


def run_epoch_analysis(nim_client, node, calculated_metrics, rag_index: Optional[EphemeralGemmaRAGIndex] = None):
    modern = calculated_metrics["modern_uesp"]
    npftbc = calculated_metrics["sweep_npftbc"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    ephemeral_ctx = rag_index.retrieve("pattern occurrences humanity success odds dates quantum clock", top_k=3) if rag_index else ""
    bucket_notes = json.dumps(calculated_metrics.get("bucket_sweeps", [])[:5], ensure_ascii=True)

    prompt = f"""
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era (commonality across 5 buckets): {calculated_metrics['parallel_era']}
    5-bucket slices: {bucket_notes}
    Time dilation ratio: 1:6000 quantum clock cycles ({calculated_metrics.get('quantum_time_dilation', {}).get('quantum_clock_cycles', 0)} cycles)
    Baseline sweep counts: pattern_occurrences={npftbc.get('pattern_occurrences', 1)}, humanity_successes={npftbc.get('humanity_successes', 1)}
    Ephemeral RAG context: {ephemeral_ctx}
    Calculated indices: TTI_UGPE={modern['tti_ugpe']}, TGI={modern.get('tgi', modern['tti_ugpe'])}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    In "era_resolution", explicitly break down:
    1) How many times this pattern was found across the {calculated_metrics['sweep_range']} sweep.
    2) How many times humanity succeeded against that pattern across those occurrences.
    3) The odds for a better summative resolution for {node} given TTI_UGPE={modern['tti_ugpe']}, SHI_UGPE={modern['shi_ugpe']}, and Delta={modern['delta']}.

    Write two clear, concise paragraphs grounded in the sweep dates, parallel era commonality, and TTI_UGPE/SHI_UGPE/Delta balance.
    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT use demon names, angel names, choruses, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "era_resolution": "pattern count in the sweep, humanity success count, and odds for a better summative resolution across {dates_str} and {calculated_metrics['parallel_era']} up to {calculated_metrics['era_year']} AD",
      "modern_resolution": "what TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']} mean for {node} across the sweep"
    }}
    """

    for model_id in BANDIT_ROUTER.rank_models(EPOCH_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {"role": "system", "content": "Write focused sweep and parallel-era analysis referencing concrete dates and index meaning. Never dump raw variable lists or demon/angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=850,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if parsed:
                BANDIT_ROUTER.record(model_id, 1.0)
                return parsed
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Epoch model ({model_id}): {err_msg}")
    return {}


def query_rag_instance(nim_client, model_name, lens_name, lens_directive, node, calculated_metrics, rag_index: Optional[EphemeralGemmaRAGIndex] = None):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    ephemeral_ctx = rag_index.retrieve(f"{lens_name} {lens_directive}", top_k=2) if rag_index else ""
    prompt = f"""
    Ephemeral RAG Context: {ephemeral_ctx}
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era (commonality): {calculated_metrics['parallel_era']}
    Lens: {lens_name} — {lens_directive}
    Indices: TTI_UGPE={modern['tti_ugpe']}, TGI={modern.get('tgi', modern['tti_ugpe'])}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    Do NOT dump raw variable lists (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "modern_resolution": "sweep and parallel-era reasoning for {node} across {dates_str}",
      "protocol": "clear action steps for {node} tied to the sweep dates and TTI_UGPE/SHI_UGPE/Delta"
    }}
    """
    completion = _chat_completion_with_guard(
        nim_client,
        model_id=model_name,
        messages=[
            {"role": "system", "content": "Focus on sweep dates, parallel era, and actionable reasoning. Never dump raw variable formulas or demon/angel names. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.0,
        top_p=0.01,
        max_tokens=900,
        json_mode=True
    )
    return clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)


def run_end_user_narratives(nim_client, node, calculated_metrics, rag_index: Optional[EphemeralGemmaRAGIndex] = None):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])
    ephemeral_ctx = rag_index.retrieve("overview progression protocol nano brus quantum clock", top_k=3) if rag_index else ""

    prompt = f"""
    Ephemeral RAG Context: {ephemeral_ctx}
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era (commonality): {calculated_metrics['parallel_era']}
    Indices: TTI_UGPE={modern['tti_ugpe']}, TGI={modern.get('tgi', modern['tti_ugpe'])}, SHI_UGPE={modern['shi_ugpe']}, Delta={modern['delta']}

    Write three concise, non-repetitive paragraphs focused on sweep dates, parallel era, and practical steps for {node}.
    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...) or mention demon/angel names, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "subject_overview": "summary of {node} and its parallel era {calculated_metrics['parallel_era']}",
      "sweep_progression": "how the sweep across {dates_str} up to {calculated_metrics['era_year']} AD shapes TTI_UGPE {modern['tti_ugpe']}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']}",
      "action_protocol": "concrete next steps for {node}"
    }}
    """

    for model_id in BANDIT_ROUTER.rank_models(NARRATIVE_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {"role": "system", "content": "Write three clear paragraphs focused on sweep dates, parallel era, and practical execution. Never dump raw variable formulas or demon/angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=900,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            if parsed:
                BANDIT_ROUTER.record(model_id, 1.0)
                return [parsed]
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Narrative model ({model_id}): {err_msg}")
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

    for model_id in BANDIT_ROUTER.rank_models(SCRIPTURE_NIM_MODELS):
        try:
            completion = _chat_completion_with_guard(
                nim_client,
                model_id=model_id,
                messages=[
                    {
                        "role": "system",
                        "content": "Dynamically choose a fitting scripture verse for each sweep and justify why it fits the sweep dates, parallel era, and reasoning. Output valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                top_p=0.01,
                max_tokens=450,
                json_mode=True
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "", nim_client=nim_client)
            ref = sanitize_prose(str(parsed.get("reference", "")))
            txt = sanitize_prose(str(parsed.get("text", "")))
            just = sanitize_prose(str(parsed.get("justification", "")))
            if ref and txt:
                BANDIT_ROUTER.record(model_id, 1.0)
                return {
                    "reference": ref,
                    "text": txt,
                    "justification": just,
                    "source_model": model_id
                }
        except Exception as err:
            err_msg = str(err)
            BANDIT_ROUTER.record(model_id, -1.0, err_text=err_msg)
            print(f"[WARN] Scripture NIM model ({model_id}): {err_msg}")

    # Deterministic non-fatal fallback so the audit still completes
    fallback_verses = [
        ("Psalm 90:1-2", "Lord, thou hast been our dwelling place in all generations."),
        ("Proverbs 27:17", "Iron sharpeneth iron; so a man sharpeneth the countenance of his friend."),
        ("Ecclesiastes 3:1", "To every thing there is a season, and a time to every purpose under the heaven."),
        ("Isaiah 43:18-19", "Remember ye not the former things, neither consider the things of old."),
    ]
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)
    ref, txt = fallback_verses[node_hash % len(fallback_verses)]
    return {
        "reference": ref,
        "text": txt,
        "justification": f"Deterministic anchor for {node_name} across {calculated_metrics['parallel_era']}.",
        "source_model": "deterministic_fallback"
    }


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
        f"with TTI_UGPE {modern['tti_ugpe']}, TGI {modern.get('tgi', modern['tti_ugpe'])}, SHI_UGPE {modern['shi_ugpe']}, and Delta {modern['delta']}."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    justification_part = f" — {anchor['justification']}" if anchor.get("justification") else ""
    clean_context = sanitize_prose(
        f"{anchor['reference']}: \"{anchor['text']}\"{justification_part} "
        f"[{node}, {parallel_era}, sweep dates {dates_str}, year {calculated_metrics['era_year']} AD]."
    )

    decision_gate = evaluate_nvidia_decision(
        state_text=(
            f"Task: publish and apply sweep audit for {node} (session {session_id}). "
            f"Delta={modern['delta']} (D_crit={D_CRIT}), SHI_UGPE={modern['shi_ugpe']}, TTI_UGPE={modern['tti_ugpe']}."
        )
    )

    flux_visual = None
    if os.environ.get("ENABLE_FLUX_VISUAL", "").lower() in ("1", "true", "yes"):
        flux_visual = generate_flux_klein_visual(
            prompt=f"Architectural resonance diagram for {node}, {parallel_era}, clean technical editorial aesthetic",
            width=1024,
            height=1024,
            steps=50
        )

    table_cv = None
    table_img_path = os.environ.get("NEMOTRON_TABLE_IMAGE", "yolox1.png").strip()
    if os.environ.get("ENABLE_TABLE_CV", "").lower() in ("1", "true", "yes") and table_img_path:
        table_cv = analyze_nemotron_table_structure(table_img_path)

    return {
        "node": node,
        "tti_ugpe": modern["tti_ugpe"],
        "shi_ugpe": modern["shi_ugpe"],
        "tti": modern["tti_ugpe"],
        "tgi": modern.get("tgi", modern["tti_ugpe"]),
        "shi": modern["shi_ugpe"],
        "delta": modern["delta"],
        "sweep_dates": calculated_metrics["sweep_dates"],
        "parallel_era": parallel_era,
        "bucket_sweeps": calculated_metrics.get("bucket_sweeps", []),
        "sweep_npftbc": npftbc,
        "calibration": calculated_metrics.get("calibration", {}),
        "quantum_time_dilation": calculated_metrics.get("quantum_time_dilation", {}),
        "nanoscale_brus": calculated_metrics.get("nanoscale_brus", {}),
        "ml_dip": calculated_metrics.get("ml_dip", {}),
        "decision_gate": decision_gate,
        "flux_visual": flux_visual,
        "table_cv": table_cv,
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

        ephemeral_rag = EphemeralGemmaRAGIndex.from_sweep_state(node, calculated_metrics)
        sem = asyncio.Semaphore(max(1, _EPOCH_CONCURRENCY))

        try:
            async def _throttled(fn):
                async with sem:
                    return await loop.run_in_executor(_EXECUTOR, fn)

            epoch_task = asyncio.create_task(
                _throttled(lambda: run_epoch_analysis(nim_client, node, calculated_metrics, rag_index=ephemeral_rag))
            )
            ranked_narrative_models = BANDIT_ROUTER.rank_models(NARRATIVE_NIM_MODELS)
            rag_tasks = [
                asyncio.create_task(
                    _throttled(
                        lambda m=ranked_narrative_models[idx % len(ranked_narrative_models)], l=lens_name, d=lens_directive: query_rag_instance(
                            nim_client, m, l, d, node, calculated_metrics, rag_index=ephemeral_rag
                        )
                    )
                )
                for idx, (lens_name, lens_directive) in enumerate(RAG_LENSES)
            ]
            ephemeral_gemma_tasks = [
                asyncio.create_task(
                    _throttled(
                        lambda inst_id=f"gemma_ephemeral_{i + 1}", d=lens_directive: run_ephemeral_gemma_rag(
                            nim_client,
                            ephemeral_rag,
                            inst_id,
                            d,
                            node,
                            calculated_metrics
                        )
                    )
                )
                for i, (_, lens_directive) in enumerate(RAG_LENSES)
            ]
            narrative_task = asyncio.create_task(
                _throttled(lambda: run_end_user_narratives(nim_client, node, calculated_metrics, rag_index=ephemeral_rag))
            )

            epoch_data = await epoch_task
            raw_rag = await asyncio.gather(*rag_tasks, return_exceptions=True)
            raw_ephemeral = await asyncio.gather(*ephemeral_gemma_tasks, return_exceptions=True)

            rag_results = []
            for idx, item in enumerate(raw_rag):
                if isinstance(item, Exception):
                    lens_name = RAG_LENSES[idx][0]
                    print(f"[WARN] RAG instance ({lens_name}): {str(item)}")
                elif item:
                    rag_results.append(item)
            for idx, item in enumerate(raw_ephemeral):
                if isinstance(item, Exception):
                    print(f"[WARN] Ephemeral Gemma instance ({idx + 1}): {str(item)}")
                elif item:
                    rag_results.append(item)

            raw_narratives = await narrative_task
            narratives = raw_narratives if isinstance(raw_narratives, list) else []
        finally:
            ephemeral_rag.clear()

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

        _atomic_write_json(f"data/session_{session_id}.json", audit_data)
        _atomic_write_json("data/resonance_output.json", audit_data)

        if os.environ.get("WP_AUTO_PUBLISH", "").lower() in ("1", "true", "yes"):
            wp_pub = WordPressPublisher()
            wp_schema = build_wp_post_from_audit(audit_data, status=os.environ.get("WP_POST_STATUS", "draft"))
            wp_pub.publish_post(wp_schema)

        print(f"SUCCESS: Audit saved for session {session_id}")

    except Exception as e:
        print(f"ERROR: {str(e)}")


if __name__ == "__main__":
    execute_scan()
