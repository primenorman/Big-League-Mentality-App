"""
TTS Arena V2 leaderboard scraper.

Scrapes TTS model rankings (ELO-based) from HuggingFace.
Source: https://huggingface.co/spaces/tts-agi/tts-arena-v2

No API key required.
"""

import re
import requests

LEADERBOARD_URL = "https://tts-agi-tts-arena-v2.hf.space/leaderboard"
CATEGORY = "text-to-speech"
SOURCE = "tts_arena"

PROVIDER_PATTERNS = {
    "elevenlabs": "elevenlabs", "eleven ": "elevenlabs",
    "openai": "openai", "gpt-4o": "openai",
    "hume": "hume", "octave": "hume",
    "google": "google", "cartesia": "cartesia", "sonic": "cartesia",
    "deepgram": "deepgram", "aura": "deepgram",
    "playht": "playht", "play.ht": "playht",
    "sesame": "sesame", "kokoro": "kokoro",
    "vocu": "vocu", "minimax": "minimax",
    "fish": "fish-audio", "lmnt": "lmnt",
}


def _parse_provider(model_name: str) -> str:
    name_lower = model_name.lower()
    for pattern, provider in PROVIDER_PATTERNS.items():
        if pattern in name_lower:
            return provider
    return "unknown"


def collect() -> dict:
    """Collect TTS model rankings from TTS Arena V2."""
    try:
        resp = requests.get(LEADERBOARD_URL, timeout=30,
                           headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        text = resp.text

        # Parse structured HTML divs
        entries = re.findall(
            r'class="rank">#?(\d+)</div>.*?'
            r'class="model-name-link">(.*?)</a>.*?'
            r'class="win-rate">(\d+)%</div>.*?'
            r'class="total-votes">([\d,]+)</div>.*?'
            r'class="elo-score">([\d,.]+)</div>',
            text, re.DOTALL
        )

        if not entries or len(entries) < 3:
            # Fallback: simpler pattern
            simple = re.findall(
                r'class="model-name-link">(.*?)</a>.*?'
                r'class="elo-score">([\d,.]+)', text, re.DOTALL)
            if not simple or len(simple) < 3:
                return {"source": SOURCE, "status": "skipped",
                        "reason": "Could not parse TTS Arena HTML"}

            models = []
            for i, (name, elo_str) in enumerate(simple):
                name = name.strip()
                try:
                    elo = float(elo_str.replace(',', ''))
                except (ValueError, TypeError):
                    continue
                if name and elo > 0:
                    models.append({
                        "model_id": f"tts_arena:{name}", "model_name": name,
                        "provider": _parse_provider(name), "category": CATEGORY,
                        "elo_score": round(elo, 1), "rank_in_category": i + 1,
                        "quality_index": None, "speed_score": None,
                        "price_input": None, "price_output": None,
                        "context_length": None,
                        "metadata": {"source": SOURCE},
                    })
        else:
            models = []
            for rank_str, name, win_rate, votes_str, elo_str in entries:
                name = name.strip()
                try:
                    elo = float(elo_str.replace(',', ''))
                    rank = int(rank_str)
                    votes = int(votes_str.replace(',', ''))
                except (ValueError, TypeError):
                    continue
                if name and elo > 0:
                    models.append({
                        "model_id": f"tts_arena:{name}", "model_name": name,
                        "provider": _parse_provider(name), "category": CATEGORY,
                        "elo_score": round(elo, 1), "rank_in_category": rank,
                        "quality_index": None, "speed_score": None,
                        "price_input": None, "price_output": None,
                        "context_length": None,
                        "metadata": {"source": SOURCE, "votes": votes,
                                    "win_rate_pct": int(win_rate)},
                    })

        models.sort(key=lambda m: m["elo_score"], reverse=True)
        for i, m in enumerate(models):
            m["rank_in_category"] = i + 1

        return {"source": SOURCE, "status": "success",
                "data": {"models": models, "total_models": len(models)}}

    except Exception as e:
        return {"source": SOURCE, "status": "error", "reason": str(e)}


if __name__ == "__main__":
    result = collect()
    if result["status"] == "success":
        for m in result["data"]["models"][:10]:
            print(f"  #{m['rank_in_category']:2d} {m['model_name']:30s} "
                  f"({m['provider']:15s}) ELO:{m['elo_score']:.0f}")
    else:
        print(f"Status: {result['status']} — {result.get('reason', '')}")
