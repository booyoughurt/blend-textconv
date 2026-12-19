#!/bin/sh
# Print a Markdown summary of every .blend file changed between BASE and HEAD.
# Used by action.yml; also handy locally:  sh pr-summary.sh origin/main > summary.md
# Exits 1 if any file could not be converted, so CI shows the problem instead of hiding it.
BASE="${1:?usage: pr-summary.sh BASE_REF}"
files=$(git diff --name-only "$BASE"...HEAD -- '*.blend')
echo "## .blend changes"
[ -z "$files" ] && { echo "No .blend files changed."; exit 0; }
status=0
err=$(mktemp)
for f in $files; do
  echo; echo "### \`$f\`"; echo
  # No textconv cache here: it writes a git note, which fails on CI runners with no git identity.
  if out=$(git -c diff.blend.cachetextconv=false diff "$BASE"...HEAD -- "$f" 2>"$err") && ! grep -q "blend-textconv:" "$err"; then
    echo '```diff'; printf '%s\n' "$out" | sed '1,/^+++ /d'; echo '```'
  else
    status=1
    echo "> [!WARNING]"; echo "> Could not convert this file:"; echo '```'; cat "$err"; echo '```'
    cat "$err" >&2
  fi
done
rm -f "$err"
exit $status
