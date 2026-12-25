# Taiwan Digital Bank Savings Rates

[繁體中文](README.md) | English

Use the AI agent you already have (an assistant that can read and write files and run commands, such as Claude Code, Codex, OpenCode or Gemini CLI) to collect savings offers from Taiwan's digital banks and see which one pays the most. Everything runs on your own computer.

**[Try it online](https://aexss12378.github.io/tw-digital-bank-rates/)**: nothing to install, works on a phone. This demo shows the rates from the date at the top of the page and does not update itself.

- **Ranking**: offers are split into "high rate lasts 3 months or more" and "high rate lasts under 3 months", so a high rate that lasts only a few days never tops the main list.
- **Piggy bank**: drop in the accounts you have to see roughly how much you earn each month and which offers end soon.
- **Rates you can actually get**: accounts you already have are calculated with existing-customer rates.

No API key is needed. It uses your own agent and its plan. Your accounts and amounts stay in your browser.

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

The full list of addresses is in [`config/banks.yaml`](config/banks.yaml).

Only official pages that can be read without logging in are used. Offer pages sometimes move; your agent will tell you when one cannot be read. To add a bank, ask your agent to follow the "新增銀行" (adding a bank) section in `AGENTS.md`.

## Commands

Your agent runs these for you, but you can also run them yourself:

| Command | What it does |
|---|---|
| `uv run rates prepare` | Downloads the pages and lists the files for the agent to read |
| `uv run rates finish` | Checks what the agent read and builds the page |
| `uv run rates open` | Opens the page |

## License

The code is under the [MIT License](LICENSE). The bank icons in `src/app/site/icons/` are not covered; they belong to the banks. The page uses the [Huninn](https://github.com/justfont/Huninn) font by justfont, under the [SIL Open Font License](src/app/site/fonts/OFL.txt).

## Disclaimer

This project is not affiliated with any bank. Trademarks belong to their owners. Rates can change at any time, and the banks' own announcements are final. Nothing here is investment or financial advice.
