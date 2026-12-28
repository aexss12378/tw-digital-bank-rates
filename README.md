# 台灣數位帳戶活存利率排名

繁體中文｜[English](README.en.md)

在自己的電腦上，用你平常在用的 AI agent（能讀寫檔案、執行指令的 AI 助手，例如 Claude Code、Codex、OpenCode、Gemini CLI），整理台灣數位帳戶的活存優惠，看哪家最划算。

**[線上版](https://aexss12378.github.io/tw-digital-bank-rates/)**：不用安裝，手機就能開。利率每週一自動更新；抓不到官網的銀行先用上次的資料，並在卡片上寫日期。

- **排名**：一家一張卡片，照舊戶也有的利率排；新戶優惠是壓在下面的黃色券，寫能領多久，不會讓只有幾天的高利率排在最前面。
- **撲滿**：把你有的帳戶投進小豬，看每月大約領多少、哪一家快到期。
- **手機**：底部有「分錢、排名、我的」三個分頁，不用一直往下滑。
- **分錢**：按右下角的計算機，填總共有多少錢，先告訴你怎麼放進已經有的帳戶；想多開一家時，每家都寫出能多領多少、領到哪天，按一下才加入。
- **看得到也拿得到**：存摺會寫你用的是新戶還是舊戶的利率，投進去時按一下就能改；新戶優惠結束就自動改用舊戶利率。

不需要 API 金鑰，用的是你自己的 agent 和訂閱額度。你的帳戶與金額只存在自己的瀏覽器裡，不會上傳。清除瀏覽資料、換瀏覽器或搬動資料夾都可能讓紀錄消失，可以在「我的存摺」下面開啟自動備份（Chrome、Edge），選一次檔案，之後每次修改都會寫進去；其他瀏覽器在網頁最下面「下載備份」。要找回來就按「還原」。

## 開始使用

把這個連結貼給你的 AI agent：

```
https://github.com/aexss12378/tw-digital-bank-rates
```

就這樣。下載、安裝、抓網頁、讀優惠、核對，到打開排名網頁，都由 agent 做。之後想看最新利率，在專案資料夾打開 agent，說「更新利率」；網頁沒有變的銀行不會重讀。

agent 要能在你的電腦上讀寫檔案、執行指令，只能聊天的網頁版 AI 不行。目前完整測試過的是 Claude Code，其他 agent 應該也能用，但還沒有完整測過。

### 給 AI agent

使用者給你這個連結，就是想在自己的電腦上看台灣數位帳戶的活存利率排名。請直接幫他們完成，不要把步驟丟回去：

1. 下載專案：`git clone https://github.com/aexss12378/tw-digital-bank-rates.git`，放在目前的資料夾裡；已經下載過就在裡面執行 `git pull`。沒有 git 就下載 [ZIP](https://github.com/aexss12378/tw-digital-bank-rates/archive/refs/heads/main.zip) 並解壓縮。
2. 進入專案資料夾，讀 `.agents/skills/update-rates/SKILL.md`，照步驟做到打開網頁。缺少的工具（uv）也照裡面的說明裝好。
3. 告訴使用者前三名、讀不到的銀行，以及專案放在哪個資料夾。

## 資料可信嗎

網頁由 AI 讀，所以每個利率、額度和日期都必須附上原文，再由程式檢查：原文是不是真的在官網上、數字是不是一樣。核對沒過的會標示「資料待人工確認」。

程式檢查不了的是語意，例如 AI 漏掉一個條件，或把新戶優惠當成舊戶的。存錢之前，請點「前往官網」再看一次。

## 目前收錄

利率全部來自銀行自己的官網，不用新聞、部落格或比較網站的數字。網頁上每個利率點開，都看得到官網那句原文、出處和查閱日期。

| 銀行 | 數位帳戶 | 利率來源（官網） |
|---|---|---|
| 台新銀行 | Richart | [richart.tw](https://richart.tw/TSDIB_RichartWeb/discount/discount-details?discount=40) |
| 永豐銀行 | DAWHO | [dawho.tw](https://dawho.tw/about/saving/) |
| 王道銀行 | O-Bank | [o-bank.com](https://www.o-bank.com/zh-tw/retail/event/event-compaign) |
| 遠東商銀 | Bankee | [bankee.com.tw](https://www.bankee.com.tw/deposit.html) |
| 第一銀行 | iLEO | [ileolife.com](https://www.ileolife.com/) |
| LINE Bank | LINE Bank | [linebank.com.tw](https://www.linebank.com.tw/deposit/pocket-account) |
| 樂天國際銀行 | 樂天國際銀行 | [rakuten-bank.com.tw](https://www.rakuten-bank.com.tw/product/pay) |
| 將來銀行 | 將來銀行 | [nextbank.com.tw](https://www.nextbank.com.tw/) |
| 台北富邦 | 富邦數位帳戶 | [fubon.com](https://www.fubon.com/banking/event/deposit/FubonDSAPromotion/index.html) |
| 聯邦銀行 | New New Bank | [newnewbank.com.tw](https://newnewbank.com.tw/deposits2026.htm) |
| 凱基銀行 | Karry | [kgibank.com.tw](https://www.kgibank.com.tw/webpages/digital-deposit-nd3-campaign/index.html) |
| 元大銀行 | 元大數位帳戶 | [yuantabank.com.tw](https://www.yuantabank.com.tw/bankwebIMG/event/Bank_Act2026/savingrewards/index.html) |
| 上海商銀 | Cloud Bank | [apply.scsb.com.tw](https://apply.scsb.com.tw/content/cloudbank/index.html) |
| 臺灣企銀 | Hokii | [tbb.com.tw](https://www.tbb.com.tw/zh-tw/digital/hokii/digital-account/intro) |
| 合作金庫 | 合庫數位帳戶 | [tcb-bank.com.tw](https://www.tcb-bank.com.tw/personal-banking/deposit-exchange/twd-services/digital-demand-deposit/promotion-01) |
| 彰化銀行 | e財寶 | [bankchb.com](https://www.bankchb.com/frontend/bonusDetail.jsp?id=3359) |
| 板信銀行 | 祿寶i存 | [bop.com.tw](https://www.bop.com.tw/Announcement/AnnouncementDetail?aid=1466&scy=Infor&spe=Personal) |
| 臺灣銀行 | 臺銀數位帳戶 | [event.bot.com.tw](https://event.bot.com.tw/digital-deposit/campaign/6) |
| 土地銀行 | 土銀數位帳戶 | [landbank.com.tw](https://www.landbank.com.tw/Bulletin/Detail/4827b4f2-618c-436c-968d-ac9200a45092?code=H300) |
| 兆豐銀行 | MegaLite | [megabank.com.tw](https://www.megabank.com.tw/about/announcement/info/public/public-detail?sno=544d3fb1043c44b894e4eefb329fcfbe) |
| 華南銀行 | SnY | [hncb.com.tw](https://www.hncb.com.tw/wps/portal/HNCB/msg/co-management/pb-best-offer/c1/t1/116sny-new) |
| 台中銀行 | Lolly Bank | [lollybank.com.tw](https://www.lollybank.com.tw/newsDetail.html?id=820e48b0-f204-41c3-966c-2f6d18695c03) |

完整網址在 [`config/banks.yaml`](config/banks.yaml)。

### 查過但沒有收錄的

要查哪些銀行，依金管會的[數位存款帳戶統計](https://www.banking.gov.tw/ch/home.jsp?id=591&parentpath=0%2C590&mcustomize=multimessage_view.jsp&dataserno=201911270001&dtable=Disclosure)：2026 年 6 月底有 36 家銀行開辦，收了 22 家，以下是查過但沒收的 14 家。只收官網寫明給數位帳戶的優惠；一般實體帳戶也適用的不收。

| 銀行 | 沒收的原因（2026/12/25 查） |
|---|---|
| 玉山銀行 | 官網[寫明](https://www.esunbank.com/zh-tw/about/faq/content?q=online_account%2F030)數位帳戶用一般牌告利率，沒有另外的優惠 |
| 國泰世華 | [活存優惠](<https://www.cathaybk.com.tw/cathaybk/personal/campaigns/ebanking/secmission>)是給綁證券交割的帳戶，實體帳戶也適用，不是數位帳戶的優惠 |
| 中國信託 | [數位帳戶頁](<https://www.ctbcbank.com/twrbo/zh_tw/dep_index/dep_product/dep_degital_index.html>)沒看到臺幣活存優惠 |
| 滙豐銀行 | [有新戶優惠](<https://www.hsbc.com.tw/accounts/time-deposit/offers/extra/>)，但至少要存 75 萬元才有，這個工具還不能表示最低存款 |
| 渣打銀行 | [上一期活動](<https://service.standardchartered.com.tw/tw/ssl/campaign/casa/index.html>)到 2026/12/20 結束，還沒看到下一期 |
| 高雄銀行 | [官網](<https://ssl.bok.com.tw/hoyaa/hoyaa.html>)只有 2025 年的舊優惠，已經結束 |
| 星展銀行 | [官網](<https://www.dbs.com.tw/personal-zh/deposits/your-accounts/millennial-account>)寫明用一般牌告利率 |
| 瑞興銀行 | [利率表](<https://www.taipeistarbank.com.tw/DepositExchange/DepositRates>)上只有數位帳戶的牌告利率，沒有另外的優惠 |
| 新光、華泰、三信 | 在官網的數位帳戶相關頁面沒看到活存優惠 |
| 陽信銀行 | [有優惠](<https://www.sunnybank.com.tw/activityevent/20260701iSunny/web.html>)，到 2026/12/31 為止，但條款做成圖片，程式沒辦法核對原文 |
| 安泰銀行 | [最高 1.05%](<https://www.entiebank.com.tw/EntieWebMigrateFiles/1080424/1080424.htm>)，要存滿 20 萬元以上，這個工具還不能表示最低存款 |
| 京城銀行 | [goyee 帳戶頁](<https://goyee.ktb.com.tw/CUST/#/product/product1>)沒看到臺幣活存優惠 |

程式會標明自己是自動讀取，不會假裝成一般瀏覽器。程式讀不到的官網（臺灣銀行、台中銀行），由你的 agent 用真正的瀏覽器打開；沒有瀏覽器可用時會略過這兩家。

官網只寫「牌告利率加碼多少」時，目前的牌告利率取自[中央銀行的公開資料](https://data.gov.tw/dataset/9464)。

只收官方網頁、不登入就看得到的內容。活動網址有時會換，抓不到時 agent 會告訴你。想增加銀行，請 agent 照 `AGENTS.md` 的「新增銀行」做。

## 指令

agent 會自己執行，你也可以手動用：

| 指令 | 作用 |
|---|---|
| `uv run rates prepare` | 抓網頁，列出 agent 要讀的檔案 |
| `uv run rates finish` | 核對讀取結果並產生網頁 |
| `uv run rates open` | 打開網頁 |

## 授權

程式採用 [MIT 授權](LICENSE)，可以自由使用和修改，只要保留原本的授權文字。`src/app/site/icons/` 裡的銀行圖示不在授權範圍內，權利屬於各銀行。網頁字體是 justfont 的[粉圓](https://github.com/justfont/Huninn)，採用 [SIL Open Font License](src/app/site/fonts/OFL.txt)。

## 聲明

本專案與各銀行無關，商標屬於各銀行。利率可能隨時變動，實際以銀行公告為準；內容不是投資或理財建議。
