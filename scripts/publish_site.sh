#!/usr/bin/env bash
# 由 GitHub 執行（.github/workflows/update.yml）：把 data/exports 的利率做成網頁，放上 gh-pages 分支。
# 在自己電腦上想看結果，加上 DRY_RUN=1，只產生、不上傳。
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f data/exports/latest.json ] || { echo "找不到 data/exports/latest.json" >&2; exit 1; }
site="$(mktemp -d)"

uv run rates --docs-dir "$site" build-site --online

# woff2 比較小，手機開得快。
uv run --no-project --with fonttools --with brotli pyftsubset "$site/fonts/Huninn-Regular.ttf" \
  --text-file="$site/index.html" --unicodes="U+20-7E" --flavor=woff2 --layout-features="*" \
  --output-file="$site/fonts/Huninn-online.woff2"
rm "$site/fonts/Huninn-Regular.ttf"
sed "s#fonts/Huninn-Regular.ttf#fonts/Huninn-online.woff2#" "$site/index.html" > "$site/index.tmp"
mv "$site/index.tmp" "$site/index.html"
touch "$site/.nojekyll"
echo "網頁在 $site"
[ -z "${DRY_RUN:-}" ] || exit 0

scripts/push_folder.sh "$site" gh-pages "Publish site"
