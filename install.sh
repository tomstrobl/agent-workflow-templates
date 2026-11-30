#!/bin/sh
# Install the agent workflow into a project.
#
#   ./install.sh /path/to/project            # copy what is missing, never overwrite
#   ./install.sh /path/to/project --update   # also replace the generic files (skills, hooks) with this version
#
# Files a project fills in (.claude/workflow.json, .claude/workflow.md, the backlog's list,
# .claude/rules/*) are never overwritten, also not with --update.
# Afterwards, open Claude Code in the project and run /workflow-setup.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
SRC="$HERE/template"
[ $# -ge 1 ] || { echo "usage: $0 <project dir> [--update]" >&2; exit 2; }
DST=$(cd "$1" && pwd)
UPDATE=0
[ "${2:-}" = "--update" ] && UPDATE=1
git -C "$DST" rev-parse --show-toplevel >/dev/null 2>&1 || { echo "$DST is not a git repository (git init first)" >&2; exit 1; }

copied=0; kept=0; updated=0
# Files the project owns once installed: never replaced.
owned() {
  case "$1" in
    .claude/workflow.json|.claude/workflow.md|.claude/skills/backlog/SKILL.md|.claude/rules/*|.claude/skills/ideas/ranking.md) return 0 ;;
    *) return 1 ;;
  esac
}
cd "$SRC"
for f in $(find .claude -type f ! -name .DS_Store | sed 's|^\./||' | sort); do
  [ "$f" = ".claude/settings.json" ] && continue
  # The example rule is only a start: never bring it back into a project that has rules of its own.
  if [ "$f" = ".claude/rules/example-topic.md" ] && [ ! -e "$DST/$f" ] && [ -d "$DST/.claude/rules" ] \
     && [ -n "$(ls -A "$DST/.claude/rules" 2>/dev/null)" ]; then
    kept=$((kept + 1)); continue
  fi
  if [ ! -e "$DST/$f" ]; then
    mkdir -p "$DST/$(dirname "$f")"; cp -p "$f" "$DST/$f"; copied=$((copied + 1))
  elif [ $UPDATE = 1 ] && ! owned "$f" && ! cmp -s "$f" "$DST/$f"; then
    cp -p "$f" "$DST/$f"; updated=$((updated + 1))
  else
    kept=$((kept + 1))
  fi
done
chmod +x "$DST"/.claude/hooks/*.py "$DST"/.claude/skills/literature/pipeline/*.sh 2>/dev/null || true

# Merge the hooks into .claude/settings.json, keeping everything already there.
python3 - "$SRC/.claude/settings.json" "$DST/.claude/settings.json" <<'EOF'
import json, os, sys
src, dst = sys.argv[1], sys.argv[2]
new = json.load(open(src))
cur = json.load(open(dst)) if os.path.exists(dst) else {}
hooks = cur.setdefault('hooks', {})
added = 0
for event, entries in new['hooks'].items():
    have = hooks.setdefault(event, [])
    known = {h['command'] for e in have for h in e.get('hooks', [])}
    for e in entries:
        if not any(h['command'] in known for h in e['hooks']):
            have.append(e); added += 1
json.dump(cur, open(dst, 'w'), indent=2); open(dst, 'a').write('\n')
print(f'settings.json: {added} hook entries added')
EOF

# Keep run state out of git.
GI="$DST/.gitignore"
touch "$GI"
for line in ".claude/state/" ".claude/overnight/" ".claude/bughunt/" ".claude/worktrees/"; do
  grep -qxF "$line" "$GI" || { [ -s "$GI" ] && [ "$(tail -c1 "$GI")" != "" ] && echo >> "$GI"; echo "$line" >> "$GI"; }
done

# The CLAUDE.md section, between markers so --update can replace it.
CM="$DST/CLAUDE.md"
if [ -f "$CM" ] && grep -q 'agent-workflow:start' "$CM"; then
  if [ $UPDATE = 1 ]; then
    python3 - "$CM" "$HERE/template/CLAUDE.workflow.md" <<'EOF'
import re, sys
cm, sec = sys.argv[1], open(sys.argv[2]).read().strip()
t = open(cm).read()
open(cm, 'w').write(re.sub(r'<!-- agent-workflow:start -->.*?<!-- agent-workflow:end -->', lambda m: sec, t, flags=re.S))
EOF
    echo "CLAUDE.md: section replaced"
  else
    echo "CLAUDE.md: section already there"
  fi
else
  { [ -s "$CM" ] && echo; cat "$HERE/template/CLAUDE.workflow.md"; } >> "$CM"
  echo "CLAUDE.md: section added"
fi

echo "files: $copied copied, $updated updated, $kept kept"
echo
echo "Next: open Claude Code in $DST and run /workflow-setup"
