#!/bin/sh
# Used by the GitHub workflows: save the league folder, the site's name from the setup form, and a new version of the project if latest.py got one.
set -e
git add league wrangler.jsonc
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
