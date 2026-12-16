import os
import json
import re
import math
import asyncio
import datetime
import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI

# Safe NumPy import with pure Python fallback
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

NODES_BASE = 144_000
SWEEP_START_YEAR = 528


def get_current_sweep_context():
    now = datetime.datetime.now()
    current_year = now.year
    current_iso = now.strftime("%Y-%m-%d %H:%M:%S")
    return current_year, current_iso, f"Sweep {SWEEP_START_YEAR} AD - {current_year} AD"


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
# 2. NIM MODEL POOLS
# =====================================================================
SWEEP_ENGINE_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct"
]

EPOCH_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3-super-120b-a12b"
]

NARRATIVE_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "qwen/qwen2.5-coder-32b-instruct",
    "meta/llama-3.3-70b-instruct",
    "mistralai/mixtral-8x22b-instruct-v0.1"
]

SCRIPTURE_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "qwen/qwen4-35b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct"
]

RAG_LENSES = [
    ("sweep_dates_rag", "Trace concrete dates and turning points along the 528 AD to current sweep for the subject and explain what each date shift means."),
    ("parallel_era_rag", "Identify the parallel era and historical progression from 528 AD to current and connect it to the subject's current state."),
    ("execution_steps_rag", "Provide concrete, actionable steps for the subject based on the 528 AD to current sweep and calculated TTI, SHI, and Delta.")
]

_RESPONSE_CACHE = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=8)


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


def clean_and_parse_json(raw_text):
    if not raw_text:
        raise ValueError("Empty response text.")
    text = re.sub(r"<think>.*?</think>", "", raw_text.strip(), flags=re.DOTALL)
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if code_block_match:
        json_str = code_block_match.group(1)
    else:
        bracket_match = re.search(r"\{.*\}", text, re.DOTALL)
        if not bracket_match:
            raise ValueError("No valid JSON structure found.")
        json_str = bracket_match.group(0)
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([\]}])", r"\1", json_str)
        return json.loads(cleaned)


def sanitize_prose(text):
    """
    Cleans internal labels and removes raw variable-dump clutter (like N=144000, P=12, F=..., T=..., B=..., C=...)
    while keeping dates, years, parallel era names, and clear reasoning intact.
    """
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


def _fallback_sweep_and_math(node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node):
    current_year, current_iso, sweep_label = get_current_sweep_context()
    sweep_span = max(1, current_year - SWEEP_START_YEAR)
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)

    f_mean = sum(friction_freqs) / max(1, len(friction_freqs))
    s_mean = sum(stabilizer_freqs) / max(1, len(stabilizer_freqs))

    # Generate valid sweep years strictly within [528, current_year]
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

    spatial_epochs = [
        round(0.25 + (0.65 * math.sin((k * 1.17) + (((node_hash >> (k * 13)) & 0xFFFF) / 65535.0) * math.pi + s_node * 0.4) ** 2), 4)
        for k in range(1, 6)
    ]
    spatial_mean = round(sum(spatial_epochs) / 5.0, 4)
    spatial_spread = round(max(spatial_epochs) - min(spatial_epochs), 4)
    temporal_epoch = round(min(0.99, max(0.10, (current_year - SWEEP_START_YEAR) / sweep_span)), 4)

    n_val = round(NODES_BASE * (0.75 + 0.25 * spatial_mean), 2)
    p_val = round(max(1.0, protocols_count * (1.0 + s_mean / 300.0)), 4)
    f_val = round(max(1.0, sum(stabilizer_freqs)), 4)
    occupations = max(1, bottlenecks_count + ((node_hash >> 21) % 5))
    t_val = round(max(1.0, occupations * (1.0 + temporal_epoch + spatial_spread)), 4)
    b_val = round(max(1.0, (bottlenecks_count / max(1, protocols_count)) * (1.0 + f_mean / 150.0) * 10.0), 4)
    c_val = round(max(1.0, sum(friction_freqs) * (1.0 + f_mean / 240.0)), 4)

    n_norm = n_val / float(NODES_BASE)
    raw_shi = ((n_norm * p_val) / (b_val * c_val)) * (f_val / t_val)
    shi_val = round(max(10.0, min(99.98, 12.0 + 87.98 * (raw_shi / (1.0 + raw_shi)))), 2)

    tti_val = round(
        max(14.0, min(99.94, 24.0 + (26.0 * spatial_mean) + (28.0 * temporal_epoch) + (12.0 * (1.0 - spatial_spread)))),
        2
    )
    delta_val = round(abs(shi_val - tti_val), 2)

    return {
        "source": "deterministic_fallback",
        "solver_model": "deterministic_fallback",
        "sweep_range": sweep_label,
        "current_timestamp": current_iso,
        "active_year": current_year,
        "sweep_dates": [f"{y} AD" for y in sweep_years],
        "parallel_era": f"Historical Transition ({SWEEP_START_YEAR} AD - {current_year} AD)",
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
        "timeline_occupations_count": occupations,
        "shi": shi_val,
        "tti": tti_val,
        "delta": delta_val,
        "raw_shi": round(raw_shi, 6)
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
    """
    Runs a dynamic sweep from 528 AD to current, letting NIM models compute the math
    and identify sweep dates and parallel era context.
    """
    current_year, current_iso, sweep_label = get_current_sweep_context()
    fallback = _fallback_sweep_and_math(
        node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node
    )

    prompt = f"""
    Run a continuous sweep from {SWEEP_START_YEAR} AD to CURRENT ({current_iso}, year {current_year}) for subject "{node_name}" at node "{node_id}".
    Never use demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Focus on actual sweep dates/years within {SWEEP_START_YEAR}..{current_year}, the parallel era, and clean reasoning.

    Inputs:
    - bottlenecks_count: {bottlenecks_count}
    - protocols_count: {protocols_count}
    - friction_weights: {friction_freqs}
    - stabilizer_weights: {stabilizer_freqs}
    - node_variance: {round(s_node, 4)}

    Return strictly valid JSON:
    {{
      "active_year": int between {SWEEP_START_YEAR} and {current_year},
      "sweep_dates": ["528 AD", "year AD", "year AD", "year AD", "{current_year} AD"],
      "parallel_era": "concise historical/parallel era title across {SWEEP_START_YEAR} AD - {current_year} AD",
      "spatial_epochs": [float, float, float, float, float],
      "temporal_epoch": float,
      "N": float anchored near {NODES_BASE},
      "P": float,
      "F": float,
      "T": float,
      "timeline_occupations_count": int,
      "B": float,
      "C": float,
      "tti": float in [14.0, 99.94],
      "shi": float in [10.0, 99.98] derived from ((N / {NODES_BASE}) * P / (B * C)) * (F / T),
      "delta": float equal to |shi - tti|
    }}
    """

    for model_name in SWEEP_ENGINE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "system",
                        "content": f"Execute a dynamic sweep from {SWEEP_START_YEAR} AD to current ({current_iso}). Provide realistic sweep dates within {SWEEP_START_YEAR}..{current_year}, a parallel era name, and calculated values in valid JSON only. Never use demon or angel names."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.35,
                max_tokens=800
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")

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

            raw_spatial = parsed.get("spatial_epochs")
            if isinstance(raw_spatial, list) and len(raw_spatial) == 5:
                spatial_epochs = [round(float(x), 4) for x in raw_spatial]
            else:
                spatial_epochs = fallback["spatial_epochs"]

            spatial_mean = round(sum(spatial_epochs) / 5.0, 4)
            spatial_spread = round(max(spatial_epochs) - min(spatial_epochs), 4)
            temporal_epoch = round(float(parsed.get("temporal_epoch", fallback["temporal_epoch"])), 4)

            n_val = round(max(1.0, float(parsed.get("N", fallback["N"]))), 2)
            p_val = round(max(0.01, float(parsed.get("P", fallback["P"]))), 4)
            f_val = round(max(0.01, float(parsed.get("F", fallback["F"]))), 4)
            t_val = round(max(0.01, float(parsed.get("T", fallback["T"]))), 4)
            b_val = round(max(0.01, float(parsed.get("B", fallback["B"]))), 4)
            c_val = round(max(0.01, float(parsed.get("C", fallback["C"]))), 4)
            occupations = int(parsed.get("timeline_occupations_count", fallback["timeline_occupations_count"]))

            n_norm = n_val / float(NODES_BASE)
            raw_shi = ((n_norm * p_val) / (b_val * c_val)) * (f_val / t_val)

            shi_val = round(max(10.0, min(99.98, float(parsed["shi"]))), 2) if parsed.get("shi") is not None else fallback["shi"]
            tti_val = round(max(14.0, min(99.94, float(parsed["tti"]))), 2) if parsed.get("tti") is not None else fallback["tti"]
            delta_val = round(abs(shi_val - tti_val), 2)
            active_year = max(SWEEP_START_YEAR, min(current_year, int(parsed.get("active_year", current_year))))
            parallel_era = sanitize_prose(str(parsed.get("parallel_era", ""))) or fallback["parallel_era"]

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
                "timeline_occupations_count": occupations,
                "shi": shi_val,
                "tti": tti_val,
                "delta": delta_val,
                "raw_shi": round(raw_shi, 6)
            }
        except Exception as err:
            print(f"[WARN] Sweep/math model ({model_name}): {str(err)}")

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

    shi = state["shi"]
    tti = state["tti"]
    delta = state["delta"]
    dates_str = ", ".join(state["sweep_dates"])
    era_header = f"{state['parallel_era']} ({state['sweep_range']})"

    era_res = (
        f"Tracing {dates_str} across {state['sweep_range']} within {state['parallel_era']} shows how structural "
        f"shifts up to {state['active_year']} AD shaped conditions for {node_name}."
    )
    modern_res = (
        f"For {node_name} across {dates_str} up to {state['active_year']} AD, the sweep yields TTI {tti}, "
        f"SHI {shi}, and a Delta of {delta}, reflecting how shifts across the period carry into current execution."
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
            "timeline_occupations_count": state["timeline_occupations_count"],
            "raw_shi": state["raw_shi"]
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
            "tti": tti,
            "shi": shi,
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
    Calculated indices: TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Write two clear, concise paragraphs grounded in the sweep dates, parallel era, and TTI/SHI/Delta balance.
    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT use demon names, angel names, choruses, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "era_resolution": "historical sweep progression across {dates_str} and {calculated_metrics['parallel_era']} up to {calculated_metrics['era_year']} AD",
      "modern_resolution": "what TTI {modern['tti']}, SHI {modern['shi']}, and Delta {modern['delta']} mean for {node} across the sweep"
    }}
    """

    for model_id in EPOCH_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Write focused sweep and parallel-era analysis referencing concrete dates and TTI/SHI/Delta meaning. Never dump raw variable lists or use demon/angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.35,
                max_tokens=850
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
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
    Indices: TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Do NOT dump raw variable lists (no N=..., P=..., F=..., T=..., B=..., C=...).
    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "modern_resolution": "sweep and parallel-era reasoning for {node} across {dates_str}",
      "protocol": "clear action steps for {node} tied to the sweep dates and TTI/SHI/Delta"
    }}
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "Focus on sweep dates, parallel era, and actionable reasoning. Never dump raw variable formulas or demon/angel names. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.35,
        max_tokens=900
    )
    return clean_and_parse_json(completion.choices[0].message.content or "")


def run_end_user_narratives(nim_client, node, calculated_metrics):
    modern = calculated_metrics["modern_uesp"]
    dates_str = ", ".join(calculated_metrics["sweep_dates"])

    prompt = f"""
    Subject: "{node}"
    Sweep range: {calculated_metrics['sweep_range']}
    Sweep dates: {dates_str}
    Active sweep year: {calculated_metrics['era_year']} AD
    Parallel era: {calculated_metrics['parallel_era']}
    Indices: TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Write three concise, non-repetitive paragraphs focused on sweep dates, parallel era, and practical steps for {node}.
    Do NOT dump raw formula parameters (no N=..., P=..., F=..., T=..., B=..., C=...) or mention demon/angel names, QCAD, UGPE, or LDOW.

    Return strictly valid JSON:
    {{
      "subject_overview": "summary of {node} and its parallel era {calculated_metrics['parallel_era']}",
      "sweep_progression": "how the sweep across {dates_str} up to {calculated_metrics['era_year']} AD shapes TTI {modern['tti']}, SHI {modern['shi']}, and Delta {modern['delta']}",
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
                temperature=0.35,
                max_tokens=900
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed:
                return [parsed]
        except Exception as err:
            print(f"[WARN] Narrative model ({model_id}): {str(err)}")
    return []


def select_dynamic_prophetic_anchor(nim_client, node_name, calculated_metrics, epoch_data=None, narratives=None):
    """
    Uses NIM models to dynamically select and justify a scripture verse based on the
    528 AD - Current sweep dates, parallel era, and calculated TTI, SHI, and Delta.
    """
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
    Indices: TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}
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
                temperature=0.7,
                max_tokens=450
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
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
        f"with TTI {modern['tti']}, SHI {modern['shi']}, and Delta {modern['delta']}."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    justification_part = f" — {anchor['justification']}" if anchor.get("justification") else ""
    clean_context = sanitize_prose(
        f"{anchor['reference']}: \"{anchor['text']}\"{justification_part} "
        f"[{node}, {calculated_metrics['parallel_era']}, sweep dates {dates_str}, year {calculated_metrics['era_year']} AD]."
    )

    return {
        "node": node,
        "tti": modern["tti"],
        "shi": modern["shi"],
        "delta": modern["delta"],
        "sweep_dates": calculated_metrics["sweep_dates"],
        "parallel_era": calculated_metrics["parallel_era"],
        "sweep_npftbc": npftbc,
        "historical_parallel": meanings["parallel_era_header"],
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
        audit_data = asyncio.run(
            _run_pipeline_async(node, session_id, bottlenecks_count, protocols_count)
        )

        os.makedirs("data", exist_ok=True)
        with open(f"data/session_{session_id}.json", "w") as f:
            json.dump(audit_data, f)
        with open("data/resonance_output.json", "w") as f:
            json.dump(audit_data, f)

        print(f"SUCCESS: Audit saved for session {session_id}")

    except Exception as e:
        print(f"ERROR: {str(e)}")


if __name__ == "__main__":
    execute_scan()
