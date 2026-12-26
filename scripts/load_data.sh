#!/usr/bin/env bash
# 從 data 分支拿回上次的利率和讀取結果，沒變的網頁就不用重讀。
set -euo pipefail
cd "$(dirname "$0")/.."
folder="$(mktemp -d)"
git fetch -q origin data
git archive FETCH_HEAD | tar -x -C "$folder"
mkdir -p data/exports data/readings
cp "$folder/latest.json" data/exports/latest.json
cp -R "$folder/readings/." data/readings/
