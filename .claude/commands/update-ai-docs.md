# Update AI Docs

> Deep-dive research on changed AI model categories. Uses Claude Code agents to research new leaders, update docs with pricing, integration code, and community sentiment.

## Variables

target: $ARGUMENTS (optional — specific category like "code" or "text". If empty, checks all.)

## Instructions

Run this pipeline autonomously — zero stops, zero prompts.

### Phase 1: PULL LIVE RANKINGS

For each category, fetch the current leaderboard via WebFetch:

**Tier 1 (LMArena — 8 categories):**
```
WebFetch https://arena.ai/leaderboard/{category}
Prompt: "Extract the leaderboard table. For each model: rank, model name, ELO score, votes, provider. Top 20."
```

**Tier 2 — TTS:**
```
WebFetch https://tts-agi-tts-arena-v2.hf.space/leaderboard
Prompt: "Extract TTS leaderboard. For each: rank, model name, ELO, win rate, votes."
```

**Tier 2 — STT:**
```
WebFetch https://voicewriter.io/speech-recognition-leaderboard
Prompt: "Extract STT comparison table. For each: name, WER, price per hour."
```

If a specific `target` was given, only fetch that category.

### Phase 2: READ CURRENT DOCS

For each `docs/{category}/state-of-the-art.md`, read and extract the documented leader from the `> Leader:` line. If no file exists, flag as `no_docs`.

### Phase 3: DIFF

Compare live #1 vs documented #1 per category. Build change list:
- `new_leader` — #1 changed
- `new_top3` — new model entered top 3
- `no_docs` — file doesn't exist

**If no changes → say "All docs current" and EXIT.**
**If target was given → always update that category.**

### Phase 4: RESEARCH (parallel agents)

For each changed category, spawn a parallel Task agent:

```
Research [MODEL] for [CATEGORY]. Currently #{RANK} on [SOURCE] with [SCORE].

Do NOT write files — return research only:
1. WebSearch: "[model] API pricing 2026", "[model] documentation"
2. WebSearch: "[model] review", "[model] vs [competitor]"
3. WebFetch: official API docs for model ID and integration code
4. WebSearch: "[model] reddit" for community sentiment

Return:
- Overview (2-3 sentences)
- Best for (3-4 bullets)
- Not ideal for (1-2 bullets)
- Pricing (exact $/unit)
- API Model ID (exact string)
- Integration code (Python, working, with SDK import)
- Community sentiment (2-3 sentences)
- Tips & gotchas (2-3 bullets)
```

Research top 2-3 models per changed category. Spawn agents in parallel.

### Phase 5: UPDATE DOCS

Write `docs/{category}/state-of-the-art.md` for each researched category:

```markdown
# [Category] — State of the Art

> Last updated: YYYY-MM-DD
> Source: [Leaderboard URL] | [vote count]+ votes
> Leader: [Model] ([Provider]) — ELO: [score] | [votes] votes

## Quick Pick
| Use Case | Best Model | Provider | API Model ID | Cost | ELO |
|----------|-----------|----------|-------------|------|-----|

## Rankings (Top 10)
| # | Model | Provider | ELO | Votes |
|---|-------|----------|-----|-------|

## Top Models — Deep Dive
### 1. [Model] — [Provider]
[Overview, specs, integration code, tips]
```

Then update `docs/README.md` with current leaders across all categories.

### Phase 6: REPORT

Output: categories checked, changes found, docs updated.
