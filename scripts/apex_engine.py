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
    return current_year, current_iso, f"{SWEEP_START_YEAR} AD - Current ({current_year}, {current_iso})"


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
    ("sweep_trajectory_rag", "Analyze the subject across the dynamic 528 AD to current sweep using the calculated N, P, F, T, B, C values and spatial/temporal states."),
    ("metric_divergence_rag", "Explain the relationship between SHI, TTI, and Delta for the subject from the sweep numbers and state shifts."),
    ("execution_steps_rag", "Provide concrete execution steps for the subject based on the sweep metrics and state transitions.")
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
    if not isinstance(text, str) or not text.strip():
        return ""
    cleaned = re.sub(
        r"\bnvidia\b|\bnemotron\b|\bparakeet\b|\bnim\b|\brag\b|\buesp\b|\bprce\b|\bqcad\b|\bugpe\b|\bldow\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def _fallback_sweep_and_math(node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node):
    current_year, current_iso, sweep_label = get_current_sweep_context()
    sweep_span = max(1, current_year - SWEEP_START_YEAR)
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)

    f_mean = sum(friction_freqs) / max(1, len(friction_freqs))
    s_mean = sum(stabilizer_freqs) / max(1, len(stabilizer_freqs))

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
        "raw_shi": round(raw_shi, 6),
        "sweep_summary": f"Sweep from {SWEEP_START_YEAR} AD to {current_year} for {node_name}."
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
    Runs a dynamic sweep from 528 AD to current and has the model calculate and
    inject spatial/temporal states, N, P, F, T, B, C, TTI, SHI, and Delta.
    """
    current_year, current_iso, sweep_label = get_current_sweep_context()
    fallback = _fallback_sweep_and_math(
        node_name, bottlenecks_count, protocols_count, friction_freqs, stabilizer_freqs, s_node
    )

    prompt = f"""
    Run a continuous sweep from {SWEEP_START_YEAR} AD to CURRENT ({current_iso}, year {current_year}) for subject "{node_name}" at node "{node_id}".
    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW in your text. Focus on the sweep, numbers, and direct reasoning.

    Inputs:
    - bottlenecks_count: {bottlenecks_count}
    - protocols_count: {protocols_count}
    - friction_weights: {friction_freqs}
    - stabilizer_weights: {stabilizer_freqs}
    - node_variance: {round(s_node, 4)}

    Calculate and return strictly valid JSON:
    {{
      "active_year": int between {SWEEP_START_YEAR} and {current_year},
      "spatial_epochs": [float, float, float, float, float],
      "temporal_epoch": float,
      "N": float anchored near {NODES_BASE},
      "P": float for resolutions across {SWEEP_START_YEAR} AD - current,
      "F": float for filter weights across {SWEEP_START_YEAR} AD - current,
      "T": float for timeline/space occupations from {SWEEP_START_YEAR} AD - current,
      "timeline_occupations_count": int,
      "B": float for bottlenecks causing SHI deviation,
      "C": float for cumulative friction/corruption weights,
      "tti": float in [14.0, 99.94],
      "shi": float in [10.0, 99.98] derived from ((N / {NODES_BASE}) * P / (B * C)) * (F / T),
      "delta": float equal to |shi - tti|,
      "sweep_summary": "direct reasoning from the 528 AD to current sweep and calculated values"
    }}
    """

    for model_name in SWEEP_ENGINE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "system",
                        "content": f"Execute a dynamic sweep from {SWEEP_START_YEAR} AD to current ({current_iso}). Calculate and inject all numeric fields and direct sweep reasoning in valid JSON only. Never use demon or angel names."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=850
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")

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

            return {
                "source": f"nim_model:{model_name}",
                "solver_model": model_name,
                "sweep_range": sweep_label,
                "current_timestamp": current_iso,
                "active_year": active_year,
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
                "raw_shi": round(raw_shi, 6),
                "sweep_summary": sanitize_prose(str(parsed.get("sweep_summary", "")))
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
    relation = f"SHI ({shi}) leads TTI ({tti}) by {delta}" if shi >= tti else f"TTI ({tti}) leads SHI ({shi}) by {delta}"

    era_res = (
        f"Across {state['sweep_range']} up to {state['active_year']} AD, spatial states {state['spatial_epochs']} "
        f"and temporal state {state['temporal_epoch']} track friction load C={state['C']} and bottleneck B={state['B']} "
        f"against resolution factor P={state['P']} and filter F={state['F']}."
    )
    modern_res = (
        f"For {node_name} across {state['sweep_range']}, N={state['N']}, P={state['P']}, F={state['F']}, "
        f"T={state['T']} (occupations={state['timeline_occupations_count']}), B={state['B']}, and C={state['C']} "
        f"produce {relation}, with ratio {ratio} and variance {round(s_node, 3)}."
    )

    return {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "era_year": state["active_year"],
        "sweep_range": state["sweep_range"],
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
            "parallel_era_header": f"Sweep {SWEEP_START_YEAR} AD - {state['active_year']} AD",
            "old_resolution": era_res,
            "resolution_map": modern_res,
            "sweep_summary": state.get("sweep_summary", "")
        },
        "modern_uesp": {
            "tti": tti,
            "shi": shi,
            "delta": delta
        }
    }


def select_dynamic_prophetic_anchor(nim_client, node_name, calculated_metrics, epoch_data=None, narratives=None):
    """
    Uses NIM models to dynamically select and justify a scripture verse based on the
    528 AD - Current sweep, N, P, F, T, B, C, TTI, SHI, Delta, and sweep reasoning.
    """
    npftbc = calculated_metrics["sweep_npftbc"]
    modern = calculated_metrics["modern_uesp"]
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
    joined_reasoning = " | ".join(reasoning_notes[:2])[:600]

    prompt = f"""
    Select a single fitting Bible verse (reference and exact verse text) for subject "{node_name}"
    based strictly on the sweep and mathematical reasoning below. Do NOT default to overused verses
    unless mathematically and contextually warranted by the numbers.

    Sweep: {calculated_metrics['sweep_range']} | Sweep year: {calculated_metrics['era_year']} AD | Timestamp: {current_iso}
    Spatial states: {calculated_metrics['spatial_epochs']} | Temporal state: {calculated_metrics['temporal_epoch']}
    Equations & values: N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} (occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}
    Derived metrics: TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}
    Sweep reasoning: {joined_reasoning or calculated_metrics['qualitative_meanings'].get('resolution_map', '')}

    Return strictly valid JSON:
    {{
      "reference": "Book Chapter:Verse",
      "text": "verse text",
      "justification": "reasoning linking TTI, SHI, Delta, N, P, F, T, B, C, and the {SWEEP_START_YEAR} AD - {current_year} sweep to this verse"
    }}
    """

    for model_id in SCRIPTURE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {
                        "role": "system",
                        "content": "Select a fitting scripture verse dynamically for each sweep and justify why it fits the equations (N, P, F, T, B, C, TTI, SHI, Delta) and sweep reasoning. Output valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.65,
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


def run_epoch_analysis(nim_client, node, calculated_metrics):
    npftbc = calculated_metrics["sweep_npftbc"]
    modern = calculated_metrics["modern_uesp"]

    prompt = f"""
    Subject: "{node}"
    Sweep: {calculated_metrics['sweep_range']} | Sweep year: {calculated_metrics['era_year']} AD
    Spatial states: {calculated_metrics['spatial_epochs']} | Temporal state: {calculated_metrics['temporal_epoch']}
    N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} (occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}
    TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "era_resolution": "sweep reasoning from {SWEEP_START_YEAR} AD through {calculated_metrics['era_year']} AD",
      "modern_resolution": "reasoning for {node} from TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']} and N, P, F, T, B, C"
    }}
    """

    for model_id in EPOCH_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Provide direct sweep reasoning from the numbers and timeline only. Never use demon or angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=900
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed:
                return parsed
        except Exception as err:
            print(f"[WARN] Epoch model ({model_id}): {str(err)}")
    return {}


def query_rag_instance(nim_client, model_name, lens_name, lens_directive, node, calculated_metrics):
    npftbc = calculated_metrics["sweep_npftbc"]
    modern = calculated_metrics["modern_uesp"]
    prompt = f"""
    Subject: "{node}"
    Sweep: {calculated_metrics['sweep_range']} | Sweep year: {calculated_metrics['era_year']} AD
    Lens: {lens_name} — {lens_directive}
    Spatial states: {calculated_metrics['spatial_epochs']} | Temporal state: {calculated_metrics['temporal_epoch']}
    N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} (occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}
    TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "modern_resolution": "direct reasoning from the sweep and math",
      "protocol": "numbered action steps derived from the sweep and metrics"
    }}
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "Provide direct sweep reasoning and action steps from the provided math only. Never use demon or angel names. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.25,
        max_tokens=950
    )
    return clean_and_parse_json(completion.choices[0].message.content or "")


def run_end_user_narratives(nim_client, node, calculated_metrics):
    npftbc = calculated_metrics["sweep_npftbc"]
    modern = calculated_metrics["modern_uesp"]

    prompt = f"""
    Subject: "{node}"
    Sweep: {calculated_metrics['sweep_range']} | Sweep year: {calculated_metrics['era_year']} AD
    Spatial states: {calculated_metrics['spatial_epochs']} | Temporal state: {calculated_metrics['temporal_epoch']}
    N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} (occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}
    TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}

    Do NOT mention demon names, angel names, choruses, QCAD, UGPE, or LDOW.
    Return strictly valid JSON:
    {{
      "subject_overview": "direct overview of {node} from the sweep and metrics",
      "sweep_progression": "how the sweep from {SWEEP_START_YEAR} AD to current shapes TTI, SHI, and Delta",
      "action_protocol": "action steps for {node} based on the calculated metrics"
    }}
    """

    for model_id in NARRATIVE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Write three clear, direct paragraphs grounded strictly in the sweep and math. Never use demon or angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=950
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed:
                return [parsed]
        except Exception as err:
            print(f"[WARN] Narrative model ({model_id}): {str(err)}")
    return []


def synthesize_detailed_report(nim_client, node, session_id, calculated_metrics, epoch_data, rag_results, narratives):
    modern = calculated_metrics["modern_uesp"]
    meanings = calculated_metrics["qualitative_meanings"]
    npftbc = calculated_metrics["sweep_npftbc"]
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
        f"Sweep {calculated_metrics['sweep_range']} for {node} at year {calculated_metrics['era_year']} AD: "
        f"TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']} "
        f"with N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} "
        f"(occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}, "
        f"spatial={calculated_metrics['spatial_epochs']}, temporal={calculated_metrics['temporal_epoch']}."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    justification_part = f" — {anchor['justification']}" if anchor.get("justification") else ""
    clean_context = sanitize_prose(
        f"{anchor['reference']}: \"{anchor['text']}\"{justification_part} "
        f"[{node}, year {calculated_metrics['era_year']} AD, TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}]."
    )

    return {
        "node": node,
        "tti": modern["tti"],
        "shi": modern["shi"],
        "delta": modern["delta"],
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
