#!/usr/bin/env sh
# tech-debt-radar installer for macOS and Linux.
#
#   curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh -s -- --project
#
# Default: installs (or updates) the skill in ~/.claude/skills/tech-debt-radar.
# --project: installs into ./.claude/skills/tech-debt-radar so it can be committed with your repository.
set -eu

REPO_URL="https://github.com/ozkurtomer/tech-debt-radar.git"
TARBALL_URL="https://github.com/ozkurtomer/tech-debt-radar/archive/refs/heads/main.tar.gz"
TARGET="${HOME}/.claude/skills/tech-debt-radar"
MODE="personal"

for arg in "$@"; do
  case "$arg" in
    --project) TARGET="$(pwd)/.claude/skills/tech-debt-radar"; MODE="project" ;;
    -h|--help)
      sed -n '2,9p' "$0" 2>/dev/null || true
      exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

say() { printf '\033[1;32m==>\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$1" >&2; }

mkdir -p "$(dirname "$TARGET")"

if [ "$MODE" = "personal" ] && [ -d "$TARGET/.git" ] && command -v git >/dev/null 2>&1; then
  say "Updating $TARGET"
  git -C "$TARGET" pull --ff-only --quiet
elif [ "$MODE" = "personal" ] && command -v git >/dev/null 2>&1 && [ ! -e "$TARGET" ]; then
  say "Installing to $TARGET"
  git clone --depth 1 --quiet "$REPO_URL" "$TARGET"
else
  # Project installs (and machines without git) get a plain copy without .git,
  # so the files can be committed into the host repository.
  if [ -e "$TARGET" ]; then
    warn "$TARGET already exists; replacing its files"
    rm -rf "$TARGET"
  fi
  say "Downloading to $TARGET"
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL "$TARBALL_URL" | tar -xz -C "$tmp"
  mv "$tmp"/tech-debt-radar-main "$TARGET"
fi

if command -v python3 >/dev/null 2>&1; then
  say "Python found: $(python3 --version 2>&1)"
else
  warn "python3 not found. The skill still works with a git-only fallback, but install Python 3.8+ for full scoring."
fi

say "Done. Start a new Claude Code session and ask: \"Run the tech debt radar\""
if [ "$MODE" = "project" ]; then
  say "Commit it for your team: git add .claude/skills/tech-debt-radar"
fi
