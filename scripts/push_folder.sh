#!/usr/bin/env bash
# 把一個資料夾的內容變成某個分支的最新版本；內容沒變就不推。用法：push_folder.sh 資料夾 分支 說明
set -euo pipefail
folder="$1" branch="$2" message="$3"
cd "$(dirname "$0")/.."
case "$branch" in gh-pages | data) ;; *) echo "只能推到 gh-pages 或 data" >&2; exit 1 ;; esac

# 用臨時的索引，不動到目前的檔案和分支。
index="$(mktemp -d)/index"
export GIT_INDEX_FILE="$index"
git --work-tree="$folder" add -A -f .
tree="$(git write-tree)"
parent=()
if git fetch -q origin "$branch" 2>/dev/null; then
  [ "$(git rev-parse 'FETCH_HEAD^{tree}')" != "$tree" ] || { echo "$branch 沒有改變"; exit 0; }
  parent=(-p "$(git rev-parse FETCH_HEAD)")
fi
commit="$(git commit-tree "$tree" ${parent[@]+"${parent[@]}"} -m "$message")"
git push -q origin "$commit:refs/heads/$branch"
echo "已更新 $branch"
