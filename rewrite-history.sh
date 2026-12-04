#!/usr/bin/env bash
# Remove Claude attribution lines from commit messages and force-push.
# Usage: REWRITE_AUTHOR=0|1 CLEAN_PRS=0|1 DRY_RUN=0|1 ./rewrite-history.sh
# Needs: git, python3, gh (only for CLEAN_PRS). strip_attribution.py must sit next to this script.
set -euo pipefail

OWNER=ducminhquan
REPOS=(qr-code-styling lich-cong-giao-pwa)
REWRITE_AUTHOR=${REWRITE_AUTHOR:-0}
CLEAN_PRS=${CLEAN_PRS:-0}
DRY_RUN=${DRY_RUN:-1}
WORK=${WORK:-$(mktemp -d)}

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

for r in "${REPOS[@]}"; do
  echo "=== $r"
  dir="$WORK/$r.git"
  git clone --mirror -q "https://github.com/$OWNER/$r.git" "$dir"
  cd "$dir"
  # Keep PR refs (read-only on GitHub) and backup branches out of the rewrite.
  git for-each-ref --format='delete %(refname)' refs/pull refs/heads/backup | git update-ref --stdin
  git for-each-ref --format='%(refname)' refs/heads refs/tags | while read -r ref; do echo "$ref $(git rev-parse "$ref^{tree}")"; done > ../$r.before
  if [ "$REWRITE_AUTHOR" = 1 ]; then python3 "$SCRIPT_DIR/strip_attribution.py" --author; else python3 "$SCRIPT_DIR/strip_attribution.py"; fi
  # Verify: every branch/tag keeps exactly the same file tree.
  while read -r ref old; do
    [ "$old" = "$(git rev-parse "$ref^{tree}")" ] || { echo "TREE MISMATCH on $ref"; exit 1; }
  done < ../$r.before
  echo "trees identical on $(wc -l < ../$r.before | tr -d ' ') branches/tags"
  left=$(git log --all --format=%B | grep -ciE 'co-authored-by: claude|claude-session|claude\.ai/code/session' || true)
  echo "attribution lines left: $left"
  [ "$left" = 0 ] || exit 1
  if [ "$DRY_RUN" = 1 ]; then
    git push --dry-run --force "https://github.com/$OWNER/$r.git" 'refs/heads/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
  else
    git push --force "https://github.com/$OWNER/$r.git" 'refs/heads/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
  fi
  cd "$WORK"
done

if [ "$CLEAN_PRS" = 1 ]; then
  if [ "$DRY_RUN" = 1 ]; then python3 "$SCRIPT_DIR/clean_pr_bodies.py" "$OWNER/qr-code-styling"; else python3 "$SCRIPT_DIR/clean_pr_bodies.py" "$OWNER/qr-code-styling" --apply; fi
fi
echo "done (DRY_RUN=$DRY_RUN). Work dir: $WORK"
