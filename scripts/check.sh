#!/usr/bin/env bash
# 全部的檢查。GitHub 也跑這一支（.github/workflows/test.yml），沒過就不會更新線上的網頁。
# 需要 uv、Node.js 和 Google Chrome；少了哪個就算沒過，不會默默跳過。
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

logs="$(mktemp -d)"
trap 'rm -rf "$logs"' EXIT
names=() pids=()
# 各項互不相干，同時跑；沒過的才印出內容。
check() {
  local name="$1"
  shift
  "$@" >"$logs/${#names[@]}" 2>&1 &
  names+=("$name")
  pids+=("$!")
}
not_in_git() {
  # 每台電腦自己產生的檔案，放進 git 就會在更新時衝突。
  local found
  found="$(git ls-files data docs)" || return 1
  [ -z "$found" ] || { echo "這些檔案不該放進 git："; echo "$found"; return 1; }
}

uv sync --frozen --quiet --group check || exit 1
run=(uv run --no-sync)
export NO_SKIP=1

check "產生的檔案沒有放進 git" not_in_git
check "Python 規則（ruff check）" "${run[@]}" ruff check src tests
check "Python 排版（ruff format）" "${run[@]}" ruff format --check src tests
check "Python 型別（mypy）" "${run[@]}" mypy
check "網頁程式型別（tsc）" npx --yes --package typescript@7.1.2 tsc
check "測試" "${run[@]}" pytest --ignore tests/test_page_in_browser.py --ignore tests/test_yearly.py
check "打開網頁測試" "${run[@]}" pytest -n 2 --dist worksteal tests/test_page_in_browser.py

failed=0
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then
    echo "通過　${names[$i]}"
  else
    echo "沒過　${names[$i]}"
    cat "$logs/$i"
    failed=1
  fi
done
exit "$failed"
