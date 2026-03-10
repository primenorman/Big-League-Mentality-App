#!/usr/bin/env bash
# install.sh — Tool installer for Big-League-Mentality-App
# Usage: ./scripts/install.sh --tool <tool-name>
#
# Supported tools:
#   claude-code   Install the Claude Code CLI (requires Node.js >= 18)

set -euo pipefail

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { printf '\033[0;34m[INFO]\033[0m  %s\n' "$*"; }
success() { printf '\033[0;32m[OK]\033[0m    %s\n' "$*"; }
warn()    { printf '\033[0;33m[WARN]\033[0m  %s\n' "$*"; }
error()   { printf '\033[0;31m[ERROR]\033[0m %s\n' "$*" >&2; }
die()     { error "$*"; exit 1; }

usage() {
  cat <<EOF
Usage: $(basename "$0") --tool <tool-name>

Options:
  --tool <name>   Tool to install (required)
  -h, --help      Show this help message

Supported tools:
  claude-code     Install the Claude Code CLI globally via npm

Examples:
  ./scripts/install.sh --tool claude-code
EOF
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
TOOL=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --tool)
      [[ -n "${2-}" ]] || die "--tool requires an argument"
      TOOL="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "Unknown option: $1\nRun '$(basename "$0") --help' for usage."
      ;;
  esac
done

[[ -n "$TOOL" ]] || { usage; die "--tool is required"; }

# ---------------------------------------------------------------------------
# Installers
# ---------------------------------------------------------------------------
install_claude_code() {
  info "Installing Claude Code CLI..."

  # Verify Node.js is available
  if ! command -v node &>/dev/null; then
    die "Node.js is not installed. Please install Node.js >= 18 first.\n  https://nodejs.org/"
  fi

  NODE_MAJOR=$(node -e 'process.stdout.write(process.versions.node.split(".")[0])')
  if (( NODE_MAJOR < 18 )); then
    die "Node.js >= 18 is required (found v$(node --version | tr -d v)). Please upgrade."
  fi
  info "Node.js $(node --version) detected — OK"

  # Verify npm is available
  if ! command -v npm &>/dev/null; then
    die "npm is not found. Please install npm alongside Node.js."
  fi
  info "npm $(npm --version) detected — OK"

  # Install
  info "Running: npm install -g @anthropic-ai/claude-code"
  if npm install -g @anthropic-ai/claude-code; then
    success "Claude Code installed successfully."
  else
    die "Installation failed. Try running with sudo or fix npm global permissions:\n  https://docs.npmjs.com/resolving-eacces-permissions-errors-accessing-resources"
  fi

  # Confirm the binary is reachable
  if command -v claude &>/dev/null; then
    success "claude binary available at: $(command -v claude)"
    info "Run 'claude --version' to verify, or 'claude' to start."
  else
    warn "'claude' binary not found in PATH after install."
    warn "You may need to add npm's global bin directory to your PATH:"
    warn "  export PATH=\"\$(npm root -g)/../bin:\$PATH\""
  fi
}

# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------
case "$TOOL" in
  claude-code)
    install_claude_code
    ;;
  *)
    die "Unknown tool: '$TOOL'\nSupported tools: claude-code\nRun '$(basename "$0") --help' for usage."
    ;;
esac
