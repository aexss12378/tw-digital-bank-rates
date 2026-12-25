#!/usr/bin/env bash
# 把目前的排名網頁當成示範版，放上 GitHub Pages（gh-pages 分支）。
# 用法：scripts/publish_demo.sh [資料夾，預設 data/exports]；加上 DRY_RUN=1 只產生、不上傳。
set -euo pipefail
cd "$(dirname "$0")/.."
exports="${1:-data/exports}"
[ -f "$exports/latest.json" ] || { echo "找不到 $exports/latest.json，請先更新利率" >&2; exit 1; }
site="$(mktemp -d)"

uv run rates --export-dir "$exports" --docs-dir "$site" build-site --demo

# 完整字體 4.7 MB，手機開網頁太慢，只留頁面用得到的字。
uv run --no-project --with fonttools --with brotli pyftsubset "$site/fonts/Huninn-Regular.ttf" \
  --text-file="$site/index.html" --unicodes="U+20-7E" --flavor=woff2 --layout-features="*" \
  --output-file="$site/fonts/Huninn-demo.woff2"
rm "$site/fonts/Huninn-Regular.ttf"
sed "s#fonts/Huninn-Regular.ttf#fonts/Huninn-demo.woff2#" "$site/index.html" > "$site/index.tmp"
mv "$site/index.tmp" "$site/index.html"
touch "$site/.nojekyll"
echo "示範版在 $site"
[ -z "${DRY_RUN:-}" ] || exit 0

remote="$(git remote get-url origin)"
name="$(git config user.name)"
email="$(git config user.email)"
git -C "$site" init -q -b gh-pages
git -C "$site" add -A
git -C "$site" -c user.name="$name" -c user.email="$email" commit -qm "Publish demo site"
git -C "$site" push -qf "$remote" gh-pages
echo "已推到 gh-pages，約一分鐘後生效"
