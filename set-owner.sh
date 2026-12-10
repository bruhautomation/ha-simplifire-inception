#!/usr/bin/env bash
# Fill in your GitHub username everywhere it's needed, then delete this script.
# Usage: ./set-owner.sh your-github-username
set -euo pipefail
owner="${1:?Usage: ./set-owner.sh your-github-username}"
sed -i "s#OWNER#${owner}#g" README.md custom_components/simplifire_inception/manifest.json
python3 - "$owner" <<'PY'
import json, sys
p = "custom_components/simplifire_inception/manifest.json"
m = json.load(open(p))
m["codeowners"] = ["@" + sys.argv[1]]
json.dump(m, open(p, "w"), indent=2)
open(p, "a").write("\n")
PY
git rm -q --cached set-owner.sh 2>/dev/null || true
rm -- "$0"
echo "Done. Review with: git diff"
