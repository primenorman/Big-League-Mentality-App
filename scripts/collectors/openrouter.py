"""
OpenRouter API collector — model catalog with pricing data.

Enriches the tracker with pricing and context length info.
Requires: OPENROUTER_API_KEY (free account at openrouter.ai)

This collector is OPTIONAL. The tracker works without it —
you just won't have pricing data in your reports.
"""

import os
import requests
from collections import Counter
from dotenv import load_dotenv
from pathlib import Path

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

API_URL = "https://openrouter.ai/api/v1/models"


def _infer_category(model: dict) -> str:
    """Infer category from model architecture fields."""
    arch = model.get("architecture") or {}
    modality = (arch.get("modality") or "").lower()
    output_mods = [m.lower() for m in (arch.get("output_modalities") or [])]
    input_mods = [m.lower() for m in (arch.get("input_modalities") or [])]

    if "image" in output_mods and "text" not in output_mods:
        return "image-generation"
    if "->image" in modality:
        return "image-generation"
    if "->audio" in modality:
        return "text-to-speech"
    if "audio" in input_mods and "text" in output_mods and "image" not in input_mods:
        return "speech-to-text"
    if "text" in input_mods and "text" in output_mods:
        return "text-generation"
    return "text-generation"


def collect() -> dict:
    """Collect model catalog from OpenRouter API."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return {"source": "openrouter", "status": "skipped",
                "reason": "Missing OPENROUTER_API_KEY (optional — add to .env)"}

    try:
        resp = requests.get(API_URL, timeout=30, headers={
            "Authorization": f"Bearer {api_key}", "Accept": "application/json"})
        resp.raise_for_status()
        models_raw = resp.json().get("data", [])

        models = []
        for item in models_raw:
            model_id = item.get("id", "")
            name = item.get("name", model_id)
            provider = model_id.split("/")[0] if "/" in model_id else ""
            pricing = item.get("pricing") or {}

            try:
                price_in = float(pricing.get("prompt", 0)) * 1_000_000
            except (ValueError, TypeError):
                price_in = None
            try:
                price_out = float(pricing.get("completion", 0)) * 1_000_000
            except (ValueError, TypeError):
                price_out = None

            models.append({
                "model_id": model_id, "model_name": name,
                "provider": provider, "category": _infer_category(item),
                "elo_score": None, "quality_index": None, "speed_score": None,
                "price_input": price_in, "price_output": price_out,
                "context_length": item.get("context_length"),
                "rank_in_category": None,
                "metadata": {"source": "openrouter",
                            "description": (item.get("description") or "")[:300]},
            })

        return {"source": "openrouter", "status": "success",
                "data": {"models": models, "total_models": len(models),
                         "categories": dict(Counter(m["category"] for m in models))}}

    except Exception as e:
        return {"source": "openrouter", "status": "error", "reason": str(e)}


if __name__ == "__main__":
    import json
    result = collect()
    print(f"Status: {result['status']}")
    if result["status"] == "success":
        print(f"Total models: {result['data']['total_models']}")
        print(f"Categories: {result['data']['categories']}")
