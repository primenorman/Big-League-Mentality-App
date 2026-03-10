#!/usr/bin/env bash
# install.sh — Copy agents from this repository to your AI tool's agents directory.
#
# Usage:
#   ./scripts/install.sh --tool claude-code [--category <category>] [--dry-run]
#
# Options:
#   --tool <tool>          Target tool. Supported: claude-code
#   --category <category>  Only install agents from a specific category directory
#                          (e.g. engineering). Defaults to all categories.
#   --dry-run              Print what would be copied without copying anything.
#   --help                 Show this help message.
#
# Examples:
#   ./scripts/install.sh --tool claude-code
#   ./scripts/install.sh --tool claude-code --category engineering
#   ./scripts/install.sh --tool claude-code --dry-run

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ── Defaults ─────────────────────────────────────────────────────────────────
TOOL=""
CATEGORY=""
DRY_RUN=false

# ── Argument parsing ──────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
  case "$1" in
    --tool)
      TOOL="$2"
      shift 2
      ;;
    --category)
      CATEGORY="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --help|-h)
      grep '^#' "$0" | head -20 | sed 's/^# \?//'
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Run with --help for usage." >&2
      exit 1
      ;;
  esac
done

# ── Validate required args ────────────────────────────────────────────────────
if [[ -z "$TOOL" ]]; then
  echo "Error: --tool is required." >&2
  echo "Run with --help for usage." >&2
  exit 1
fi

# ── Resolve destination directory ─────────────────────────────────────────────
case "$TOOL" in
  claude-code)
    DEST_DIR="${HOME}/.claude/agents"
    ;;
  *)
    echo "Error: unsupported tool '$TOOL'." >&2
    echo "Supported tools: claude-code" >&2
    exit 1
    ;;
esac

# ── Prepare destination ───────────────────────────────────────────────────────
if [[ "$DRY_RUN" == true ]]; then
  echo "[dry-run] Would create destination: $DEST_DIR"
else
  mkdir -p "$DEST_DIR"
fi

# ── Collect source .md files ──────────────────────────────────────────────────
COPIED=0

install_from_dir() {
  local src_dir="$1"
  for agent_file in "$src_dir"/*.md; do
    # Skip glob if no .md files found
    [[ -f "$agent_file" ]] || continue

    local filename
    filename="$(basename "$agent_file")"
    local dest_file="${DEST_DIR}/${filename}"

    if [[ "$DRY_RUN" == true ]]; then
      echo "[dry-run] Would copy: $agent_file -> $dest_file"
    else
      cp "$agent_file" "$dest_file"
      echo "Installed: $filename -> $dest_file"
    fi
    COPIED=$(( COPIED + 1 ))
  done
}

if [[ -n "$CATEGORY" ]]; then
  src_dir="${REPO_ROOT}/${CATEGORY}"
  if [[ ! -d "$src_dir" ]]; then
    echo "Error: category directory not found: $src_dir" >&2
    exit 1
  fi
  install_from_dir "$src_dir"
else
  # Iterate all top-level non-hidden, non-scripts directories
  for src_dir in "$REPO_ROOT"/*/; do
    dir_name="$(basename "$src_dir")"
    [[ "$dir_name" == "scripts" ]] && continue
    [[ "$dir_name" == .* ]] && continue
    [[ -d "$src_dir" ]] || continue
    install_from_dir "$src_dir"
  done
fi

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
if [[ "$DRY_RUN" == true ]]; then
  echo "Dry run complete. $COPIED agent(s) would be installed to: $DEST_DIR"
else
  if [[ $COPIED -eq 0 ]]; then
    echo "No agent .md files found to install."
  else
    echo "Done. $COPIED agent(s) installed to: $DEST_DIR"
  fi
fi
