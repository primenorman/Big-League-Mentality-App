"""
LMArena (arena.ai) leaderboard scraper.

Scrapes live ELO rankings for 8 AI model categories from arena.ai.
The site uses Next.js SSR — data is embedded as JSON in self.__next_f.push() chunks.

No API key required — public website.
"""

import json
import requests
from collections import Counter

BASE_URL = "https://arena.ai/leaderboard"

CATEGORIES = [
    "text", "code", "vision", "text-to-image",
    "image-edit", "search", "text-to-video", "image-to-video",
]

# Map organizations and model name patterns to canonical provider names
ORG_MAP = {
    "anthropic": "anthropic", "openai": "openai", "google": "google",
    "xai": "xai", "meta": "meta", "mistral": "mistral", "cohere": "cohere",
    "alibaba": "alibaba", "microsoft": "microsoft", "amazon": "amazon",
    "deepseek": "deepseek", "bytedance": "bytedance", "stability": "stability",
    "black forest": "black-forest-labs", "midjourney": "midjourney",
    "ideogram": "ideogram", "recraft": "recraft",
}

NAME_PATTERNS = {
    "claude": "anthropic", "gpt-": "openai", "chatgpt": "openai",
    "o1-": "openai", "o3-": "openai", "o4-": "openai",
    "gemini": "google", "gemma": "google", "imagen": "google", "veo-": "google",
    "grok": "xai", "deepseek": "deepseek", "llama": "meta",
    "mistral": "mistral", "mixtral": "mistral", "qwen": "alibaba",
    "phi-": "microsoft", "dall-e": "openai", "gpt-image": "openai",
    "stable-diffusion": "stability", "flux": "black-forest-labs",
    "midjourney": "midjourney", "sora": "openai", "kling": "kuaishou",
    "doubao": "bytedance", "seed": "bytedance", "dola-seed": "bytedance",
}


def _parse_provider(model_name: str, organization: str | None = None) -> str:
    """Get provider from organization field, falling back to name patterns."""
    if organization:
        org_lower = organization.lower()
        for pattern, provider in ORG_MAP.items():
            if pattern in org_lower:
                return provider

    name_lower = model_name.lower()
    for pattern, provider in NAME_PATTERNS.items():
        if pattern in name_lower:
            return provider
    return organization or "unknown"


def _fetch_leaderboard(category: str) -> list[dict] | None:
    """Fetch leaderboard entries for a single category from arena.ai."""
    url = f"{BASE_URL}/{category}"
    resp = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    text = resp.text

    pos = text.find("entries")
    if pos < 0:
        return None

    bracket_start = text.find("[", pos)
    if bracket_start < 0:
        return None

    # Extract and unescape the JSON
    chunk = text[bracket_start:bracket_start + 500000]
    unescaped = chunk.replace(chr(92) + chr(34), chr(34))

    # Find matching closing bracket
    depth = 0
    end = 0
    for j, c in enumerate(unescaped):
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                end = j + 1
                break

    if end == 0:
        return None

    return json.loads(unescaped[:end])


def collect() -> dict:
    """Collect ELO scores from all 8 LMArena categories."""
    all_models = []
    errors = []

    for category in CATEGORIES:
        try:
            entries = _fetch_leaderboard(category)
            if entries is None:
                errors.append(f"{category}: no entries found")
                continue

            for entry in entries:
                rating = entry.get("rating")
                if not rating or rating <= 0:
                    continue

                model_name = entry.get("modelDisplayName", "")
                organization = entry.get("modelOrganization")

                all_models.append({
                    "model_id": f"lmarena:{model_name}",
                    "model_name": model_name,
                    "provider": _parse_provider(model_name, organization),
                    "category": category,
                    "elo_score": round(rating, 1),
                    "quality_index": None, "speed_score": None,
                    "price_input": None, "price_output": None,
                    "context_length": None,
                    "rank_in_category": entry.get("rank"),
                    "metadata": {
                        "source": "lmarena",
                        "organization": organization,
                        "votes": entry.get("votes"),
                        "license": entry.get("license"),
                    },
                })
        except Exception as e:
            errors.append(f"{category}: {e}")

    if not all_models:
        return {"source": "lmarena", "status": "error",
                "reason": f"No models collected. Errors: {'; '.join(errors)}"}

    return {
        "source": "lmarena", "status": "success",
        "data": {
            "models": all_models,
            "total_models": len(all_models),
            "categories": dict(Counter(m["category"] for m in all_models)),
            "errors": errors if errors else None,
        }
    }


if __name__ == "__main__":
    result = collect()
    if result["status"] == "success":
        data = result["data"]
        print(f"Total models: {data['total_models']}")
        print(f"Categories: {data['categories']}")
        for cat in CATEGORIES:
            top = [m for m in data["models"] if m["category"] == cat]
            if top:
                m = top[0]
                print(f"  {cat:20s}: {m['model_name']} ({m['provider']}) ELO:{m['elo_score']}")
    else:
        print(f"Error: {result.get('reason')}")
