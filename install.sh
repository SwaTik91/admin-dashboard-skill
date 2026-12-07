#!/bin/sh
# Admin Dashboard Design - installer for the "admin-dashboard-design" agent skill.
# Developed by Sharon Shalmiev and Miya - https://shalmievsharon.ru
# Repository: https://github.com/SwaTik91/admin-dashboard-skill  (MIT License)
#
# One command:
#   curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh
#
# Options (pass after "sh -s --" when piping):
#   -g, --global        install for the current user (~/.cursor, ~/.claude, ~/.agents)
#   -a, --agent LIST    comma list: cursor, claude, agents, all   (default: auto-detect)
#   -d, --dir PATH      install into PATH/admin-dashboard-design (overrides --agent)
#   -r, --ref REF       git branch or tag to install (default: main)
#   -f, --force         accepted for compatibility; an existing install is always replaced
#   -h, --help          show this help
#
# Auto-detect (project mode): installs into every of .cursor/skills, .claude/skills,
# .agents/skills whose parent folder (.cursor, .claude, .agents) already exists;
# if none exists, installs into .agents/skills.
# Global mode does the same with ~/.cursor, ~/.claude, ~/.agents.
#
# Env: ADS_ARCHIVE_URL overrides the tarball URL (for mirrors and tests).
set -eu

NAME="admin-dashboard-design"
REPO="SwaTik91/admin-dashboard-skill"
REF="main"
GLOBAL=0
AGENTS=""
DIR=""

usage() {
  cat <<'EOT'
Admin Dashboard Design installer. Developed by Sharon Shalmiev and Miya, https://shalmievsharon.ru
Usage: curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- [options]
  -g, --global        install for the current user (~/.cursor, ~/.claude, ~/.agents)
  -a, --agent LIST    comma list: cursor, claude, agents, all (default: auto-detect)
  -d, --dir PATH      install into PATH/admin-dashboard-design (overrides --agent)
  -r, --ref REF       git branch or tag to install (default: main)
  -f, --force         accepted for compatibility; an existing install is always replaced
  -h, --help          show this help
EOT
}

while [ $# -gt 0 ]; do
  case "$1" in
    -g|--global) GLOBAL=1 ;;
    -a|--agent) shift; AGENTS="${1:-}" ;;
    --agent=*) AGENTS="${1#*=}" ;;
    -d|--dir) shift; DIR="${1:-}" ;;
    --dir=*) DIR="${1#*=}" ;;
    -r|--ref) shift; REF="${1:-main}" ;;
    --ref=*) REF="${1#*=}" ;;
    -f|--force) ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

command -v tar >/dev/null 2>&1 || { echo "error: tar is required" >&2; exit 1; }
if command -v curl >/dev/null 2>&1; then
  fetch() { curl -fsSL "$1" -o "$2"; }
elif command -v wget >/dev/null 2>&1; then
  fetch() { wget -q "$1" -O "$2"; }
else
  echo "error: curl or wget is required" >&2; exit 1
fi

if [ "$GLOBAL" = 1 ]; then BASE="${HOME:?HOME is not set}"; else BASE="$(pwd)"; fi

targets=""
add() { targets="$targets
$1"; }

if [ -n "$DIR" ]; then
  add "$DIR/$NAME"
else
  if [ -z "$AGENTS" ]; then
    for a in cursor claude agents; do
      [ -d "$BASE/.$a" ] && AGENTS="${AGENTS:+$AGENTS,}$a"
    done
    [ -n "$AGENTS" ] || AGENTS="agents"
  fi
  for a in $(printf '%s' "$AGENTS" | tr ',' ' '); do
    case "$a" in
      cursor) add "$BASE/.cursor/skills/$NAME" ;;
      claude|claude-code) add "$BASE/.claude/skills/$NAME" ;;
      agents|universal) add "$BASE/.agents/skills/$NAME" ;;
      all) add "$BASE/.cursor/skills/$NAME"; add "$BASE/.claude/skills/$NAME"; add "$BASE/.agents/skills/$NAME" ;;
      *) echo "error: unknown agent '$a' (use cursor, claude, agents, all)" >&2; exit 2 ;;
    esac
  done
fi

URL="${ADS_ARCHIVE_URL:-https://github.com/$REPO/archive/$REF.tar.gz}"
TMP="$(mktemp -d 2>/dev/null || mktemp -d -t ads)"
trap 'rm -rf "$TMP"' EXIT INT TERM

echo "Downloading $NAME ($REF)..."
fetch "$URL" "$TMP/src.tar.gz"
mkdir "$TMP/src"
tar -xzf "$TMP/src.tar.gz" -C "$TMP/src"
SRC="$(find "$TMP/src" -type f -path "*/skills/$NAME/SKILL.md" | head -n 1)"
[ -n "$SRC" ] || { echo "error: skill not found in archive" >&2; exit 1; }
SRC="$(dirname "$SRC")"

echo "$targets" | while IFS= read -r t; do
  [ -n "$t" ] || continue
  rm -rf "$t"
  mkdir -p "$t"
  cp -R "$SRC/." "$t/"
  echo "Installed: $t"
done

echo "Done. Restart your agent or open a new session; ask it to design or review an admin dashboard."
echo "Developed by Sharon Shalmiev and Miya - https://shalmievsharon.ru"
