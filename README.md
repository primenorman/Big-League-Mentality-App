# AI Landscape Tracker

An autonomous system that scans AI model leaderboards daily, stores rankings in a local SQLite database, detects changes overnight, and outputs reference docs that any AI agent can read.

## What It Does

1. Scans **10 AI model categories** every morning from public leaderboards
2. Stores rankings in a local SQLite database
3. Compares today vs yesterday and flags what changed
4. Outputs a JSON summary + markdown report
5. Generates living reference docs your Claude Code agent can read
6. (Optional) Spawns Claude Code research agents to deep-dive any changes

## Categories Tracked

- **Tier 1 (LMArena — arena.ai):** text, code, vision, text-to-image, image-edit, search, text-to-video, image-to-video
- **Tier 2:** text-to-speech (TTS Arena V2), speech-to-text (Voice Writer)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your OpenRouter API key (optional)
```

## Usage

```bash
# Run a scan
python scripts/scan.py

# Force re-collect even if today's data exists
python scripts/scan.py --force

# Preview without writing to DB
python scripts/scan.py --dry-run
```

## Deep Dive Research (Claude Code)

When the scanner detects changes, use the Claude Code command:

```
/update-ai-docs text
```

## Cost

- **$0/day** for scanning (all public data)
- **~$5-15** if you run the deep-dive research command

## Requirements

- Python 3.11+
- Claude Code (for the research command)

*Built by Liam Ottley*
