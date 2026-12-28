# 台灣數位帳戶活存利率排名

這是在使用者自己電腦上執行的工具：程式抓銀行官方網頁，AI agent 讀出優惠，程式核對引用原文，最後產生排名和存錢筒網頁。任何能讀寫檔案、執行指令的 agent 都能用。

## 使用者想更新或查看利率時

照 `.agents/skills/update-rates/SKILL.md` 的步驟做（你的工具不支援 skill 時，直接讀這個檔案）。簡單說：

```bash
uv sync                # 第一次才需要；沒有 uv 就先照 SKILL.md 的「安裝 uv」裝好
uv run rates prepare   # 抓網頁，列出要你讀的檔案
# 你讀 data/pages/*.txt，寫 data/readings/*.json
uv run rates finish    # 核對並產生網頁
uv run rates open      # 打開網頁
```

## 修改程式時

- 不要直接改 `main`。從最新的 `main` 開分支，一個分支只做一件事，commit 後推上去開 PR。GitHub 的檢查通過、使用者同意後才合併；合併後會更新線上網頁。
- 一律用 `uv run`，不要用 `python`、`python3`、`pip`、`pip3`。
- 改完執行 `uv run ruff format src tests`，再執行 `scripts/check.sh`（需要 Node.js 和 Google Chrome）。它檢查寫法、型別和所有測試，也會用 Chrome 打開網頁，把每個按鈕按過。GitHub 跑同一支，沒過就不會更新線上的網頁。
- 檢查沒過就修程式，不要放寬檢查。修錯誤時，先加一個會因為這個錯誤而沒過的測試；畫面和操作的測試放在 `tests/test_page_in_browser.py`。
- 給網頁的欄位寫在 `site/build_site.py` 的 `PageOffer`、`PageBank`。`site/page-data.d.ts` 是測試依這些欄位和樣板的 id 產生的，不要手改；改了欄位或 id 後，第一次檢查會更新它並顯示沒過，再跑一次就好。每個優惠的 `tags`（新戶、舊戶、要做任務……）是固定的代碼，規則只寫在 `src/app/tags.py`，要篩選就用它。
- 網頁程式分成 `site/logic.js`（日期、分錢、排名的計算）和 `site/page/`（畫面，一個功能一個檔案，第一行寫著負責什麼）。它們依 `page.html.j2` 裡的順序放進同一個 `<script>`，所以不用 `import`，名稱也不能重複；新增檔案時要寫進樣板，放在 `start.js` 前面。
- 引用核對（`src/app/readers/reading.py`）是資料可信的關鍵，不要為了讓資料通過而放寬。
- 到期日和分錢（`site/logic.js`）改動後，`tests/test_correctness.py` 一定要過：日期用銀行官網自己的範例核對，分錢和「所有放法試一遍」的結果比對。新的起算方式要連同官網範例一起加進測試。
- 網頁的卡片不使用左側粗色裝飾線（`border-left`、`border-l-*`，或用陰影、偽元素畫出的同樣效果）。
- 網頁不使用紫藍漸層，也不使用發光的圓角按鈕（按鈕外圍加光暈或彩色陰影）。按鈕用單色底或細框。

### 資料怎麼流動

| 步驟 | 程式 | 產出 |
|---|---|---|
| 抓網頁 | `commands/fetch.py`、`fetchers/http_fetcher.py` | `data/raw/`、`data/browser/` |
| 列出要讀的 | `commands/agent_flow.py` | `data/pages/*.txt` |
| agent 讀 | `.agents/skills/update-rates/SKILL.md` | `data/readings/*.json`（檔名帶網頁內容的指紋，網頁變了就要重讀） |
| 另一個 agent 再讀一次（可以不做） | 同上 | `data/readings/second/*.json` |
| 核對、比對兩次讀取、整理 | `readers/reading.py`、`commands/extract.py` | `data/exports/latest.json` |
| 比較 | `diffing.py` | `data/exports/changes.json` |
| 產生網頁 | `site/build_site.py`、`site/page.html.j2` | `docs/` |

還沒有 agent 讀取結果時，Richart 會退回 `parsers/banks/` 裡的規則 parser；其他銀行沒有設定規則 parser。

使用者在網頁上的紀錄存在瀏覽器的 localStorage（`site/page/record.js`），可以自動備份到使用者選的檔案、下載備份和還原。舊版存在個人資料夾的 `.tw-digital-bank-rates/my-accounts.json`，`rates open` 會用 `records.py` 放一份 `docs/move.js`，讓網頁搬進瀏覽器。這些都是私人資料，agent 不要讀取；測試時用環境變數 `RATES_HOME` 換到別的資料夾。

`data/`、`docs/` 的內容都是在各自電腦上產生的，不放進 git，更新工具時才不會衝突。

### 線上版（只有專案維護者需要）

`.github/workflows/update.yml` 每週一更新線上版，在 GitHub 的 Actions 頁面按 Run workflow 可以馬上更新。改了程式並推上 `main`，也會用現有的利率重做網頁。每次都先跑 `scripts/check.sh`，沒過就停下來，線上保留原本的網頁。

| 步驟 | 程式 |
|---|---|
| 拿回上次的利率和讀取結果（`data` 分支） | `scripts/load_data.sh` |
| 抓網頁，請 Claude 讀內容有變的 | `rates prepare`、`scripts/read_pages.sh` |
| 核對；抓不到或沒通過的銀行整家沿用上次的資料 | `rates finish --keep-last` |
| 存回 `data` 分支，把網頁放上 `gh-pages` 分支 | `scripts/save_data.sh`、`scripts/publish_site.sh` |

- Claude 的通行碼放在 GitHub secret `CLAUDE_CODE_OAUTH_TOKEN`，用 `claude setup-token` 產生，一年要換一次。不要寫進檔案或對話。
- 讀網頁的工作沒有寫入專案的權限，Claude 也不能執行指令或上網。不要放寬。
- 核對沒過，或某一家超過 30 天抓不到時，其他銀行照樣更新，但這次執行會標成失敗，GitHub 會寄信。
- `tests/test_yearly.py` 是時間到了就要補的資料，例如明年的國定假日。它在網頁更新以後才執行，沒過只會寄信，不會擋住利率更新。
- 上海商銀不接受 GitHub 的電腦連線；臺灣企銀有時會跳出機器人檢查，不要讓程式去通過它。要更新這兩家，就在自己的電腦照上面的步驟更新利率，`finish` 沒有警告後執行 `scripts/save_data.sh`。

### 新增銀行

只收官網寫明給**數位帳戶**（線上開立）的優惠；一般實體帳戶也適用的不收。

1. 在 `config/banks.yaml` 加一筆：`bank_id`、`display_name`、`account_name`、`enabled`、`sources`。
2. 每個 `sources` 填銀行**官方**網址：
   - `must_contain`：正常網頁一定會有的字，用來發現網址換了內容或抓到攔截頁。
   - `type: pdf`：網址是 PDF 時使用，`page_url` 填放附件的網頁。
   - `type: browser`：程式讀不到、要用真正的瀏覽器打開時使用。文字存在 `data/browser/`，超過一天要重存。用 `uv run --group browser rates prepare` 時，程式會自己開 Chrome 存好。
   - `posted_rate`：官網只寫「牌告利率加碼多少」時使用，或要多放錢才給優惠、多放的部分照牌告利率計息時使用，會從中央銀行的[公開資料](https://data.gov.tw/dataset/9464)補上目前的牌告利率。
   - `type: json`：網址是資料介面時使用，並用 `page_url` 填給人看的網址。
3. 可以把官方圖示放在 `src/app/site/icons/{bank_id}.png`（或 `.svg`）。沒有圖示時，網頁會顯示名稱的第一個字。
4. 照上面的流程更新一次，和官網對照結果。
