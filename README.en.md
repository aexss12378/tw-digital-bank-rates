# Taiwan Digital Bank Savings Rates

[繁體中文](README.md) | English

Use the AI agent you already have (an assistant that can read and write files and run commands, such as Claude Code, Codex, OpenCode or Gemini CLI) to collect savings offers from Taiwan's digital banks and see which one pays the most. Everything runs on your own computer.

**[Try it online](https://aexss12378.github.io/tw-digital-bank-rates/)**: nothing to install, works on a phone. Rates update every Monday. If a bank's site cannot be read, its card keeps the last rates and shows their date.

- **Ranking**: one card per bank, ordered by the rate existing customers get. The offer for new customers is a yellow coupon tucked under the card that says how long it lasts, so a high rate that lasts only a few days never tops the list.
- **Piggy bank**: drop in the accounts you have to see roughly how much you earn each month and which offers end soon.
- **Split your money**: open the calculator and enter your total. It fills the accounts you already have first, then shows how much more you would earn by opening each new one; tap to add it.
- **On a phone**: three tabs at the bottom keep the split, the rankings, and your accounts apart.
- **Rates you can actually get**: the passbook says whether it uses the new-customer or the existing-customer rate, lets you change that with one tap, and switches to existing-customer rates when that offer ends.

No API key is needed. It uses your own agent and its plan. Your accounts and amounts stay in your own browser and are never uploaded. Clearing browsing data, switching browsers or moving the folder can lose them, so turn on 開啟自動備份 (automatic backup, Chrome and Edge) under your accounts: pick a file once and every change is written to it. In other browsers use 下載備份 (download backup) at the bottom of the page. 還原 (restore) brings a backup back.

The web page itself is in Traditional Chinese only.

## Getting started

Paste this link to your AI agent:

```
https://github.com/aexss12378/tw-digital-bank-rates
```

That is all. The agent downloads and installs everything, reads the bank pages, has the quotes checked and opens the ranking page. For the latest rates later on, open your agent in the project folder and say "update the rates". Pages that have not changed are not read again.

The agent must be able to read and write files and run commands on your computer; a chat-only web assistant will not work. Claude Code is the only agent tested from start to finish so far. Others should work, but have not been fully tested.

### For AI agents

A user who gives you this link wants to see the ranking of Taiwan's digital bank savings rates on their own computer. Do it for them instead of handing the steps back:

1. Download the project into the current folder: `git clone https://github.com/aexss12378/tw-digital-bank-rates.git`. If it is already there, run `git pull` inside it. Without git, download and unpack the [ZIP](https://github.com/aexss12378/tw-digital-bank-rates/archive/refs/heads/main.zip).
2. In the project folder, read `.agents/skills/update-rates/SKILL.md` and follow it until the page is open. It also explains how to install uv if that is missing.
3. Tell the user the top three banks, any banks you could not read, and where the project folder is.

## Can I trust the data?

An AI reads the pages, so every rate, limit and date must come with a quote from the original. The program then checks that the quote is really on the bank's page and that the numbers match. Anything that fails is marked on the page as needing a manual check.

The program cannot check meaning. It will not notice if the AI missed a condition, or took a new-customer offer for an existing-customer one. Check the bank's own page before you move money.

## Banks covered

Every rate comes from the bank's own website, never from news, blogs or comparison sites. Open any card to see the sentence it came from, a link to the page and the date it was checked.

| Bank | Account | Official source |
|---|---|---|
| Taishin | Richart | [richart.tw](https://richart.tw/TSDIB_RichartWeb/discount/discount-details?discount=40) |
| SinoPac | DAWHO | [dawho.tw](https://dawho.tw/about/saving/) |
| O-Bank | O-Bank | [o-bank.com](https://www.o-bank.com/zh-tw/retail/event/event-compaign) |
| Far Eastern | Bankee | [bankee.com.tw](https://www.bankee.com.tw/deposit.html) |
| First Bank | iLEO | [ileolife.com](https://www.ileolife.com/) |
| LINE Bank | LINE Bank | [linebank.com.tw](https://www.linebank.com.tw/deposit/pocket-account) |
| Rakuten | Rakuten | [rakuten-bank.com.tw](https://www.rakuten-bank.com.tw/product/pay) |
| NEXT Bank | NEXT Bank | [nextbank.com.tw](https://www.nextbank.com.tw/) |
| Taipei Fubon | Fubon digital account | [fubon.com](https://www.fubon.com/banking/event/deposit/FubonDSAPromotion/index.html) |
| Union Bank of Taiwan | New New Bank | [newnewbank.com.tw](https://newnewbank.com.tw/deposits2026.htm) |
| KGI Bank | Karry | [kgibank.com.tw](https://www.kgibank.com.tw/webpages/digital-deposit-nd3-campaign/index.html) |
| Yuanta | Yuanta digital account | [yuantabank.com.tw](https://www.yuantabank.com.tw/bankwebIMG/event/Bank_Act2026/savingrewards/index.html) |
| Shanghai Commercial & Savings | Cloud Bank | [apply.scsb.com.tw](https://apply.scsb.com.tw/content/cloudbank/index.html) |
| Taiwan Business Bank | Hokii | [tbb.com.tw](https://www.tbb.com.tw/zh-tw/digital/hokii/digital-account/intro) |
| Taiwan Cooperative Bank | TCB digital account | [tcb-bank.com.tw](https://www.tcb-bank.com.tw/personal-banking/deposit-exchange/twd-services/digital-demand-deposit/promotion-01) |
| Chang Hwa | e財寶 | [bankchb.com](https://www.bankchb.com/frontend/bonusDetail.jsp?id=3359) |
| Bank of Panhsin | 祿寶i存 | [bop.com.tw](https://www.bop.com.tw/Announcement/AnnouncementDetail?aid=1466&scy=Infor&spe=Personal) |
| Bank of Taiwan | Bank of Taiwan digital account | [event.bot.com.tw](https://event.bot.com.tw/digital-deposit/campaign/6) |
| Land Bank | Land Bank digital account | [landbank.com.tw](https://www.landbank.com.tw/Bulletin/Detail/4827b4f2-618c-436c-968d-ac9200a45092?code=H300) |
| Mega | MegaLite | [megabank.com.tw](https://www.megabank.com.tw/about/announcement/info/public/public-detail?sno=544d3fb1043c44b894e4eefb329fcfbe) |
| Hua Nan | SnY | [hncb.com.tw](https://www.hncb.com.tw/wps/portal/HNCB/msg/co-management/pb-best-offer/c1/t1/116sny-new) |
| Taichung | Lolly Bank | [lollybank.com.tw](https://www.lollybank.com.tw/newsDetail.html?id=820e48b0-f204-41c3-966c-2f6d18695c03) |

The full list of addresses is in [`config/banks.yaml`](config/banks.yaml).

### Checked but not included

The list of banks to check comes from the regulator's [digital account statistics](https://www.banking.gov.tw/ch/home.jsp?id=591&parentpath=0%2C590&mcustomize=multimessage_view.jsp&dataserno=201911270001&dtable=Disclosure): 36 banks offered digital accounts at the end of June 2026. Twenty-two are included; the 14 below were checked and left out. Only offers the bank states are for its digital account are included, not ones that also cover ordinary branch accounts.

| Bank | Why it is not included (checked 2026/12/25) |
|---|---|
| E.SUN | Its site [says](https://www.esunbank.com/zh-tw/about/faq/content?q=online_account%2F030) digital accounts earn the standard posted rate, with no separate offer |
| Cathay United | Its [savings offer](<https://www.cathaybk.com.tw/cathaybk/personal/campaigns/ebanking/secmission>) is for accounts linked to a brokerage, including ordinary branch accounts, not for the digital account |
| CTBC | No savings offer was found on its [digital account page](<https://www.ctbcbank.com/twrbo/zh_tw/dep_index/dep_product/dep_degital_index.html>) |
| HSBC | It has a [new-customer offer](<https://www.hsbc.com.tw/accounts/time-deposit/offers/extra/>), but only for balances of NT$750,000 or more; the tool cannot show minimum balances yet |
| Standard Chartered | The [last offer](<https://service.standardchartered.com.tw/tw/ssl/campaign/casa/index.html>) ended 2026/12/20 and no new one was found |
| Bank of Kaohsiung | [Its site](<https://ssl.bok.com.tw/hoyaa/hoyaa.html>) only shows a 2025 offer that has ended |
| DBS | [Its site](<https://www.dbs.com.tw/personal-zh/deposits/your-accounts/millennial-account>) says the account earns the standard posted rate |
| Taipei Star | The [rate table](<https://www.taipeistarbank.com.tw/DepositExchange/DepositRates>) only has a posted rate for digital accounts, with no separate offer |
| Shin Kong, Hwatai, COTA | No savings offer was found on their digital account pages |
| Sunny | It has an [offer](<https://www.sunnybank.com.tw/activityevent/20260701iSunny/web.html>) until 2026/12/31, but the terms are an image, so quotes cannot be checked |
| EnTie | [Up to 1.05%](<https://www.entiebank.com.tw/EntieWebMigrateFiles/1080424/1080424.htm>), but only from NT$200,000; the tool cannot show minimum balances yet |
| King's Town | No savings offer was found on its [goyee page](<https://goyee.ktb.com.tw/CUST/#/product/product1>) |

The program says openly that it is automated and does not pose as a browser. Two sites it cannot read (Bank of Taiwan and Taichung) are opened by your agent in a real browser; without one, those banks are skipped.

When a bank only states a margin over its posted rate, the current posted rate comes from the central bank's [open data](https://data.gov.tw/dataset/9464).

Only official pages that can be read without logging in are used. Offer pages sometimes move; your agent will tell you when one cannot be read. To add a bank, ask your agent to follow the "新增銀行" (adding a bank) section in `AGENTS.md`.

## Commands

Your agent runs these for you, but you can also run them yourself:

| Command | What it does |
|---|---|
| `uv run rates prepare` | Downloads the pages and lists the files for the agent to read |
| `uv run rates finish` | Checks what the agent read and builds the page |
| `uv run rates open` | Opens the page. Your changes are saved in the browser; use 下載備份 (download backup) and 還原 (restore) at the bottom of the page to keep a copy |

## License

The code is under the [MIT License](LICENSE). The bank icons in `src/app/site/icons/` are not covered; they belong to the banks. The page uses the [Huninn](https://github.com/justfont/Huninn) font by justfont, under the [SIL Open Font License](src/app/site/fonts/OFL.txt).

## Disclaimer

This project is not affiliated with any bank. Trademarks belong to their owners. Rates can change at any time, and the banks' own announcements are final. Nothing here is investment or financial advice.
