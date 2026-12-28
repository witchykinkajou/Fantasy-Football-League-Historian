#!/bin/sh
# Used by the GitHub workflows: save the league folder if anything in it changed.
set -e
git add league
if git diff --cached --quiet; then
  echo "Nothing changed."
  exit 0
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -q -m "$1"
git pull -q --rebase
git push -q
echo "Saved."
