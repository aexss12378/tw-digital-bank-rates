#!/usr/bin/env bash
# 把這次的利率和讀取結果存到 data 分支，GitHub 每週更新時從這裡接著做。
# 只有這兩種資料，沒有任何個人紀錄。在自己電腦更新完利率後也可以執行，會請 GitHub 重做網頁。
set -euo pipefail
cd "$(dirname "$0")/.."
folder="$(mktemp -d)"
when() { uv run python -c 'import json,sys; print(json.load(open(sys.argv[1]))["generated_at"])' "$1"; }

if git fetch -q origin data 2>/dev/null; then
  git archive FETCH_HEAD | tar -x -C "$folder"
  # 舊的不能蓋掉新的。
  if [[ "$(when data/exports/latest.json)" < "$(when "$folder/latest.json")" ]]; then
    echo "線上的利率比較新，不覆蓋。請先更新利率。" >&2
    exit 1
  fi
fi
mkdir -p "$folder/readings"
cp -R data/readings/. "$folder/readings/"
cp data/exports/latest.json "$folder/latest.json"
scripts/push_folder.sh "$folder" data "Save rates"

[ -z "${GITHUB_ACTIONS:-}" ] || exit 0
gh workflow run update.yml -R "$(git remote get-url origin | sed -E 's#.*github.com[:/]##; s#\.git$##')" -f read=false
