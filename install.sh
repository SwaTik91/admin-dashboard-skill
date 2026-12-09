#!/bin/sh
# Sharon Skills - installer for the "admin-dashboard-design" and "geo-ru" agent skills.
# Developed by Sharon Shalmiev and Miya - https://shalmievsharon.ru
# Repository: https://github.com/SwaTik91/sharon-skills  (MIT License)
#
# One command:
#   curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh
#
# Options (pass after "sh -s --" when piping):
#   -g, --global        install for the current user (~/.cursor, ~/.claude, ~/.agents)
#   -a, --agent LIST    comma list: cursor, claude, agents, all   (default: auto-detect)
#   -d, --dir PATH      install into PATH/<skill> (overrides --agent)
#   -s, --skill NAME    admin-dashboard-design, geo-ru, or all (default: admin-dashboard-design)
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

DEFAULT_SKILL="admin-dashboard-design"
SKILLS=""
REPO="SwaTik91/sharon-skills"
REF="main"
GLOBAL=0
AGENTS=""
DIR=""

usage() {
  cat <<'EOT'
Sharon Skills installer (admin-dashboard-design, geo-ru). Developed by Sharon Shalmiev and Miya, https://shalmievsharon.ru
Usage: curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- [options]
  -g, --global        install for the current user (~/.cursor, ~/.claude, ~/.agents)
  -a, --agent LIST    comma list: cursor, claude, agents, all (default: auto-detect)
  -d, --dir PATH      install into PATH/<skill> (overrides --agent)
  -s, --skill NAME    admin-dashboard-design, geo-ru, or all (default: admin-dashboard-design)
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
    -s|--skill) shift; SKILLS="${1:-}" ;;
    --skill=*) SKILLS="${1#*=}" ;;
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

case "${SKILLS:-$DEFAULT_SKILL}" in
  admin-dashboard-design|geo-ru) SKILLS="${SKILLS:-$DEFAULT_SKILL}" ;;
  all) SKILLS="admin-dashboard-design,geo-ru" ;;
  *) echo "error: unknown skill '$SKILLS' (use admin-dashboard-design, geo-ru, all)" >&2; exit 2 ;;
esac

if [ "$GLOBAL" = 1 ]; then BASE="${HOME:?HOME is not set}"; else BASE="$(pwd)"; fi

targets=""
add() { targets="$targets
$1"; }

if [ -n "$DIR" ]; then
  add "$DIR"
else
  if [ -z "$AGENTS" ]; then
    for a in cursor claude agents; do
      [ -d "$BASE/.$a" ] && AGENTS="${AGENTS:+$AGENTS,}$a"
    done
    [ -n "$AGENTS" ] || AGENTS="agents"
  fi
  for a in $(printf '%s' "$AGENTS" | tr ',' ' '); do
    case "$a" in
      cursor) add "$BASE/.cursor/skills" ;;
      claude|claude-code) add "$BASE/.claude/skills" ;;
      agents|universal) add "$BASE/.agents/skills" ;;
      all) add "$BASE/.cursor/skills"; add "$BASE/.claude/skills"; add "$BASE/.agents/skills" ;;
      *) echo "error: unknown agent '$a' (use cursor, claude, agents, all)" >&2; exit 2 ;;
    esac
  done
fi

URL="${ADS_ARCHIVE_URL:-https://github.com/$REPO/archive/$REF.tar.gz}"
TMP="$(mktemp -d 2>/dev/null || mktemp -d -t ads)"
trap 'rm -rf "$TMP"' EXIT INT TERM

echo "Downloading skills ($REF)..."
fetch "$URL" "$TMP/src.tar.gz"
mkdir "$TMP/src"
tar -xzf "$TMP/src.tar.gz" -C "$TMP/src"

for skill in $(printf '%s' "$SKILLS" | tr ',' ' '); do
  SRC="$(find "$TMP/src" -type f -path "*/skills/$skill/SKILL.md" | head -n 1)"
  [ -n "$SRC" ] || { echo "error: skill '$skill' not found in archive" >&2; exit 1; }
  SRC="$(dirname "$SRC")"
  echo "$targets" | while IFS= read -r base; do
    [ -n "$base" ] || continue
    t="$base/$skill"
    rm -rf "$t"
    mkdir -p "$t"
    cp -R "$SRC/." "$t/"
    echo "Installed: $t"
  done
done

echo "Done. Restart your agent or open a new session to use the installed skill(s)."
echo "Developed by Sharon Shalmiev and Miya - https://shalmievsharon.ru"
