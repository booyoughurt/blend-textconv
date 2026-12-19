#!/bin/sh
# Print a Markdown summary of every .blend file changed between BASE and HEAD.
# Used by action.yml; also handy locally:  sh pr-summary.sh origin/main > summary.md
BASE="${1:?usage: pr-summary.sh BASE_REF}"
files=$(git diff --name-only "$BASE"...HEAD -- '*.blend')
echo "## .blend changes"
[ -z "$files" ] && { echo "No .blend files changed."; exit 0; }
echo "$files" | while IFS= read -r f; do
  echo; echo "### \`$f\`"; echo; echo '```diff'
  git diff "$BASE"...HEAD -- "$f" | sed '1,/^+++ /d'   # drop git's header lines
  echo '```'
done
