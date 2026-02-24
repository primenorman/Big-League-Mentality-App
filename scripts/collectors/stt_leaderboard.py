"""
Voice Writer Speech-to-Text leaderboard scraper.

Scrapes STT model rankings from voicewriter.io.
Metric: WER (Word Error Rate) — lower is better.
Stored as NEGATIVE elo_score so ORDER BY DESC puts best first.

Source: https://voicewriter.io/speech-recognition-leaderboard
No API key required.
"""

import re
import requests

LEADERBOARD_URL = "https://voicewriter.io/speech-recognition-leaderboard"
CATEGORY = "speech-to-text"
SOURCE = "voice_writer"

PROVIDER_PATTERNS = {
    "openai": "openai", "gpt": "openai", "whisper": "openai",
    "google": "google", "gemini": "google", "chirp": "google",
    "deepgram": "deepgram", "nova": "deepgram",
    "assemblyai": "assemblyai", "assembly": "assemblyai",
    "elevenlabs": "elevenlabs", "eleven": "elevenlabs",
    "amazon": "amazon", "aws": "amazon",
    "azure": "microsoft", "microsoft": "microsoft",
    "speechmatics": "speechmatics", "nvidia": "nvidia",
    "gladia": "gladia", "soniox": "soniox", "groq": "groq",
}


def _parse_provider(model_name: str) -> str:
    name_lower = model_name.lower()
    for pattern, provider in PROVIDER_PATTERNS.items():
        if pattern in name_lower:
            return provider
    return "unknown"


def collect() -> dict:
    """Collect STT model rankings from Voice Writer."""
    try:
        resp = requests.get(LEADERBOARD_URL, timeout=30,
                           headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        html = resp.text

        table_match = re.search(r'<table[^>]*>(.*?)</table>', html, re.DOTALL)
        if not table_match:
            return {"source": SOURCE, "status": "skipped",
                    "reason": "No table found on Voice Writer page"}

        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', table_match.group(1), re.DOTALL)
        if len(rows) < 2:
            return {"source": SOURCE, "status": "skipped", "reason": "No data rows"}

        models = []
        rank = 0

        for row_html in rows[1:]:  # Skip header
            cells = re.findall(r'<td[^>]*>(.*?)</td>', row_html, re.DOTALL)
            if len(cells) < 3:
                continue

            # Model name from <span>
            name_match = re.search(r'<span>(.*?)</span>', cells[0])
            name = name_match.group(1).strip() if name_match else re.sub(r'<[^>]+>', '', cells[0]).strip()
            if not name:
                continue

            # WER — format: "5.4<!-- -->%"
            wer_text = re.sub(r'<[^>]+>', '', cells[1]).replace('<!--', '').replace('-->', '')
            wer_match = re.search(r'([\d.]+)\s*%?', wer_text)
            if not wer_match:
                continue
            wer = float(wer_match.group(1))

            # Price per hour
            price_per_hour = None
            if len(cells) > 3:
                price_match = re.search(r'\$?([\d.]+)', re.sub(r'<[^>]+>', '', cells[3]))
                if price_match:
                    price_per_hour = float(price_match.group(1))

            rank += 1
            models.append({
                "model_id": f"voice_writer:{name}", "model_name": name,
                "provider": _parse_provider(name), "category": CATEGORY,
                "elo_score": round(-wer, 2),  # Negative so DESC sort = best first
                "quality_index": None, "speed_score": None,
                "price_input": price_per_hour, "price_output": None,
                "context_length": None, "rank_in_category": rank,
                "metadata": {"source": SOURCE, "wer_pct": wer,
                            "price_per_hour_usd": price_per_hour},
            })

        if not models or len(models) < 3:
            return {"source": SOURCE, "status": "skipped", "reason": "Too few models parsed"}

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
            wer = m["metadata"]["wer_pct"]
            price = m["metadata"].get("price_per_hour_usd")
            price_str = f"${price:.2f}/hr" if price else "N/A"
            print(f"  #{m['rank_in_category']:2d} {m['model_name']:30s} "
                  f"({m['provider']:15s}) WER:{wer:.1f}%  {price_str}")
    else:
        print(f"Status: {result['status']} — {result.get('reason', '')}")
